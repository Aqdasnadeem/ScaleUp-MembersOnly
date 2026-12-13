# Expense & Anomaly Agent Tools (P2-37)

Read-only tools in `backend/app/agent_tools/expenses_anomalies.py`, following
the P2-36 sales/inventory convention (`backend/app/agent_tools/sales_inventory.py`).

Every tool is a plain Python callable with the signature

```python
tool(conn, business_id, args: <InputModel>) -> {"data": ..., "evidence": [...]}
```

`business_id` is supplied by the trusted caller (the business verified from
the JWT by `current_business_id`); it is **never** accepted from the agent/LLM.
No input model contains a `business_id` field, and all input models forbid
extra fields (`ConfigDict(extra="forbid")`).

Dependency note: P2-29 (anomalies) was already on `main`, but P2-36 and
P2-27/P2-28 were not merged into `main`. This branch integrates them first
(P2-36 cherry-picked; the clean P2-27/P2-28 files `expense_flags.py`,
`routes_expenses.py`, docs and tests added with the expenses router registered
in `app/main.py`). The old expenses branch's committed merge-conflict markers
lived in unrelated inherited files (`db.py`, `pipeline.py`, `routes_uploads.py`)
and were not copied.

## Tools

| Tool function | Input model | Arguments | Underlying API/service |
|---|---|---|---|
| `get_expense_category_summary` | `ExpenseCategorySummaryInput` | `month` (required, `YYYY-MM`) | `routes_expenses.expenses_by_category` → `expense_flags.category_summary` (`GET /expenses/categories`) |
| `get_unusual_expense_increases` | `UnusualExpenseIncreasesInput` | `month` (required, `YYYY-MM`) | `expense_flags.flag_categories` (P2-28 service; no flagged-only HTTP route exists) |
| `get_expense_category_entries` | `ExpenseCategoryEntriesInput` | `category` (required, non-empty), `month` (required, `YYYY-MM`), `limit` (default 20, 1–500), `offset` (default 0, ≥0) | `routes_expenses.expense_category_entries` → `expense_flags.category_entries` (`GET /expenses/categories/{category}/entries`) |
| `get_anomalies` | `AnomalyListInput` | `anomaly_type` (optional: `sales` \| `inventory` \| `expense`) | `routes_anomalies.list_anomalies` (`GET /anomalies`) |
| `get_anomaly_detail` | `AnomalyDetailInput` | `anomaly_id` (required, ≥1) | `routes_anomalies.get_anomaly` (`GET /anomalies/{id}`) |

Validation:

- `month` must match `^\d{4}-(0[1-9]|1[0-2])$` (same rule as the expenses
  routes); anything else is rejected by Pydantic before any data access.
- `limit`/`offset` bounds mirror the entries route (`limit` 1–500, `offset`
  ≥0). The default `limit=20` (route default is 100) keeps tool output concise
  for an LLM, following the P2-36 precedent of narrowing route limits.
- `anomaly_type` is a `Literal` with exactly the route's `VALID_TYPES`.
- `category` is normalized server-side by the existing route (trim + lower);
  a blank category raises the route's 422, surfaced as `ValueError`.
- Route `HTTPException`s (422 invalid month/type, 404 anomaly not found) are
  converted to `ValueError` with the route's detail message, exactly as in
  P2-36 (`_call_route`). Other underlying errors (e.g. the
  `EXPENSE_RUPEE_THRESHOLD` `RuntimeError` from `expense_flags` when that
  environment variable is unset) propagate unchanged and are not swallowed.
- `get_anomalies` truncates the returned list to the 20 most recent anomalies
  (route order: `detected_at DESC`); `counts` still reflects all anomalies.
  `POST /anomalies/run` is deliberately **not** exposed: agent tools are
  read-only, and triggering detection is a mutation.

## Return structure

All tools return `{"data": <underlying result>, "evidence": [<one dict>]}`.
`data` preserves the underlying route/service shape (for
`get_unusual_expense_increases`, `{"month": ..., "flags": [...]}` where each
flag is `{category, observed, expected, percentage_increase, rupee_increase}`).
Empty results are returned as empty lists inside `data`, not errors.

Evidence identifies the source table and the relevant entity/date range:

- Expenses summary / unusual increases:
  `{"source_table": "expenses", "month": "YYYY-MM", "previous_month": "YYYY-MM" (summary only), "date_range": {"from": "YYYY-MM-01", "to": <last day of month>}}`
- Expense entries:
  `{"source_table": "expenses", "category": <normalized>, "month": "YYYY-MM", "date_range": {"from": <oldest returned expense_date>, "to": <newest returned expense_date>}}` (both `None` when empty)
- Anomaly list:
  `{"source_table": "anomalies", "type": <requested type or null>, "date_range": {"from": <min metric_date>, "to": <max metric_date>}}` (both `None` when empty)
- Anomaly detail:
  `{"source_table": "anomalies", "anomaly_id": <id>, "type": <type>, "metric_date": "YYYY-MM-DD"}`. The anomaly's own supporting evidence (e.g. baseline mean/std/z-score series for sales, product stock drop for inventory, category/month for expenses) is preserved in `data.evidence` by the underlying serializer.

## Business scoping and security

- The trusted `business_id` argument is passed to every underlying
  route/service as `biz`/`business_id`; all underlying queries filter by it.
  A business therefore cannot read another business's expenses or anomalies,
  and an anomaly id belonging to another business returns "Anomaly not found".
- Input models have no `business_id` field and reject extra fields, so LLM
  arguments cannot inject a business scope.
- No SQL or expense/anomaly calculation is duplicated in the tool layer; the
  P2-27/P2-28 month-over-month and unusual-increase rules (>50% **and**
  above the configured rupee threshold) and the P2-29 detection stored
  results are reused as-is.

## LangGraph integration status and limitations

- There is **no working LangGraph agent in this project yet**: no
  `langgraph`/`langchain` dependency in `backend/requirements.txt`, no agent
  graph, endpoint, provider or API-key configuration (SRS FR-AGENT-01 names
  LangGraph/Gemini orchestration as M6 scope; provider/model config is
  unspecified). P2-37 therefore does not invent one.
- Integration boundary: the future agent wiring (FR-AGENT-01) should wrap
  each function as a structured tool whose LLM-facing schema is the input
  model here, injecting `conn` and the JWT-verified `business_id` from the
  trusted request context — never from model output. The
  `{"data", "evidence"}` result maps directly onto the SRS
  answer/steps/evidence requirement.
- Limitations until that wiring exists: no step limit, conversation state,
  LLM provider, or tool-registration registry (P2-36 also has none;
  `agent_tools/__init__.py` is empty). Tools are independently unit-testable
  as plain functions.

## Tests

`backend/tests/test_agent_tools_expenses_anomalies.py` — isolated unit tests
with mocked route/service functions (no database, no Neon). Every tool has
individual tests for: result pass-through, `{data, evidence}` structure,
exact arguments passed to the underlying function, business scoping (trusted
id reaches the underlying call; other business never does), invalid
month/type/id/limit/offset/category, empty results, missing anomaly (404 →
`ValueError`), exception propagation, and absence of `business_id` in input
models.

Run from `backend/` (the shared `tests/conftest.py` session fixture creates
and drops a uniquely-named **disposable** local test database, so point the
libpq variables at a local disposable PostgreSQL only — never the shared
Neon database):

```powershell
$env:PGHOST="127.0.0.1"; $env:PGPORT="5432"; $env:PGUSER="postgres"; $env:PGPASSWORD="postgres"
$env:EXPENSE_RUPEE_THRESHOLD="1000"
python -m pytest tests/test_agent_tools_expenses_anomalies.py -q
python -m pytest tests/test_agent_tools_sales_inventory.py tests/test_expense_analytics.py tests/test_anomalies.py -q
```
