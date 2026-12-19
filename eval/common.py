# eval/common.py
# Shared helpers for the evaluation scripts: test-set loading, query
# formatting, knowledge-base loading and condition matching.

import csv
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = ROOT / "eval"
OUTPUT_DIR = EVAL_DIR / "outputs"
TESTSET = EVAL_DIR / "testset.csv"

# rag_chain.py uses relative paths (chroma_db/), so run from the repo root.
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

SPECIES_LABEL = {"cattle": "Cow", "chicken": "Chicken"}  # labels used by dialogue.py
SUPPORTED_SPECIES = set(SPECIES_LABEL)
SEVERITIES = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]

# Threshold used in rag_chain.retrieve_context().
from rag_chain import DISTANCE_THRESHOLD as DEPLOYED_DISTANCE_THRESHOLD  # noqa: E402


def load_testset(path: Path = TESTSET) -> list[dict]:
    """Load test cases; only cattle and chicken are allowed."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if r["species"] not in SUPPORTED_SPECIES:
            raise ValueError(f"{r['case_id']}: unsupported species {r['species']!r}")
        if r["gold_severity"] not in SEVERITIES:
            raise ValueError(f"{r['case_id']}: bad gold_severity {r['gold_severity']!r}")
        r["gold_escalate"] = r["gold_escalate"].strip().lower() == "true"
        r["gold_aliases"] = [a.strip() for a in r["gold_condition"].split("|") if a.strip()]
    return rows


def symptom_summary(case: dict) -> str:
    """Query text passed to retrieval / run_triage (mirrors the first line of
    dialogue.format_answers_for_prompt, then free-text symptoms)."""
    return f"Animal type: {SPECIES_LABEL[case['species']]}\nReported signs: {case['symptom_text']}"


def condition_matches(predicted_name: str, aliases: list[str]) -> bool:
    """True if any gold alias appears (case-insensitive) in the predicted name."""
    p = predicted_name.lower()
    return any(a.lower() in p for a in aliases)


def load_kb_chunks(dedupe: bool = True) -> list[dict]:
    """Read all chunks (text, metadata, stored embedding) straight from ChromaDB.
    With dedupe=True, exact-duplicate texts are collapsed to one chunk."""
    import chromadb
    from rag_chain import CHROMA_DIR, COLLECTION_NAME

    client = chromadb.PersistentClient(path=str(ROOT / CHROMA_DIR))
    col = client.get_collection(COLLECTION_NAME)
    data = col.get(include=["documents", "metadatas", "embeddings"])
    chunks, seen = [], set()
    for i, text in enumerate(data["documents"]):
        if dedupe and text in seen:
            continue
        seen.add(text)
        chunks.append({
            "id": data["ids"][i],
            "text": text,
            "meta": data["metadatas"][i] or {},
            "embedding": list(data["embeddings"][i]),
        })
    return chunks


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def md_table(headers: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)
