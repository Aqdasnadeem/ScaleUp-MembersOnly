"""Read-only agent tools for sales and inventory data."""

from datetime import date
from typing import Literal

from fastapi import HTTPException
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, ConfigDict, Field

from ..routes_sales import sales_kpis, revenue_trend
from ..routes_products import product_ranking
from ..routes_inventory_alerts import inventory_alerts
from ..routes_inventory_history import inventory_history


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SalesKpisInput(ToolInput):
    date_from: date | None = None
    date_to: date | None = None


class RevenueTrendInput(ToolInput):
    date_from: date | None = None
    date_to: date | None = None
    granularity: Literal["day", "month"] = "day"


class TopProductsInput(ToolInput):
    date_from: date | None = None
    date_to: date | None = None
    sort: Literal["revenue", "margin"] = "revenue"
    limit: int = Field(default=5, ge=1, le=10)


class InventoryAlertsInput(ToolInput):
    pass


class ProductStockHistoryInput(ToolInput):
    product_id: int = Field(ge=1)


def _validate_date_range(args):
    if (
        args.date_from is not None
        and args.date_to is not None
        and args.date_from > args.date_to
    ):
        raise ValueError("date_from must not be after date_to")


def _date_range(result, key="range"):
    date_range = result.get(key) or {}
    return {
        "from": date_range.get("from"),
        "to": date_range.get("to"),
    }


def _call_route(route, **kwargs):
    try:
        return route(**kwargs)
    except HTTPException as exc:
        raise ValueError(str(exc.detail)) from exc


def product_names(conn, business_id, product_ids) -> dict:
    """{product_id: name} for this business only (the name, or the product key when it has no name). Lets a tool that
    knows only a product_id also tell the model which product it is."""
    ids = sorted({int(i) for i in product_ids if i is not None})
    if not ids:
        return {}
    cur = conn.cursor()
    cur.execute("SELECT product_id, COALESCE(NULLIF(product_name, ''), product_key) FROM products "
                "WHERE business_id = %s AND product_id = ANY(%s)", (business_id, ids))
    return {row[0]: row[1] for row in cur.fetchall()}


def get_sales_kpis(conn, business_id, args: SalesKpisInput) -> dict:
    """Return business sales KPIs for the requested date range."""
    _validate_date_range(args)

    result = _call_route(
        sales_kpis,
        conn=conn,
        biz=business_id,
        date_from=args.date_from,
        date_to=args.date_to,
    )

    return {
        "data": result,
        "evidence": [
            {
                "source_table": "sales",
                "date_range": _date_range(result),
            }
        ],
    }


def get_revenue_trend(conn, business_id, args: RevenueTrendInput) -> dict:
    """Return daily or monthly business revenue trend."""
    _validate_date_range(args)

    result = _call_route(
        revenue_trend,
        conn=conn,
        biz=business_id,
        date_from=args.date_from,
        date_to=args.date_to,
        granularity=args.granularity,
    )

    points = result.get("data", [])

    if args.granularity == "day" and len(points) > 60:
        raise ValueError(
            "Daily trend exceeds 60 points; use monthly granularity."
        )

    return {
        "data": result,
        "evidence": [
            {
                "source_table": "sales",
                "date_range": _date_range(result),
            }
        ],
    }


def get_top_products(conn, business_id, args: TopProductsInput) -> dict:
    """Return the top business products by revenue or margin."""
    _validate_date_range(args)

    result = _call_route(
        product_ranking,
        conn=conn,
        biz=business_id,
        date_from=args.date_from,
        date_to=args.date_to,
        sort=args.sort,
        limit=args.limit,
    )

    result["data"] = result.get("data", [])[:10]

    return {
        "data": result,
        "evidence": [
            {
                "source_table": "sales",
                "related_table": "products",
                "date_range": {
                    "from": result.get("from"),
                    "to": result.get("to"),
                },
            }
        ],
    }


def get_inventory_alerts(conn, business_id, args: InventoryAlertsInput) -> dict:
    """Return the business's current low-stock and stockout alerts."""
    result = _call_route(
        inventory_alerts,
        conn=conn,
        business_id=business_id,
    )

    result["alerts"] = result.get("alerts", [])[:20]

    return {
        "data": result,
        "evidence": [
            {
                "source_table": "inventory",
                "business_id": str(business_id),
            }
        ],
    }


def get_product_stock_history(
    conn,
    business_id,
    args: ProductStockHistoryInput,
) -> dict:
    """Return the latest 30 inventory snapshots for a business product."""
    result = _call_route(
        inventory_history,
        conn=conn,
        business_id=business_id,
        product_id=args.product_id,
    )

    snapshots = result.get("snapshots", [])
    result["snapshots"] = snapshots[-30:]
    result["product_name"] = product_names(conn, business_id, [args.product_id]).get(args.product_id)

    selected = result["snapshots"]

    date_range = {
        "from": selected[0]["snapshot_date"] if selected else None,
        "to": selected[-1]["snapshot_date"] if selected else None,
    }

    return {
        "data": result,
        "evidence": [
            {
                "source_table": "inventory",
                "product_id": args.product_id,
                "date_range": date_range,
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
        _make_langgraph_tool(get_sales_kpis, SalesKpisInput, conn, business_id),
        _make_langgraph_tool(get_revenue_trend, RevenueTrendInput, conn, business_id),
        _make_langgraph_tool(get_top_products, TopProductsInput, conn, business_id),
        _make_langgraph_tool(
            get_inventory_alerts, InventoryAlertsInput, conn, business_id
        ),
        _make_langgraph_tool(
            get_product_stock_history, ProductStockHistoryInput, conn, business_id
        ),
    ]
