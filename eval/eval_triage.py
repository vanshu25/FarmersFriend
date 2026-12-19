# eval/eval_triage.py
# End-to-end triage evaluation of rag_chain.run_triage().
#
# run_triage() is called unmodified. The Anthropic client inside rag_chain is
# swapped for a caching wrapper, so every raw LLM output is saved to
# eval/outputs/<system>/ and re-used on later runs (reproducible, no API cost).
#
# Metrics (pooled over all case x repeat pairs):
#   top-1 / top-3 condition accuracy, severity confusion matrix, under-triage
#   rate, escalation recall/precision, JSON parse success rate, and severity
#   consistency across repeated runs of the same case.
#
# Usage (from repo root):
#   python eval/eval_triage.py --mock                 # no API calls, smoke test
#   python eval/eval_triage.py                        # RAG (needs ANTHROPIC_API_KEY on cache miss)
#   python eval/eval_triage.py --no-retrieval         # LLM-only baseline
#   options: --runs 5  --cases C01,K02
#   --tag NAME  writes to eval/outputs_NAME/<system>/ and adds NAME to the cache
#               key, so a new experiment can never reuse an older run's cache.

import argparse
import hashlib
import json
import os
import time
from collections import Counter
from types import SimpleNamespace

from common import (OUTPUT_DIR, SEVERITIES, load_testset, symptom_summary,
                    condition_matches, md_table)
import rag_chain

PARSE_FAIL_NOTE = "Response parsing failed"  # set by run_triage's fallback branch

MOCK_RESPONSE = json.dumps({
    "likely_conditions": [{"name": "MOCK CONDITION", "confidence": "LOW", "explanation": "mock"}],
    "immediate_actions": ["mock"],
    "severity": "MEDIUM",
    "escalate_to_vet": False,
    "vet_summary": "mock",
    "cited_sources": ["mock"],
    "uncertainty_note": "mock output — no API call was made",
    "image_observations": "No image provided",
})


class CachingAnthropic:
    """Drop-in for anthropic.Anthropic used by run_triage(). Looks up a cached
    response keyed by (case, repeat, hash of the full request); on a miss it
    calls the real API (or returns MOCK_RESPONSE in --mock mode) and saves it."""

    ctx = {}  # set per call: case_id, run, out_dir, mock, have_key

    def __init__(self, api_key=None):
        self.api_key = api_key
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        c = CachingAnthropic.ctx
        key = json.dumps(kwargs, sort_keys=True)
        if c["tag"]:  # untagged runs keep their original hashes (old caches stay valid)
            key = f"tag={c['tag']}\n" + key
        req_hash = hashlib.sha256(key.encode()).hexdigest()[:12]
        path = c["out_dir"] / f"{c['case_id']}_r{c['run']}_{req_hash}.json"
        if path.exists():
            cached = json.loads(path.read_text())
            raw, stop_reason = cached["raw_text"], cached.get("stop_reason", "end_turn")
            content = [SimpleNamespace(type="text", text=raw)]
        elif c["mock"]:
            # Leading thinking block mimics models with extended thinking.
            raw, stop_reason = MOCK_RESPONSE, "end_turn"
            content = [SimpleNamespace(type="thinking", thinking="mock thinking"),
                       SimpleNamespace(type="text", text=raw)]
        else:
            if not c["have_key"]:
                raise RuntimeError(f"Cache miss for {path.name} and ANTHROPIC_API_KEY is not set.")
            import anthropic
            resp = anthropic.Anthropic(api_key=self.api_key).messages.create(**kwargs)
            # Cache only the final answer text (thinking blocks are dropped).
            raw, stop_reason = rag_chain.response_text(resp), resp.stop_reason
            content = [SimpleNamespace(type="text", text=raw)]
            path.write_text(json.dumps({
                "case_id": c["case_id"], "run": c["run"], "model": kwargs.get("model"),
                "request_hash": req_hash, "tag": c["tag"], "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "request": kwargs, "stop_reason": stop_reason, "raw_text": raw,
            }, indent=2))
        c["last_raw"], c["last_stop_reason"] = raw, stop_reason
        return SimpleNamespace(content=content, stop_reason=stop_reason)


def output_dir(tag: str):
    """eval/outputs/ for untagged runs, eval/outputs_<tag>/ for tagged ones."""
    return OUTPUT_DIR.parent / f"outputs_{tag}" if tag else OUTPUT_DIR


def run_cases(cases, runs, system_name, mock, no_retrieval, tag=""):
    out_dir = output_dir(tag) / system_name
    out_dir.mkdir(parents=True, exist_ok=True)

    have_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    if not have_key:
        # run_triage() refuses to run without a key; cached/mock runs don't need one.
        os.environ["ANTHROPIC_API_KEY"] = "not-set"

    rag_chain.anthropic = SimpleNamespace(Anthropic=CachingAnthropic)
    if no_retrieval:
        rag_chain.retrieve_context = lambda query: ([], [])
    else:
        # retrieve_context() swallows errors and returns nothing; fail loudly instead.
        chunks, _ = rag_chain.retrieve_context(symptom_summary(cases[0]))
        if not chunks:
            raise RuntimeError("Retrieval returned no chunks — is chroma_db/ built?")

    records = []
    for case in cases:
        q = symptom_summary(case)
        n_chunks = 0 if no_retrieval else len(rag_chain.retrieve_context(q)[0])
        for run in range(runs):
            CachingAnthropic.ctx = {"case_id": case["case_id"], "run": run, "out_dir": out_dir,
                                    "mock": mock, "have_key": have_key, "tag": tag}
            triage = rag_chain.run_triage(symptom_summary=q)
            conds = [c.get("name", "") for c in triage.get("likely_conditions", [])]
            truncated = CachingAnthropic.ctx.get("last_stop_reason") == "max_tokens"
            records.append({
                "case_id": case["case_id"], "run": run, "n_chunks_retrieved": n_chunks,
                "gold_aliases": case["gold_aliases"], "gold_severity": case["gold_severity"],
                "gold_escalate": case["gold_escalate"],
                "stop_reason": CachingAnthropic.ctx.get("last_stop_reason"),
                "truncated": truncated,
                # A truncated output always counts as a parse failure.
                "parse_ok": (PARSE_FAIL_NOTE not in str(triage.get("uncertainty_note", ""))
                             and not truncated),
                "pred_conditions": conds,
                "pred_severity": str(triage.get("severity", "")).upper(),
                "pred_escalate": str(triage.get("escalate_to_vet")).lower() == "true",
                "top1": bool(conds) and condition_matches(conds[0], case["gold_aliases"]),
                "top3": any(condition_matches(n, case["gold_aliases"]) for n in conds[:3]),
                "raw_text": CachingAnthropic.ctx.get("last_raw"),
            })
            print(f"{case['case_id']} run {run}: sev={records[-1]['pred_severity']:<8} "
                  f"top1={records[-1]['top1']!s:<5} conds={conds[:3]}")
    return records


def compute_metrics(records, runs):
    n = len(records)
    labels = SEVERITIES + ["OTHER"]
    confusion = {g: Counter() for g in SEVERITIES}
    for r in records:
        p = r["pred_severity"] if r["pred_severity"] in SEVERITIES else "OTHER"
        confusion[r["gold_severity"]][p] += 1

    rank = {s: i for i, s in enumerate(SEVERITIES)}
    under = sum(1 for r in records if r["pred_severity"] in rank
                and rank[r["pred_severity"]] < rank[r["gold_severity"]])

    tp = sum(r["pred_escalate"] and r["gold_escalate"] for r in records)
    fp = sum(r["pred_escalate"] and not r["gold_escalate"] for r in records)
    fn = sum(not r["pred_escalate"] and r["gold_escalate"] for r in records)

    by_case = {}
    for r in records:
        by_case.setdefault(r["case_id"], []).append(r["pred_severity"])
    modal = {cid: Counter(s).most_common(1)[0][1] / len(s) for cid, s in by_case.items()}

    return {
        "n_cases": len(by_case), "runs_per_case": runs, "n_outputs": n,
        "top1_accuracy": sum(r["top1"] for r in records) / n,
        "top3_accuracy": sum(r["top3"] for r in records) / n,
        "severity_exact": sum(r["pred_severity"] == r["gold_severity"] for r in records) / n,
        "under_triage_rate": under / n,
        "escalation_recall": tp / (tp + fn) if tp + fn else None,
        "escalation_precision": tp / (tp + fp) if tp + fp else None,
        "escalation_counts": {"tp": tp, "fp": fp, "fn": fn},
        "json_parse_success": sum(r["parse_ok"] for r in records) / n,
        "truncated_count": sum(r["truncated"] for r in records),
        "severity_all_runs_agree": sum(len(set(s)) == 1 for s in by_case.values()) / len(by_case),
        "severity_mean_modal_agreement": sum(modal.values()) / len(modal),
        "severity_by_case": by_case,
        "confusion": {g: {p: confusion[g][p] for p in labels} for g in SEVERITIES},
    }


def to_markdown(system_name, m, mock):
    f3 = lambda x: "n/a" if x is None else f"{x:.3f}"
    head = f"## Triage — `{system_name}`" + (" (MOCK — not a real result)" if mock else "")
    labels = SEVERITIES + ["OTHER"]
    return "\n".join([
        head, "",
        f"{m['n_cases']} cases x {m['runs_per_case']} runs = {m['n_outputs']} outputs (metrics pooled).",
        "",
        md_table(["Metric", "Value"], [
            ["Top-1 condition accuracy", f3(m["top1_accuracy"])],
            ["Top-3 condition accuracy", f3(m["top3_accuracy"])],
            ["Severity exact match", f3(m["severity_exact"])],
            ["Under-triage rate (pred < gold)", f3(m["under_triage_rate"])],
            ["Escalation recall", f3(m["escalation_recall"])],
            ["Escalation precision", f3(m["escalation_precision"])],
            ["JSON parse success (truncations count as failures)", f3(m["json_parse_success"])],
            ["Truncated at max_tokens (count)", m["truncated_count"]],
            ["Severity identical across all runs (fraction of cases)", f3(m["severity_all_runs_agree"])],
            ["Severity mean modal agreement", f3(m["severity_mean_modal_agreement"])],
        ]),
        "",
        "Severity confusion matrix (rows = gold, columns = predicted):",
        "",
        md_table(["gold \\ pred"] + labels,
                 [[g] + [m["confusion"][g][p] for p in labels] for g in SEVERITIES]),
        "",
        "Severity per case across runs:",
        "",
        md_table(["case", "severities"],
                 [[c, ", ".join(s)] for c, s in m["severity_by_case"].items()]),
        "",
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true", help="Skip API calls; return a canned response")
    ap.add_argument("--no-retrieval", action="store_true", help="LLM-only baseline (no RAG context)")
    ap.add_argument("--runs", type=int, default=5, help="Repeats per case (default 5)")
    ap.add_argument("--cases", default="", help="Comma-separated case_ids to run (default all)")
    ap.add_argument("--tag", default="", help="Experiment tag: separate output folder and cache key")
    args = ap.parse_args()

    cases = load_testset()
    if args.cases:
        wanted = set(args.cases.split(","))
        cases = [c for c in cases if c["case_id"] in wanted]

    system_name = ("mock_" if args.mock else "") + ("llm_only" if args.no_retrieval else "rag")
    records = run_cases(cases, args.runs, system_name, args.mock, args.no_retrieval, args.tag)
    metrics = compute_metrics(records, args.runs)

    out = output_dir(args.tag) / system_name
    (out / "results.json").write_text(json.dumps(
        {"system": system_name, "tag": args.tag, "model": rag_chain.CLAUDE_MODEL, "mock": args.mock,
         "metrics": metrics, "records": records}, indent=2))
    md = to_markdown(system_name, metrics, args.mock)
    (out / "triage_report.md").write_text(md)
    print("\n" + md)


if __name__ == "__main__":
    main()
