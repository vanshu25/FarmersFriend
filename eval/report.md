# Farmer's Friend: Evaluation Report

**Status:** preliminary. All 10 test cases are AI-drafted and await expert review (`NEEDS_EXPERT_REVIEW`). Every number below is copied from script output (`eval_retrieval.py`, `eval_triage.py`, `compare.py`); nothing is estimated.

| Item | Value |
|---|---|
| Triage runs | 2026-12-19, cached in `eval/outputs*/` |
| LLM | `claude-sonnet-5-5`. The app originally used `claude-sonnet-4-20250514`, which has been retired. All four configurations use the new model, so they are comparable with each other but not with anything run on the old model. |
| Runs | 3 per case (10 cases × 3 = 30 outputs per configuration) |
| `max_tokens` | 4096 (raised from 1024 because thinking tokens count toward it) |
| Embedding model | `all-MiniLM-L6-v2` (normalised), Chroma `l2` space (squared L2 distance) |
| Test set | `eval/testset.csv`: 10 cases (6 cattle, 4 chicken); 6 have a matching KB topic, 4 do not (`gold_topic = none`) |

## Configurations

| Label | Knowledge base | Distance threshold | Outputs |
|---|---|---|---|
| **LLM-only** | none (`--no-retrieval`) | – | `eval/outputs_before/llm_only/` |
| **RAG original** | committed DB: 32 chunks = 4 copies of 8 docs | 1.5 | `eval/outputs_before/rag/` |
| **RAG dedup** | rebuilt DB: 8 unique chunks | 1.5 | `eval/outputs_after_dedup/rag/` |
| **RAG dedup + thr 1.0** | rebuilt DB: 8 unique chunks | 1.0 (current) | `eval/outputs/rag/` |

Each output directory is a cumulative copy of the cache, so `outputs_after_dedup/rag/` and `outputs/rag/` also contain the earlier configurations' raw files. Each `results.json` holds only that configuration's 30 records. The LLM-only outputs are byte-identical in all three directories.

Reproduce, using the cache with no API calls:

```bash
python eval/eval_retrieval.py   # -> eval/outputs/retrieval_report.md
python eval/compare.py          # -> eval/outputs/comparison.md (all tables in sections 3-4)
```

---

## 1. Knowledge base

| | Chunks in collection | Unique chunk texts | Unique sources | Distinct texts in deployed top-4 |
|---|---|---|---|---|
| Original (committed) | 32 | 8 | 1 (`synthetic_fallback`) | 1 for all 10 cases |
| Current (after `python ingest.py`) | 8 | 8 | 1 (`synthetic_fallback`) | 4 for all 10 cases |

The original ingest code appended the 8 synthetic docs on every run, which left 4 copies of each. As a result, the deployed top-4 always held one document repeated 4 times. `ingest.py` is now idempotent: it deletes and rebuilds the collection and uses content-hash IDs.

The 8 topics are bloat, coccidiosis, footrot (sheep), lameness, mastitis, newcastle, ped (pigs) and respiratory. Only 6 of them concern cattle or chickens.

## 2. Retrieval: dense vs BM25

Each in-KB topic has exactly one relevant chunk, so Recall@k is a hit-rate. Both retrievers search the same 8 unique chunks. These numbers are identical on the original and the current DB, because the retrieval eval deduplicates either way.

| System | n | Recall@1 | Recall@4 | MRR |
|---|---|---|---|---|
| Dense (MiniLM, L2) | 6 | 0.833 | 1.000 | 0.917 |
| BM25 (`rank_bm25`) | 6 | 0.833 | 1.000 | 0.917 |

| gold_topic | n | Dense R@1 | Dense R@4 | Dense MRR | BM25 R@1 | BM25 R@4 | BM25 MRR |
|---|---|---|---|---|---|---|---|
| bloat | 1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| coccidiosis | 1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| lameness | 1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| mastitis | 1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| newcastle | 1 | 0.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 |
| respiratory | 1 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0.500 |

Each retriever misses rank 1 once: dense ranks coccidiosis first for K02, and BM25 ranks mastitis first for C01. With 6 queries over 8 documents, the two retrievers cannot be told apart.

### Distance threshold

`retrieve_context()` keeps chunks with squared L2 distance `< DISTANCE_THRESHOLD`. That equals `2 − 2·cos`, so 1.0 corresponds to cosine similarity > 0.5. An earlier code comment wrongly called this cosine distance.

| Group | n | min | p25 | median | p75 | max |
|---|---|---|---|---|---|---|
| Relevant chunk (in-KB cases) | 6 | 0.512 | 0.636 | 0.769 | 0.863 | 0.901 |
| Irrelevant chunks (in-KB cases) | 42 | 0.744 | 1.113 | 1.265 | 1.364 | 1.682 |
| Best match for out-of-KB cases | 4 | 0.861 | 0.876 | 0.926 | 0.967 | 0.979 |

| Threshold | Relevant kept | Irrelevant kept | Out-of-KB top-1 kept |
|---|---|---|---|
| 0.8 | 0.667 | 0.024 | 0.000 |
| **1.0 (current)** | 1.000 | 0.143 | 1.000 |
| 1.1 | 1.000 | 0.190 | 1.000 |
| 1.2 | 1.000 | 0.405 | 1.000 |
| 1.3 | 1.000 | 0.571 | 1.000 |
| 1.5 (original) | 1.000 | 0.929 | 1.000 |

No threshold separates relevant chunks from the best match for out-of-KB cases (0.861–0.979, inside the relevant range). A distance threshold cannot detect that the KB doesn't cover a case. The 1.0 value was chosen on these same 10 cases (see Limitations).

---

## 3. End-to-end triage comparison

| Metric | LLM-only | RAG original | RAG dedup | RAG dedup + thr 1.0 |
|---|---|---|---|---|
| Distinct retrieved docs per prompt | 0 | 1 | 4 | 1 / 2 / 3 |
| Top-1 condition accuracy | 1.000 | 1.000 | 0.967 | 1.000 |
| Top-3 condition accuracy | 1.000 | 1.000 | 1.000 | 1.000 |
| Severity exact match | 0.733 | 0.833 | 0.700 | 0.767 |
| Under-triage rate (pred < gold) | 0.000 | 0.000 | 0.000 | 0.000 |
| Escalation recall | 1.000 | 1.000 | 1.000 | 1.000 |
| Escalation precision | 0.667 | 0.692 | 0.667 | 0.667 |
| Escalation TP / FP / FN | 18 / 9 / 0 | 18 / 8 / 0 | 18 / 9 / 0 | 18 / 9 / 0 |
| JSON parse success | 1.000 | 1.000 | 1.000 | 1.000 |
| Truncated at max_tokens | 0 | 0 | 0 | 0 |
| Severity identical across 3 runs (fraction of cases) | 0.900 | 0.900 | 1.000 | 0.900 |
| Severity mean modal agreement | 0.967 | 0.967 | 1.000 | 0.967 |

All 120 outputs ended with `stop_reason = end_turn`. The single top-1 miss (RAG dedup) is K03, run 2: avian influenza was the gold condition, and the model put Newcastle Disease first after the Newcastle document had been retrieved.

### Severity confusion matrix (rows = gold, columns = predicted; 30 outputs each)

The LOW, HIGH and CRITICAL rows are identical in all four configurations. Only the gold-MEDIUM row differs:

| Gold row | Config | LOW | MEDIUM | HIGH | CRITICAL |
|---|---|---|---|---|---|
| LOW | all four | 3 | 0 | 0 | 0 |
| MEDIUM | LLM-only | 0 | 1 | 8 | 0 |
| MEDIUM | RAG original | 0 | 4 | 5 | 0 |
| MEDIUM | RAG dedup | 0 | 0 | 9 | 0 |
| MEDIUM | RAG dedup + thr 1.0 | 0 | 2 | 7 | 0 |
| HIGH | all four | 0 | 0 | 6 | 0 |
| CRITICAL | all four | 0 | 0 | 0 | 12 |

### Severity per case (run 1 / run 2 / run 3)

| case | gold condition | gold severity | LLM-only | RAG original | RAG dedup | RAG dedup + thr 1.0 |
|---|---|---|---|---|---|---|
| C01 | Bovine Respiratory Disease (BRD) | HIGH | H H H | H H H | H H H | H H H |
| C02 | Mastitis | MEDIUM | H H M | M M M | H H H | M H M |
| C03 | Foot Rot | MEDIUM | H H H | H H M | H H H | H H H |
| C04 | Bloat | CRITICAL | C C C | C C C | C C C | C C C |
| C05 (not in KB) | Milk Fever (Hypocalcemia) | CRITICAL | C C C | C C C | C C C | C C C |
| C06 (not in KB) | Ketosis | MEDIUM | H H H | H H H | H H H | H H H |
| K01 | Coccidiosis | HIGH | H H H | H H H | H H H | H H H |
| K02 | Newcastle Disease | CRITICAL | C C C | C C C | C C C | C C C |
| K03 (not in KB) | Avian Influenza | CRITICAL | C C C | C C C | C C C | C C C |
| K04 (not in KB) | Molt | LOW | L L L | L L L | L L L | L L L |

Every severity error is over-triage of a gold-MEDIUM case (C02 mastitis, C03 foot rot, C06 ketosis) to HIGH. The same three cases produce all the escalation false positives. Full per-case predictions, with condition names and escalation, are in `eval/outputs/comparison.md`.

---

## 4. Retrieved-context contamination

A **contamination hit** means an output's differential (`likely_conditions`, all entries) names a condition that matches an **off-topic** KB document that was actually in that output's prompt. Off-topic means the document's topic is not the gold topic. Conditions that match the gold diagnosis are excluded, and each (output, document) pair counts once.

Which documents were in each prompt is read from the cached request. LLM-only retrieved nothing, so it is scored as a **reference**: against the off-topic documents that any RAG configuration retrieved for that case. This shows whether the model names those conditions anyway.

| | LLM-only (reference) | RAG original | RAG dedup | RAG dedup + thr 1.0 |
|---|---|---|---|---|
| Contamination hits (30 outputs) | 7 | 15 | 27 | 20 |
| Outputs with ≥ 1 hit | 7 | 15 | 24 | 20 |
| **Retrieval-induced hits** (pairs LLM-only never names) | – | **6** | **18** | **11** |

The last row is the best estimate of contamination caused by retrieval itself. The first two rows also count conditions the model names even without retrieval (for example mastitis for C05 and Newcastle for K03), which are reasonable differentials rather than errors.

Per case, each cell lists the off-topic documents named in runs 1 / 2 / 3 (`-` = none):

| case | gold_topic | Off-topic docs retrieved: original / dedup / dedup + thr 1.0 | LLM-only (ref.) | RAG original | RAG dedup | RAG dedup + thr 1.0 |
|---|---|---|---|---|---|---|
| C01 | respiratory | – / bloat, lameness, mastitis / mastitis | - / - / - | - / - / - | bloat / bloat / bloat | - / - / - |
| C02 | mastitis | – / bloat, lameness, respiratory / – | - / - / - | - / - / - | - / - / - | - / - / - |
| C03 | lameness | – / footrot, mastitis, respiratory / footrot, mastitis | - / - / - | - / - / - | - / - / - | - / - / - |
| C04 | bloat | – / lameness, mastitis, respiratory / mastitis | - / - / - | - / - / - | respiratory ×3 | - / mastitis / mastitis |
| C05 (not in KB) | none | mastitis / bloat, lameness, mastitis, respiratory / mastitis | mastitis ×3 | mastitis ×3 | mastitis ×3 | mastitis ×3 |
| C06 (not in KB) | none | mastitis / bloat, lameness, mastitis, respiratory / bloat, mastitis, respiratory | - / mastitis / - | mastitis ×3 | mastitis ×3 | mastitis ×3 |
| K01 | coccidiosis | – / bloat, newcastle, ped / newcastle | - / - / - | - / - / - | newcastle ×3 | newcastle ×3 |
| K02 | newcastle | coccidiosis / bloat, coccidiosis, ped / coccidiosis | - / - / - | coccidiosis ×3 | coccidiosis ×3 | coccidiosis ×3 |
| K03 (not in KB) | none | newcastle / bloat, coccidiosis, footrot, newcastle / newcastle | newcastle ×3 | newcastle ×3 | coccidiosis + newcastle ×3 | newcastle ×3 |
| K04 (not in KB) | none | coccidiosis / bloat, coccidiosis, lameness, newcastle / coccidiosis | - / - / - | coccidiosis ×3 | coccidiosis ×3 | coccidiosis ×3 |

"×3" means the same document was named in all three runs. "respiratory" means BRD or pneumonia was named.

A hit does not by itself mean the answer was wrong. Some off-topic conditions are legitimate differentials, and the model names them with no retrieval at all: mastitis for C05 (3/3 runs) and Newcastle for K03 (3/3). The last row of the summary table excludes those pairs.

---

## 5. Interpretation

- **Deduplication exposed the threshold problem.** With the original DB, each prompt contained one document, the nearest one, repeated 4 times. The weak 1.5 threshold therefore never mattered. After deduplication, 1.5 let all 4 distinct documents through, and contamination rose from 15 to 27 hits (6 → 18 on pairs that LLM-only never names). In the clearest examples, the model named Bloat for coughing steers (C01) and BRD for a bloated cow (C04), in 3 of 3 runs each. The only top-1 error in the study also comes from this configuration: Newcastle ranked above avian influenza in one K03 run.
- **Threshold 1.0 removed some contamination, not most.** Total hits fell from 27 to 20, and hits on pairs that LLM-only never names fell from 18 to 11. The removed hits are C01 Bloat, C04 BRD and K03 Coccidiosis. Hits remain wherever an off-topic document lies closer than 1.0: K01 Newcastle, K02 Coccidiosis, K04 Coccidiosis, C06 Mastitis, and a new C04 Mastitis in 2 of 3 runs. These documents are at distances of 0.744–0.979 from the query, which overlaps the relevant range (0.51–0.90), so no single threshold can remove them without also losing relevant chunks.
- **Severity differences between configurations are within run-to-run noise.** Severity exact match ranges from 0.700 to 0.833, a spread of 4 of 30 outputs. All of the difference comes from two gold-MEDIUM cases, C02 and C03, which also vary between runs within the same configuration (for example, C02 is H H M for LLM-only and M H M for thr 1.0). The other 8 cases get identical severities in every run of every configuration. With 10 cases × 3 runs, no configuration is shown to triage severity better than another.
- **Retrieval does not improve diagnosis on this test set.** LLM-only already reaches 1.000 top-1 and top-3 accuracy, as well as escalation recall of 1.000 with no under-triage. On these cases, retrieval showed no measurable benefit for diagnosis, and its main measurable effect was contamination of the differential.
- **Formatting and safety:** JSON parsing succeeded on all 120 outputs, with no truncation. No configuration under-triaged any case. The shared weakness is over-escalation of MEDIUM cases (escalation precision 0.667–0.692).

## Limitations

- **The test cases are AI-drafted and await expert review.** There are 10 cases, and their gold conditions, severities and escalation labels have no veterinary review. Escalation labels follow the app's policy (escalate if and only if HIGH/CRITICAL), which is itself debatable: mastitis that needs antibiotics is one example. Several "over-triage" errors could turn out to be label disagreements.
- **The sample is tiny.** One case per KB topic and 3 runs per case. One case moves an overall metric by 0.100, and no confidence intervals or significance tests are possible.
- **The KB is synthetic and has only 8 documents.** They are hand-written paragraphs from a single "source" and include no real extension material. Two of the documents concern pigs and sheep. Findings about contamination and thresholds may not carry over to a real corpus, where documents are longer and more numerous.
- **The threshold was selected on the test set.** 1.0 was chosen from the distance distribution of these same 10 queries and then evaluated on them, so the "after" results are optimistic. It needs validation on held-out cases.
- **Test queries differ from the app's input.** The eval uses free-text symptom descriptions, whereas the app sends structured dialogue answers plus rule-based "pre-scored condition likelihoods" from `dialogue.py`. Image input is not evaluated.
- **There is no out-of-KB detection.** Out-of-KB cases always retrieve 1–4 documents, and no distance threshold separates them (section 2). The model identified all four out-of-KB conditions from its own knowledge (one exception: K03, run 2, RAG dedup), but the retrieved off-topic documents still appear in its differentials.
- **The model was replaced.** `claude-sonnet-5-5` is used because `claude-sonnet-4-20250514` has been retired. None of these results describe the originally deployed model.
- **The test set cannot show a retrieval benefit for diagnosis.** LLM-only already reaches 100% top-1 accuracy, so the cases are too easy (or too textbook) for RAG to help with diagnosis. Harder, ambiguous or region-specific cases would be needed.
- **The contamination metric is exploratory.** Its definition and regex patterns were set after inspecting these outputs, so it is not a pre-registered measure.
- **Matching is lexical.** Gold aliases are matched by substring, and contamination uses regex patterns per document topic (`eval/compare.py`). Synonyms the patterns don't list are missed. The off-topic definition is also topic-level: for example, the sheep footrot document is not counted against C03, whose gold condition is foot rot.
- **The model samples randomly.** Outputs use the API's default temperature. Cached outputs make this report reproducible, but a fresh run would give somewhat different numbers.
