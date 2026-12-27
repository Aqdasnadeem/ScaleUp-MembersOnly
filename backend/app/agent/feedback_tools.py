"""Registers the P2-38 feedback search tool (app/agent_tools/feedback_rag.py, not edited here) in the agent's tool
registry, on the same pattern as sales_inventory_tools.py and expense_anomaly_tools.py:

  * one evidence item per returned review: id "feedback:<feedback_id>", source "feedback", text = rating plus a short
    excerpt of the review;
  * a ValueError from the tool (blank query) becomes a ToolError, so the model gets the message. Any other failure
    (embedding model, database) is left to graph.py, which reports only "tool failed";
  * the tool's own "answer" and "found" fields are not passed on: semantic search always returns the nearest rows,
    so "Found 10 relevant records" would be claimed even for a question no review is about."""
from ..agent_tools import feedback_rag as rag
from . import tools as T
from .sales_inventory_tools import _jsonable

EXCERPT_CHARS = 200
NOTE = (" Returns the nearest reviews even when none is about the query, so read each review before saying that it "
        "is relevant. The search matches the topic, not the mood: when the user asks about complaints, problems or "
        "bad experiences, write the query in negative words, for example 'late delivery, missing tracking, rude "
        "courier, complaint', or it may return the praising reviews.")


def _excerpt(text) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= EXCERPT_CHARS else text[:EXCERPT_CHARS - 3].rstrip() + "..."


def _evidence(item) -> dict:
    rating = "no rating" if item.get("rating") is None else "rating %s" % item["rating"]
    return {"id": "feedback:%s" % item["feedback_id"], "source": "feedback",
            "text": "%s: %s" % (rating, _excerpt(item.get("review_text"))),
            **{k: item.get(k) for k in ("feedback_id", "feedback_date", "rating", "similarity")}}


def _search(conn, business_id, args):
    try:
        result = rag.search_relevant_feedback(conn, business_id, args)
    except ValueError as exc:
        raise T.ToolError(str(exc)) from exc
    result = _jsonable(result)
    items = result["data"]["items"]
    return {"data": {"query": args.query, "items": items}, "evidence": [_evidence(i) for i in items]}


T.register("search_relevant_feedback", rag.search_relevant_feedback.__doc__.strip() + NOTE,
           rag.FeedbackSearchInput)(_search)
