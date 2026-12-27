"""Registers the P2-37 expense and anomaly tools (app/agent_tools/expenses_anomalies.py, not edited here) in the
agent's tool registry, on the same pattern as sales_inventory_tools.py:

  * evidence items get "id" (readable, one per distinct call), "source" (their source_table) and "text";
  * "business_id" is removed wherever it appears in the result (anomaly rows carry a free-form "evidence" object);
  * data is made JSON-serialisable;
  * a ValueError from a tool ("Anomaly not found", bad month ...) becomes a ToolError, so the model gets the message.
    Any other exception (for example RuntimeError) is left to graph.py, which reports only "tool failed".
The Pydantic input models give no hint about the month format to Gemini (the schema cleaner drops "pattern"), so it
is written into the tool description here."""
from ..agent_tools import expenses_anomalies as ea
from . import tools as T
from .sales_inventory_tools import _jsonable, _nice_date

MONTH_HINT = " The month argument must be written as YYYY-MM, for example 2026-10."


def _without_business_id(value):
    if isinstance(value, dict):
        return {k: _without_business_id(v) for k, v in value.items() if k != "business_id"}
    if isinstance(value, list):
        return [_without_business_id(v) for v in value]
    return value


def _month_name(month) -> str:
    return _nice_date("%s-01" % month)[2:]          # "1 Oct 2026" -> "Oct 2026"


def _dates(item) -> str:
    date_range = item.get("date_range") or {}
    start, end = date_range.get("from"), date_range.get("to")
    if not start and not end:
        return "no records"
    return "%s to %s" % (_nice_date(start), _nice_date(end))


def _summary_label(item, args):
    return "expenses:summary:%s" % args.month, "Expenses by category, %s vs the month before" % _month_name(args.month)


def _unusual_label(item, args):
    return "expenses:unusual:%s" % args.month, "Unusual expense increases, %s" % _month_name(args.month)


def _entries_label(item, args):
    category = "-".join(args.category.lower().split())
    page = "" if (args.offset, args.limit) == (0, 20) else ":%d+%d" % (args.offset, args.limit)
    return ("expenses:entries:%s:%s%s" % (category, args.month, page),
            "%s expense entries, %s" % (args.category.strip().capitalize(), _month_name(args.month)))


def _anomalies_label(item, args):
    kind = args.anomaly_type or "all"
    return "anomalies:list:%s" % kind, "Detected anomalies (%s), %s" % (kind, _dates(item))


def _anomaly_label(item, args):
    when = " on %s" % _nice_date(item["metric_date"]) if item.get("metric_date") else ""
    return "anomaly:%d" % args.anomaly_id, "Anomaly %d (%s)%s" % (args.anomaly_id, item.get("type") or "unknown", when)


def _adapt(fn, labeller):
    def tool(conn, business_id, args):
        try:
            result = fn(conn, business_id, args)
        except ValueError as exc:
            raise T.ToolError(str(exc)) from exc
        result = _without_business_id(_jsonable(result))
        evidence = []
        for item in result.get("evidence") or []:
            evidence_id, text = labeller(item, args)
            evidence.append({"id": evidence_id, "source": item.get("source_table") or "unknown", "text": text,
                             **{k: v for k, v in item.items() if k not in ("id", "source", "text")}})
        return {"data": result.get("data"), "evidence": evidence}
    return tool


for _name, _fn, _args, _label, _hint in (
    ("get_expense_category_summary", ea.get_expense_category_summary, ea.ExpenseCategorySummaryInput, _summary_label, MONTH_HINT),
    ("get_unusual_expense_increases", ea.get_unusual_expense_increases, ea.UnusualExpenseIncreasesInput, _unusual_label, MONTH_HINT),
    ("get_expense_category_entries", ea.get_expense_category_entries, ea.ExpenseCategoryEntriesInput, _entries_label, MONTH_HINT),
    ("get_anomalies", ea.get_anomalies, ea.AnomalyListInput, _anomalies_label, ""),
    ("get_anomaly_detail", ea.get_anomaly_detail, ea.AnomalyDetailInput, _anomaly_label, ""),
):
    T.register(_name, _fn.__doc__.strip() + _hint, _args)(_adapt(_fn, _label))
