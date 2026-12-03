# P2-23-BE — Sales KPIs + Revenue Trend API

## Ticket and branch
- Ticket: P2-23-BE (#19)
- Branch: p2-23-be-sales-kpi-api
- Owner: Alishba

## Files added/changed
- `backend/app/routes_sales.py` — sales KPI and revenue trend endpoints.
- `backend/tests/test_sales_kpis.py` — API tests.
- `backend/docs/checks/P2-23_manual_check.sql` — manual SQL verification queries.
- `backend/sample/demo/demo_sales.csv` — demo sales dataset.

## Endpoints
- `GET /analytics/sales/kpis?from=YYYY-MM-DD&to=YYYY-MM-DD`
  - Returns gross revenue, distinct orders, units sold and average order value.
- `GET /analytics/sales/trend?from=YYYY-MM-DD&to=YYYY-MM-DD&granularity=day`
  - Returns daily revenue, including empty dates.
- `GET /analytics/sales/trend?from=YYYY-MM-DD&to=YYYY-MM-DD&granularity=month`
  - Returns monthly revenue, including empty months.

Date parameters are optional. The API resolves missing dates from the business's available sales range. Invalid date ranges and invalid granularity return HTTP 422. Empty sales data returns zero KPI values and an empty trend.

## Shared-file integration required
Do not copy or replace shared files from this ticket.

In `backend/app/main.py`, add:

    from .routes_sales import router as sales_router

Then register the router:

    app.include_router(sales_router)

### Shared authentication issue to resolve
- `backend/app/config.py` currently defines `jwt_secret` as a string alias of `JWT_SECRET`.
- `backend/app/auth.py` currently calls `jwt_secret()` in token creation and token verification.
- This causes `TypeError: 'str' object is not callable`.
- Integrator should make the shared auth implementation consistent (for example, use the imported string directly rather than calling it).
- The sales test file contains a test-only runtime shim for this issue. It does not modify the shared authentication source.

## Test command and result

Run:

    python -m pytest backend/tests/test_sales_kpis.py -v

Latest result:

    8 passed, 1 warning in 2.13s

The warning is a Starlette/AnyIO deprecation warning and did not cause test failure.

## Demo dataset
File: `backend/sample/demo/demo_sales.csv`

- 360 sales rows.
- 90 days: 2026-01-01 through 2026-03-31.
- 20 unique products.
- 3 products have missing cost prices (54 sales rows with blank cost).
- Planted sales spike: SKU001, 150 units on 2026-02-15.
- The planted spike can also be used for P2-29 anomaly detection.

## Manual SQL check
File: `backend/docs/checks/P2-23_manual_check.sql`

Before running, replace the placeholder business UUID with a valid `business_id` from the target database. Adjust the date range if needed.

## Gaps / notes
- The SQL file and demo CSV have been created and the CSV has been validated.
- API tests pass.
- Manual SQL execution against the demo dataset has not yet been recorded.
- The shared JWT authentication issue must be resolved during integration.
