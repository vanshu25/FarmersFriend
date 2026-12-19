# 🌾 Farmer's Friend — AI-Powered Livestock Triage Assistant

> **UIUC Precision Digital Agriculture Hackathon 2026**
> Track: Smart Livestock — Enhancing animal welfare, health, and productivity with digital monitoring and decision support under real farm constraints.

---

## Problem Statement

### The Core Crisis: Veterinary Shortage
Rural America faces a severe vet shortage — over 200 million Americans live in federally designated Veterinary Shortage Areas. Agricultural vets are retiring faster than replacements enter the field, leaving many rural counties with zero large-animal practitioners.

### What That Causes
Without timely access to veterinary guidance, farmers face a critical 24–72 hour gap between noticing symptoms and getting professional help. In that window:

### Treatable conditions escalate into severe infections
Contagious diseases spread through herds undetected. Farmers can't distinguish "monitor for 48 hours" from "act now"
 
A single mismanaged case can cost $2,000–$3,000. A BRD outbreak can wipe out 5–10% of a herd.
Farmer's Friend fills exactly that gap — not replacing vets, but providing the triage layer that tells farmers what they're looking at, how urgent it is, and what to do right now.

---

## Solution Overview

Farmer's Friend is a conversational AI triage assistant built for farmers. A farmer selects their animal species (cattle or chicken), answers a guided set of symptom questions, optionally uploads a photo, and receives a structured AI-generated health assessment with:

- Ranked list of possible conditions with confidence levels
- Immediate action steps tailored to the symptoms
- A severity rating (LOW / MEDIUM / HIGH / CRITICAL)
- A vet-consultation alert when the model recommends escalation or severity is HIGH/CRITICAL
- A one-click pre-filled email to their veterinarian
- A persistent health dashboard tracking all animals over time

The system is designed for **zero technical overhead on the farmer's side** — no app install, no account, no vet degree required.

---

## Data Acquisition / Inputs

### Structured Symptom Collection
The dialogue engine (`dialogue.py`) collects inputs through a guided Q&A flow rather than free text, eliminating ambiguity:

| Input | Description |
|---|---|
| Species | Cattle or Chicken (single bird or flock) |
| Issue type | Physical / Behavioural / Both |
| Duration | Same-day → over a week |
| Visible signs | Multi-select per species (e.g. limping, bloating, discharge) |
| Eating & drinking status | Normal / Reduced / Not at all |
| Multiple animals affected | Yes / No / Unsure |
| Body area affected | Species-specific (e.g. udder, hooves, respiratory) |
| Dynamic follow-ups | Hoof detail injected for cattle with limping; RESP/DIGEST/NEURO branching for chickens |
| Animal ID | CO1–CO4 for cattle, CH1–CH3 for chickens — links triage to health history |

### Photo Input (Optional Multimodal)
Farmers can upload a photo of the affected animal. The image is base64-encoded and passed as a multimodal content block to Claude alongside the symptom text, enabling visual observations (swelling, discharge colour, posture) to inform the assessment.

### Knowledge Base
The current knowledge base is **8 synthetic placeholder summaries** written into `ingest.py` (metadata `source = synthetic_fallback`). They cover 6 cattle/chicken topics (respiratory/BRD, mastitis, lameness, bloat, Newcastle disease, coccidiosis) plus one pig and one sheep topic. They are not official extension or USDA documents, and the prompt tells the model so.

Real documents can be added as `.pdf` or `.txt` files under `data/`; `python ingest.py` chunks and embeds them alongside the placeholders.

---

## Processing / Model — Technical Approach

### RAG Pipeline (`rag_chain.py`)

The core inference pipeline uses **Retrieval-Augmented Generation (RAG)**: Claude's answer is given reference text retrieved from the knowledge base (currently the 8 synthetic summaries above) in addition to its own knowledge.

```
Symptom answers
      │
      ▼
format_answers_for_prompt()         ← structured text summary
      │
      ▼
Query Embedding                     ← all-MiniLM-L6-v2 (384-dim, CPU, normalized)
      │
      ▼
ChromaDB similarity_search(k=4)     ← squared L2 distance < 1.0 threshold
      │
      ▼
build_user_prompt()                 ← symptom summary + retrieved chunks under source labels
      │
      ▼
Claude claude-sonnet-5-5           ← multimodal: text + optional image
      │
      ▼
JSON-constrained output             ← structured triage result
```

**Embedding Model:** `sentence-transformers/all-MiniLM-L6-v2`
- 384-dimensional dense vectors
- Runs fully on CPU — no GPU required
- `normalize_embeddings=True`, so squared L2 distance = 2 − 2 × cosine similarity

**Vector Store:** ChromaDB
- Persisted locally at `./chroma_db/`
- Collection name: `farmguard_livestock`
- Retrieval: top-4 chunks, filtered at squared L2 distance < 1.0 (`DISTANCE_THRESHOLD`; chosen in `eval/eval_retrieval.py`)
- Each retrieved chunk is shown to the model under a source label built from its metadata, e.g. `[S1] synthetic_fallback / respiratory (cow)`; `cited_sources` must use these labels, or "general knowledge"

**Document Ingestion (`ingest.py`):**
- LangChain `RecursiveCharacterTextSplitter`: chunk size 400 characters, overlap 50 characters
- Idempotent: deletes and rebuilds the collection on every run, with content-hash chunk IDs (no duplicates)
- Balances context completeness with retrieval precision

**LLM: `claude-sonnet-5-5`** (replaces the retired `claude-sonnet-4-20250514`)
- Anthropic Python SDK
- `max_tokens=4096` (thinking tokens count toward the limit)
- System prompt enforces: always cite sources, rank 2–3 conditions by likelihood, output valid JSON only, flag uncertainty explicitly, use farmer-friendly language
- Multimodal: image passed as `type: "image"` content block alongside text

### Structured JSON Output Schema

```json
{
  "likely_conditions": [
    { "name": "Foot Rot", "confidence": "HIGH", "explanation": "..." }
  ],
  "immediate_actions": ["Examine hooves for swelling...", "..."],
  "severity": "MEDIUM",
  "escalate_to_vet": false,
  "vet_summary": "Pre-written paragraph for vet email...",
  "cited_sources": ["[S1] synthetic_fallback / lameness (cow)", "general knowledge"],
  "uncertainty_note": "Cannot confirm without physical examination...",
  "image_observations": "Visible swelling noted on left rear hoof..."
}
```

### Dynamic Question Branching
The dialogue engine adapts in real time based on prior answers:
- **Cattle + limping answer** → `maybe_insert_hoof_question()` injects a follow-up about hoof condition
- **Chicken single + respiratory signs** → `insert_chicken_detail_if_needed()` adds `CHICKEN_RESP_DETAIL` questions
- Same branching logic for digestive and neurological symptom patterns

### Animal Registry (`animal_registry.py`)
A lightweight flat-file persistence layer (`farm_data.json`) stores all registered animals and triage records with no database dependency:
- Auto-seeded with demo animals on first run (CO1–CO4 cattle, CH1–CH3 chickens)
- ID format: prefix (CO/CH) + farmer-supplied number
- `record_saved` flag prevents double-writes on Streamlit reruns
- All dashboard analytics are derived live from this file

---

## Outputs

### Triage Result Screen
| Output | Description |
|---|---|
| Severity banner | Color-coded: green (LOW), amber (MEDIUM), red (HIGH/CRITICAL) |
| Possible conditions | Ranked list with HIGH/MEDIUM/LOW confidence badges and explanations |
| Immediate actions | Numbered step-by-step farmer instructions |
| Uncertainty note | Explicit statement of what the AI cannot determine without physical exam |
| Sources used | The model's `cited_sources`: retrieved-source labels (e.g. `[S1] synthetic_fallback / lameness (cow)`) or "general knowledge" |
| Image observations | Vision analysis if photo was uploaded |

### Health Dashboard
Per-species analytics filtered by animal ID prefix:
- Total animals registered
- Total health checks performed
- High/critical incident count
- Vet alerts (counts records flagged `vet_alerted`; new triage records are currently saved with `vet_alerted = False`, so only the seeded demo records count)
- Per-animal status table: last check date, severity, top condition, vet alerted flag
- Recent records timeline (last 10 checks), colour-coded by severity

### Farm Incident Report
Auto-generated printable report card containing animal ID, species, timestamp, all symptom answers, triage result, and action steps.

---

## Decision / Action Layer

The result screen always shows the severity banner, possible conditions, immediate actions, uncertainty note and sources. The vet alert is shown when **`escalate_to_vet` is true OR severity is HIGH/CRITICAL** (`app.py`):

| Condition | Vet alert | Vet contact |
|---|---|---|
| `escalate_to_vet = true`, or severity HIGH / CRITICAL | 🚨 "Vet Consultation Recommended" | Button opening a pre-filled `mailto:` email (simulated in Judge Mode) |
| Otherwise (LOW / MEDIUM without the flag) | Not shown | — |

**Alert system (`alert.py`):** RFC-2368 `mailto:` protocol with pre-filled subject and body drawn from the LLM's `vet_summary` field. Zero external dependencies — works in any environment where the farmer has an email client. `alert.py` also contains an optional Twilio `send_sms_alert()` helper, but the app does not call it.

---

## Feedback Loop

| Mechanism | Description |
|---|---|
| Health history dashboard | Every completed triage auto-saves to `farm_data.json`, building a longitudinal record per animal. Farmers and vets can see severity trends over time. |
| Animal ID continuity | Because each triage is linked to a named animal ID (CO1, CH1 etc.), repeated checks on the same animal accumulate a health timeline visible on the dashboard. |
| Vet-in-the-loop | The pre-filled vet email includes the full symptom history and AI assessment, enabling the vet to review and correct the triage remotely — feeding ground truth back to the farmer. |

---

## Results

Measured results are in [Evaluation](#evaluation) below; the full write-up is [`eval/report.md`](eval/report.md).

---

## Run Instructions

### Prerequisites

```bash
python >= 3.10
pip install streamlit anthropic langchain-community langchain-chroma \
            langchain-huggingface sentence-transformers chromadb Pillow
```

### 1. Knowledge base

The repo ships with `chroma_db/` already built (the 8 synthetic summaries used in the evaluation). **If `chroma_db/` is missing or you change `data/`, run `python ingest.py` (it rebuilds the collection from scratch).** To add real documents, place `.pdf` / `.txt` files in `./data/` first:

```bash
python ingest.py
```

### 2. Set your API key

```bash
export ANTHROPIC_API_KEY="key_id"
```

Or add it to a `.env` file / Streamlit secrets (for cloud deployment).

### 3. Run the app

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

### 4. Judge / Demo Mode

Turn on **Judge Mode** in the sidebar (it is off by default) to run without an API key. The full triage flow then uses a cached HIGH-severity BRD result that demonstrates every output component. With Judge Mode off, the app calls Claude live.

### Cloud Deployment (Streamlit Community Cloud)

1. Push repo to GitHub (commit `farm_data.json` for pre-seeded demo data)
2. Go to [share.streamlit.io](https://share.streamlit.io) → New app → select repo and `app.py`
3. Under Advanced Settings → Secrets, add: `ANTHROPIC_API_KEY = "sk-ant-..."`
4. Deploy — live shareable link in ~3 minutes

### File Structure

```
farmguard-ai/
├── app.py                  # Streamlit UI + session state router
├── animal_registry.py      # Flat-file persistence (farm_data.json)
├── dialogue.py             # Structured question trees per species
├── rag_chain.py            # RAG pipeline: ChromaDB + embeddings + Claude API
├── alert.py                # Vet alert: mailto: link (+ unused optional Twilio SMS helper)
├── ingest.py               # Document ingestion → ChromaDB (idempotent rebuild)
├── requirements.txt        # Python dependencies
├── farm_data.json          # Auto-created; stores animals + triage records
├── chroma_db/              # Built vector store (8 synthetic summaries)
├── eval/                   # Evaluation scripts, test set, cached outputs, report.md
└── data/                   # Optional source documents for RAG (PDFs, TXTs)
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Streamlit 1.32+ |
| LLM | claude-sonnet-5-5 (Anthropic SDK) |
| RAG Framework | LangChain Community |
| Vector Store | ChromaDB (local persistence) |
| Embeddings | sentence-transformers `all-MiniLM-L6-v2` (384-dim, CPU) |
| Image Analysis | Claude Multimodal Vision (base64 content blocks) |
| Persistence | JSON flat-file (`farm_data.json`) |
| Alert System | RFC-2368 `mailto:` protocol |

## Evaluation & Improvement

### Evaluation

| Metric | LLM-only | RAG original | RAG dedup | RAG dedup + thr 1.0 | + honest source labels (current) |
|---|---|---|---|---|---|
| Top-1 condition accuracy | 1.000 | 1.000 | 0.967 | 1.000 | 1.000 |
| Severity exact match | 0.733 | 0.833 | 0.700 | 0.767 | 0.700 |
| Escalation recall | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Retrieval-induced contamination hits (of 30 outputs) | – | 6 | 18 | 11 | 9 |
| Document citations calling the source an extension/USDA document | n/a | 28 / 28 | 56 / 57 | 43 / 43 | 0 / 41 |

RAG original = the original 32-chunk DB (4 duplicate copies of each summary), threshold 1.5. RAG dedup = 8 unique chunks, threshold 1.5. Escalation uses the model's `escalate_to_vet` flag; recall is the same under the app's vet-alert rule.

- **Deduplication exposed the threshold problem.** With duplicates, the model only ever saw one document repeated 4 times. With 4 distinct documents passing the old 1.5 threshold, retrieval-induced contamination rose from 6 to 18 hits, for example Bloat suggested for coughing steers.
- **Threshold 1.0 reduced contamination** to 11 hits, but could not remove it: some off-topic documents are as close to the query as relevant ones.
- **Honest source labels fixed the mislabelled citations.** The share of document citations calling the synthetic text an extension/USDA document went from 100% (43/43) to 0% (0/41), and answers mentioning it elsewhere went from 12/30 to 0/30.
- **No diagnostic benefit from retrieval on this test set.** LLM-only already reaches 100% top-1 accuracy.

Scope: 10 AI-drafted cases (cattle and chicken) × 3 runs, `claude-sonnet-5-5`, **awaiting expert review**. Severity differences between configurations are within run-to-run noise.

Everything else (retrieval metrics, escalation definitions, contamination and citation analysis, limitations) is in **[`eval/report.md`](eval/report.md)**. To reproduce the tables from the cached outputs (no API key needed):

```bash
python eval/compare.py          # -> eval/outputs/comparison.md
python eval/eval_retrieval.py   # retrieval metrics (local, no LLM)
```

## Limitation

- **Synthetic knowledge base.** The KB is 8 hand-written placeholder summaries (`synthetic_fallback`), not real extension or USDA documents, so retrieval and threshold findings may not carry over to a real corpus.
- **Small, unreviewed test set.** The evaluation uses 10 AI-drafted cases (cattle and chicken) × 3 runs, awaiting expert veterinary review; differences of a few outputs are within run-to-run noise.
- **No out-of-KB detection.** Questions the KB doesn't cover still retrieve 1–4 documents, and no distance threshold separates them from relevant matches.
- **Image input not evaluated.** Photo-based assessment has not been tested.

Full list: [Limitations in `eval/report.md`](eval/report.md#limitations).

---

*Built for the UIUC Precision Digital Agriculture Hackathon 2026 — Smart Livestock Track.*
