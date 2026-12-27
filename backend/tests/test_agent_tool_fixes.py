"""Agent diagnosis fixes (additive only): product_name next to product_id, SQL month total, complaint hint."""
import json
import uuid
from datetime import date

import pytest

from app.agent import feedback_tools, tools as agent_tools   # noqa: F401  (registers the tools)
from app.agent import expense_anomaly_tools, sales_inventory_tools  # noqa: F401
from app.agent_tools.expenses_anomalies import (
    AnomalyDetailInput, AnomalyListInput, ExpenseCategorySummaryInput, get_anomalies, get_anomaly_detail,
    get_expense_category_summary)
from app.agent_tools.sales_inventory import ProductStockHistoryInput, get_product_stock_history
from tests.helpers import new_job

OCTOBER = {"electricity": 25300, "internet": 4500, "marketing": 800, "rent": 85000, "salaries": 160000,
           "supplies": 44300, "transport": 19000}                     # the manual-test business, October 2026


def _product(conn, biz, name="Black Tea 250g"):
    job = new_job(conn, biz, "sales", "Order No,Date,SKU,Product,Qty,Unit Price,Customer\nD,01/10/2026,D,D,1,1,T\n")
    cur = conn.cursor()
    cur.execute("INSERT INTO products (business_id, job_id, product_key, product_name) VALUES (%s,%s,'BEV-02',%s) "
                "RETURNING product_id", (biz, job, name.lower()))
    pid = cur.fetchone()[0]
    cur.execute("INSERT INTO inventory (business_id, job_id, product_id, snapshot_date, stock_quantity) "
                "VALUES (%s,%s,%s,'2026-12-03',48)", (biz, job, pid))
    conn.commit()
    return pid


def test_stock_history_names_the_product(conn, biz):
    pid = _product(conn, biz)
    data = get_product_stock_history(conn, biz, ProductStockHistoryInput(product_id=pid))["data"]
    assert data["product_id"] == pid and data["product_name"] == "black tea 250g"


def test_stock_history_name_is_business_scoped(conn, biz):
    pid = _product(conn, biz)
    other = uuid.uuid4()
    conn.cursor().execute("INSERT INTO businesses(business_id, business_name) VALUES (%s,'Other')", (other,)); conn.commit()
    with pytest.raises(ValueError, match="product not found"):       # the route already refuses; no name can leak
        get_product_stock_history(conn, other, ProductStockHistoryInput(product_id=pid))


def test_inventory_anomaly_carries_product_name_and_keeps_fields(conn, biz):
    pid = _product(conn, biz)
    cur = conn.cursor()
    cur.execute("INSERT INTO anomalies (business_id, anomaly_type, severity, metric_date, subject_key, observed_value, "
                "expected_value, evidence) VALUES (%s,'inventory','critical','2026-12-03',%s,48,140,%s) RETURNING anomaly_id",
                (biz, str(pid), json.dumps({"product_id": pid, "current_quantity": 48, "previous_quantity": 140})))
    aid = cur.fetchone()[0]; conn.commit()
    item = get_anomalies(conn, biz, AnomalyListInput(anomaly_type="inventory"))["data"]["anomalies"][0]
    assert item["product_name"] == "black tea 250g" and item["evidence"]["product_id"] == pid
    assert {"anomaly_id", "type", "severity", "metric_date", "observed_value", "expected_value", "size_pct"} <= set(item)
    detail = get_anomaly_detail(conn, biz, AnomalyDetailInput(anomaly_id=aid))["data"]
    assert detail["product_name"] == "black tea 250g"


def test_expense_summary_total_is_the_sum_of_the_categories(conn, biz):
    job = new_job(conn, biz, "expenses", "Date,Category,Amount\n01/10/2026,x,1\n")
    cur = conn.cursor()
    for i, (cat, amount) in enumerate(OCTOBER.items(), start=1):
        cur.execute("INSERT INTO expenses (business_id, job_id, expense_date, category, amount, row_hash) "
                    "VALUES (%s,%s,%s,%s,%s,%s)", (biz, job, date(2026, 10, i), cat, amount, "h%d" % i))
    cur.execute("INSERT INTO expenses (business_id, job_id, expense_date, category, amount, row_hash) "
                "VALUES (%s,%s,'2026-09-30','rent',99999,'hx')", (biz, job))      # other month: must not count
    conn.commit()
    data = get_expense_category_summary(conn, biz, ExpenseCategorySummaryInput(month="2026-10"))["data"]
    assert data["total_amount"] == 338900.0
    assert data["total_amount"] == sum(item["total_amount"] for item in data["items"])
    assert {"month", "previous_month", "items"} <= set(data)


def test_expense_summary_total_is_zero_for_an_empty_month(conn, biz):
    data = get_expense_category_summary(conn, biz, ExpenseCategorySummaryInput(month="2026-10"))["data"]
    assert data["total_amount"] == 0.0


def test_feedback_search_description_tells_the_model_to_use_negative_words():
    description = agent_tools.REGISTRY["search_relevant_feedback"].description
    assert "complaints" in description and "negative words" in description and "late delivery" in description
