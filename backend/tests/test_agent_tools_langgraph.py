import json
from datetime import date
from decimal import Decimal
from unittest.mock import patch
import uuid

import pytest
from fastapi import HTTPException
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from pydantic import ValidationError

from app.agent_tools import expenses_anomalies as ea
from app.agent_tools import sales_inventory as si

BIZ = uuid.uuid4()
OTHER_BIZ = uuid.uuid4()
CONN = object()


@pytest.fixture(autouse=True)
def _no_month_total_query():
    """These tests use a fake connection; the SQL month total has its own test (test_agent_tool_fixes.py)."""
    with patch.object(ea, "_month_total", return_value=0.0):
        yield

EXPENSE_TOOL_NAMES = [
    "get_expense_category_summary",
    "get_unusual_expense_increases",
    "get_expense_category_entries",
    "get_anomalies",
    "get_anomaly_detail",
]

SALES_TOOL_NAMES = [
    "get_sales_kpis",
    "get_revenue_trend",
    "get_top_products",
    "get_inventory_alerts",
    "get_product_stock_history",
]


def tools_by_name(tools):
    return {tool.name: tool for tool in tools}


def test_expense_tools_register_as_langgraph_tools():
    tools = ea.make_langgraph_tools(CONN, BIZ)
    assert [tool.name for tool in tools] == EXPENSE_TOOL_NAMES
    assert all(isinstance(tool, BaseTool) for tool in tools)
    for tool in tools:
        assert tool.description
        assert "business_id" not in tool.args_schema.model_fields


def test_sales_tools_register_as_langgraph_tools():
    tools = si.make_langgraph_tools(CONN, BIZ)
    assert [tool.name for tool in tools] == SALES_TOOL_NAMES
    assert all(isinstance(tool, BaseTool) for tool in tools)
    for tool in tools:
        assert "business_id" not in tool.args_schema.model_fields


def test_summary_tool_invocation_uses_trusted_business():
    expected = {"month": "2026-10", "previous_month": "2026-09", "items": []}
    tool = tools_by_name(ea.make_langgraph_tools(CONN, BIZ))[
        "get_expense_category_summary"
    ]
    with patch.object(ea, "expenses_by_category", return_value=expected) as mock:
        result = tool.invoke({"month": "2026-10"})
    assert mock.call_args.kwargs["biz"] == BIZ
    assert mock.call_args.kwargs["biz"] != OTHER_BIZ
    assert result["data"] == expected
    assert result["evidence"][0]["source_table"] == "expenses"


def test_unusual_increases_tool_invocation():
    flagged = [
        {
            "category": "rent",
            "observed": Decimal("15000.00"),
            "expected": Decimal("10000.00"),
            "percentage_increase": Decimal("50.00"),
            "rupee_increase": Decimal("5000.00"),
        }
    ]
    tool = tools_by_name(ea.make_langgraph_tools(CONN, BIZ))[
        "get_unusual_expense_increases"
    ]
    with patch.object(ea, "flag_categories", return_value=flagged) as mock:
        result = tool.invoke({"month": "2026-10"})
    mock.assert_called_once_with(CONN, BIZ, date(2026, 10, 1))
    assert result["data"] == {"month": "2026-10", "flags": flagged}


def test_entries_tool_invocation():
    expected = {
        "month": "2026-10",
        "category": "rent",
        "items": [],
        "limit": 20,
        "offset": 0,
    }
    tool = tools_by_name(ea.make_langgraph_tools(CONN, BIZ))[
        "get_expense_category_entries"
    ]
    with patch.object(ea, "expense_category_entries", return_value=expected) as mock:
        result = tool.invoke({"category": "rent", "month": "2026-10"})
    assert mock.call_args.kwargs["biz"] == BIZ
    assert mock.call_args.kwargs["limit"] == 20
    assert result["data"] == expected


def test_anomalies_tool_invocation():
    expected = {
        "counts": {"sales": 0, "inventory": 0, "expense": 1},
        "anomalies": [
            {
                "anomaly_id": 1,
                "type": "expense",
                "metric_date": date(2026, 10, 2),
                "evidence": {"category": "rent"},
            }
        ],
    }
    tool = tools_by_name(ea.make_langgraph_tools(CONN, BIZ))["get_anomalies"]
    with patch.object(ea, "list_anomalies", return_value=expected) as mock:
        result = tool.invoke({"anomaly_type": "expense"})
    assert mock.call_args.kwargs["biz"] == BIZ
    assert result["evidence"][0]["source_table"] == "anomalies"


def test_anomaly_detail_tool_invocation_and_missing_record():
    tool = tools_by_name(ea.make_langgraph_tools(CONN, BIZ))["get_anomaly_detail"]
    expected = {
        "anomaly_id": 7,
        "type": "expense",
        "metric_date": date(2026, 10, 2),
        "evidence": {"category": "rent"},
    }
    with patch.object(ea, "get_anomaly", return_value=expected) as mock:
        result = tool.invoke({"anomaly_id": 7})
    assert mock.call_args.kwargs["biz"] == BIZ
    assert result["data"] == expected

    with patch.object(
        ea,
        "get_anomaly",
        side_effect=HTTPException(404, "Anomaly not found"),
    ):
        with pytest.raises(ValueError, match="Anomaly not found"):
            tool.invoke({"anomaly_id": 999})


def test_tool_rejects_invalid_arguments_without_calling_underlying():
    tools = ea.make_langgraph_tools(CONN, BIZ)
    by_name = tools_by_name(tools)
    with patch.object(ea, "expenses_by_category") as mock:
        with pytest.raises(ValidationError):
            by_name["get_expense_category_summary"].invoke({"month": "2026-13"})
        mock.assert_not_called()

    with pytest.raises(ValidationError):
        by_name["get_anomaly_detail"].invoke({"anomaly_id": 0})
    with pytest.raises(ValidationError):
        by_name["get_anomalies"].invoke({"anomaly_type": "revenue"})


def test_tools_reject_business_id_injection():
    tool = tools_by_name(ea.make_langgraph_tools(CONN, BIZ))[
        "get_expense_category_summary"
    ]
    with patch.object(ea, "expenses_by_category") as mock:
        with pytest.raises(ValidationError):
            tool.invoke({"month": "2026-10", "business_id": str(OTHER_BIZ)})
        mock.assert_not_called()


def _tool_graph(tools):
    return (
        StateGraph(MessagesState)
        .add_node("tools", ToolNode(tools))
        .add_edge(START, "tools")
        .add_edge("tools", END)
        .compile()
    )


def _ai_tool_call(name, args, call_id="call-1"):
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": call_id, "type": "tool_call"}
        ],
    )


def test_tools_run_inside_langgraph_graph():
    expected = {"month": "2026-10", "previous_month": "2026-09", "items": []}
    graph = _tool_graph(ea.make_langgraph_tools(CONN, BIZ))
    with patch.object(ea, "expenses_by_category", return_value=expected) as mock:
        output = graph.invoke(
            {"messages": [_ai_tool_call("get_expense_category_summary", {"month": "2026-10"})]}
        )
    assert mock.call_args.kwargs["biz"] == BIZ
    last = output["messages"][-1]
    assert isinstance(last, ToolMessage)
    assert last.name == "get_expense_category_summary"
    payload = json.loads(last.content)
    assert payload["data"] == expected
    assert payload["evidence"][0]["source_table"] == "expenses"


def test_langgraph_graph_propagates_tool_errors():
    # ToolNode (langgraph-prebuilt 1.1) does not convert this ValueError to an
    # error ToolMessage; the underlying route error must surface unchanged.
    graph = _tool_graph(ea.make_langgraph_tools(CONN, BIZ))
    with patch.object(
        ea,
        "get_anomaly",
        side_effect=HTTPException(404, "Anomaly not found"),
    ):
        with pytest.raises(ValueError, match="Anomaly not found"):
            graph.invoke(
                {"messages": [_ai_tool_call("get_anomaly_detail", {"anomaly_id": 999})]}
            )


def test_sales_tool_invocation_remains_compatible():
    tool = tools_by_name(si.make_langgraph_tools(CONN, BIZ))["get_sales_kpis"]
    expected = {
        "range": {"from": "2026-10-01", "to": "2026-10-02"},
        "gross_revenue": 50.0,
        "orders": 2,
        "units_sold": 5,
        "avg_order_value": 25.0,
    }
    with patch.object(si, "sales_kpis", return_value=expected) as mock:
        result = tool.invoke({"date_from": "2026-10-01", "date_to": "2026-10-02"})
    assert mock.call_args.kwargs["biz"] == BIZ
    assert result["data"] == expected


def test_sales_tool_invalid_date_range_is_rejected():
    tool = tools_by_name(si.make_langgraph_tools(CONN, BIZ))["get_sales_kpis"]
    with pytest.raises(ValueError, match="date_from"):
        tool.invoke({"date_from": "2026-10-10", "date_to": "2026-10-01"})
