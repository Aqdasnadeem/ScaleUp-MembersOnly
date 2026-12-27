"""The written rules (P2-13, P2-29) must keep matching the code."""
from pathlib import Path

from app import anomalies, expense_flags

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_anomaly_doc_states_the_parameters_the_code_uses():
    text = (DOCS / "ANOMALIES.md").read_text(encoding="utf-8")
    for name in ("BASELINE_DAYS", "MIN_POINTS", "Z_THRESHOLD"):
        assert "`%s = %s" % (name, getattr(anomalies, name)) in text
    assert "above %s%%" % expense_flags.PERCENTAGE_THRESHOLD in text


def test_cleaning_doc_states_who_removes_cancelled_invoices():
    text = (DOCS / "CLEANING_RULES.md").read_text(encoding="utf-8")
    assert "removes cancelled invoices from the file BEFORE uploading" in text
