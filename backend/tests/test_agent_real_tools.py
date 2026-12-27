"""P2-35 + P2-36: the real sales/inventory tools through the agent's registry, graph and POST /agent/ask.
No network: the model is faked. Needs the same PostgreSQL test database as the rest of the suite."""
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.agent import gemini
from app.agent import tools as T
from app.main import app
from app.routes_agent import get_agent_model
from tests.conftest import make_token
from tests.test_agent_skeleton import FakeModel, answer, call
from tests.test_agent_tools_sales_inventory import seed_inventory, seed_sales

REAL = ["get_sales_kpis", "get_revenue_trend", "get_top_products", "get_inventory_alerts", "get_product_stock_history"]
OCT = {"date_from": "2026-10-01", "date_to": "2026-10-31"}


@pytest.fixture()
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def new_business(conn):
    cur = conn.cursor()
    cur.execute("insert into businesses(business_name,date_format) values(%s,'DD/MM/YYYY') returning business_id",
                ("T-" + uuid.uuid4().hex[:8],))
    business_id = cur.fetchone()[0]
    conn.commit()
    return business_id


def ask(client, conn, business_id, script, question="q"):
    model = FakeModel(script)
    app.dependency_overrides[get_agent_model] = lambda: model
    r = client.post("/agent/ask", json={"question": question},
                    headers={"Authorization": "Bearer " + make_token(conn, business_id)})
    assert r.status_code == 200, r.text
    return r.json(), model


def test_real_tools_are_registered_and_the_stub_sales_tool_is_gone():
    product_tools = [n for n in T.REGISTRY if n != "get_stub_sales"]     # the skeleton tests add that name temporarily
    assert set(REAL) <= set(product_tools) and "search_relevant_feedback" in product_tools
    for name in REAL:
        assert T.REGISTRY[name].description


def _walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def test_declarations_are_sanitised_for_gemini():
    declarations = {d["name"]: gemini._declaration(d) for d in T.tool_declarations()}
    for name in REAL:
        for node in _walk(declarations[name].get("parameters", {})):
            assert not {"additionalProperties", "title", "default", "$defs", "$ref", "anyOf"} & set(node), (name, node)
    assert "parameters" not in declarations["get_inventory_alerts"]          # no arguments -> no parameters object
    trend = declarations["get_revenue_trend"]["parameters"]["properties"]
    assert trend["date_from"] == {"type": "string", "format": "date", "nullable": True}
    assert trend["granularity"] == {"type": "string", "enum": ["day", "month"]}
    assert declarations["get_product_stock_history"]["parameters"]["required"] == ["product_id"]


@pytest.mark.parametrize("tool,args,evidence_id,source", [
    ("get_sales_kpis", OCT, "sales:kpis:2026-10-01..2026-10-31", "sales"),
    ("get_revenue_trend", OCT, "sales:trend-day:2026-10-01..2026-10-31", "sales"),
    ("get_top_products", OCT, "sales:top-revenue-5:2026-10-01..2026-10-31", "sales"),
    ("get_inventory_alerts", {}, "inventory:alerts", "inventory"),
    ("get_product_stock_history", "PRODUCT", None, "inventory"),
])
def test_each_real_tool_through_the_endpoint(client, conn, biz, tool, args, evidence_id, source):
    product_id = seed_sales(conn, biz)
    seed_inventory(conn, biz, product_id)
    if args == "PRODUCT":
        args, evidence_id = {"product_id": product_id}, "inventory:product-%d" % product_id
    body, model = ask(client, conn, biz, [call(tool, args), answer("ok")])
    assert body["status"] == "completed" and body["steps"][0]["tool"] == tool
    assert "error" not in body["steps"][0]["result"][:20]
    [item] = body["evidence"]
    assert (item["id"], item["source"]) == (evidence_id, source) and item["text"]
    assert "business_id" not in item and str(biz) not in json.dumps(body)
    assert body["steps"][0]["evidence_ids"] == [evidence_id]
    # what goes back to Gemini is plain JSON (no Decimal/date/UUID objects left)
    json.dumps(model.seen[1]["messages"])


def test_too_many_daily_points_is_a_failed_step_and_the_model_can_retry_monthly(client, conn, biz):
    seed_sales(conn, biz)
    year = {"date_from": "2026-01-01", "date_to": "2026-10-31"}
    body, model = ask(client, conn, biz, [
        call("get_revenue_trend", {**year, "granularity": "day"}),
        call("get_revenue_trend", {**year, "granularity": "month"}),
        answer("monthly trend"),
    ])
    assert body["status"] == "completed" and body["answer"] == "monthly trend"
    first, second = body["steps"]
    assert "use monthly granularity" in first["result"] and first["evidence_ids"] == []
    assert second["evidence_ids"] == ["sales:trend-month:2026-01-01..2026-10-31"]
    assert "use monthly granularity" in json.dumps(model.seen[1]["messages"])       # the model was told why


def test_one_business_never_gets_anothers_data(client, conn):
    a, b = new_business(conn), new_business(conn)
    product_b = seed_sales(conn, b)
    seed_inventory(conn, b, product_b)
    body, model_a = ask(client, conn, a, [
        call("get_sales_kpis", OCT), call("get_top_products", OCT), call("get_inventory_alerts"),
        call("get_product_stock_history", {"product_id": product_b}), answer("done"),
    ])
    text = json.dumps(body)
    assert "Pen" not in text and "Pen" not in json.dumps(model_a.seen[-1]["messages"])    # nothing reached the model either
    assert body["steps"][1]["evidence_ids"] == ["sales:top-revenue-5:2026-10-01..2026-10-31"]  # asked range, no rows
    assert "product not found" in body["steps"][3]["result"] and body["steps"][3]["evidence_ids"] == []
    _, model_b = ask(client, conn, b, [call("get_top_products", OCT), answer("done")])
    assert "Pen" in json.dumps(model_b.seen[1]["messages"])


@pytest.mark.parametrize("name", REAL)
def test_business_id_is_not_an_argument_and_is_rejected_if_sent(conn, biz, name):
    spec = T.REGISTRY[name]
    assert "business_id" not in spec.args_model.model_fields
    args = {"business_id": str(uuid.uuid4())}
    if name == "get_product_stock_history":
        args["product_id"] = 1
    with pytest.raises(T.ToolError, match="business_id"):
        T.run_tool(name, conn, biz, args)
