# eval/eval_retrieval.py
# Retrieval evaluation: dense (all-MiniLM-L6-v2 + Chroma L2 distance) vs BM25.
#
#   - Recall@1, Recall@4 and MRR, overall and by gold_topic
#     (a chunk is relevant if its metadata "topic" == gold_topic).
#     Cases with gold_topic == "none" have no relevant chunk in the KB and are
#     excluded from recall/MRR, but used for the distance analysis.
#   - Distribution of dense distance scores (relevant vs irrelevant chunks,
#     and best match for out-of-KB queries) to choose a sensible threshold.
#
# Usage (from repo root):  python eval/eval_retrieval.py
# Writes: eval/outputs/retrieval_results.json, eval/outputs/retrieval_report.md

import json
import statistics

import numpy as np

from common import (OUTPUT_DIR, DEPLOYED_DISTANCE_THRESHOLD, load_testset,
                    load_kb_chunks, symptom_summary, md_table)
from baselines import BM25Retriever

K_VALUES = (1, 4)  # 4 == rag_chain.RETRIEVAL_K


def load_embedder():
    from langchain_huggingface import HuggingFaceEmbeddings
    from rag_chain import EMBED_MODEL
    return HuggingFaceEmbeddings(
        model_name=EMBED_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


def dense_rank(query_vec, chunks) -> list[tuple[int, float]]:
    """Exact nearest neighbours by squared L2 distance — the score Chroma's
    default 'l2' space returns from similarity_search_with_score()."""
    q = np.asarray(query_vec)
    dists = [float(np.sum((q - np.asarray(c["embedding"])) ** 2)) for c in chunks]
    return sorted(enumerate(dists), key=lambda x: x[1])


def rank_metrics(ranked_ids: list[int], chunks, gold_topic: str) -> dict:
    rel = [i for i, c in enumerate(chunks) if c["meta"].get("topic") == gold_topic]
    first = next((r for r, i in enumerate(ranked_ids, 1) if i in rel), None)
    m = {f"recall@{k}": float(first is not None and first <= k) for k in K_VALUES}
    m["rr"] = 1.0 / first if first else 0.0
    m["first_relevant_rank"] = first
    return m


def summarise(values):
    if not values:
        return {"n": 0}
    v = sorted(values)
    q = statistics.quantiles(v, n=4) if len(v) > 1 else [v[0]] * 3
    return {"n": len(v), "min": v[0], "p25": q[0], "median": q[1], "p75": q[2], "max": v[-1]}


def main():
    cases = load_testset()
    raw_chunks = load_kb_chunks(dedupe=False)
    chunks = load_kb_chunks(dedupe=True)
    embedder = load_embedder()
    bm25 = BM25Retriever(chunks)

    kb_info = {
        "chunks_in_collection": len(raw_chunks),
        "unique_chunk_texts": len(chunks),
        "unique_sources": sorted({c["meta"].get("source", "?") for c in raw_chunks}),
        "topics": sorted({c["meta"].get("topic", "?") for c in chunks}),
    }
    print("KB:", json.dumps(kb_info))

    per_case = []
    dist_relevant, dist_irrelevant, dist_oov_top1 = [], [], []
    for case in cases:
        q = symptom_summary(case)
        qv = embedder.embed_query(q)
        dense = dense_rank(qv, chunks)
        dense_raw = dense_rank(qv, raw_chunks)
        bm = bm25.rank(q)
        row = {
            "case_id": case["case_id"],
            "species": case["species"],
            "gold_topic": case["gold_topic"],
            "dense_top4": [(chunks[i]["meta"].get("topic"), round(d, 4)) for i, d in dense[:4]],
            "bm25_top4": [(chunks[i]["meta"].get("topic"), round(s, 4)) for i, s in bm[:4]],
            # As deployed (with any duplicate chunks): how many distinct texts in top-4?
            "dense_raw_unique_in_top4": len({raw_chunks[i]["text"] for i, _ in dense_raw[:4]}),
        }
        if case["gold_topic"] != "none":
            row["dense"] = rank_metrics([i for i, _ in dense], chunks, case["gold_topic"])
            row["bm25"] = rank_metrics([i for i, _ in bm], chunks, case["gold_topic"])
            for i, d in dense:
                (dist_relevant if chunks[i]["meta"].get("topic") == case["gold_topic"]
                 else dist_irrelevant).append(d)
        else:
            dist_oov_top1.append(dense[0][1])
        per_case.append(row)

    # ── Aggregate metrics ─────────────────────────────────────────────────────
    scored = [r for r in per_case if "dense" in r]
    topics = sorted({r["gold_topic"] for r in scored})

    def agg(rows, system):
        n = len(rows)
        return {
            "n": n,
            **{f"recall@{k}": sum(r[system][f"recall@{k}"] for r in rows) / n for k in K_VALUES},
            "mrr": sum(r[system]["rr"] for r in rows) / n,
        }

    overall = {s: agg(scored, s) for s in ("dense", "bm25")}
    by_topic = {t: {s: agg([r for r in scored if r["gold_topic"] == t], s)
                    for s in ("dense", "bm25")} for t in topics}

    # ── Distance distribution & threshold sweep ───────────────────────────────
    distances = {
        "relevant_chunk": summarise(dist_relevant),
        "irrelevant_chunk": summarise(dist_irrelevant),
        "out_of_kb_query_top1": summarise(dist_oov_top1),
    }
    candidates = sorted({0.8, 1.0, 1.1, 1.2, 1.3, 1.5, DEPLOYED_DISTANCE_THRESHOLD})
    sweep = []
    for t in candidates:
        sweep.append({
            "threshold": t,
            "relevant_kept": sum(d < t for d in dist_relevant) / max(len(dist_relevant), 1),
            "irrelevant_kept": sum(d < t for d in dist_irrelevant) / max(len(dist_irrelevant), 1),
            "out_of_kb_top1_kept": sum(d < t for d in dist_oov_top1) / max(len(dist_oov_top1), 1),
        })
    separable = bool(dist_relevant and (dist_irrelevant or dist_oov_top1) and
                     max(dist_relevant) < min(dist_irrelevant + dist_oov_top1))

    results = {
        "kb": kb_info, "overall": overall, "by_topic": by_topic,
        "distances": distances, "threshold_sweep": sweep,
        "relevant_vs_rest_separable": separable,
        "raw_distances": {"relevant": dist_relevant, "irrelevant": dist_irrelevant,
                          "out_of_kb_top1": dist_oov_top1},
        "per_case": per_case,
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "retrieval_results.json").write_text(json.dumps(results, indent=2))

    # ── Markdown report fragment ──────────────────────────────────────────────
    f3 = lambda x: f"{x:.3f}"
    md = ["### Knowledge base",
          md_table(["Chunks in collection", "Unique chunk texts", "Unique sources", "Topics"],
                   [[kb_info["chunks_in_collection"], kb_info["unique_chunk_texts"],
                     len(kb_info["unique_sources"]), ", ".join(kb_info["topics"])]]),
          "",
          f"### Retrieval (n = {len(scored)} in-KB cases; deduplicated chunks)",
          md_table(["System", "Recall@1", "Recall@4", "MRR"],
                   [[s, f3(m["recall@1"]), f3(m["recall@4"]), f3(m["mrr"])]
                    for s, m in overall.items()]),
          "",
          "### By gold_topic",
          md_table(["gold_topic", "n", "Dense R@1", "Dense R@4", "Dense MRR",
                    "BM25 R@1", "BM25 R@4", "BM25 MRR"],
                   [[t, m["dense"]["n"], f3(m["dense"]["recall@1"]), f3(m["dense"]["recall@4"]),
                     f3(m["dense"]["mrr"]), f3(m["bm25"]["recall@1"]), f3(m["bm25"]["recall@4"]),
                     f3(m["bm25"]["mrr"])] for t, m in by_topic.items()]),
          "",
          "### Dense distance distribution (squared L2 on normalised embeddings; lower = closer)",
          md_table(["Group", "n", "min", "p25", "median", "p75", "max"],
                   [[g, s["n"], *(f3(s[k]) if s["n"] else "-" for k in
                                  ("min", "p25", "median", "p75", "max"))]
                    for g, s in distances.items()]),
          "",
          f"Relevant chunks fully separable from irrelevant/out-of-KB by a single threshold: **{separable}**",
          "",
          "### Threshold sweep (fraction of chunks with distance < threshold)",
          md_table(["Threshold", "Relevant kept", "Irrelevant kept", "Out-of-KB top-1 kept"],
                   [[r["threshold"], f3(r["relevant_kept"]), f3(r["irrelevant_kept"]),
                     f3(r["out_of_kb_top1_kept"])] for r in sweep]),
          "",
          "### Per case (dense vs BM25 top-4 topics)",
          md_table(["case", "gold_topic", "Dense top-4 (topic, dist)", "BM25 top-4 (topic, score)",
                    "Distinct texts in deployed top-4"],
                   [[r["case_id"], r["gold_topic"],
                     "; ".join(f"{t} {d:.3f}" for t, d in r["dense_top4"]),
                     "; ".join(f"{t} {s:.2f}" for t, s in r["bm25_top4"]),
                     r["dense_raw_unique_in_top4"]] for r in per_case]),
          ]
    text = "\n".join(md)
    (OUTPUT_DIR / "retrieval_report.md").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
