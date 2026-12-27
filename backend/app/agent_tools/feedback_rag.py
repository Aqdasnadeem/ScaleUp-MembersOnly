"""Read-only agent tool for semantic feedback search (P2-38, depends on P2-34).

Follows the P2-36/P2-37 wrapper convention: plain callables taking
(conn, business_id, args) and returning {"data": ..., "evidence": [...]}.
business_id always comes from the trusted caller (verified JWT context via
current_business_id), never from the agent-facing input model.

Underlying functionality is the P2-34 semantic search service
app.semantic_search.search_feedback, exposed by
POST /analytics/feedback/search. No SQL, embedding, or ranking logic is
duplicated here. There is no LLM in this tool: the "answer" deterministically
cites the feedback rows the semantic search actually returned.

LangGraph compatibility: make_langgraph_tools(conn, business_id) wraps the
function below as a langchain_core StructuredTool (usable directly by
LangGraph ToolNode/graphs), with conn and business_id captured from trusted
caller context. No complete conversational agent exists in this project.
See backend/docs/AGENT_TOOLS_FEEDBACK_RAG.md.
"""

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, ConfigDict, Field

from ..semantic_search import search_feedback


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FeedbackSearchInput(ToolInput):
    # Mirrors the P2-34 SemanticSearchRequest constraints exactly.
    query: str = Field(min_length=1, max_length=10000)
    limit: int = Field(default=10, ge=1, le=50)


def _validate_query(args):
    if not args.query.strip():
        raise ValueError("search query must not be empty")


def search_relevant_feedback(conn, business_id, args: FeedbackSearchInput) -> dict:
    """Search the business's feedback semantically and cite the matching rows."""
    _validate_query(args)

    items = search_feedback(conn, business_id, args.query, limit=args.limit)

    evidence = [
        {
            "source_table": "feedback",
            "feedback_id": item["feedback_id"],
            "feedback_date": item.get("feedback_date"),
            "review_text": item.get("review_text"),
            "rating": item.get("rating"),
            "similarity": item.get("similarity"),
        }
        for item in items
    ]

    if items:
        citations = ", ".join(
            "feedback_id=%s" % item["feedback_id"] for item in items
        )
        answer = (
            "Found %d relevant feedback record(s) for '%s': %s. "
            "The cited feedback rows are listed in evidence."
            % (len(items), args.query, citations)
        )
    else:
        answer = "No relevant feedback found for '%s'." % args.query

    return {
        "data": {
            "query": args.query,
            "found": bool(items),
            "answer": answer,
            "items": items,
        },
        "evidence": evidence,
    }


def _make_langgraph_tool(func, args_schema, conn, business_id):
    def run(**kwargs):
        return func(conn, business_id, args_schema(**kwargs))

    return StructuredTool.from_function(
        func=run,
        name=func.__name__,
        description=func.__doc__,
        args_schema=args_schema,
    )


def make_langgraph_tools(conn, business_id):
    """Return this tool as a LangGraph-usable StructuredTool.

    conn and business_id are bound here from the trusted caller; they are
    not part of the tool's LLM-facing argument schema.
    """
    return [
        _make_langgraph_tool(
            search_relevant_feedback, FeedbackSearchInput, conn, business_id
        ),
    ]
