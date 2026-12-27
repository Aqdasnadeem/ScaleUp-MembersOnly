"""Tool registry for the agent. Every tool has the signature tool(conn, business_id, args) -> dict, where `args`
is a validated Pydantic model.

Rules for every tool (including the real ones P2-36 to P2-38 will add):
  * `conn` and `business_id` come from the CODE (the JWT, via auth.current_business_id), never from the model. The
    args model must therefore NOT have a business_id field; unknown fields the model sends are ignored.
  * The model never writes SQL. A tool runs its own fixed, parameterised queries filtered by business_id.
  * Evidence goes under the "evidence" key of the result as a list of dicts. Each item should have a stable "id"
    (e.g. "sales-2026-10-14") and a "source" (e.g. "sales"); the graph adds "tool" and "step" and fills a missing id.

How to plug in a real tool (another ticket):

    class SalesArgs(BaseModel):
        start: dt.date
        end: dt.date

    @register("get_sales_summary", "Total sales between two dates.", SalesArgs)
    def get_sales_summary(conn, business_id, args: SalesArgs) -> dict:
        ...run a query WHERE business_id = %s...
        return {"total": ..., "evidence": [{"id": "...", "source": "sales", ...}]}

The real tools are registered by agent/sales_inventory_tools.py (P2-36), expense_anomaly_tools.py (P2-37) and
feedback_tools.py (P2-38)."""
from dataclasses import dataclass
from typing import Any, Callable, Dict, Type

from pydantic import BaseModel, ValidationError


class ToolError(Exception):
    """Unknown tool or invalid arguments. The loop feeds the message back to the model instead of crashing."""


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    args_model: Type[BaseModel]
    fn: Callable[[Any, Any, BaseModel], dict]


REGISTRY: Dict[str, ToolSpec] = {}


def register(name: str, description: str, args_model: Type[BaseModel]):
    def deco(fn):
        REGISTRY[name] = ToolSpec(name, description, args_model, fn)
        return fn
    return deco


def unregister(name: str) -> None:
    REGISTRY.pop(name, None)


def run_tool(name: str, conn, business_id, raw_args: dict) -> dict:
    spec = REGISTRY.get(name)
    if spec is None:
        raise ToolError("unknown tool: %s" % name)
    if not isinstance(raw_args, dict):
        raise ToolError("invalid arguments for %s: expected an object" % name)
    try:
        args = spec.args_model(**raw_args)
    except (ValidationError, TypeError) as exc:
        raise ToolError("invalid arguments for %s: %s" % (name, exc))
    return spec.fn(conn, business_id, args)


def tool_declarations() -> list:
    """What the model is told about each tool: name, description, JSON schema of the args (from the Pydantic model).
    The Gemini-specific clean-up of the schema lives in agent/gemini.py."""
    return [
        {"name": spec.name, "description": spec.description, "parameters": spec.args_model.model_json_schema()}
        for spec in REGISTRY.values()
    ]
