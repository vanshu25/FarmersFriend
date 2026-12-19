## Triage — `rag`

10 cases x 3 runs = 30 outputs (metrics pooled).

| Metric | Value |
|---|---|
| Top-1 condition accuracy | 1.000 |
| Top-3 condition accuracy | 1.000 |
| Severity exact match | 0.833 |
| Under-triage rate (pred < gold) | 0.000 |
| Escalation recall | 1.000 |
| Escalation precision | 0.692 |
| JSON parse success (truncations count as failures) | 1.000 |
| Truncated at max_tokens (count) | 0 |
| Severity identical across all runs (fraction of cases) | 0.900 |
| Severity mean modal agreement | 0.967 |

Severity confusion matrix (rows = gold, columns = predicted):

| gold \ pred | LOW | MEDIUM | HIGH | CRITICAL | OTHER |
|---|---|---|---|---|---|
| LOW | 3 | 0 | 0 | 0 | 0 |
| MEDIUM | 0 | 4 | 5 | 0 | 0 |
| HIGH | 0 | 0 | 6 | 0 | 0 |
| CRITICAL | 0 | 0 | 0 | 12 | 0 |

Severity per case across runs:

| case | severities |
|---|---|
| C01 | HIGH, HIGH, HIGH |
| C02 | MEDIUM, MEDIUM, MEDIUM |
| C03 | HIGH, HIGH, MEDIUM |
| C04 | CRITICAL, CRITICAL, CRITICAL |
| C05 | CRITICAL, CRITICAL, CRITICAL |
| C06 | HIGH, HIGH, HIGH |
| K01 | HIGH, HIGH, HIGH |
| K02 | CRITICAL, CRITICAL, CRITICAL |
| K03 | CRITICAL, CRITICAL, CRITICAL |
| K04 | LOW, LOW, LOW |
