# Feedback RAG Agent Tool (P2-38)

Read-only agent tool in `backend/app/agent_tools/feedback_rag.py`, following
the P2-36/P2-37 conventions: a plain callable
`search_relevant_feedback(conn, business_id, args) -> {"data": ..., "evidence": [...]}`
plus `make_langgraph_tools(conn, business_id)` returning genuine
`langchain_core.tools.StructuredTool` instances for LangGraph `ToolNode`/graphs.

## Purpose and P2-34 dependency

The tool accepts a natural-language feedback query, runs the existing P2-34
semantic (embedding cosine-similarity) search over the business's feedback,
and returns a deterministic answer that cites the actual feedback rows
returned. It contains no LLM, SQL, embedding, or ranking logic of its own.

Dependency integrated on this branch (P2-34 was not merged into the base
branch): `backend/app/semantic_search.py`, `backend/app/embeddings.py`,
`backend/app/routes_embedding_search.py`, migration
`db/008_add_feedback_embeddings.{up,down}.sql`, and the router registration
in `backend/app/main.py` — copied cleanly from `origin/p2-34-semantic-search`;
the rest of that old-based branch was deliberately not merged. Note: actually
executing a search requires the P2-33/P2-34 runtime embedding stack
(`sentence-transformers`, loaded lazily by `app/embeddings.py` only when a
search runs) in the deployment environment; importing this tool does not.

Exact reused functionality:

- Endpoint: `POST /analytics/feedback/search`
  (`app/routes_embedding_search.feedback_search`), business taken from the
  verified JWT via `current_business_id`, never from the request body.
- Service: `app.semantic_search.search_feedback(conn, business_id, query, limit=10)`
  — `WHERE business_id = %s AND embedding IS NOT NULL ORDER BY embedding <=> query_vector LIMIT %s`
  over the `feedback` table (primary key `feedback_id`).

The tool calls the service function directly (the established internal
pattern from P2-37), passing the trusted `business_id` separately.

## Tool name and input schema

| Tool function | Input model | Arguments |
|---|---|---|
| `search_relevant_feedback` | `FeedbackSearchInput` | `query` (required, 1–10000 chars, non-blank), `limit` (default 10, 1–50) |

Constraints mirror the P2-34 `SemanticSearchRequest` exactly (`query`:
`min_length=1, max_length=10000`; `limit`: default 10, `ge=1, le=50`).
A whitespace-only query raises `ValueError("search query must not be empty")`
(the service raises the same). All models forbid extra fields, so a
`business_id` argument is rejected with a validation error before any search.

LangGraph registration:

```python
from app.agent_tools.feedback_rag import make_langgraph_tools

tools = make_langgraph_tools(conn, trusted_business_id)  # [StructuredTool(name="search_relevant_feedback")]
# pass `tools` to LangGraph's ToolNode / create_react_agent-style wiring
```

`conn` and `business_id` are captured by the factory from trusted caller
context (JWT-verified business); they never appear in the tool's
LLM-facing schema. There is no complete conversational agent, LLM provider,
or endpoint in this ticket — only the tool.

## Output structure

```json
{
  "data": {
    "query": "late delivery",
    "found": true,
    "answer": "Found 2 relevant feedback record(s) for 'late delivery': feedback_id=101, feedback_id=102. The cited feedback rows are listed in evidence.",
    "items": [
      {"feedback_id": 101, "feedback_date": "2026-10-01", "review_text": "Delivery was late", "rating": 2, "distance": 0.25, "similarity": 0.75}
    ]
  },
  "evidence": [
    {"source_table": "feedback", "feedback_id": 101, "feedback_date": "2026-10-01", "review_text": "Delivery was late", "rating": 2, "similarity": 0.75}
  ]
}
```

(IDs/text above are illustrative mock data, shaped exactly like the P2-34
service result.)

How citations work:

- `data.items` is the P2-34 service result verbatim — nothing is invented,
  re-scored, or added.
- `evidence` contains one citation per returned row, carrying the actual
  `feedback_id` (the `feedback` primary key) plus `feedback_date`,
  `review_text`, `rating`, and `similarity` copied from that row. Only rows
  actually returned by semantic search can appear.
- `data.answer` deterministically enumerates the cited `feedback_id`s; when
  no rows match it reads `No relevant feedback found for '<query>'.` with
  `found: false`, empty `items`, and an empty `evidence` list.
- Errors from the semantic search (validation `ValueError`, embedding/model
  failures) propagate unchanged, consistent with P2-36/P2-37; inside a
  LangGraph graph they surface to the caller (see the P2-37 ToolNode note in
  `AGENT_TOOLS_EXPENSES_ANOMALIES.md`).

## Business isolation

The factory binds the trusted `business_id`; the tool passes it as a separate
argument to `search_feedback`, whose SQL filters `WHERE business_id = %s`.
The LLM/user cannot supply or override it: the input model has no
`business_id` field and rejects extra fields, and the StructuredTool schema
is generated from that model. Another business's feedback cannot be retrieved
through this tool.

## Tests

`backend/tests/test_agent_tools_feedback_rag.py` — isolated unit tests with
the P2-34 service mocked (no live database/Neon, no embedding model):
relevant-result pass-through, citation IDs matching service IDs, answer
citations, empty-result behaviour, error propagation, blank/invalid
query and limit validation, `business_id` absence/injection rejection,
business scoping, StructuredTool factory, and execution through a compiled
LangGraph `StateGraph` + `ToolNode`.

Run from `backend/` (point libpq variables at a disposable local PostgreSQL
only — the shared `tests/conftest.py` session fixture creates/drops a
uniquely-named disposable database; never the shared Neon database):

```powershell
$env:PGHOST="127.0.0.1"; $env:PGPORT="5432"; $env:PGUSER="postgres"; $env:PGPASSWORD="postgres"
$env:EXPENSE_RUPEE_THRESHOLD="1000"
python -m pytest tests/test_agent_tools_feedback_rag.py -q
python -m pytest tests/test_agent_tools_expenses_anomalies.py tests/test_agent_tools_sales_inventory.py tests/test_agent_tools_langgraph.py -q
```
