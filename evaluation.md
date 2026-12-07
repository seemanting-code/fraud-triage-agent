# Pipeline Evaluation

## Counts

| Metric | Count / result |
|---|---:|
| Alert rows (predicted positives) | 500 |
| Alert rows with `isFraud = 1` (true positives) | 493 |
| Alert rows with `isFraud = 0` (false positives) | 7 |
| Dataset fraud rows (`isFraud = 1`) | 8,213 |
| Alert precision | 493 / 500 = 98.60% |
| Alert recall | 493 / 8,213 = 6.00% |
| Qualifying chains with the tight rule | 0 |
| Cases regenerated as single alerts | 10 |
| Top-10 single-alert cases with `isFraud = 1` | 10 |
| Share of top-10 single-alert cases with `isFraud = 1` | 10 / 10 = 100.00% |

## Interpretation

- **Alert precision:** Of the 500 rows in the alerts table, 493 were labeled `isFraud = 1`, so 98.60% of alerted transactions were fraud-labeled.
- **Alert recall:** The alerts table identified 493 of the 8,213 dataset transactions labeled `isFraud = 1`, so it retrieved 6.00% of all fraud-labeled transactions.
- **Case construction:** Chain and ring clustering was ruled out, so the 10 selected cases are now single alerts ranked by `risk_score` and amount.
- **Top-10 alert share:** All 10 regenerated single-alert cases have `isFraud = 1`; this measure is separate from the alert precision and recall totals.
