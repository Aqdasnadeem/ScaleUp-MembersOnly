from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch
import uuid

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.agent_tools import expenses_anomalies as tools
from app.agent_tools.expenses_anomalies import (
    AnomalyDetailInput,
    AnomalyListInput,
    ExpenseCategoryEntriesInput,
    ExpenseCategorySummaryInput,
    UnusualExpenseIncreasesInput,
    get_anomalies,
    get_anomaly_detail,
    get_expense_category_entries,
    get_expense_category_summary,
    get_unusual_expense_increases,
)

BIZ = uuid.uuid4()
OTHER_BIZ = uuid.uuid4()
CONN = object()


@pytest.fixture(autouse=True)
def _no_month_total_query():
    """These tests use a fake connection; the SQL month total has its own test (test_agent_tool_fixes.py)."""
    with patch.object(tools, "_month_total", return_value=0.0):
        yield


def summary_result(items=None):
    return {
        "month": "2026-10",
        "previous_month": "2026-09",
        "items": items
        if items is not None
        else [
            {
                "category": "rent",
                "total_amount": Decimal("15000.00"),
                "previous_month_total": Decimal("10000.00"),
                "percentage_change": Decimal("50.00"),
                "unusual_increase": True,
                "anomaly_status": "flagged",
                "anomaly_score": Decimal("50.00"),
                "anomaly_explanation": "flagged",
            }
        ],
    }


def anomaly(anomaly_id=1, metric_date=date(2026, 10, 2), anomaly_type="expense"):
    return {
        "anomaly_id": anomaly_id,
        "type": anomaly_type,
        "severity": "warning",
        "metric_date": metric_date,
        "observed_value": Decimal("15000.00"),
        "expected_value": Decimal("10000.00"),
        "size_pct": 50.0,
        "evidence": {"category": "rent", "month": "2026-10"},
        "detected_at": "2026-10-03T00:00:00",
    }


# --- get_expense_category_summary ---


def test_expense_category_summary_matches_existing_route():
    expected = summary_result()
    with patch.object(tools, "expenses_by_category", return_value=expected) as mock:
        actual = get_expense_category_summary(
            CONN, BIZ, ExpenseCategorySummaryInput(month="2026-10")
        )
    mock.assert_called_once_with(month="2026-10", biz=BIZ, conn=CONN)
    assert actual["data"] == expected
    assert actual["evidence"] == [
        {
            "source_table": "expenses",
            "month": "2026-10",
            "previous_month": "2026-09",
            "date_range": {"from": "2026-10-01", "to": "2026-10-31"},
        }
    ]


def test_expense_category_summary_empty_result():
    with patch.object(
        tools, "expenses_by_category", return_value=summary_result(items=[])
    ):
        actual = get_expense_category_summary(
            CONN, BIZ, ExpenseCategorySummaryInput(month="2026-10")
        )
    assert actual["data"]["items"] == []
    assert actual["evidence"][0]["source_table"] == "expenses"


@pytest.mark.parametrize("month", ["2026-13", "2026-00", "2026-1", "2026/10", "oct-2026"])
def test_expense_category_summary_invalid_month_is_rejected(month):
    with pytest.raises(ValidationError):
        ExpenseCategorySummaryInput(month=month)


def test_expense_category_summary_route_error_becomes_value_error():
    with patch.object(
        tools,
        "expenses_by_category",
        side_effect=HTTPException(422, "month must use YYYY-MM format"),
    ):
        with pytest.raises(ValueError, match="YYYY-MM"):
            get_expense_category_summary(
                CONN, BIZ, ExpenseCategorySummaryInput(month="2026-10")
            )


# --- get_unusual_expense_increases ---


def test_unusual_expense_increases_matches_existing_flag_service():
    flagged = [
        {
            "category": "rent",
            "observed": Decimal("15000.00"),
            "expected": Decimal("10000.00"),
            "percentage_increase": Decimal("50.00"),
            "rupee_increase": Decimal("5000.00"),
        }
    ]
    with patch.object(tools, "flag_categories", return_value=flagged) as mock:
        actual = get_unusual_expense_increases(
            CONN, BIZ, UnusualExpenseIncreasesInput(month="2026-10")
        )
    mock.assert_called_once_with(CONN, BIZ, date(2026, 10, 1))
    assert actual["data"] == {"month": "2026-10", "flags": flagged}
    assert actual["evidence"][0]["source_table"] == "expenses"
    assert actual["evidence"][0]["date_range"] == {
        "from": "2026-10-01",
        "to": "2026-10-31",
    }


def test_unusual_expense_increases_empty_result():
    with patch.object(tools, "flag_categories", return_value=[]):
        actual = get_unusual_expense_increases(
            CONN, BIZ, UnusualExpenseIncreasesInput(month="2026-10")
        )
    assert actual["data"] == {"month": "2026-10", "flags": []}


def test_unusual_expense_increases_invalid_month_is_rejected():
    with pytest.raises(ValidationError):
        UnusualExpenseIncreasesInput(month="2026-13")


def test_unusual_expense_increases_service_error_propagates():
    # e.g. EXPENSE_RUPEE_THRESHOLD unset in expense_flags: must not be swallowed.
    with patch.object(
        tools, "flag_categories", side_effect=RuntimeError("threshold not set")
    ):
        with pytest.raises(RuntimeError, match="threshold not set"):
            get_unusual_expense_increases(
                CONN, BIZ, UnusualExpenseIncreasesInput(month="2026-10")
            )


# --- get_expense_category_entries ---


def entries_result(items=None):
    return {
        "month": "2026-10",
        "category": "rent",
        "items": items
        if items is not None
        else [
            {
                "expense_id": 2,
                "expense_date": "2026-10-20",
                "category": "Rent",
                "amount": Decimal("100.00"),
                "description": "office",
            },
            {
                "expense_id": 1,
                "expense_date": "2026-10-01",
                "category": "Rent",
                "amount": Decimal("50.00"),
                "description": None,
            },
        ],
        "limit": 20,
        "offset": 0,
    }


def test_expense_category_entries_matches_existing_route():
    expected = entries_result()
    with patch.object(tools, "expense_category_entries", return_value=expected) as mock:
        actual = get_expense_category_entries(
            CONN,
            BIZ,
            ExpenseCategoryEntriesInput(category="RENT", month="2026-10"),
        )
    mock.assert_called_once_with(
        category="RENT", month="2026-10", limit=20, offset=0, biz=BIZ, conn=CONN
    )
    assert actual["data"] == expected
    assert actual["evidence"] == [
        {
            "source_table": "expenses",
            "category": "rent",
            "month": "2026-10",
            "date_range": {"from": "2026-10-01", "to": "2026-10-20"},
        }
    ]


def test_expense_category_entries_truncates_to_limit():
    items = entries_result()["items"] * 3
    result = entries_result(items=items)
    with patch.object(tools, "expense_category_entries", return_value=result):
        actual = get_expense_category_entries(
            CONN,
            BIZ,
            ExpenseCategoryEntriesInput(
                category="rent", month="2026-10", limit=2, offset=0
            ),
        )
    assert len(actual["data"]["items"]) == 2


def test_expense_category_entries_empty_result():
    with patch.object(
        tools, "expense_category_entries", return_value=entries_result(items=[])
    ):
        actual = get_expense_category_entries(
            CONN,
            BIZ,
            ExpenseCategoryEntriesInput(category="rent", month="2026-10"),
        )
    assert actual["data"]["items"] == []
    assert actual["evidence"][0]["date_range"] == {"from": None, "to": None}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"category": "", "month": "2026-10"},
        {"category": "rent", "month": "2026-10", "limit": 0},
        {"category": "rent", "month": "2026-10", "limit": 501},
        {"category": "rent", "month": "2026-10", "offset": -1},
        {"category": "rent", "month": "2026-13"},
    ],
)
def test_expense_category_entries_invalid_arguments_are_rejected(kwargs):
    with pytest.raises(ValidationError):
        ExpenseCategoryEntriesInput(**kwargs)


def test_expense_category_entries_blank_category_route_error():
    with patch.object(
        tools,
        "expense_category_entries",
        side_effect=HTTPException(422, "category must not be empty"),
    ):
        with pytest.raises(ValueError, match="category must not be empty"):
            get_expense_category_entries(
                CONN,
                BIZ,
                ExpenseCategoryEntriesInput(category="   ", month="2026-10"),
            )


# --- get_anomalies ---


def test_anomalies_matches_existing_route():
    expected = {
        "counts": {"sales": 1, "inventory": 0, "expense": 1},
        "anomalies": [anomaly()],
    }
    with patch.object(tools, "list_anomalies", return_value=expected) as mock:
        actual = get_anomalies(CONN, BIZ, AnomalyListInput(anomaly_type="expense"))
    mock.assert_called_once_with(anomaly_type="expense", conn=CONN, biz=BIZ)
    assert actual["data"] == expected
    assert actual["evidence"] == [
        {
            "source_table": "anomalies",
            "type": "expense",
            "date_range": {"from": "2026-10-02", "to": "2026-10-02"},
        }
    ]


def test_anomalies_defaults_to_all_types_and_truncates_to_20():
    anomalies = [
        anomaly(anomaly_id=i, metric_date=date(2026, 10, 1) + timedelta(days=i))
        for i in range(25)
    ]
    expected = {
        "counts": {"sales": 0, "inventory": 0, "expense": 25},
        "anomalies": anomalies,
    }
    with patch.object(tools, "list_anomalies", return_value=expected) as mock:
        actual = get_anomalies(CONN, BIZ, AnomalyListInput())
    mock.assert_called_once_with(anomaly_type=None, conn=CONN, biz=BIZ)
    assert actual["data"]["counts"]["expense"] == 25
    assert len(actual["data"]["anomalies"]) == 20
    assert actual["evidence"][0]["date_range"] == {
        "from": "2026-10-01",
        "to": "2026-10-20",
    }


def test_anomalies_empty_result():
    expected = {
        "counts": {"sales": 0, "inventory": 0, "expense": 0},
        "anomalies": [],
    }
    with patch.object(tools, "list_anomalies", return_value=expected):
        actual = get_anomalies(CONN, BIZ, AnomalyListInput())
    assert actual["data"]["anomalies"] == []
    assert actual["evidence"][0]["date_range"] == {"from": None, "to": None}


def test_anomalies_invalid_type_is_rejected():
    with pytest.raises(ValidationError):
        AnomalyListInput(anomaly_type="revenue")


def test_anomalies_route_error_becomes_value_error():
    with patch.object(
        tools,
        "list_anomalies",
        side_effect=HTTPException(422, "Invalid anomaly type"),
    ):
        with pytest.raises(ValueError, match="Invalid anomaly type"):
            get_anomalies(CONN, BIZ, AnomalyListInput(anomaly_type="expense"))


# --- get_anomaly_detail ---


def test_anomaly_detail_matches_existing_route():
    expected = anomaly()
    with patch.object(tools, "get_anomaly", return_value=expected) as mock:
        actual = get_anomaly_detail(CONN, BIZ, AnomalyDetailInput(anomaly_id=1))
    mock.assert_called_once_with(anomaly_id=1, conn=CONN, biz=BIZ)
    assert actual["data"] == expected
    assert actual["data"]["evidence"] == {"category": "rent", "month": "2026-10"}
    assert actual["evidence"] == [
        {
            "source_table": "anomalies",
            "anomaly_id": 1,
            "type": "expense",
            "metric_date": "2026-10-02",
        }
    ]


def test_anomaly_detail_missing_record_becomes_value_error():
    with patch.object(
        tools,
        "get_anomaly",
        side_effect=HTTPException(404, "Anomaly not found"),
    ):
        with pytest.raises(ValueError, match="Anomaly not found"):
            get_anomaly_detail(CONN, BIZ, AnomalyDetailInput(anomaly_id=999))


@pytest.mark.parametrize("anomaly_id", [0, -1])
def test_anomaly_detail_invalid_id_is_rejected(anomaly_id):
    with pytest.raises(ValidationError):
        AnomalyDetailInput(anomaly_id=anomaly_id)


# --- cross-cutting: business isolation and input shape ---


def test_business_id_is_not_in_tool_input_models():
    models = [
        ExpenseCategorySummaryInput,
        UnusualExpenseIncreasesInput,
        ExpenseCategoryEntriesInput,
        AnomalyListInput,
        AnomalyDetailInput,
    ]
    for model in models:
        assert "business_id" not in model.model_fields


def test_tools_reject_business_id_input():
    with pytest.raises(ValidationError):
        ExpenseCategorySummaryInput(month="2026-10", business_id=str(OTHER_BIZ))
    with pytest.raises(ValidationError):
        AnomalyListInput(business_id=str(OTHER_BIZ))


def test_tools_are_business_scoped():
    with patch.object(
        tools, "expenses_by_category", return_value=summary_result()
    ) as summary_mock, patch.object(
        tools, "flag_categories", return_value=[]
    ) as flags_mock, patch.object(
        tools, "expense_category_entries", return_value=entries_result()
    ) as entries_mock, patch.object(
        tools,
        "list_anomalies",
        return_value={"counts": {}, "anomalies": []},
    ) as list_mock, patch.object(
        tools, "get_anomaly", return_value=anomaly()
    ) as detail_mock:
        get_expense_category_summary(
            CONN, BIZ, ExpenseCategorySummaryInput(month="2026-10")
        )
        get_unusual_expense_increases(
            CONN, BIZ, UnusualExpenseIncreasesInput(month="2026-10")
        )
        get_expense_category_entries(
            CONN,
            BIZ,
            ExpenseCategoryEntriesInput(category="rent", month="2026-10"),
        )
        get_anomalies(CONN, BIZ, AnomalyListInput())
        get_anomaly_detail(CONN, BIZ, AnomalyDetailInput(anomaly_id=1))

    assert summary_mock.call_args.kwargs["biz"] == BIZ
    assert flags_mock.call_args.args[1] == BIZ
    assert entries_mock.call_args.kwargs["biz"] == BIZ
    assert list_mock.call_args.kwargs["biz"] == BIZ
    assert detail_mock.call_args.kwargs["biz"] == BIZ
    for mock in (summary_mock, entries_mock, list_mock, detail_mock):
        assert mock.call_args.kwargs["biz"] != OTHER_BIZ
    assert flags_mock.call_args.args[1] != OTHER_BIZ
