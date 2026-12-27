"""Registers the P2-36 sales and inventory tools (app/agent_tools/sales_inventory.py, not edited here) in the agent's
tool registry and converts their output to what the agent response and the frontend expect:

  * evidence items get "id" (stable, readable), "source" (their source_table) and "text" (short label); their
    "business_id" field is removed; the other fields stay as they were;
  * data is made JSON-serialisable (Decimal -> float, date/datetime -> ISO string, UUID -> str);
  * a ValueError from a tool (bad date range, "use monthly granularity", route 404 ...) becomes a ToolError, so the
    graph records a failed step and hands the message back to the model, which can retry."""
import datetime as dt
import uuid
from decimal import Decimal

from ..agent_tools import sales_inventory as si
from . import tools as T


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    return value


def _nice_date(value) -> str:
    try:
        d = dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        return str(value)
    return "%d %s %d" % (d.day, d.strftime("%b"), d.year)


def _range_of(item: dict, args=None) -> tuple:
    """(id part, label part) for the evidence item's date range. A tool with no matching rows may report no range,
    so the dates that were asked for are used then."""
    date_range = item.get("date_range") or {}
    start, end = date_range.get("from"), date_range.get("to")
    if not start and not end:
        start, end = (_jsonable(getattr(args, name, None)) for name in ("date_from", "date_to"))
    if not start and not end:
        return "all", "all dates"
    return "%s..%s" % (start or "", end or ""), "%s to %s" % (_nice_date(start) if start else "the start",
                                                           _nice_date(end) if end else "today")


def _kpis_label(item, args):
    part, label = _range_of(item, args)
    return "sales:kpis:%s" % part, "Sales KPIs, %s" % label


def _trend_label(item, args):
    part, label = _range_of(item, args)
    word = "Daily" if args.granularity == "day" else "Monthly"
    return "sales:trend-%s:%s" % (args.granularity, part), "%s revenue trend, %s" % (word, label)


def _top_label(item, args):
    part, label = _range_of(item, args)
    return "sales:top-%s-%d:%s" % (args.sort, args.limit, part), "Top %d products by %s, %s" % (args.limit, args.sort, label)


def _alerts_label(item, args):
    return "inventory:alerts", "Current low-stock and stockout alerts"


def _history_label(item, args):
    part, label = _range_of(item, args)
    return "inventory:product-%d" % args.product_id, "Stock history of product %d, %s" % (args.product_id, label)


def _adapt(fn, labeller):
    def tool(conn, business_id, args):
        try:
            result = fn(conn, business_id, args)
        except ValueError as exc:
            raise T.ToolError(str(exc)) from exc
        result = _jsonable(result)
        evidence = []
        for item in result.get("evidence") or []:
            item = {k: v for k, v in item.items() if k != "business_id"}
            evidence_id, text = labeller(item, args)
            evidence.append({"id": evidence_id, "source": item.get("source_table") or "unknown", "text": text,
                             **{k: v for k, v in item.items() if k not in ("id", "source", "text")}})
        return {"data": result.get("data"), "evidence": evidence}
    return tool


for _name, _fn, _args, _label in (
    ("get_sales_kpis", si.get_sales_kpis, si.SalesKpisInput, _kpis_label),
    ("get_revenue_trend", si.get_revenue_trend, si.RevenueTrendInput, _trend_label),
    ("get_top_products", si.get_top_products, si.TopProductsInput, _top_label),
    ("get_inventory_alerts", si.get_inventory_alerts, si.InventoryAlertsInput, _alerts_label),
    ("get_product_stock_history", si.get_product_stock_history, si.ProductStockHistoryInput, _history_label),
):
    T.register(_name, _fn.__doc__.strip(), _args)(_adapt(_fn, _label))
