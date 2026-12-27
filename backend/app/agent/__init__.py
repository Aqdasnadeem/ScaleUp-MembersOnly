"""P2-35: agent skeleton (tool registry + ReAct loop). Real tools arrive in P2-36/37/38."""
import logging

# uvicorn only configures its own loggers, so without this the INFO "agent step" / "agent run" lines would be dropped.
# The handler is added only once (the guard stops a second import from adding a duplicate) and propagate is False so
# a line is never printed twice. Log messages carry ids, tool names and timings only, never question text or results.
_logger = logging.getLogger("app.agent")
_logger.setLevel(logging.INFO)
if not _logger.handlers:
    _handler = logging.StreamHandler()          # stderr
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    _logger.addHandler(_handler)
_logger.propagate = False

from . import sales_inventory_tools  # noqa: E402,F401  (P2-36: registers the real sales/inventory tools)
from . import expense_anomaly_tools  # noqa: E402,F401  (P2-37: registers the expense and anomaly tools)
from . import feedback_tools  # noqa: E402,F401  (P2-38: registers the feedback search tool)
