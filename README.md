# 🌾 Farmer's Friend — LLM Livestock Triage Assistant (RAG)

> Built at the **UIUC Precision Digital Agriculture Hackathon 2026** (Smart Livestock track).
> This `evaluation` branch adds a systematic evaluation of the RAG pipeline, plus the retrieval and prompt fixes it led to, on top of the team's hackathon build.

Farmer's Friend is a Streamlit app that helps farmers triage sick cattle and chickens. A farmer answers a guided set of symptom questions, can upload a photo, and gets a structured assessment: likely conditions, a severity level, immediate actions, and a vet alert with a pre-filled email when the case needs a veterinarian. It is a triage layer for the 24–72 hour gap before a vet is available, not a replacement for one.

**Stack:** Python · Streamlit · Claude (`claude-sonnet-5-5`, multimodal) · LangChain · ChromaDB · sentence-transformers

---

## Contents

1. [Key findings](#key-findings)
2. [What this branch adds](#what-this-branch-adds)
3. [How it works](#how-it-works)
4. [Quickstart](#quickstart)
5. [Repository structure](#repository-structure)
6. [Limitations](#limitations)
7. [Team](#team)

---

## Key findings

The RAG pipeline was evaluated in five configurations against an LLM-only baseline: 10 labelled cases (cattle and chicken), 3 runs each.

| Metric | LLM-only | RAG original | RAG dedup | RAG dedup + thr 1.0 | + honest source labels (current) |
|---|---|---|---|---|---|
| Top-1 condition accuracy | 1.000 | 1.000 | 0.967 | 1.000 | 1.000 |
| Severity exact match | 0.733 | 0.833 | 0.700 | 0.767 | 0.700 |
| Escalation recall | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Retrieval-induced contamination hits (of 30 outputs) | – | 6 | 18 | 11 | 9 |
| Document citations calling the source an extension/USDA document | n/a | 28 / 28 | 56 / 57 | 43 / 43 | 0 / 41 |

*RAG original* = the originally committed DB (4 duplicate copies of each document), distance threshold 1.5. *RAG dedup* = 8 unique chunks, threshold 1.5. Escalation uses the model's `escalate_to_vet` flag, which in this data matches the app's vet-alert rule.

- **Fixing duplicates exposed a second bug.** The original database held 4 copies of every document, so the model always saw one document repeated 4 times. Removing the duplicates let 4 *different* documents through a threshold that filtered almost nothing (93% of irrelevant chunks passed), and off-topic conditions in the model's differentials tripled (6 → 18 hits), e.g. bloat suggested for coughing steers.
- **Recalibrating the threshold reduced, but could not remove, contamination** (18 → 11). Some off-topic documents sit as close to the query as relevant ones, so no single distance cut-off separates them.
- **Honest source labels fixed misattributed citations.** The prompt had described synthetic placeholder text as "agricultural extension documents". After labelling each chunk with its real source, citations calling it extension/USDA material fell from 100% to 0%, and answers saying so elsewhere fell from 12/30 to 0/30.
- **Retrieval showed no diagnostic benefit on this test set.** The LLM-only baseline already reaches 100% top-1 accuracy, and severity differences between configurations are within run-to-run noise. No configuration under-triaged any case.

Full write-up, including retrieval metrics (dense vs BM25), threshold analysis, escalation definitions and the contamination method: **[`eval/report.md`](eval/report.md)**.

---

## What this branch adds

| Area | Change |
|---|---|
| **Evaluation framework** (`eval/`) | Labelled test set; retrieval eval (Recall@k, MRR, dense vs BM25); end-to-end triage eval (condition accuracy, severity confusion matrix, escalation recall/precision, JSON validity, run-to-run consistency); LLM-only baseline; response caching so every table reproduces without an API key |
| **Ingestion** (`ingest.py`) | Idempotent rebuild with content-hash IDs; the original code re-added every document on each run |
| **Retrieval** (`rag_chain.py`) | Distance threshold 1.5 → 1.0, chosen from the measured distance distributions; corrected the metric (squared L2, not cosine) |
| **Prompt** (`rag_chain.py`) | Each retrieved chunk is labelled with its real source (e.g. `[S1] synthetic_fallback / respiratory (cow)`); citations must use these labels or "general knowledge" |
| **Model migration** | `claude-sonnet-4-20250514` was retired, so live mode failed. Moved to `claude-sonnet-5-5`, handled its thinking blocks, and raised `max_tokens` to 4096 |
| **Documentation** | Rewrote the README to match the code: escalation logic, knowledge-base contents, chunking, Judge Mode default |

---

## How it works

```
Guided symptom Q&A (+ optional photo)
      │
      ▼
format_answers_for_prompt()     structured text summary          dialogue.py
      │
      ▼
Embed query                     all-MiniLM-L6-v2 (384-d, CPU)    rag_chain.py
      │
      ▼
ChromaDB top-4                  keep squared L2 distance < 1.0
      │
      ▼
build_user_prompt()             symptoms + source-labelled chunks
      │
      ▼
claude-sonnet-5-5               text + optional image
      │
      ▼
JSON triage result  ──►  result screen · vet alert · dashboard   app.py
```

### 1. Symptom collection (`dialogue.py`)
A guided question flow instead of free text keeps the input unambiguous:

| Input | Description |
|---|---|
| Species | Cattle or chicken (single bird or flock) |
| Issue type / duration | Physical, behavioural or both; same-day to over a week |
| Visible signs | Species-specific multi-select (e.g. limping, bloating, discharge) |
| Eating & drinking | Normal / reduced / not at all |
| Multiple animals affected | Yes / no / unsure |
| Body area | Species-specific (e.g. udder, hooves, respiratory) |
| Dynamic follow-ups | Hoof detail for limping cattle; respiratory / digestive / neurological branches for chickens |
| Animal ID | Links each triage to the animal's health history |

An optional photo is sent to Claude as a base64 image block alongside the text.

### 2. Retrieval (`rag_chain.py`, `ingest.py`)
- **Knowledge base:** 8 synthetic placeholder summaries written into `ingest.py` (`source = synthetic_fallback`), covering respiratory disease/BRD, mastitis, lameness, bloat, Newcastle disease and coccidiosis, plus one pig and one sheep topic. They are **not** official extension or USDA documents, and the prompt tells the model so. Real `.pdf`/`.txt` files can be added under `data/`.
- **Chunking:** `RecursiveCharacterTextSplitter`, 400 characters with 50-character overlap.
- **Embeddings:** `all-MiniLM-L6-v2`, normalised, so squared L2 distance = 2 − 2 × cosine similarity.
- **Vector store:** ChromaDB at `./chroma_db/` (collection `farmguard_livestock`); top-4 chunks with distance below `DISTANCE_THRESHOLD = 1.0`.

### 3. Assessment (`rag_chain.py`)
The system prompt asks Claude to rank 2–3 possible conditions, flag uncertainty, cite its sources, use farmer-friendly language and return JSON only:

```json
{
  "likely_conditions": [
    { "name": "Foot Rot", "confidence": "HIGH", "explanation": "..." }
  ],
  "immediate_actions": ["Examine hooves for swelling...", "..."],
  "severity": "MEDIUM",
  "escalate_to_vet": false,
  "vet_summary": "Pre-written paragraph for the vet email...",
  "cited_sources": ["[S1] synthetic_fallback / lameness (cow)", "general knowledge"],
  "uncertainty_note": "Cannot confirm without physical examination...",
  "image_observations": "Visible swelling noted on left rear hoof..."
}
```

Severity scale: LOW (monitor at home) · MEDIUM (act today) · HIGH (call vet today) · CRITICAL (emergency vet now).

### 4. Decision and action layer (`app.py`, `alert.py`)
The result screen always shows a colour-coded severity banner, ranked conditions with confidence badges, numbered actions, the uncertainty note, sources and any image observations.

| Condition | Vet alert | Vet contact |
|---|---|---|
| `escalate_to_vet = true`, or severity HIGH / CRITICAL | 🚨 "Vet Consultation Recommended" | Button opening a pre-filled `mailto:` email (simulated in Judge Mode) |
| Otherwise | Not shown | — |

The email uses the RFC 2368 `mailto:` scheme with the model's `vet_summary`, so it needs no external service. (`alert.py` also contains an optional Twilio SMS helper that the app does not call.)

### 5. Health records and dashboard (`animal_registry.py`)
Every triage is saved to a flat JSON file (`farm_data.json`) under the animal's ID, building a timeline per animal. The dashboard shows, per species: animals registered, health checks, high/critical incidents, vet alerts, a per-animal status table and the 10 most recent checks. A printable incident report summarises each triage.

> Note: new triage records are currently saved with `vet_alerted = False`, so the dashboard's vet-alert count only reflects the seeded demo records.

---

## Quickstart

```bash
git clone https://github.com/vanshu25/FarmersFriend.git && cd FarmersFriend
git checkout evaluation
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

**Run the app**

```bash
export ANTHROPIC_API_KEY="sk-ant-..."   # not needed in Judge Mode
streamlit run app.py                     # http://localhost:8501
```

Turn on **Judge Mode** in the sidebar (off by default) to run the full flow without an API key, using a cached HIGH-severity BRD result.

**Knowledge base.** `chroma_db/` ships pre-built with the 8 summaries used in the evaluation. If it is missing, or you add documents to `data/`, run `python ingest.py`; it rebuilds the collection from scratch.

**Reproduce the evaluation (no API key needed)**

```bash
python eval/eval_retrieval.py   # retrieval metrics (local embeddings only)
python eval/compare.py          # all triage tables, from cached model outputs
```

Re-running the triage eval itself (`python eval/eval_triage.py`) calls the API; see [`eval/report.md`](eval/report.md) for options.

**Deploy (Streamlit Community Cloud).** Push the repo, create an app at [share.streamlit.io](https://share.streamlit.io) pointing to `app.py`, and add `ANTHROPIC_API_KEY` under Secrets.

---

## Repository structure

```
FarmersFriend/
├── app.py               # Streamlit UI and session-state router
├── dialogue.py          # Guided question trees per species
├── rag_chain.py         # Retrieval, prompt construction, Claude call, JSON parsing
├── ingest.py            # Idempotent document ingestion into ChromaDB
├── alert.py             # mailto: vet alert (+ unused optional Twilio helper)
├── animal_registry.py   # Flat-file persistence (farm_data.json)
├── farm_data.json       # Demo animals and triage records
├── chroma_db/           # Pre-built vector store (8 synthetic summaries)
├── data/                # Optional source documents (PDF/TXT)
├── eval/                # Test set, evaluation scripts, cached outputs, report.md
└── requirements.txt
```

---

## Limitations

- **Synthetic knowledge base.** 8 hand-written placeholder summaries, not real extension or USDA material, so retrieval and threshold findings may not carry over to a real corpus.
- **Small, unreviewed test set.** 10 AI-drafted cases × 3 runs, awaiting expert veterinary review; the 1.0 threshold was also selected on these same cases, so results are optimistic.
- **No out-of-knowledge-base detection.** Cases the KB doesn't cover still retrieve 1–4 documents, and no distance threshold separates them from relevant matches.
- **Partial pipeline coverage.** The evaluation tests `run_triage()` with free-text symptoms, not the full guided dialogue, and does not test image input.
- **Not veterinary advice.** The app is a triage aid and always defers to a veterinarian for diagnosis and treatment.

Full list: [Limitations in `eval/report.md`](eval/report.md#limitations).

---

## Team

Built by Vanshika Namdev, Kritika Sukhramani, Allison Strackman at the UIUC Precision Digital Agriculture Hackathon 2026.
Evaluation, retrieval fixes and model migration on this branch: **Ting-Yun Chen** ([@cty9024](https://github.com/cty9024)).
