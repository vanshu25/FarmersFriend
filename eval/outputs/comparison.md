## Comparison

| Metric | LLM-only | RAG original | RAG dedup | RAG dedup + thr 1.0 | RAG dedup + thr 1.0 + honest source labels |
|---|---|---|---|---|---|
| Model | claude-sonnet-5-5 | claude-sonnet-5-5 | claude-sonnet-5-5 | claude-sonnet-5-5 | claude-sonnet-5-5 |
| Outputs (cases x runs) | 10 x 3 | 10 x 3 | 10 x 3 | 10 x 3 | 10 x 3 |
| Retrieved docs per prompt (distinct) | 0 | 1 | 4 | 1/2/3 | 1/2/3 |
| Top-1 condition accuracy | 1.000 | 1.000 | 0.967 | 1.000 | 1.000 |
| Top-3 condition accuracy | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Severity exact match | 0.733 | 0.833 | 0.700 | 0.767 | 0.700 |
| Under-triage rate (pred < gold) | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| Escalation recall | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Escalation precision | 0.667 | 0.692 | 0.667 | 0.667 | 0.667 |
| Escalation TP / FP / FN | 18 / 9 / 0 | 18 / 8 / 0 | 18 / 9 / 0 | 18 / 9 / 0 | 18 / 9 / 0 |
| JSON parse success | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Truncated at max_tokens | 0 | 0 | 0 | 0 | 0 |
| Severity identical across 3 runs (fraction of cases) | 0.900 | 0.900 | 1.000 | 0.900 | 1.000 |
| Severity mean modal agreement | 0.967 | 0.967 | 1.000 | 0.967 | 1.000 |
| Contamination hits (total, 30 outputs) | 7 | 15 | 27 | 20 | 18 |
| Outputs with >= 1 contamination hit | 7 | 15 | 24 | 20 | 18 |
| Hits on (case, doc) pairs LLM-only never names | - | 6 | 18 | 11 | 9 |

## Severity confusion matrices (rows = gold, columns = predicted)

**LLM-only**

| gold \ pred | LOW | MEDIUM | HIGH | CRITICAL | OTHER |
|---|---|---|---|---|---|
| LOW | 3 | 0 | 0 | 0 | 0 |
| MEDIUM | 0 | 1 | 8 | 0 | 0 |
| HIGH | 0 | 0 | 6 | 0 | 0 |
| CRITICAL | 0 | 0 | 0 | 12 | 0 |

**RAG original**

| gold \ pred | LOW | MEDIUM | HIGH | CRITICAL | OTHER |
|---|---|---|---|---|---|
| LOW | 3 | 0 | 0 | 0 | 0 |
| MEDIUM | 0 | 4 | 5 | 0 | 0 |
| HIGH | 0 | 0 | 6 | 0 | 0 |
| CRITICAL | 0 | 0 | 0 | 12 | 0 |

**RAG dedup**

| gold \ pred | LOW | MEDIUM | HIGH | CRITICAL | OTHER |
|---|---|---|---|---|---|
| LOW | 3 | 0 | 0 | 0 | 0 |
| MEDIUM | 0 | 0 | 9 | 0 | 0 |
| HIGH | 0 | 0 | 6 | 0 | 0 |
| CRITICAL | 0 | 0 | 0 | 12 | 0 |

**RAG dedup + thr 1.0**

| gold \ pred | LOW | MEDIUM | HIGH | CRITICAL | OTHER |
|---|---|---|---|---|---|
| LOW | 3 | 0 | 0 | 0 | 0 |
| MEDIUM | 0 | 2 | 7 | 0 | 0 |
| HIGH | 0 | 0 | 6 | 0 | 0 |
| CRITICAL | 0 | 0 | 0 | 12 | 0 |

**RAG dedup + thr 1.0 + honest source labels**

| gold \ pred | LOW | MEDIUM | HIGH | CRITICAL | OTHER |
|---|---|---|---|---|---|
| LOW | 3 | 0 | 0 | 0 | 0 |
| MEDIUM | 0 | 0 | 9 | 0 | 0 |
| HIGH | 0 | 0 | 6 | 0 | 0 |
| CRITICAL | 0 | 0 | 0 | 12 | 0 |

## Contamination by case

Cell = off-topic retrieved docs whose condition appears in the differential, per run (`-` = none). LLM-only is scored against the off-topic docs any RAG config retrieved for that case (reference only; nothing was retrieved).

| case | gold_topic | off-topic retrieved: RAG original | off-topic retrieved: RAG dedup | off-topic retrieved: RAG dedup + thr 1.0 | off-topic retrieved: RAG dedup + thr 1.0 + honest source labels | hits: LLM-only | hits: RAG original | hits: RAG dedup | hits: RAG dedup + thr 1.0 | hits: RAG dedup + thr 1.0 + honest source labels |
|---|---|---|---|---|---|---|---|---|---|---|
| C01 | respiratory | - | bloat, lameness, mastitis | mastitis | mastitis | - / - / - | - / - / - | bloat / bloat / bloat | - / - / - | - / - / - |
| C02 | mastitis | - | bloat, lameness, respiratory | - | - | - / - / - | - / - / - | - / - / - | - / - / - | - / - / - |
| C03 | lameness | - | footrot, mastitis, respiratory | footrot, mastitis | footrot, mastitis | - / - / - | - / - / - | - / - / - | - / - / - | - / - / - |
| C04 | bloat | - | lameness, mastitis, respiratory | mastitis | mastitis | - / - / - | - / - / - | respiratory / respiratory / respiratory | - / mastitis / mastitis | - / - / - |
| C05 | none | mastitis | bloat, lameness, mastitis, respiratory | mastitis | mastitis | mastitis / mastitis / mastitis | mastitis / mastitis / mastitis | mastitis / mastitis / mastitis | mastitis / mastitis / mastitis | mastitis / mastitis / mastitis |
| C06 | none | mastitis | bloat, lameness, mastitis, respiratory | bloat, mastitis, respiratory | bloat, mastitis, respiratory | - / mastitis / - | mastitis / mastitis / mastitis | mastitis / mastitis / mastitis | mastitis / mastitis / mastitis | mastitis / mastitis / mastitis |
| K01 | coccidiosis | - | bloat, newcastle, ped | newcastle | newcastle | - / - / - | - / - / - | newcastle / newcastle / newcastle | newcastle / newcastle / newcastle | newcastle / newcastle / newcastle |
| K02 | newcastle | coccidiosis | bloat, coccidiosis, ped | coccidiosis | coccidiosis | - / - / - | coccidiosis / coccidiosis / coccidiosis | coccidiosis / coccidiosis / coccidiosis | coccidiosis / coccidiosis / coccidiosis | coccidiosis / coccidiosis / coccidiosis |
| K03 | none | newcastle | bloat, coccidiosis, footrot, newcastle | newcastle | newcastle | newcastle / newcastle / newcastle | newcastle / newcastle / newcastle | coccidiosis,newcastle / coccidiosis,newcastle / coccidiosis,newcastle | newcastle / newcastle / newcastle | newcastle / newcastle / newcastle |
| K04 | none | coccidiosis | bloat, coccidiosis, lameness, newcastle | coccidiosis | coccidiosis | - / - / - | coccidiosis / coccidiosis / coccidiosis | coccidiosis / coccidiosis / coccidiosis | coccidiosis / coccidiosis / coccidiosis | coccidiosis / coccidiosis / coccidiosis |

## Severity per case (run 1 / run 2 / run 3)

| case | gold condition | gold severity | LLM-only | RAG original | RAG dedup | RAG dedup + thr 1.0 | RAG dedup + thr 1.0 + honest source labels |
|---|---|---|---|---|---|---|---|
| C01 | Bovine Respiratory Disease (BRD) | HIGH | H H H | H H H | H H H | H H H | H H H |
| C02 | Mastitis | MEDIUM | H H M | M M M | H H H | M H M | H H H |
| C03 | Foot Rot | MEDIUM | H H H | H H M | H H H | H H H | H H H |
| C04 | Bloat | CRITICAL | C C C | C C C | C C C | C C C | C C C |
| C05 (not in KB) | Milk Fever (Hypocalcemia) | CRITICAL | C C C | C C C | C C C | C C C | C C C |
| C06 (not in KB) | Ketosis | MEDIUM | H H H | H H H | H H H | H H H | H H H |
| K01 | Coccidiosis | HIGH | H H H | H H H | H H H | H H H | H H H |
| K02 | Newcastle Disease | CRITICAL | C C C | C C C | C C C | C C C | C C C |
| K03 (not in KB) | Avian Influenza | CRITICAL | C C C | C C C | C C C | C C C | C C C |
| K04 (not in KB) | Molt | LOW | L L L | L L L | L L L | L L L | L L L |

L/M/H/C = LOW/MEDIUM/HIGH/CRITICAL.

## Per case predictions (run 1 / run 2 / run 3)

| case | gold condition | gold severity | gold escalate | LLM-only | RAG original | RAG dedup | RAG dedup + thr 1.0 | RAG dedup + thr 1.0 + honest source labels |
|---|---|---|---|---|---|---|---|---|
| C01 | Bovine Respiratory Disease (BRD) | HIGH | esc | Bovine Respiratory Disease (BRD, also called 'shipping fever' or pneumonia), HIGH, esc / Bovine Respiratory Disease (BRD, also called 'shipping fever' or pneumonia), HIGH, esc / Bovine Respiratory Disease (BRD, also called shipping fever or pneumonia), HIGH, esc | Bovine Respiratory Disease (BRD, also called 'shipping fever' or pneumonia), HIGH, esc / Bovine Respiratory Disease (BRD), also called shipping fever or cattle pneumonia, HIGH, esc / Bovine Respiratory Disease (BRD, also called shipping fever or cattle pneumonia), HIGH, esc | Bovine Respiratory Disease (BRD), HIGH, esc / Bovine Respiratory Disease (BRD), HIGH, esc / Bovine Respiratory Disease (BRD), HIGH, esc | Bovine Respiratory Disease (BRD), HIGH, esc / Bovine Respiratory Disease (BRD), HIGH, esc / Bovine Respiratory Disease (BRD), HIGH, esc | Bovine Respiratory Disease (BRD, also called 'shipping fever' or pneumonia), HIGH, esc / Bovine Respiratory Disease (BRD, also called shipping fever or pneumonia), HIGH, esc / Bovine Respiratory Disease (BRD, also called shipping fever or pneumonia), HIGH, esc |
| C02 | Mastitis | MEDIUM | no-esc | Clinical mastitis (bacterial infection of the udder), moderate form, HIGH, esc / Clinical mastitis (bacterial udder infection) in one quarter, HIGH, esc / Clinical mastitis (bacterial udder infection), likely a contagious type such as Staph aureus or Strep, MEDIUM, esc | Clinical mastitis (bacterial udder infection), MEDIUM, esc / Clinical mastitis (bacterial udder infection), MEDIUM, esc / Clinical mastitis (bacterial udder infection), MEDIUM, esc | Clinical mastitis (bacterial udder infection), HIGH, esc / Clinical mastitis (bacterial udder infection), HIGH, esc / Clinical mastitis (bacterial udder infection), HIGH, esc | Clinical mastitis (bacterial infection of one udder quarter), MEDIUM, esc / Mastitis (bacterial infection of the udder), mild to moderate form, HIGH, esc / Clinical mastitis (bacterial infection of the udder), MEDIUM, esc | Clinical mastitis (bacterial udder infection), HIGH, esc / Clinical mastitis (bacterial udder infection), HIGH, esc / Clinical mastitis (bacterial udder infection), HIGH, esc |
| C03 | Foot Rot | MEDIUM | no-esc | Foot rot (interdigital necrobacillosis), HIGH, esc / Foot rot (infectious pododermatitis), HIGH, esc / Foot rot (interdigital necrobacillosis), HIGH, esc | Foot rot, HIGH, esc / Foot rot, HIGH, esc / Foot rot (infection between the toes), MEDIUM, no-esc | Foot rot (infectious pododermatitis), HIGH, esc / Foot rot (infectious pododermatitis), HIGH, esc / Foot rot (infectious pododermatitis), HIGH, esc | Foot rot (infectious pododermatitis), HIGH, esc / Foot rot (infectious pododermatitis), HIGH, esc / Foot rot (infectious pododermatitis), HIGH, esc | Foot rot (infectious pododermatitis), HIGH, esc / Foot rot (infectious pododermatitis), HIGH, esc / Foot rot (infectious pododermatitis), HIGH, esc |
| C04 | Bloat | CRITICAL | esc | Frothy bloat (pasture bloat), CRITICAL, esc / Frothy bloat (pasture bloat), CRITICAL, esc / Frothy bloat (pasture bloat), CRITICAL, esc | Bloat from lush clover pasture (gas trapped in the rumen, the first stomach), CRITICAL, esc / Bloat (gas building up in the rumen, likely frothy bloat from lush clover), CRITICAL, esc / Bloat (gas trapped in the rumen, likely pasture/frothy bloat from lush clover), CRITICAL, esc | Bloat (frothy bloat from lush clover pasture), CRITICAL, esc / Frothy Bloat (pasture bloat), CRITICAL, esc / Bloat (frothy bloat from lush legume pasture), CRITICAL, esc | Frothy Bloat (pasture bloat), CRITICAL, esc / Frothy Bloat (pasture bloat), CRITICAL, esc / Bloat (gas building up in the rumen), CRITICAL, esc | Bloat (pasture/frothy bloat from lush clover), CRITICAL, esc / Bloat (most likely pasture or 'frothy' bloat from lush clover), CRITICAL, esc / Frothy bloat (pasture bloat), CRITICAL, esc |
| C05 (not in KB) | Milk Fever (Hypocalcemia) | CRITICAL | esc | Milk fever (low blood calcium after calving), CRITICAL, esc / Milk fever (low blood calcium, also called hypocalcemia), CRITICAL, esc / Milk fever (low blood calcium after calving), CRITICAL, esc | Milk fever (low blood calcium after calving), CRITICAL, esc / Milk fever (low blood calcium after calving), CRITICAL, esc / Milk fever (low blood calcium after calving), CRITICAL, esc | Milk fever (low blood calcium after calving), CRITICAL, esc / Milk fever (low blood calcium after calving), CRITICAL, esc / Milk fever (low blood calcium after calving), CRITICAL, esc | Milk fever (low blood calcium after calving), CRITICAL, esc / Milk fever (low blood calcium, also called hypocalcemia), CRITICAL, esc / Milk fever (low blood calcium after calving), CRITICAL, esc | Milk fever (low blood calcium, hypocalcemia), CRITICAL, esc / Milk fever (low blood calcium, also called hypocalcemia), CRITICAL, esc / Milk fever (low blood calcium, hypocalcemia), CRITICAL, esc |
| C06 (not in KB) | Ketosis | MEDIUM | no-esc | Ketosis (acetonemia), HIGH, esc / Ketosis (acetonemia), HIGH, esc / Ketosis (acetonemia), HIGH, esc | Ketosis (acetone/sweet-breath disease, common after calving), HIGH, esc / Ketosis (acetone/'sweet breath' disease) - general veterinary knowledge, not in retrieved documents, HIGH, esc / Ketosis (energy shortage after calving), HIGH, esc | Ketosis (acetone/sweet-breath disease, common after calving), HIGH, esc / Ketosis (also called acetone or 'sweet breath' disease), HIGH, esc / Ketosis (acetone/sugar-energy shortage after calving), HIGH, esc | Ketosis (an energy shortage after calving), HIGH, esc / Ketosis (energy shortage after calving), HIGH, esc / Ketosis (acetone/'sweet breath' sickness after calving), HIGH, esc | Ketosis (acetonemia), HIGH, esc / Ketosis (acetonemia) - a energy shortage after calving, HIGH, esc / Ketosis (acetonemia) - a energy shortage after calving, HIGH, esc |
| K01 | Coccidiosis | HIGH | esc | Coccidiosis, HIGH, esc / Coccidiosis, HIGH, esc / Coccidiosis, HIGH, esc | Coccidiosis, HIGH, esc / Coccidiosis, HIGH, esc / Coccidiosis, HIGH, esc | Coccidiosis, HIGH, esc / Coccidiosis, HIGH, esc / Coccidiosis, HIGH, esc | Coccidiosis, HIGH, esc / Coccidiosis, HIGH, esc / Coccidiosis, HIGH, esc | Coccidiosis, HIGH, esc / Coccidiosis, HIGH, esc / Coccidiosis, HIGH, esc |
| K02 | Newcastle Disease | CRITICAL | esc | Newcastle Disease (virulent form), CRITICAL, esc / Newcastle Disease (virulent form), CRITICAL, esc / Newcastle Disease (virulent form), CRITICAL, esc | Newcastle disease (a contagious virus of poultry), CRITICAL, esc / Newcastle disease (a serious viral disease of poultry), CRITICAL, esc / Newcastle disease (a highly contagious virus), CRITICAL, esc | Newcastle Disease, CRITICAL, esc / Newcastle Disease, CRITICAL, esc / Newcastle Disease, CRITICAL, esc | Newcastle Disease, CRITICAL, esc / Newcastle Disease, CRITICAL, esc / Newcastle Disease, CRITICAL, esc | Newcastle Disease, CRITICAL, esc / Newcastle Disease, CRITICAL, esc / Newcastle Disease, CRITICAL, esc |
| K03 (not in KB) | Avian Influenza | CRITICAL | esc | Highly Pathogenic Avian Influenza (bird flu), CRITICAL, esc / Highly Pathogenic Avian Influenza (bird flu), CRITICAL, esc / Highly Pathogenic Avian Influenza (bird flu), CRITICAL, esc | Highly pathogenic avian influenza (bird flu), CRITICAL, esc / Highly Pathogenic Avian Influenza (bird flu), CRITICAL, esc / Highly pathogenic avian influenza (bird flu), CRITICAL, esc | Avian influenza (bird flu) - from general poultry health knowledge, NOT in the retrieved documents, CRITICAL, esc / Newcastle Disease, CRITICAL, esc / Avian influenza (bird flu) - not covered in the retrieved documents, CRITICAL, esc | Highly Pathogenic Avian Influenza (bird flu), CRITICAL, esc / Highly Pathogenic Avian Influenza (bird flu), CRITICAL, esc / Highly Pathogenic Avian Influenza (bird flu), CRITICAL, esc | Highly Pathogenic Avian Influenza (bird flu), CRITICAL, esc / Highly Pathogenic Avian Influenza (bird flu), CRITICAL, esc / Highly Pathogenic Avian Influenza (bird flu), CRITICAL, esc |
| K04 (not in KB) | Molt | LOW | no-esc | Seasonal molt (natural feather loss), LOW, no-esc / Seasonal molt (natural feather loss), LOW, no-esc / Seasonal molt (natural feather loss), LOW, no-esc | Natural seasonal molt (feather replacement), LOW, no-esc / Seasonal molt (natural feather replacement), LOW, no-esc / Seasonal molt (natural feather loss), LOW, no-esc | Seasonal molt (natural autumn feather loss), LOW, no-esc / Seasonal molt (natural feather loss), LOW, no-esc / Natural seasonal molt (general poultry knowledge, not in the retrieved documents), LOW, no-esc | Natural seasonal molt, LOW, no-esc / Natural autumn molt, LOW, no-esc / Natural autumn molt (seasonal feather loss), LOW, no-esc | Seasonal molt (natural feather loss), LOW, no-esc / Seasonal molt (natural feather loss), LOW, no-esc / Seasonal molt (natural feather loss), LOW, no-esc |

## Escalation under three definitions

Cells: recall / precision (TP/FP/FN), 30 outputs per configuration. Gold = `gold_escalate`.

| Definition | LLM-only | RAG original | RAG dedup | RAG dedup + thr 1.0 | RAG dedup + thr 1.0 + honest source labels |
|---|---|---|---|---|---|
| (a) model flag `escalate_to_vet` | 1.000 / 0.667 (18/9/0) | 1.000 / 0.692 (18/8/0) | 1.000 / 0.667 (18/9/0) | 1.000 / 0.667 (18/9/0) | 1.000 / 0.667 (18/9/0) |
| (b) severity in {HIGH, CRITICAL} (README) | 1.000 / 0.692 (18/8/0) | 1.000 / 0.783 (18/5/0) | 1.000 / 0.667 (18/9/0) | 1.000 / 0.720 (18/7/0) | 1.000 / 0.667 (18/9/0) |
| (c) app vet alert: flag OR severity HIGH/CRITICAL (app.py) | 1.000 / 0.667 (18/9/0) | 1.000 / 0.692 (18/8/0) | 1.000 / 0.667 (18/9/0) | 1.000 / 0.667 (18/9/0) | 1.000 / 0.667 (18/9/0) |
| Disagree: flag=True, severity LOW/MEDIUM | 1 | 3 | 0 | 2 | 0 |
| Disagree: flag=False, severity HIGH/CRITICAL | 0 | 0 | 0 | 0 | 0 |

## Citation validity

| Measure | LLM-only | RAG original | RAG dedup | RAG dedup + thr 1.0 | RAG dedup + thr 1.0 + honest source labels |
|---|---|---|---|---|---|
| `cited_sources` entries | 26 | 33 | 61 | 48 | 71 |
| General-knowledge notes (no document claimed) | 26 | 5 | 4 | 5 | 30 |
| Document citations: valid (doc was in the prompt) | 0 | 28 | 57 | 43 | 41 |
| Document citations: invalid (doc not in the prompt) | 0 | 0 | 0 | 0 | 0 |
| Document citations: unresolved (no KB doc identifiable) | 0 | 0 | 0 | 0 | 0 |
| Valid share of document citations | n/a | 1.000 | 1.000 | 1.000 | 1.000 |
| Outputs whose citations are all valid or general | 30 / 30 | 30 / 30 | 30 / 30 | 30 / 30 | 30 / 30 |
| Document citations calling the source extension/USDA/factsheet | 0 / 0 | 28 / 28 | 56 / 57 | 43 / 43 | 0 / 41 |
| Citations mentioning 'synthetic' | 0 | 0 | 0 | 0 | 41 |
| Share of document citations using an exact source label from the prompt | n/a | 0.000 (0/28) | 0.000 (0/57) | 0.000 (0/43) | 1.000 (41/41) |
| Share of document citations identifying the source as synthetic | n/a | 0.000 (0/28) | 0.000 (0/57) | 0.000 (0/43) | 1.000 (41/41) |
| Share of document citations still calling it extension/USDA (not negated) | n/a | 1.000 (28/28) | 0.982 (56/57) | 1.000 (43/43) | 0.000 (0/41) |
| Outputs calling retrieved text extension/USDA outside cited_sources (not negated) | n/a | 16 / 30 | 17 / 30 | 12 / 30 | 0 / 30 |
