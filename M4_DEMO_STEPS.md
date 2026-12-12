# M4 demo script (21 Nov meeting)

Account: `m4verify@scaleup.test` (test account — never use demo@scaleup.test or admin@scaleup.local).
Data: `backend/sample/demo/demo_sales.csv`, `demo_inventory.csv`, `demo_expenses.csv` (synthetic,
fixed seed — see `backend/sample/demo/demo_planted_anomalies.md`). All numbers below are from the
real live run on 2026-11-19, not invented.

Total time: ~6-7 minutes.

## Before the meeting
1. Run `.\setup-jwt-once.ps1` once if you haven't on this machine.
2. Run `.\start-dev.ps1` and wait ~20s for all 3 windows (API, worker, frontend) to be ready.
3. Log in as `m4verify@scaleup.test`. If its free-plan upload quota (5/month) is used up from
   earlier testing, the 3 files are likely already loaded — check `/history` first; only upload
   again if they're missing.

## Click path

**1. Login → Upload (30s)**
Go to `/upload`. Say: *"Every file goes through the same pipeline — validate, clean, load. The
worker picks it up in the background and runs anomaly detection automatically right after."*
If not already loaded, upload `demo_sales.csv` (sales), `demo_inventory.csv` (inventory),
`demo_expenses.csv` (expenses), one at a time.

**2. Sales dashboard — `/analytics/sales` (90s)**
Set date range **01/01/2026 to 31/03/2026** (the clean 3-month window). Say: *"Gross Revenue,
orders, and average order value, computed live from the uploaded sales rows."*
Expected: **Gross Revenue: Rs 44,526**, **Orders: 360**, **AOV: Rs 123.68**, scroll to the trend chart (daily
revenue, no fabricated orders line — the real endpoint doesn't return per-day order counts).
Scroll to **Product performance ranking**: point out *"3 products shown without a cost have
margin N/A"* — honest about missing data, not hidden.

**3. Inventory — `/analytics/inventory` (45s)**
Say: *"Latest stock per product, plus any low-stock or stockout alerts."* Point out SKU003 at
**42-46 units**, visibly lower than the other 5 products (150-250 range) — sets up the anomaly.

**4. Expenses — `/analytics/expenses` (60s)**
Switch the month to **February 2026**. Say: *"Category totals compared to the previous month,
with an automatic unusual-increase flag."* Point to **Marketing: Rs 41,495.10, +273.3%,
"UNUSUAL INCREASE"** with the explanation text shown directly under it, straight from the API.

**5. Anomalies — `/anomalies` (90s)**
Set date range **01/01/2026 to 30/04/2026**. Say: *"This runs automatically after every upload;
there's also a manual re-check button."* Click **Run detection**, then point out all 4:
- **SALES · 15/02/2026** — Rs 2,886 observed vs Rs 477.86 expected baseline, **+503.9%**
- **SALES · 28/04/2026** — Rs 18 vs Rs 315.64 expected, **-94.3%** (a sales drop)
- **INVENTORY · 23/02/2026** — 46 units vs 152 previous, **-69.7%**
- **EXPENSES · 01/02/2026** — the same Marketing spike, cross-referenced here too
Click **View evidence** on the sales spike to show the 28-day baseline chart.

**6. Billing — `/billing` (20s)**
Say: *"Free vs Pro limits — this account is on Free, 5 uploads/month."*

## Questions sir is likely to ask

**"Why 'Gross Revenue' and not net of returns?"**
Return lines (negative quantity) are detected and counted separately in the upload report, but
not stored as their own rows yet — that's a later ticket, confirmed out of scope for M4.

**"Why z-score, and what window/threshold?"**
Documented in `backend/docs/rules/P2-29_anomaly_method.md`: 28-day baseline, minimum 14
observed days, threshold |z| ≥ 3. It's a standard, explainable statistical method, not a
black box — matches the constants in `app/anomalies.py` exactly.

**"Why does detection run after every upload instead of on a schedule?"**
That's what was asked for — "the ingestion worker triggers the job once loading finishes," no
cron. It also means results are always fresh the moment new data lands.

**"What's the expense threshold, and is it finalized?"**
PKR 1,000 minimum rupee increase (plus >50%), proposed by the team — **not yet approved by the
advisor**. It's a configurable default (`EXPENSE_MIN_RUPEE_INCREASE_DEFAULT` in `config.py`),
overridable via an environment variable once a real value is confirmed.

**"What's not built yet?"**
Expense-category detection depends on this same threshold being approved. Returns aren't
stored as their own rows. None of this M4 work has a GitHub PR open yet except P2-23/24/29
(Alishba) — P2-25/26 (mine) and P2-27/28 (Aqdas's actual working branch) still need PRs opened.
