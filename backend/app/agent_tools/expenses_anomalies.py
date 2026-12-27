"""Read-only agent tools for expenses and anomalies.

Follows the P2-36 sales/inventory wrapper convention: plain callables taking
(conn, business_id, args) and returning {"data": ..., "evidence": [...]}.
business_id always comes from the trusted caller (verified JWT context via
current_business_id), never from the agent-facing input model.

LangGraph compatibility: make_langgraph_tools(conn, business_id) wraps each
function above as a langchain_core StructuredTool (usable directly by
LangGraph ToolNode/graphs). conn and business_id are captured by the factory
from trusted caller context; the LLM-facing tool schemas contain only the
input-model fields, never business_id. No complete conversational agent,
LLM provider, or model configuration exists in this project (FR-AGENT-01
agent wiring is separate scope). See
backend/docs/AGENT_TOOLS_EXPENSES_ANOMALIES.md.
"""

import calendar
from datetime import date
from typing import Literal

from fastapi import HTTPException
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, ConfigDict, Field

from ..expense_flags import flag_categories
from ..routes_anomalies import list_anomalies, get_anomaly
from ..routes_expenses import expenses_by_category, expense_category_entries
from .sales_inventory import product_names

_MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExpenseCategorySummaryInput(ToolInput):
    month: str = Field(pattern=_MONTH_PATTERN)


class UnusualExpenseIncreasesInput(ToolInput):
    month: str = Field(pattern=_MONTH_PATTERN)


class ExpenseCategoryEntriesInput(ToolInput):
    category: str = Field(min_length=1)
    month: str = Field(pattern=_MONTH_PATTERN)
    limit: int = Field(default=20, ge=1, le=500)
    offset: int = Field(default=0, ge=0)


class AnomalyListInput(ToolInput):
    anomaly_type: Literal["sales", "inventory", "expense"] | None = None


class AnomalyDetailInput(ToolInput):
    anomaly_id: int = Field(ge=1)


def _month_date(month: str) -> date:
    return date.fromisoformat(month + "-01")


def _month_range(month):
    if not month:
        return {"from": None, "to": None}
    first = _month_date(month)
    last_day = calendar.monthrange(first.year, first.month)[1]
    return {"from": first.isoformat(), "to": date(first.year, first.month, last_day).isoformat()}


def _call_route(route, **kwargs):
    try:
        return route(**kwargs)
    except HTTPException as exc:
        raise ValueError(str(exc.detail)) from exc


def _month_total(conn, business_id, month: str) -> float:
    """All of the business's expenses in the month, summed by SQL, so the model never has to add the categories up."""
    first = _month_date(month)
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    cur = conn.cursor()
    cur.execute("SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE business_id = %s AND expense_date BETWEEN %s AND %s",
                (business_id, first, last))
    return float(cur.fetchone()[0])


def get_expense_category_summary(conn, business_id, args: ExpenseCategorySummaryInput) -> dict:
    """Return business expense totals by category for a month vs the previous month."""
    result = _call_route(
        expenses_by_category,
        month=args.month,
        biz=business_id,
        conn=conn,
    )
    result["total_amount"] = _month_total(conn, business_id, args.month)

    return {
        "data": result,
        "evidence": [
            {
                "source_table": "expenses",
                "month": result.get("month"),
                "previous_month": result.get("previous_month"),
                "date_range": _month_range(result.get("month")),
            }
        ],
    }


def get_unusual_expense_increases(conn, business_id, args: UnusualExpenseIncreasesInput) -> dict:
    """Return only the business expense categories flagged as unusual increases for a month."""
    flagged = flag_categories(conn, business_id, _month_date(args.month))

    return {
        "data": {"month": args.month, "flags": flagged},
        "evidence": [
            {
                "source_table": "expenses",
                "month": args.month,
                "date_range": _month_range(args.month),
            }
        ],
    }


def get_expense_category_entries(conn, business_id, args: ExpenseCategoryEntriesInput) -> dict:
    """Return paginated expense entries for one business category and month."""
    result = _call_route(
        expense_category_entries,
        category=args.category,
        month=args.month,
        limit=args.limit,
        offset=args.offset,
        biz=business_id,
        conn=conn,
    )

    result["items"] = result.get("items", [])[: args.limit]
    items = result["items"]

    date_range = {
        "from": items[-1]["expense_date"] if items else None,
        "to": items[0]["expense_date"] if items else None,
    }

    return {
        "data": result,
        "evidence": [
            {
                "source_table": "expenses",
                "category": result.get("category"),
                "month": result.get("month"),
                "date_range": date_range,
            }
        ],
    }


def _add_product_names(conn, business_id, anomalies) -> None:
    """Adds "product_name" next to the existing fields of an anomaly whose evidence names a product_id (stock drops),
    so the model can tell which product it is. Nothing existing is changed."""
    def _pid(item):
        evidence = item.get("evidence")
        return evidence.get("product_id") if isinstance(evidence, dict) else None
    names = product_names(conn, business_id, [_pid(item) for item in anomalies])
    for item in anomalies:
        if _pid(item) is not None:
            item["product_name"] = names.get(_pid(item))


def get_anomalies(conn, business_id, args: AnomalyListInput) -> dict:
    """Return the business's detected anomalies, optionally filtered by type."""
    result = _call_route(
        list_anomalies,
        anomaly_type=args.anomaly_type,
        conn=conn,
        biz=business_id,
    )

    result["anomalies"] = result.get("anomalies", [])[:20]
    anomalies = result["anomalies"]
    _add_product_names(conn, business_id, anomalies)

    metric_dates = [
        str(item["metric_date"]) for item in anomalies if item.get("metric_date") is not None
    ]
    date_range = {
        "from": min(metric_dates) if metric_dates else None,
        "to": max(metric_dates) if metric_dates else None,
    }

    return {
        "data": result,
        "evidence": [
            {
                "source_table": "anomalies",
                "type": args.anomaly_type,
                "date_range": date_range,
            }
        ],
    }


def get_anomaly_detail(conn, business_id, args: AnomalyDetailInput) -> dict:
    """Return one business anomaly by id, including its supporting evidence."""
    result = _call_route(
        get_anomaly,
        anomaly_id=args.anomaly_id,
        conn=conn,
        biz=business_id,
    )

    _add_product_names(conn, business_id, [result])
    metric_date = result.get("metric_date")

    return {
        "data": result,
        "evidence": [
            {
                "source_table": "anomalies",
                "anomaly_id": args.anomaly_id,
                "type": result.get("type"),
                "metric_date": str(metric_date) if metric_date is not None else None,
            }
        ],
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
    """Return these tools as LangGraph-usable StructuredTools.

    conn and business_id are bound here from the trusted caller; they are
    not part of any tool's LLM-facing argument schema.
    """
    return [
        _make_langgraph_tool(
            get_expense_category_summary, ExpenseCategorySummaryInput, conn, business_id
        ),
        _make_langgraph_tool(
            get_unusual_expense_increases, UnusualExpenseIncreasesInput, conn, business_id
        ),
        _make_langgraph_tool(
            get_expense_category_entries, ExpenseCategoryEntriesInput, conn, business_id
        ),
        _make_langgraph_tool(get_anomalies, AnomalyListInput, conn, business_id),
        _make_langgraph_tool(
            get_anomaly_detail, AnomalyDetailInput, conn, business_id
        ),
    ]
