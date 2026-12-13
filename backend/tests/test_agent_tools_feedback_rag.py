import json
from unittest.mock import patch
import uuid

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from pydantic import ValidationError

from app.agent_tools import feedback_rag as rag
from app.agent_tools.feedback_rag import (
    FeedbackSearchInput,
    make_langgraph_tools,
    search_relevant_feedback,
)

BIZ = uuid.uuid4()
OTHER_BIZ = uuid.uuid4()
CONN = object()


def feedback_item(feedback_id=101, review_text="Delivery was late", rating=2):
    # Exact shape returned by app.semantic_search.search_feedback (P2-34).
    return {
        "feedback_id": feedback_id,
        "feedback_date": "2026-10-01",
        "review_text": review_text,
        "rating": rating,
        "distance": 0.25,
        "similarity": 0.75,
    }


def test_relevant_feedback_is_returned_with_citations():
    items = [
        feedback_item(101, "Delivery was late", 2),
        feedback_item(102, "Driver was rude", 1),
    ]
    with patch.object(rag, "search_feedback", return_value=items) as mock:
        result = search_relevant_feedback(
            CONN, BIZ, FeedbackSearchInput(query="late delivery")
        )

    mock.assert_called_once_with(CONN, BIZ, "late delivery", limit=10)
    assert result["data"]["found"] is True
    assert result["data"]["items"] == items
    assert result["data"]["query"] == "late delivery"


def test_citation_ids_match_semantic_search_ids():
    items = [feedback_item(101), feedback_item(102), feedback_item(103)]
    with patch.object(rag, "search_feedback", return_value=items):
        result = search_relevant_feedback(
            CONN, BIZ, FeedbackSearchInput(query="delivery", limit=3)
        )

    assert [entry["feedback_id"] for entry in result["evidence"]] == [101, 102, 103]
    assert result["evidence"][0] == {
        "source_table": "feedback",
        "feedback_id": 101,
        "feedback_date": "2026-10-01",
        "review_text": "Delivery was late",
        "rating": 2,
        "similarity": 0.75,
    }
    for feedback_id in (101, 102, 103):
        assert "feedback_id=%s" % feedback_id in result["data"]["answer"]


def test_explicit_limit_is_passed_to_semantic_search():
    with patch.object(rag, "search_feedback", return_value=[]) as mock:
        search_relevant_feedback(
            CONN, BIZ, FeedbackSearchInput(query="price", limit=3)
        )
    mock.assert_called_once_with(CONN, BIZ, "price", limit=3)


def test_no_relevant_feedback_returns_empty_evidence():
    with patch.object(rag, "search_feedback", return_value=[]):
        result = search_relevant_feedback(
            CONN, BIZ, FeedbackSearchInput(query="nonexistent topic")
        )
    assert result["data"]["found"] is False
    assert result["data"]["items"] == []
    assert result["evidence"] == []
    assert "No relevant feedback found" in result["data"]["answer"]


def test_semantic_search_errors_propagate():
    with patch.object(
        rag,
        "search_feedback",
        side_effect=RuntimeError("embedding model unavailable"),
    ):
        with pytest.raises(RuntimeError, match="embedding model unavailable"):
            search_relevant_feedback(
                CONN, BIZ, FeedbackSearchInput(query="delivery")
            )

    with patch.object(
        rag,
        "search_feedback",
        side_effect=ValueError("search query must not be empty"),
    ):
        with pytest.raises(ValueError, match="search query must not be empty"):
            search_relevant_feedback(
                CONN, BIZ, FeedbackSearchInput(query="delivery")
            )


@pytest.mark.parametrize("query", ["", "x" * 10001])
def test_invalid_query_length_is_rejected(query):
    with pytest.raises(ValidationError):
        FeedbackSearchInput(query=query)


def test_blank_query_is_rejected_without_calling_semantic_search():
    with patch.object(rag, "search_feedback") as mock:
        with pytest.raises(ValueError, match="search query must not be empty"):
            search_relevant_feedback(
                CONN, BIZ, FeedbackSearchInput(query="   ")
            )
    mock.assert_not_called()


@pytest.mark.parametrize("limit", [0, 51, -1])
def test_invalid_limit_is_rejected(limit):
    with pytest.raises(ValidationError):
        FeedbackSearchInput(query="delivery", limit=limit)


def test_business_id_is_not_in_tool_input_schema():
    assert "business_id" not in FeedbackSearchInput.model_fields
    tool = make_langgraph_tools(CONN, BIZ)[0]
    assert "business_id" not in tool.args_schema.model_fields


def test_business_id_injection_is_rejected():
    with pytest.raises(ValidationError):
        FeedbackSearchInput(query="delivery", business_id=str(OTHER_BIZ))

    tool = make_langgraph_tools(CONN, BIZ)[0]
    with patch.object(rag, "search_feedback") as mock:
        with pytest.raises(ValidationError):
            tool.invoke(
                {"query": "delivery", "business_id": str(OTHER_BIZ)}
            )
    mock.assert_not_called()


def test_tool_is_business_scoped():
    with patch.object(rag, "search_feedback", return_value=[]) as mock:
        search_relevant_feedback(CONN, BIZ, FeedbackSearchInput(query="delivery"))
    assert mock.call_args.args[1] == BIZ
    assert mock.call_args.args[1] != OTHER_BIZ


def test_factory_returns_genuine_langgraph_tool():
    tools = make_langgraph_tools(CONN, BIZ)
    assert len(tools) == 1
    tool = tools[0]
    assert isinstance(tool, BaseTool)
    assert tool.name == "search_relevant_feedback"
    assert tool.description

    items = [feedback_item(101)]
    with patch.object(rag, "search_feedback", return_value=items) as mock:
        result = tool.invoke({"query": "late delivery"})
    assert mock.call_args.args[1] == BIZ
    assert result["data"]["items"] == items
    assert result["evidence"][0]["feedback_id"] == 101


def test_tool_runs_inside_langgraph_graph():
    items = [feedback_item(101), feedback_item(102)]
    graph = (
        StateGraph(MessagesState)
        .add_node("tools", ToolNode(make_langgraph_tools(CONN, BIZ)))
        .add_edge(START, "tools")
        .add_edge("tools", END)
        .compile()
    )
    message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "search_relevant_feedback",
                "args": {"query": "late delivery", "limit": 5},
                "id": "call-1",
                "type": "tool_call",
            }
        ],
    )
    with patch.object(rag, "search_feedback", return_value=items) as mock:
        output = graph.invoke({"messages": [message]})

    assert mock.call_args.args[1] == BIZ
    assert mock.call_args.kwargs["limit"] == 5
    last = output["messages"][-1]
    assert isinstance(last, ToolMessage)
    assert last.name == "search_relevant_feedback"
    payload = json.loads(last.content)
    assert [entry["feedback_id"] for entry in payload["evidence"]] == [101, 102]
    assert payload["data"]["found"] is True
