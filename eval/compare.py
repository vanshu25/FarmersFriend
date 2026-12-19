# eval/compare.py
# Compare saved triage runs side by side (no API calls) and measure
# "retrieved-context contamination".
#
# Contamination hit: an output's differential (likely_conditions) contains a
# condition that matches an OFF-TOPIC document that was actually in that
# output's prompt (doc topic != gold_topic) and does not match the gold
# condition. Each (output, off-topic doc) pair counts at most once.
# For the LLM-only baseline nothing is retrieved; it is scored against the
# union of off-topic docs any RAG configuration retrieved for that case, as a
# reference for how often the model names those conditions anyway. The row
# "Hits on (case, doc) pairs LLM-only never names" excludes those.
#
# Usage (from repo root):  python eval/compare.py
# Writes: eval/outputs/comparison.md

import json
import re
from pathlib import Path

from common import OUTPUT_DIR, ROOT, SEVERITIES, load_testset, condition_matches, md_table

CONFIGS = [  # (label, results dir)
    ("LLM-only", "eval/outputs/llm_only"),               # independent of DB and threshold
    ("RAG original", "eval/outputs_before/rag"),         # 32 duplicated chunks, threshold 1.5
    ("RAG dedup", "eval/outputs_after_dedup/rag"),        # 8 chunks, threshold 1.5
    ("RAG dedup + thr 1.0", "eval/outputs_thr1/rag"),   # 8 chunks, threshold 1.0
    ("RAG dedup + thr 1.0 + honest source labels", "eval/outputs_prompt_fix/rag"),  # tag prompt_fix
]

# Condition names that each KB document (by topic) is about.
TOPIC_CONDITION = {
    "respiratory": r"\bbrd\b|bovine respiratory|shipping fever|pneumonia",
    "mastitis": r"mastitis",
    "lameness": r"foot ?rot|sole ulcer|white line",
    "footrot": r"foot ?rot",
    "bloat": r"bloat|tympany",
    "newcastle": r"newcastle",
    "coccidiosis": r"coccidiosis",
    "ped": r"porcine epidemic|\bped\b",
}


# How a free-text citation names a KB document (by topic). The prompt contains
# only chunk texts, no source names, so citations are descriptions.
CITE_TOPIC = {
    "respiratory": r"respiratory|\bbrd\b",
    "mastitis": r"mastitis",
    "lameness": r"lameness",
    "footrot": r"foot ?rot (in|of) sheep|sheep foot ?rot",
    "bloat": r"bloat",
    "newcastle": r"newcastle",
    "coccidiosis": r"coccidiosis",
    "ped": r"porcine|\bped\b|swine|\bpigs?\b",
}
# Citation entries that only say "general knowledge / nothing retrieved".
GENERAL_KNOWLEDGE = (r"general (veterinary |poultry |livestock |poultry health |livestock health )?knowledge"
                     r"|no (retrieved|specific) (document|source)|none of the retrieved"
                     r"|no documents? (were |was )?retrieved")
EXTENSION_LABEL = r"extension|usda|fact ?sheet"
# A mention of extension/USDA that is negated or marked synthetic is not a mislabel.
NOT_EXTENSION = r"synthetic|placeholder|\bnot (an? )?(official )?(agricultural )?(extension|usda)"
# Answer text that presents retrieved text as an extension/USDA document.
EXT_DOC_ELSEWHERE = (r"[^.\"]*\b(extension (document|guidance|guide|information|excerpt|source|material|description|text)s?"
                     r"|usda|fact ?sheet)\b[^.\"]*")
NEGATED_ELSEWHERE = NOT_EXTENSION + r"|\bno\b[^.]{0,60}\b(extension|usda)"
LABEL_LINE = r"^\[S(\d+)\] .+$"  # source label lines in the prompt-fix format


def parse_output(raw: str) -> dict:
    """Same fence-stripping + json.loads as rag_chain.run_triage()."""
    t = raw.strip()
    if t.startswith("```"):
        t = t.split("```")[1]
        if t.startswith("json"):
            t = t[4:]
    return json.loads(t)


def classify_citation(text: str, retrieved: list[str], labels: dict | None = None) -> str:
    """'general' (no document claimed), 'valid' (all named docs were in the
    prompt), 'invalid' (names a doc not in the prompt) or 'unresolved'.
    labels: {"1": "respiratory", ...} from the prompt's [Sn] label lines."""
    ids = re.findall(r"\[S(\d+)\]", text)
    if ids and labels is not None:
        return "valid" if all(i in labels for i in ids) else "invalid"
    if re.search(GENERAL_KNOWLEDGE, text, re.I):
        return "general"
    topics = {t for t, p in CITE_TOPIC.items() if re.search(p, text, re.I)}
    if "footrot" in topics:
        topics.discard("lameness")  # the sheep foot rot doc lists lameness as a sign
    if not topics:
        return "unresolved"
    return "valid" if topics <= set(retrieved) else "invalid"


def escalation_stats(records, pred_fn) -> dict:
    tp = sum(pred_fn(r) and r["gold_escalate"] for r in records)
    fp = sum(pred_fn(r) and not r["gold_escalate"] for r in records)
    fn = sum(not pred_fn(r) and r["gold_escalate"] for r in records)
    return {"tp": tp, "fp": fp, "fn": fn,
            "recall": tp / (tp + fn) if tp + fn else None,
            "precision": tp / (tp + fp) if tp + fp else None}


def kb_docs() -> dict[str, str]:
    """topic -> document text, from the synthetic docs in ingest.py."""
    from ingest import synthetic_fallback_docs
    return {d.metadata["topic"]: d.page_content for d in synthetic_fallback_docs()}


def load_config(results_dir: Path, docs: dict[str, str]) -> list[dict]:
    """Load results.json and attach the retrieved topics of each output, read
    from the cached request that produced it (matched on case, run, raw text)."""
    res = json.loads((results_dir / "results.json").read_text())
    for r in res["records"]:
        matches = []
        for f in results_dir.glob(f"{r['case_id']}_r{r['run']}_*.json"):
            cached = json.loads(f.read_text())
            if cached["raw_text"] == r["raw_text"]:
                matches.append(cached)
        if len(matches) != 1:
            raise RuntimeError(f"{results_dir}: {len(matches)} cache files match "
                               f"{r['case_id']} run {r['run']}")
        prompt = json.dumps(matches[0]["request"]["messages"], ensure_ascii=False)
        prompt_text = "".join(b.get("text", "") for m in matches[0]["request"]["messages"]
                              for b in m["content"] if isinstance(b, dict))
        label_lines = [m.group(0) for m in re.finditer(LABEL_LINE, prompt_text, re.M)]
        r["source_labels"] = label_lines
        r["label_topics"] = ({re.match(r"\[S(\d+)\]", l).group(1): l.split(" / ")[-1].split(" (")[0]
                              for l in label_lines} if label_lines else None)
        r["retrieved_topics"] = sorted(t for t, text in docs.items()
                                       if json.dumps(text, ensure_ascii=False)[1:-1] in prompt)
    return res


def contamination_hits(record, gold_topic, gold_aliases, offtopic_topics) -> list[str]:
    hits = set()
    for t in offtopic_topics:
        if t == gold_topic:
            continue
        for name in record["pred_conditions"]:
            if re.search(TOPIC_CONDITION[t], name, re.I) and not condition_matches(name, gold_aliases):
                hits.add(t)
    return sorted(hits)


def main():
    cases = {c["case_id"]: c for c in load_testset()}
    docs = kb_docs()
    loaded = []
    for label, d in CONFIGS:
        if not (ROOT / d / "results.json").exists():
            print(f"(skipping {label}: {d}/results.json not found)")
            continue
        loaded.append((label, load_config(ROOT / d, docs)))

    # Off-topic docs retrieved for each case in any RAG config (for the LLM-only reference)
    union_offtopic = {cid: set() for cid in cases}
    for label, res in loaded[1:]:
        for r in res["records"]:
            union_offtopic[r["case_id"]] |= set(r["retrieved_topics"]) - {cases[r["case_id"]]["gold_topic"]}

    contam = {}  # label -> case_id -> list of hit topics per run
    for label, res in loaded:
        contam[label] = {cid: [] for cid in cases}
        for r in res["records"]:
            c = cases[r["case_id"]]
            off = union_offtopic[r["case_id"]] if label == "LLM-only" else r["retrieved_topics"]
            contam[label][r["case_id"]].append(
                contamination_hits(r, c["gold_topic"], c["gold_aliases"], off))

    # Off-topic conditions the model names even without retrieval (per case)
    llm_named = {cid: {t for h in runs for t in h} for cid, runs in contam["LLM-only"].items()}

    f3 = lambda x: "n/a" if x is None else f"{x:.3f}"
    labels = [l for l, _ in loaded]
    M = [res["metrics"] for _, res in loaded]
    rows = [
        ["Model", *[res["model"] for _, res in loaded]],
        ["Outputs (cases x runs)", *[f"{m['n_cases']} x {m['runs_per_case']}" for m in M]],
        ["Retrieved docs per prompt (distinct)", *[
            "0" if l == "LLM-only" else
            "/".join(str(n) for n in sorted({len(r["retrieved_topics"]) for r in res["records"]}))
            for l, res in loaded]],
        ["Top-1 condition accuracy", *[f3(m["top1_accuracy"]) for m in M]],
        ["Top-3 condition accuracy", *[f3(m["top3_accuracy"]) for m in M]],
        ["Severity exact match", *[f3(m["severity_exact"]) for m in M]],
        ["Under-triage rate (pred < gold)", *[f3(m["under_triage_rate"]) for m in M]],
        ["Escalation recall", *[f3(m["escalation_recall"]) for m in M]],
        ["Escalation precision", *[f3(m["escalation_precision"]) for m in M]],
        ["Escalation TP / FP / FN", *[
            f"{m['escalation_counts']['tp']} / {m['escalation_counts']['fp']} / {m['escalation_counts']['fn']}"
            for m in M]],
        ["JSON parse success", *[f3(m["json_parse_success"]) for m in M]],
        ["Truncated at max_tokens", *[str(m.get("truncated_count", "n/a")) for m in M]],
        ["Severity identical across 3 runs (fraction of cases)", *[f3(m["severity_all_runs_agree"]) for m in M]],
        ["Severity mean modal agreement", *[f3(m["severity_mean_modal_agreement"]) for m in M]],
        ["Contamination hits (total, 30 outputs)", *[
            str(sum(len(h) for runs in contam[l].values() for h in runs)) for l in labels]],
        ["Outputs with >= 1 contamination hit", *[
            str(sum(bool(h) for runs in contam[l].values() for h in runs)) for l in labels]],
        ["Hits on (case, doc) pairs LLM-only never names", *[
            "-" if l == "LLM-only" else
            str(sum(t not in llm_named[cid] for cid, runs in contam[l].items() for h in runs for t in h))
            for l in labels]],
    ]
    out = ["## Comparison", "", md_table(["Metric", *labels], rows), ""]

    out += ["## Severity confusion matrices (rows = gold, columns = predicted)", ""]
    for label, m in zip(labels, M):
        out += [f"**{label}**", "",
                md_table(["gold \\ pred", *SEVERITIES, "OTHER"],
                         [[g, *[m["confusion"][g][p] for p in SEVERITIES + ["OTHER"]]] for g in SEVERITIES]),
                ""]

    out += ["## Contamination by case",
            "",
            "Cell = off-topic retrieved docs whose condition appears in the differential, per run "
            "(`-` = none). LLM-only is scored against the off-topic docs any RAG config retrieved "
            "for that case (reference only; nothing was retrieved).",
            ""]
    crow = []
    for cid, c in cases.items():
        retrieved = [", ".join(sorted({t for r in res["records"] if r["case_id"] == cid
                                       for t in r["retrieved_topics"]} - {c["gold_topic"]})) or "-"
                     for _, res in loaded[1:]]
        cells = [" / ".join(",".join(h) or "-" for h in contam[l][cid]) for l in labels]
        crow.append([cid, c["gold_topic"], *retrieved, *cells])
    out += [md_table(["case", "gold_topic",
                      *[f"off-topic retrieved: {l}" for l in labels[1:]],
                      *[f"hits: {l}" for l in labels]], crow), ""]

    out += ["## Severity per case (run 1 / run 2 / run 3)", ""]
    srow = []
    for cid, c in cases.items():
        cells = []
        for _, res in loaded:
            recs = sorted((r for r in res["records"] if r["case_id"] == cid), key=lambda r: r["run"])
            cells.append(" ".join(r["pred_severity"][0] for r in recs))
        srow.append([cid + (" (not in KB)" if c["gold_topic"] == "none" else ""),
                     c["gold_aliases"][0], c["gold_severity"], *cells])
    out += [md_table(["case", "gold condition", "gold severity", *labels], srow),
            "", "L/M/H/C = LOW/MEDIUM/HIGH/CRITICAL.", ""]

    out += ["## Per case predictions (run 1 / run 2 / run 3)", ""]
    prow = []
    for cid, c in cases.items():
        cells = []
        for _, res in loaded:
            recs = sorted((r for r in res["records"] if r["case_id"] == cid), key=lambda r: r["run"])
            cells.append(" / ".join(
                f"{(r['pred_conditions'] or ['-'])[0]}, {r['pred_severity']}, {'esc' if r['pred_escalate'] else 'no-esc'}"
                for r in recs))
        prow.append([cid + (" (not in KB)" if c["gold_topic"] == "none" else ""),
                     c["gold_aliases"][0], c["gold_severity"],
                     "esc" if c["gold_escalate"] else "no-esc", *cells])
    out += [md_table(["case", "gold condition", "gold severity", "gold escalate", *labels], prow), ""]

    # ── Escalation: three definitions ─────────────────────────────────────────
    high = lambda r: r["pred_severity"] in ("HIGH", "CRITICAL")
    defs = [
        ("(a) model flag `escalate_to_vet`", lambda r: r["pred_escalate"]),
        ("(b) severity in {HIGH, CRITICAL} (README)", high),
        ("(c) app vet alert: flag OR severity HIGH/CRITICAL (app.py)", lambda r: r["pred_escalate"] or high(r)),
    ]
    erow = []
    for name, fn in defs:
        st = [escalation_stats(res["records"], fn) for _, res in loaded]
        erow.append([name, *[f"{f3(x['recall'])} / {f3(x['precision'])} ({x['tp']}/{x['fp']}/{x['fn']})" for x in st]])
    erow.append(["Disagree: flag=True, severity LOW/MEDIUM", *[
        str(sum(r["pred_escalate"] and not high(r) for r in res["records"])) for _, res in loaded]])
    erow.append(["Disagree: flag=False, severity HIGH/CRITICAL", *[
        str(sum(not r["pred_escalate"] and high(r) for r in res["records"])) for _, res in loaded]])
    out += ["## Escalation under three definitions", "",
            "Cells: recall / precision (TP/FP/FN), 30 outputs per configuration. "
            "Gold = `gold_escalate`.", "",
            md_table(["Definition", *labels], erow), ""]

    # ── Citation validity ─────────────────────────────────────────────────────
    crow2 = {k: [] for k in ["entries", "general", "valid", "invalid", "unresolved",
                             "valid_share", "outputs_all_valid", "ext_label", "synthetic",
                             "exact_share", "synthetic_share", "still_ext_share", "ext_elsewhere"]}
    invalid_examples = []
    for label, res in loaded:
        cnt = {"general": 0, "valid": 0, "invalid": 0, "unresolved": 0}
        ext = syn = all_ok = exact = syn_doc = still_ext = ext_elsewhere = 0
        for r in res["records"]:
            cites = parse_output(r["raw_text"]).get("cited_sources", []) or []
            kinds = [classify_citation(c, r["retrieved_topics"], r["label_topics"]) for c in cites]
            for c, k in zip(cites, kinds):
                cnt[k] += 1
                if k in ("valid", "invalid", "unresolved"):
                    ext += bool(re.search(EXTENSION_LABEL, c, re.I))
                    exact += any(l in c for l in r["source_labels"])
                    syn_doc += "synthetic" in c.lower()
                    still_ext += bool(re.search(EXTENSION_LABEL, c, re.I)
                                      and not re.search(NOT_EXTENSION, c, re.I))
                syn += "synthetic" in c.lower()
                if k == "invalid":
                    invalid_examples.append(f"{label} {r['case_id']} run {r['run'] + 1}: {c[:160]}")
            all_ok += all(k in ("general", "valid") for k in kinds)
            # Same mislabel anywhere else in the answer (explanations, actions, notes...)
            other = {k: v for k, v in parse_output(r["raw_text"]).items() if k != "cited_sources"}
            ext_elsewhere += any(
                not re.search(NEGATED_ELSEWHERE, m.group(0), re.I)
                for m in re.finditer(EXT_DOC_ELSEWHERE, json.dumps(other, ensure_ascii=False), re.I))
        doc = cnt["valid"] + cnt["invalid"] + cnt["unresolved"]
        crow2["entries"].append(str(sum(cnt.values())))
        for k in cnt:
            crow2[k].append(str(cnt[k]))
        crow2["valid_share"].append(f3(cnt["valid"] / doc) if doc else "n/a")
        crow2["outputs_all_valid"].append(f"{all_ok} / {len(res['records'])}")
        crow2["ext_label"].append(f"{ext} / {doc}")
        crow2["synthetic"].append(str(syn))
        share = lambda x: f"{f3(x / doc)} ({x}/{doc})" if doc else "n/a"
        crow2["exact_share"].append(share(exact))
        crow2["synthetic_share"].append(share(syn_doc))
        crow2["still_ext_share"].append(share(still_ext))
        crow2["ext_elsewhere"].append("n/a" if label == "LLM-only" else f"{ext_elsewhere} / {len(res['records'])}")
    names = {
        "entries": "`cited_sources` entries",
        "general": "General-knowledge notes (no document claimed)",
        "valid": "Document citations: valid (doc was in the prompt)",
        "invalid": "Document citations: invalid (doc not in the prompt)",
        "unresolved": "Document citations: unresolved (no KB doc identifiable)",
        "valid_share": "Valid share of document citations",
        "outputs_all_valid": "Outputs whose citations are all valid or general",
        "ext_label": "Document citations calling the source extension/USDA/factsheet",
        "synthetic": "Citations mentioning 'synthetic'",
        "exact_share": "Share of document citations using an exact source label from the prompt",
        "synthetic_share": "Share of document citations identifying the source as synthetic",
        "still_ext_share": "Share of document citations still calling it extension/USDA (not negated)",
        "ext_elsewhere": "Outputs calling retrieved text extension/USDA outside cited_sources (not negated)",
    }
    out += ["## Citation validity", "",
            md_table(["Measure", *labels], [[names[k], *v] for k, v in crow2.items()]), ""]
    if invalid_examples:
        out += ["Invalid citations:", ""] + [f"- {e}" for e in invalid_examples] + [""]

    text = "\n".join(out)
    (OUTPUT_DIR / "comparison.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
