# ScaleUp Manual Test Plan (M2-M4 + extras)

Written 2026-11-19. Every "Expected result" is tagged **[LIVE]** (seen running in this session,
with `m4verify@scaleup.test`) or **[CODE]** (read from the backend/frontend source, not run).
No number in this document was invented — see the **Appendix** for how every data-dependent
number was computed.

Covers: `/login /signup /forgot-password /reset-password /onboarding /dashboard /upload /history
/analytics/sales /analytics/inventory /analytics/inventory/[productId] /alerts /analytics/expenses
/anomalies /billing /profile /admin /admin/businesses /admin/businesses/[businessId] /admin/users
/admin/users/[userId]` and the matching backend routes (`auth`, `uploads`, `analytics/sales`,
`analytics/products/ranking`, `analytics/inventory/*`, `expenses/categories*`, `anomalies*`,
`admin/*`, `billing/*`). Sidebar items marked "PLANNED (FYP-2)" (Ask the assistant, Recommendations,
Evidence, Investigation, Forecasting) are not built yet and are out of scope.

---

## 0. How to start the project

**One time only**, from `D:\ScaleUp-Project`:
```powershell
.\setup-jwt-once.ps1
```
Creates a random JWT secret in your Windows user environment. It is never printed or saved in
any file. **Open a new PowerShell window afterward** before running `start-dev.ps1`.

**Every time**, from `D:\ScaleUp-Project`:
```powershell
.\start-dev.ps1
```
Asks for the Postgres password once (masked input), then opens 3 windows:
- **API** on port 8001
- **worker** (background job processor)
- **frontend** on port 3000 — this one takes **~15-20 seconds longer** to become ready (Next.js
  cold-compiling); this is normal, not a failure.

**How to know it's up:**
- API: open `http://localhost:8001/docs` — you should see the FastAPI Swagger UI.
- Frontend: open `http://localhost:3000` — you should see the ScaleUp login/landing page.

**How to stop:** close the 3 PowerShell windows (or Ctrl-C in each).

### Common problems and fixes (verified this session)

| Problem | Cause | Fix |
|---|---|---|
| `...setup-jwt-once.ps1 cannot be loaded...not digitally signed` | Windows PowerShell execution policy blocks unsigned scripts | Run once: `powershell -ExecutionPolicy Bypass -File .\setup-jwt-once.ps1` (doesn't change your system policy) |
| `JWT_SECRET missing or shorter than 32 chars` | `setup-jwt-once.ps1` hasn't been run yet, or you're in the same PowerShell window from before it was set | Run `setup-jwt-once.ps1` (above), it takes effect immediately even in the same window since `start-dev.ps1` reads it fresh from the registry each time |
| Frontend shows connection errors right after `start-dev.ps1` returns | Frontend needs ~15-20s to cold-compile; this is normal | Wait, then refresh |
| "database password wrong" / psql auth error | Wrong Postgres password typed at the prompt | Close the window, re-run `start-dev.ps1`, retype carefully (characters are masked) |
| Frontend prints `⚠ Port 3000 is in use by process <PID>, using available port 3001 instead` then `⨯ Another next dev server is already running` | A leftover frontend dev server from an earlier session is still holding port 3000 — confirmed **[LIVE]**. Running on 3001 instead is **not safe to use**: the backend's `CORS_ORIGINS` only allows `http://localhost:3000`, so the frontend on 3001 cannot call the API (CORS errors on every request) | Run `taskkill /PID <PID> /F` using the PID shown in that exact message, then re-run `.\start-dev.ps1` |
| API window shows "port 8001 already in use" (same idea, backend side) | An old API window from an earlier session is still running | Close the old API window (check Task Manager for a stray `python.exe`/`uvicorn` process if unsure which) |

### Which accounts to use
- **M4 tests (sections 1-8):** a **fresh test business you sign up yourself** right before
  testing (see section 2, case A2). Do not reuse `m4verify@scaleup.test` if its upload quota is
  exhausted (check `/billing` first — this session's account shows **5/5 used**, [LIVE]).
- **Admin tests (section 9):** the real admin account (`admin@scaleup.local`) **only for
  reading** the admin pages — never suspend/deactivate/change a plan on it or on
  `demo@scaleup.test`. Create your own throwaway test business(es)/users to perform any
  suspend/reactivate/plan-change actions. Cleanup steps are listed at the end of section 9.

### Free plan: 5 uploads/month — upload order
Each of `demo_sales.csv`, `demo_inventory.csv`, `demo_expenses.csv` is **one** upload = 3 of
your 5. Upload in this order so a wrong-type/duplicate mistake doesn't cost you a 4th slot:
1. `demo_sales.csv` (type: Sales)
2. `demo_inventory.csv` (type: Inventory)
3. `demo_expenses.csv` (type: Expenses)

That leaves 2 slots for the custom test file in section 1 and one retry. To get more slots:
switch the test business to Pro via **section 9b** (Upgrade button, test payment, no real
admin needed), or just sign up a second fresh test business.

---

## 1. Test data

| File | Path | Type on upload page | Rows | What it's for |
|---|---|---|---|---|
| `demo_sales.csv` | `backend/sample/demo/` | Sales | 388 | Main sales dataset, Jan-Apr 2026, includes the planted spike (15/02) and drop (28/04) |
| `demo_inventory.csv` | `backend/sample/demo/` | Inventory | 78 | 6 products, 13 weekly snapshots, includes the planted SKU003 drop |
| `demo_expenses.csv` | `backend/sample/demo/` | Expenses | 39 | 6 categories, 3 months, includes the planted Marketing spike (Feb) |
| `bad_sales.csv` | `backend/sample/` | Sales | 20 | Pre-existing sample with messy formatting (currency symbol in price, blank customer) |
| `over20_bad_rows.csv` | `backend/sample/` | Sales | 10 | Pre-existing sample designed to exceed the 20% bad-row limit |

All three `demo_*` files are synthetic, documented in `backend/sample/demo/demo_planted_anomalies.md`
and generated by `backend/scripts/generate_demo_data.py` (fixed seed 42).

### Custom file: returns + bad rows (save this yourself, 10-20 rows)

Save as `returns_and_bad_rows_test.csv` anywhere on your machine, upload as type **Sales**:

```csv
Order No,Date,SKU,Product,Qty,Unit Price,Customer
T1,2026-03-01,SKU001,Product 01,2,20,CustomerA
T2,2026-03-01,SKU002,Product 02,1,15,CustomerB
T3,2026-03-02,SKU001,Product 01,-1,20,CustomerA
T4,2026-03-02,SKU002,Product 02,3,15,CustomerC
T5,2026-03-03,SKU001,Product 01,-2,20,CustomerD
T6,2026-03-03,SKU003,Product 03,2,25,CustomerE
T7,not-a-date,SKU001,Product 01,1,20,CustomerF
T8,2026-03-04,SKU002,Product 02,0,15,CustomerG
T9,2026-03-04,SKU003,Product 03,2,25,CustomerH
T10,2026-03-05,SKU001,Product 01,1,20,CustomerI
T11,2026-03-05,SKU002,Product 02,2,15,CustomerJ
T12,2026-03-06,SKU003,Product 03,-1,25,CustomerK
T13,2026-03-06,SKU001,Product 01,2,20,CustomerL
T14,2026-03-07,SKU002,Product 02,3,15,CustomerM
T15,2026-03-07,SKU003,Product 03,1,25,CustomerN
T16,2026-03-08,SKU001,Product 01,2,20,CustomerO
```

**Expected result [CODE, computed — see Appendix A]:** status `completed_with_warnings`,
**Total rows: 16, Loaded: 11, Rejected: 2, Returned: 3**. The 2 rejected: row 8 (`T7`, bad date)
and row 9 (`T8`, quantity 0 — "must not be 0 (a return is a negative quantity)"). The 3 returned:
`T3`, `T5`, `T12` (negative quantity = a return, not a bad row, worth PKR 85 combined).

---

## 2. Authentication

| ID | Page/URL | Steps | Expected result | Pass/Fail | Notes |
|---|---|---|---|---|---|
| A1 | `/signup` | 1. Go to `/signup`. 2. Enter a business name, a fresh email, an 8+ char password. 3. Submit. | Account created, redirected to `/dashboard` (business_user role) **[CODE]**, `role==="super_admin" ? "/admin" : "/dashboard"` in `AuthForm.tsx:41` | ☐ | |
| A2 | `/signup` | Repeat A1's email | 409 "email already registered" **[CODE, CONTRACT.md]** | ☐ | |
| A3 | `/login` | Correct email, wrong password | 401 `{"detail":"Incorrect email or password"}` — same text for wrong password and unknown email **[LIVE]**, confirmed via API this session | ☐ | |
| A4 | any page, logged out | Clear cookies/local storage, visit `/dashboard` directly | Redirected to `/login?next=%2Fdashboard` **[LIVE]**, confirmed this session | ☐ | |
| A5 | `/dashboard` | Sign out (sidebar button), then refresh | Redirected to login (token cleared) **[CODE]**, `redirectToLogin()` in `api.ts:190-194` | ☐ | |
| A6 | any page | Refresh the page while logged in | Still logged in, same page content (token persists in localStorage) **[LIVE]** | ☐ | |
| A7 | n/a | Token expiry (60 min, `TOKEN_MINUTES` in `config.py`) | On the next API call after expiry, any page gets a 401 and is silently redirected to plain `/login` (**no** "session expired" message shown) **[CODE]** — not practical to wait 60 min; trust the code read | ☐ | Not run live (too slow to wait out) |

---

## 3. Upload and ingestion (M2/M3)

| ID | Page/URL | Steps | Expected result | Pass/Fail | Notes |
|---|---|---|---|---|---|
| U1 | `/upload` | Select type "Sales", choose `demo_sales.csv`, submit | Status cycles pending → processing → completed (spinner visible), result shows **Loaded 388, Rejected 0** **[LIVE]**, confirmed via `/history` this session (figures may already be loaded — check `/history` first) | ☐ | |
| U2 | `/upload` | Upload `returns_and_bad_rows_test.csv` (section 1) as Sales | **Loaded 11, Rejected 2, Returned 3** shown on the result card, incl. "Returned rows" field **[CODE, computed]** | ☐ | |
| U3 | `/upload` | Upload `bad_sales.csv` as Sales | Status `completed_with_warnings`, **Loaded 17, Rejected 3** **[CODE, computed — Appendix B]** | ☐ | |
| U4 | `/upload` | Upload `over20_bad_rows.csv` as Sales | Status `failed`, **Loaded 0** (30% bad rows exceeds the 20% limit) **[CODE, computed — Appendix B]** | ☐ | |
| U5 | `/upload` | Upload the exact same file twice | Second attempt shows a dialog: **"This exact file was already loaded."** with **Skip**/**Cancel** buttons (no "Replace" — not built, returns 501 per `CONTRACT.md`) **[CODE]**, `upload/page.tsx:541` | ☐ | |
| U6 | `/upload` | Choose a non-CSV file (e.g. a `.txt` renamed or a real `.png`) | 415 error, rejected before saving **[CODE, CONTRACT.md]** | ☐ | |
| U7 | `/upload` | Choose a file over 50 MB | 413 error **[CODE]**, `MAX_UPLOAD_MB` default 50 in `config.py` | ☐ | |
| U8 | `/upload` | Choose a genuinely empty CSV (header only, 0 data rows) | Rejected with a file-problem message (handled by `cleaning.read_csv`) **[CODE]** | ☐ | Exact message not verified live |
| U9 | `/history` | After a few uploads | Table lists FILE/TYPE/STATUS/LOADED/REJECTED/DATE, newest first **[LIVE]** | ☐ | |
| U10 | `/upload` | After using all 5 uploads this month, try a 6th | Error: **"You've used all 5 uploads included in the Free plan this month."** with a link **"Upgrade your plan"** to `/billing` **[CODE]**, `upload/page.tsx:284-289` | ☐ | This session's `m4verify` account is already at 5/5 — good account to test this with directly |

---

## 4. Sales analytics (P2-23, P2-24)

Demo data spans **2026-01-01 to 2026-04-30**; the page's **default date range is the last 30
days**, which won't overlap the data — you must set the date range manually every time.

| ID | Page/URL | Steps | Expected result | Pass/Fail | Notes |
|---|---|---|---|---|---|
| S1 | `/analytics/sales` | Load with default (last 30 days) date range | **Rs 0** for all 3 KPI cards, empty trend, "No product sales were found..." — empty state, not an error **[LIVE]**, confirmed this session | ☐ | |
| S2 | `/analytics/sales` | Set From `01/01/2026` To `31/03/2026`, Apply | KPI label reads **"Gross Revenue"** (capitalized); **Gross Revenue: Rs 44,526, Orders: 360, AOV: Rs 123.68** **[LIVE]** | ☐ | |
| S3 | `/analytics/sales` | Same range, scroll to trend chart | Daily revenue line only (no fabricated "orders" line — the real API has no per-day order count) **[LIVE]** | ☐ | |
| S4 | `/analytics/sales` | Scroll to Product performance ranking | Table sorted by revenue; note above table: **"3 products shown without a cost have margin N/A"** (SKU018/19/20) **[LIVE]** | ☐ | |
| S5 | `/analytics/sales` | Click a product row with no cost | Margin column shows **"N/A"**, not an error or 0% **[LIVE]** | ☐ | |
| S6 | `/dashboard` | Visit directly | Same sales dashboard content as `/analytics/sales` (same component) **[LIVE]**, confirmed this session | ☐ | |

---

## 5. Inventory (P2-25, P2-26)

| ID | Page/URL | Steps | Expected result | Pass/Fail | Notes |
|---|---|---|---|---|---|
| I1 | `/analytics/inventory` or `/alerts` | Load after `demo_inventory.csv` is uploaded | 6 products listed with current stock: SKU001 171-231, SKU002 217, SKU003 **42-46**, SKU004 182, SKU005 185, SKU006 237 units (exact figure depends on how much of the file is loaded) **[LIVE]** | ☐ | |
| I2 | `/alerts` | Check Stock alerts section | **"No low-stock or stockout alerts in the latest snapshots."** — threshold is 10 units, none of the 6 products are below it **[LIVE]** | ☐ | |
| I3 | `/analytics/inventory` | Click into SKU003's product row | Opens `/analytics/inventory/346`: **Current stock: 42 units**, **Latest snapshot: 30/03/2026** **[LIVE]**, confirmed this session | ☐ | |
| I4 | `/analytics/inventory/346` | Click "View snapshot data" | Full table incl. **16/02/2026: 152** → **23/02/2026: 46** (the planted drop, -69.7%/-106 units) **[LIVE]**, exact table confirmed this session (see Appendix C) | ☐ | |

---

## 6. Expenses (P2-27, P2-28)

| ID | Page/URL | Steps | Expected result | Pass/Fail | Notes |
|---|---|---|---|---|---|
| E1 | `/analytics/expenses` | Load after `demo_expenses.csv` is uploaded, default month | Current calendar month (likely empty — demo data is Jan-Mar 2026) | ☐ | |
| E2 | `/analytics/expenses` | Set month to `2026-02` | 6 categories listed, **Marketing: Rs 41,495.10, +273.3% vs last month**, badge **"UNUSUAL INCREASE"**, explanation text: *"Spending increased by 273.33% (PKR 30380.15), exceeding both the 50% and PKR 1000 thresholds."* **[LIVE]**, confirmed this session with real screenshot (`evidence/P2-28-expense-flag.png`) | ☐ | |
| E3 | `/analytics/expenses` | Click Marketing row to expand | Entries list for that category/month, paginated | ☐ | Not run live this session |
| E4 | `/analytics/expenses` | Set month to `2026-03` (no spike that month) | No "UNUSUAL INCREASE" badge on any category; real percentage changes shown (all under 50% or under threshold) **[LIVE]**, confirmed this session | ☐ | |
| E5 | n/a | — | The minimum rupee increase for the flag defaults to **PKR 1,000**, proposed by the team, **awaiting advisor confirmation** — not a final value **[CODE]**, `config.EXPENSE_MIN_RUPEE_INCREASE_DEFAULT` | ☐ | |

---

## 7. Anomalies (P2-29)

| ID | Page/URL | Steps | Expected result | Pass/Fail | Notes |
|---|---|---|---|---|---|
| N1 | `/anomalies` | Set date range `01/01/2026` to `30/04/2026` | All 4 planted anomalies listed (see table below) **[LIVE]**, confirmed this session | ☐ | |
| N2 | `/anomalies` | — | **SALES · 15/02/2026**, severity critical, observed Rs 2,886 vs expected Rs 477.86, **+503.9%** **[LIVE]** | ☐ | |
| N3 | `/anomalies` | — | **SALES · 28/04/2026**, severity warning, observed Rs 18 vs expected Rs 315.64, **-94.3%** **[LIVE]** | ☐ | |
| N4 | `/anomalies` | — | **INVENTORY · 23/02/2026**, severity critical, observed 46 vs expected 152 units, **-69.7%** **[LIVE]** | ☐ | |
| N5 | `/anomalies` | — | **EXPENSES · 01/02/2026**, severity warning, observed Rs 41,495.10 vs expected Rs 11,114.95, **+273.3%** **[LIVE]** | ☐ | |
| N6 | `/anomalies` | Click "View evidence" on the sales spike | Chart with a 28-day baseline line + reference line, table of values below it **[LIVE]** | ☐ | |
| N7 | `/anomalies` | Click "Run detection" | Re-runs detection; the same 4 anomalies reappear, not duplicated (idempotent upsert on business+type+date) **[LIVE]**, confirmed this session (clicked twice, count stayed the same) | ☐ | |
| N8 | n/a | Upload any file and watch the worker window | Within a couple seconds of the job showing "completed" in `/history`, new/updated anomalies appear in `/anomalies` **without** clicking "Run detection" — proves the automatic trigger. You can also check the worker's own PowerShell window for its log lines. | ☐ | Confirmed this session via the API directly (job completed → anomalies table updated with no manual call) rather than reading the worker window text, which runs in an untracked separate window [LIVE, indirect] |
| N9 | `/anomalies` | Click the "Sales" / "Expenses" / "Inventory" filter buttons | List filters to just that type; counts elsewhere stay the same | ☐ | |

---

## 8. Cross-cutting

| ID | Area | Steps | Expected result | Pass/Fail | Notes |
|---|---|---|---|---|---|
| X1 | Tenant isolation | 1. Sign up Business A, upload sales data. 2. Sign out. 3. Sign up Business B (different email). 4. Check `/analytics/sales`, `/analytics/inventory`, `/anomalies` as Business B. | Business B sees **none** of Business A's data — every page shows the empty state **[CODE]**, every route filters by `current_business_id` from the JWT, never from the request body | ☐ | |
| X2 | Loaders | Throttle network (see 9c) and watch `/analytics/sales`, `/analytics/inventory`, `/analytics/expenses`, `/anomalies` while loading | Skeleton placeholders shown before data arrives, not a blank page **[LIVE]**, confirmed via Skeleton components throughout this session's walkthrough | ☐ | |
| X3 | Double-click guard | On `/upload`, click Submit twice quickly; on `/anomalies`, click "Run detection" twice quickly | Second click is ignored while the first request is in flight (`useAsyncAction`'s ref-guard); button shows a spinner and stays disabled **[CODE]** | ☐ | |
| X4 | Console | On every page tested above | No **persistent** red console errors. One `Uncaught SyntaxError` was seen once, immediately after a hot-reload during development — did not recur across ~15 subsequent page loads this session; treat a *persistent* error (same one on every fresh load) as a real bug, a one-off right after an edit as HMR noise **[LIVE]** | ☐ | |
| X5 | Refresh | Mid-session, refresh any logged-in page | Still logged in, page re-renders with the same data **[LIVE]** | ☐ | |

---

## 9. Extra features (not M4 tickets)

> ⚠️ **Admin tests change real data** (suspend/deactivate/plan changes). Use only throwaway
> test businesses/users you create for this section. **Never** act on `demo@scaleup.test` or
> `admin@scaleup.local` beyond logging in to admin to *read* its pages. Cleanup steps are at
> the end of this section.

### 9a. Super admin

| ID | Steps | Expected result | Pass/Fail | Notes |
|---|---|---|---|---|
| AD1 | Log in as `admin@scaleup.local` | Redirected to `/admin`, not `/dashboard` **[CODE]**, `AuthForm.tsx:41` | ☐ | |
| AD2 | Log in as a business_user account, visit `/admin` directly | Redirected away from `/admin` **[CODE]**, `AppShell.tsx:72` (client-side guard) | ☐ | |
| AD3 | `/admin` | Overview page | Business/user/job counts — exact labels not verified live | ☐ | |
| AD4 | `/admin/businesses` | List, then create a new throwaway business | New business appears in the list | ☐ | |
| AD5 | `/admin/businesses/[id]` | Edit the throwaway business's name | Name updates | ☐ | |
| AD6 | `/admin/businesses/[id]` | Suspend it, then reactivate it | Status toggles; a suspended business's users can't log in **[CODE]**, `routes_auth.py` login checks `is_active`/status | ☐ | Use only your throwaway business |
| AD7 | `/admin/businesses/[id]` | Set plan to Pro, then back to Free | Plan badge updates; `/billing` for that business reflects it | ☐ | |
| AD8 | `/admin/users` | List, create a throwaway user, edit email | Changes save | ☐ | |
| AD9 | `/admin/users/[id]` | Deactivate a throwaway user, then reactivate | A deactivated user can't log in **[CODE]** | ☐ | |
| AD10 | As admin, try a business API directly (e.g. `GET /analytics/sales/kpis`) | **403** — admin role is blocked from business-data routes **[CODE]**, `auth.py`'s `current_business_id` rejects `super_admin` | ☐ | |

### 9b. Plans/billing

| ID | Steps | Expected result | Pass/Fail | Notes |
|---|---|---|---|---|
| B1 | `/billing` | Load as any business user | Current plan, uploads-used bar, Free vs Pro table **[LIVE]**: Free row shows 5 uploads/month, 10,000 max rows/file; Pro row shows 100 uploads/month, 200,000 max rows/file | ☐ | |
| B2 | `/billing` | Click "Upgrade (test payment - demo)" | Plan badge flips to Pro; message confirms it's a test payment, no real gateway **[LIVE]** | ☐ | |
| B3 | `/billing` | — | "Agent questions per day" shown as "(planned)" for both tiers — not built yet **[LIVE]** | ☐ | |
| B4 | n/a | An expired Pro plan (`plan_expires_at` in the past) | Counts as Free automatically **[CODE]**, `billing.py`'s `effective_plan()`, computed at request time, no cron | ☐ | Not practical to test live without backdating a date in the database |

### 9c. Loaders

| ID | Steps | Expected result | Pass/Fail | Notes |
|---|---|---|---|---|
| L1 | Open DevTools → Network tab → set throttling to "Slow 4G" | — | ☐ | Chrome: F12 → Network tab → the "No throttling" dropdown → Slow 4G |
| L2 | With Slow 4G, reload `/analytics/sales`, `/analytics/inventory`, `/analytics/expenses`, `/anomalies`, each `/admin/*` page | Skeleton loaders visible for longer, no blank flash, no crash | ☐ | |
| L3 | With Slow 4G, upload a file | Upload polling spinner stays visible until status leaves pending/processing | ☐ | |
| L4 | — | Buttons using the shared `Button`/`useAsyncAction` pattern (disable + spinner during a request), confirmed in code: `admin/businesses` list+detail, `admin/users` list+detail, `/billing` (Upgrade), `/upload` (Submit), `AnomaliesList` (Run detection), `AuthForm` (login/signup submit) **[CODE]** | all 8 | ☐ | |

### Cleanup after section 9
1. In `/admin/businesses`, delete (or leave suspended, your choice) every throwaway business you created.
2. In `/admin/users`, deactivate any throwaway users not already removed with their business.
3. Confirm `demo@scaleup.test` is still on its original plan and **not** suspended.
4. Confirm `admin@scaleup.local` is still active.
5. Sign out of the admin account.

---

## 10. Backend/frontend checks (VS Code terminal)

**Backend tests:**
```powershell
cd D:\ScaleUp-Project\backend
$env:PGPASSWORD = Read-Host "Postgres password"
py -m pytest -q -p no:cacheprovider
```
Expected (real count, run this session): **318 passed, 6 skipped, 0 failed** [LIVE].

**Frontend:**
```powershell
cd D:\ScaleUp-Project\frontend
npx tsc --noEmit
npm run lint
npm run test
npm run build
```
Expected (real counts, run this session): `tsc` — no output (clean); `lint` — no output (clean);
`test` — **37 passed, 4 skipped, 0 failed**; `build` — succeeds (ignore the one-time Next.js
security-upgrade nudge on the first attempt; it succeeds on retry without running the upgrade) [LIVE].

**API calls (PowerShell, token never printed):**
```powershell
$body = @{ email = "m4verify@scaleup.test"; password = "VerifyPass123" } | ConvertTo-Json
$login = Invoke-RestMethod -Uri "http://localhost:8001/auth/login" -Method Post -Body $body -ContentType "application/json"
$headers = @{ Authorization = "Bearer $($login.access_token)" }

(Invoke-RestMethod -Uri "http://localhost:8001/analytics/sales/kpis?from=2026-01-01&to=2026-03-31" -Headers $headers).PSObject.Properties.Name
(Invoke-RestMethod -Uri "http://localhost:8001/analytics/products/ranking?from=2026-01-01&to=2026-03-31" -Headers $headers).PSObject.Properties.Name
(Invoke-RestMethod -Uri "http://localhost:8001/anomalies" -Headers $headers).PSObject.Properties.Name
(Invoke-RestMethod -Uri "http://localhost:8001/expenses/categories?month=2026-02" -Headers $headers).PSObject.Properties.Name
```
Expected keys **[LIVE]**, confirmed this session:
- sales kpis: `range, gross_revenue, orders, units_sold, avg_order_value`
- product ranking: `from, to, previous_range, sort, limit, products_without_cost, data`
- anomalies: `counts, anomalies`
- expenses categories: `month, previous_month, items`

---

## 11. Results sheet

| Area | # cases | Passed | Failed | Notes |
|---|---|---|---|---|
| 2. Authentication | 7 | | | |
| 3. Upload/ingestion | 10 | | | |
| 4. Sales analytics | 6 | | | |
| 5. Inventory | 4 | | | |
| 6. Expenses | 5 | | | |
| 7. Anomalies | 9 | | | |
| 8. Cross-cutting | 5 | | | |
| 9a. Super admin | 10 | | | |
| 9b. Billing | 4 | | | |
| 9c. Loaders | 4 | | | |
| **Total** | **64** | | | |

### Known limitations / not built yet (verified, not claimed)
- Expense-category anomaly detection depends on `EXPENSE_MIN_RUPEE_INCREASE_DEFAULT` (PKR 1,000),
  which is a **proposed, not advisor-approved**, value.
- Return lines (negative quantity) are counted and reported but **not stored** as their own rows —
  confirmed scope decision, not a gap.
- "Ask the assistant", Recommendations, Evidence, Investigation, Forecasting pages are sidebar
  items marked "PLANNED (FYP-2)" — not built.
- Upload's "Replace" option (for a duplicate file) returns `501 Not Implemented` — only "Skip" works.
- No GitHub PR exists yet for P2-25-BE, P2-26-BE, or P2-27/28 (Aqdas's working branch has no PR).

### Bugs/mismatches found while writing this plan
1. `start-dev.ps1`'s window-title line used to throw a `CommandNotFoundException` in each of the
   3 windows (the quotes around the title string were stripped when passed through
   `Start-Process -ArgumentList`). **Fixed** (sir, 20 Nov) by switching to `-EncodedCommand`;
   verified live, no error text in any window. The old script is kept as `start-dev.ps1.bak`.

---

## Appendix: how every data-dependent number was computed

### A. Custom returns+bad-rows file (section 1)
Ran the backend's own `app.schemas.validate_rows` (the exact function the API uses) against the
file in this plan, after `app.mapping.suggest_mapping`/`check_mapping` (also the real code):
```
total_rows = 16
loaded (good) = 11
rejected (issues) = 2
returned = 3
returned_value = 85
issues: row 8 column Date reason "date does not match DD/MM/YYYY"
        row 9 column Qty reason "must not be 0 (a return is a negative quantity)"
base (total-returned) = 13, bad/base = 15.4% (under the 20% limit, so it does NOT fail)
```
`returned_value` = |-1×20| + |-2×20| + |-1×25| = 20 + 40 + 25 = 85, matching `_return_value()`
in `app/schemas.py`.

### B. Pre-existing sample files (section 3)
Same method, run against the real files in `backend/sample/`:
```
bad_sales.csv:        total=20 loaded=17 rejected=3 returned=0  bad/base=15.0% -> completed_with_warnings
over20_bad_rows.csv:   total=10 loaded=7  rejected=3 returned=0  bad/base=30.0% -> FAILS the 20% rule, 0 loaded
```

### C. SKU003 inventory snapshots (section 5)
Read live from `/analytics/inventory/346`'s "View snapshot data" table this session:
```
05/01 193, 12/01 181, 19/01 178, 26/01 174, 02/02 170, 09/02 164, 16/02 152,
23/02 46, 02/03 46, 09/03 43, 16/03 46, 23/03 43, 30/03 42
```
Drop: 152 → 46 between 16/02 and 23/02 = -106 units = -69.7%, matching the anomaly's own
`size_pct` field (-69.74, rounds to -69.7%).

### D. Sales/expense anomaly values (section 7)
All read live from `GET /anomalies` this session (not recomputed independently, since the
backend's own `anomalies.py` already computes and stores these from the uploaded data — the
values quoted are exactly what the API returned, screenshotted and logged during this session's
testing, cross-checked against `demo_planted_anomalies.md`'s predicted values).
