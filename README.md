# Fraud Triage Case Study

Built by Karen See.

**Question:** Can simple rules prioritise risky transactions well enough to build evidence packets a human reviewer can decide from?
**Result:** The top-500 alert queue was 98.6% precision (493 of 500 fraud-labelled) at 6.0% recall (493 of 8,213), because the queue is capped at 500.
**Limit:** PaySim is simulated data, and AI case notes are evidence-grounded drafts, not independently verified decisions.

This project builds a simple fraud-review workflow on the PaySim simulated
transaction dataset.

## Live demo

Try it: https://fraud-triage-agent.vercel.app. The demo is gated. Reviewers can request access directly.

![Screenshot of the fraud triage web demo showing a generated case note](demo.png)

Screenshot of the web demo using a synthetic PaySim packet.

## Data

The project uses PaySim, synthetic mobile-money transaction data, from the
[PaySim Kaggle dataset](https://www.kaggle.com/datasets/ealaxi/paysim1).
Download `PS_20174392719_1491204439457_log.csv` and place it at
`data/paysim.csv`. The Kaggle page lists the license as **CC BY-SA 4.0**.

The repository includes `data/sample_paysim.csv` for a no-download quick
start. Scripts use `data/paysim.csv` when present and otherwise print a
message and use the sample file.

## What it does

- Uses rule-based features to create alerts from `TRANSFER` and `CASH_OUT`
  transactions.
- Saves the top 10 alerts as individual evidence packets, ranked by risk score
  and amount.
- The local packet exporter does not call an AI API; the optional web demo
  sends pasted packets to OpenRouter for a case note.
- The packets exclude `isFraud` and `isFlaggedFraud`; the answer key is kept
  separately at `cases\answer_key.csv` for grading.

## Architecture

From simulated transactions to evidence packets, AI-assisted case notes, and human review.

![Fraud triage workflow from simulated transactions to human case review](docs/architecture.jpg)

## Example case note

```json
{
  "summary": "Step 124 shows a TRANSFER of 9,639,052.83 from sender C167488694 to recipient C629818525. The sender's balance changed from 9,639,052.83 to 0.00, with a drain ratio of 1.0 and emptied_sender=1. Additional concern flags include hour_of_day=4, dest_looks_new=1, recipient transaction count=6, recipient unique sender count=6, and risk_score=6.",
  "confidence": "Low-moderate: the packet provides strong drain and timing indicators, but the sender has no listed other transactions and no direct evidence of authorization or intent.",
  "recommended_action": "Escalate this alert for manual review before allowing any further transfer activity.",
  "evidence_that_would_change_my_mind": "Verified authorization or a documented legitimate purpose for the 9,639,052.83 transfer, plus evidence that C629818525 is established or that the 6 prior recipient transactions and 6 unique senders are expected."
}
```

Reviewed by me against the packet.

## Optional Vercel web demo

The static page and serverless function can be hosted on Vercel. In the Vercel
project settings, set `ACCESS_CODE` and `OPENROUTER_API_KEY` as environment
variables; never put either secret in a source file. The API key is used only
by the server function. Packets pasted into the demo are sent to OpenRouter,
so only use data approved for that service.

### Web demo files in plain English

- `index.html` displays the access-code box, evidence-packet text area, submit
  button, and case-note result area. Its small built-in browser script sends
  the form to the server function and displays the reply.
- `api/case-note.js` is the Vercel server function. It checks the access code,
  sends the prompt and packet to OpenRouter using the server-side API key, and
  returns the generated note. It does not contain the API key.
- `.gitignore` tells Git not to commit local `.env` and `.env.local` secret
  files.

## Results

- The alert table contains 500 rows.
- 493 of those 500 rows are labeled fraud: **98.6% precision**.
- It finds 493 of 8,213 fraud-labeled transactions: **6.0% recall**, because
  the alert table retains only the top 500 alerts.
- Chain and ring clustering was tested and ruled out. Broad chain clustering
  found 10 clusters with 67 linked transactions and 0 fraud-labeled
  transactions. A tighter chain rule found 0 qualifying chains.
- The project therefore uses single-alert cases. All 10 top-alert cases have
  `isFraud = 1` in the answer key.

See [evaluation.md](evaluation.md) for the counts and table.

## Output: the alerts queue

The local alert-building workflow runs `features.sql` followed by `alerts.sql`.
`features.sql` reads the raw PaySim transactions from `data/paysim.csv`, or
`data/sample_paysim.csv` when the full dataset is absent, and
builds the `features` table with hour of day, drain ratio, emptied sender,
new-looking recipient, transactions per recipient, unique senders per
recipient, and `risk_score`. `alerts.sql` filters those features into the
`alerts` table: the 500 riskiest `TRANSFER` and `CASH_OUT` transactions,
ranked by `risk_score`.

`top500_alerts.csv` is generated output and is not committed. After running
`python build_tables.py`, regenerate it from the `alerts` table in PowerShell:

```powershell
@'
import duckdb

with duckdb.connect("fraud.duckdb") as connection:
    connection.execute(
        "COPY (SELECT * FROM alerts ORDER BY risk_score DESC) "
        "TO 'top500_alerts.csv' (HEADER, DELIMITER ',', OVERWRITE_OR_IGNORE true)"
    )
'@ | .\.venv\Scripts\python.exe
```

## Limits

- PaySim is simulated data, not real customer or payment activity.
- AI case notes use the prompt in `cases\system_prompt.txt`; they are
  evidence-grounded summaries, not independently verified decisions.
- The automated tests were adjusted once while establishing the single-alert
  behavior.
- Rule-based precision is high on the 500-row alert set, but recall is limited
  by that cap and is not evidence of real-world performance.

## Next step

With real data, I would add account tenure and behavior history, device and
network identifiers, payment-instrument data, beneficiary relationships,
timestamps, and review outcomes. I would also measure precision and recall at
multiple alert limits and backtest the rules across time periods before use.

## Quick start (no download)

When `data/paysim.csv` is absent, the scripts automatically use the included
synthetic sample.

Tested on Python 3.13.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python load_data.py
python build_tables.py
python agent.py --limit 10
```

The run opens a local DuckDB database and writes packet files under
`cases\packets\`.
