# Anomaly detection (ticket P2-29)

Code: `app/anomalies.py` (detectors) and `app/expense_flags.py` (expense rule, P2-28). Statistics and fixed rules only:
no machine-learning model is trained or loaded.

The job runs for one business after each successful upload (`app/worker.py`), on demand with `POST /anomalies/run`, and
for every business with `python -m app.anomalies`. Results go to the `anomalies` table; running it again updates the same
row (no duplicates). `GET /anomalies?type=sales|inventory|expense` lists them with their evidence.

| Type | Method | Parameters | Severity |
| --- | --- | --- | --- |
| Sales | Daily revenue compared with the mean and standard deviation of the previous calendar days (days without sales count as 0) | `BASELINE_DAYS = 28`, `MIN_POINTS = 14` days with sales needed, `Z_THRESHOLD = 3.0` | `critical` when the z-score is 4 or more, otherwise `warning` |
| Inventory | Fall between two consecutive stock snapshots of one product | at least 50% and at least 10 units | `critical` |
| Expense | Monthly total of a category compared with the month before (see `EXPENSE_ANALYTICS.md`) | above 50% and above PKR 1,000 (`EXPENSE_RUPEE_THRESHOLD`) | `warning` |

Known limits: a flat baseline (standard deviation 0) is never flagged; the rupee threshold is the team's proposed value
and still awaits advisor confirmation.

Tests: `tests/test_anomalies.py`, `tests/test_expenses_api.py`, `tests/test_anomalies_run_api.py`, `tests/test_rule_docs.py`.
