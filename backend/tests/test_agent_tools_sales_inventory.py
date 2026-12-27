from datetime import date
from decimal import Decimal
import uuid

import pytest
from psycopg2.extras import register_uuid

register_uuid()
from pydantic import ValidationError

from app.agent_tools.sales_inventory import (
    SalesKpisInput,
    RevenueTrendInput,
    TopProductsInput,
    InventoryAlertsInput,
    ProductStockHistoryInput,
    get_sales_kpis,
    get_revenue_trend,
    get_top_products,
    get_inventory_alerts,
    get_product_stock_history,
)
from app.routes_sales import sales_kpis, revenue_trend
from app.routes_products import product_ranking
from app.routes_inventory_alerts import inventory_alerts
from app.routes_inventory_history import inventory_history
from tests.helpers import new_job


def seed_sales(conn, biz):
    job = new_job(
        conn,
        biz,
        "sales",
        "Order No,Date,SKU,Product,Qty,Unit Price,Customer\n"
        "DUMMY,01/10/2026,DUMMY,Dummy,1,1,Test\n",
    )

    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO products
            (business_id, job_id, product_key, product_name, cost_price)
        VALUES (%s, %s, 'P1', 'Pen', 5)
        RETURNING product_id
        """,
        (biz, job),
    )
    product_id = cur.fetchone()[0]

    cur.execute(
        """
        INSERT INTO sales
            (business_id, job_id, product_id, order_id,
             sale_date, quantity, unit_price, total_amount)
        VALUES
            (%s, %s, %s, 'O1', '2026-10-01', 2, 10, 20),
            (%s, %s, %s, 'O2', '2026-10-02', 3, 10, 30)
        """,
        (biz, job, product_id, biz, job, product_id),
    )
    conn.commit()
    return product_id


def seed_inventory(conn, biz, product_id):
    job = new_job(
        conn,
        biz,
        "inventory",
        "SKU,Product,Stock,Date\nP1,Pen,4,2026-03-01\n",
    )

    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO inventory
            (business_id, job_id, product_id, snapshot_date, stock_quantity)
        VALUES
            (%s, %s, %s, '2026-03-01', 4),
            (%s, %s, %s, '2026-03-02', 2)
        """,
        (biz, job, product_id, biz, job, product_id),
    )
    conn.commit()


def test_sales_kpis_matches_existing_route(conn, biz):
    seed_sales(conn, biz)

    args = SalesKpisInput(
        date_from=date(2026, 10, 1),
        date_to=date(2026, 10, 2),
    )

    actual = get_sales_kpis(conn, biz, args)
    expected = sales_kpis(
        conn=conn,
        biz=biz,
        date_from=args.date_from,
        date_to=args.date_to,
    )

    assert actual["data"] == expected
    assert actual["data"]["gross_revenue"] == Decimal("50.00")
    assert actual["evidence"][0]["source_table"] == "sales"


def test_revenue_trend_matches_existing_route(conn, biz):
    seed_sales(conn, biz)

    args = RevenueTrendInput(
        date_from=date(2026, 10, 1),
        date_to=date(2026, 10, 2),
        granularity="day",
    )

    actual = get_revenue_trend(conn, biz, args)
    expected = revenue_trend(
        conn=conn,
        biz=biz,
        date_from=args.date_from,
        date_to=args.date_to,
        granularity=args.granularity,
    )

    assert actual["data"] == expected
    assert len(actual["data"]["data"]) == 2


def test_top_products_matches_existing_route(conn, biz):
    seed_sales(conn, biz)

    args = TopProductsInput(
        date_from=date(2026, 10, 1),
        date_to=date(2026, 10, 2),
        sort="revenue",
        limit=5,
    )

    actual = get_top_products(conn, biz, args)
    expected = product_ranking(
        conn=conn,
        biz=biz,
        date_from=args.date_from,
        date_to=args.date_to,
        sort=args.sort,
        limit=args.limit,
    )

    assert actual["data"] == expected
    assert len(actual["data"]["data"]) <= 10


def test_inventory_alerts_matches_existing_route(conn, biz):
    product_id = seed_sales(conn, biz)
    seed_inventory(conn, biz, product_id)

    args = InventoryAlertsInput()

    actual = get_inventory_alerts(conn, biz, args)
    expected = inventory_alerts(conn=conn, business_id=biz)

    assert actual["data"] == expected
    assert actual["data"]["alerts"][0]["stock_quantity"] == 2


def test_product_stock_history_matches_existing_route(conn, biz):
    product_id = seed_sales(conn, biz)
    seed_inventory(conn, biz, product_id)

    args = ProductStockHistoryInput(product_id=product_id)

    actual = get_product_stock_history(conn, biz, args)
    expected = inventory_history(
        conn=conn,
        business_id=biz,
        product_id=product_id,
    )

    assert actual["data"] == {**expected, "product_name": "Pen"}      # the name is the only added field
    assert len(actual["data"]["snapshots"]) == 2


def test_sales_tools_are_business_scoped(conn, biz):
    other_biz = uuid.uuid4()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO businesses(business_id, business_name) VALUES (%s, %s)",
        (other_biz, "Other business"),
    )
    conn.commit()

    seed_sales(conn, other_biz)

    args = SalesKpisInput(
        date_from=date(2026, 10, 1),
        date_to=date(2026, 10, 2),
    )

    result = get_sales_kpis(conn, biz, args)

    assert result["data"]["gross_revenue"] == 0.00
    assert result["data"]["orders"] == 0


def test_inventory_tools_are_business_scoped(conn, biz):
    product_id = seed_sales(conn, biz)
    seed_inventory(conn, biz, product_id)

    other_biz = uuid.uuid4()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO businesses(business_id, business_name) VALUES (%s, %s)",
        (other_biz, "Other business"),
    )
    conn.commit()

    alerts = get_inventory_alerts(conn, other_biz, InventoryAlertsInput())
    assert alerts["data"]["alerts"] == []

    with pytest.raises(ValueError, match="product not found"):
        get_product_stock_history(
            conn,
            other_biz,
            ProductStockHistoryInput(product_id=product_id),
        )


def test_invalid_date_range_is_rejected():
    args = SalesKpisInput(
        date_from=date(2026, 10, 10),
        date_to=date(2026, 10, 1),
    )

    with pytest.raises(ValueError, match="date_from"):
        get_sales_kpis(None, uuid.uuid4(), args)


def test_top_products_limit_above_10_is_rejected():
    with pytest.raises(ValidationError):
        TopProductsInput(limit=11)


def test_product_id_zero_is_rejected():
    with pytest.raises(ValidationError):
        ProductStockHistoryInput(product_id=0)


def test_business_id_is_not_in_tool_input_models():
    models = [
        SalesKpisInput,
        RevenueTrendInput,
        TopProductsInput,
        InventoryAlertsInput,
        ProductStockHistoryInput,
    ]

    for model in models:
        assert "business_id" not in model.model_fields


def test_revenue_trend_rejects_more_than_60_daily_points(conn, biz):
    seed_sales(conn, biz)

    args = RevenueTrendInput(
        date_from=date(2026, 1, 1),
        date_to=date(2026, 3, 5),
        granularity="day",
    )

    with pytest.raises(ValueError, match="60 points"):
        get_revenue_trend(conn, biz, args)
