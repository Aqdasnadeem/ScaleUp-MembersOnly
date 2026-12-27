"""P2-35 + P2-37: the expense and anomaly tools through the agent's registry, graph and POST /agent/ask.
No network: the model is faked. Needs the same PostgreSQL test database as the rest of the suite."""
import json
import logging
import uuid

import pytest
from fastapi.testclient import TestClient

from app.agent import gemini
from app.agent import tools as T
from app.main import app
from app.pipeline import process_job
from app.routes_agent import get_agent_model
from tests.conftest import make_token
from tests.helpers import new_job
from tests.test_agent_real_tools import _walk, new_business
from tests.test_agent_skeleton import FakeModel, answer, call

NEW_TOOLS = ["get_expense_category_summary", "get_unusual_expense_increases", "get_expense_category_entries",
             "get_anomalies", "get_anomaly_detail"]


@pytest.fixture()
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def seed_expenses(conn, business_id):
    job = new_job(conn, business_id, "expenses",
                  "Date,Category,Amount,Description\n"
                  "05/09/2026,Rent,5000,SecretSeptember\n"
                  "05/10/2026,Rent,10000,SecretOctober\n"
                  "06/10/2026,Utilities,700,Power\n")
    assert process_job(conn, job)["status"] == "completed"


def seed_anomaly(conn, business_id):
    cur = conn.cursor()
    cur.execute(
        "insert into anomalies(business_id, anomaly_type, severity, metric_date, subject_key, observed_value,"
        " expected_value, evidence) values(%s,'expense','warning','2026-10-01','rent',10000,5000,%s) returning anomaly_id",
        (business_id, json.dumps({"category": "rent", "business_id": str(business_id)})))
    anomaly_id = cur.fetchone()[0]
    conn.commit()
    return anomaly_id


def ask(client, conn, business_id, script):
    model = FakeModel(script)
    app.dependency_overrides[get_agent_model] = lambda: model
    r = client.post("/agent/ask", json={"question": "q"},
                    headers={"Authorization": "Bearer " + make_token(conn, business_id)})
    assert r.status_code == 200, r.text
    return r.json(), model


def test_the_five_tools_are_registered_without_business_id():
    assert set(NEW_TOOLS) <= set(T.REGISTRY)
    declarations = {d["name"]: gemini._declaration(d) for d in T.tool_declarations()}
    for name in NEW_TOOLS:
        assert T.REGISTRY[name].description
        assert "business_id" not in T.REGISTRY[name].args_model.model_fields
        assert "business_id" not in json.dumps(declarations[name])
        for node in _walk(declarations[name].get("parameters", {})):
            assert not {"additionalProperties", "title", "default", "$defs", "$ref", "anyOf", "pattern"} & set(node)
    assert "YYYY-MM" in declarations["get_expense_category_summary"]["description"]
    assert declarations["get_anomalies"]["parameters"]["properties"]["anomaly_type"] == {
        "type": "string", "enum": ["sales", "inventory", "expense"], "nullable": True}


@pytest.mark.parametrize("name", NEW_TOOLS)
def test_a_business_id_from_the_model_is_rejected(name):
    args = {"business_id": str(uuid.uuid4()), "month": "2026-10", "category": "rent", "anomaly_id": 1}
    allowed = T.REGISTRY[name].args_model.model_fields
    args = {k: v for k, v in args.items() if k == "business_id" or k in allowed}
    with pytest.raises(T.ToolError, match="business_id"):
        T.run_tool(name, None, None, args)


@pytest.mark.parametrize("tool,args,evidence_id,source", [
    ("get_expense_category_summary", {"month": "2026-10"}, "expenses:summary:2026-10", "expenses"),
    ("get_unusual_expense_increases", {"month": "2026-10"}, "expenses:unusual:2026-10", "expenses"),
    ("get_expense_category_entries", {"category": "Rent", "month": "2026-10"}, "expenses:entries:rent:2026-10", "expenses"),
    ("get_anomalies", {}, "anomalies:list:all", "anomalies"),
    ("get_anomaly_detail", "ANOMALY", None, "anomalies"),
])
def test_each_tool_through_the_endpoint(client, conn, biz, tool, args, evidence_id, source):
    seed_expenses(conn, biz)
    anomaly_id = seed_anomaly(conn, biz)
    if args == "ANOMALY":
        args, evidence_id = {"anomaly_id": anomaly_id}, "anomaly:%d" % anomaly_id
    body, model = ask(client, conn, biz, [call(tool, args), answer("ok")])
    assert body["status"] == "completed" and body["steps"][0]["tool"] == tool
    [item] = body["evidence"]
    assert (item["id"], item["source"]) == (evidence_id, source) and item["text"]
    assert body["steps"][0]["evidence_ids"] == [evidence_id]
    sent_to_model = json.dumps(model.seen[1]["messages"])                  # plain JSON, nothing tenant-identifying
    for text in (sent_to_model, json.dumps(body)):
        assert str(biz) not in text and "business_id" not in text


def test_unusual_increase_and_entries_chain(client, conn, biz):
    seed_expenses(conn, biz)
    body, model = ask(client, conn, biz, [
        call("get_unusual_expense_increases", {"month": "2026-10"}),
        call("get_expense_category_entries", {"category": "rent", "month": "2026-10"}),
        answer("rent doubled"),
    ])
    assert body["answer"] == "rent doubled" and [s["step"] for s in body["steps"]] == [1, 2]
    flags = model.seen[1]["messages"][-1]["parts"][0]["functionResponse"]["response"]["data"]["data"]["flags"]
    assert [f["category"] for f in flags] == ["rent"]
    assert "SecretOctober" in json.dumps(model.seen[2]["messages"])


@pytest.mark.parametrize("tool,args,message", [
    ("get_anomaly_detail", {"anomaly_id": 999999999}, "Anomaly not found"),
    ("get_expense_category_summary", {"month": "October 2026"}, "invalid arguments"),
])
def test_value_errors_go_back_to_the_model(client, conn, biz, tool, args, message):
    body, model = ask(client, conn, biz, [call(tool, args), answer("not found")])
    assert body["status"] == "completed" and body["evidence"] == []
    assert message in body["steps"][0]["result"]
    assert message in json.dumps(model.seen[1]["messages"])


def test_runtime_error_is_a_failed_step_not_a_500(client, conn, biz, monkeypatch, caplog):
    def broken(*a, **k):
        raise RuntimeError("EXPENSE_RUPEE_THRESHOLD is secret-detail")
    monkeypatch.setattr("app.agent_tools.expenses_anomalies.flag_categories", broken)
    logger = logging.getLogger("app.agent")
    logger.addHandler(caplog.handler)
    try:
        body, model = ask(client, conn, biz, [call("get_unusual_expense_increases", {"month": "2026-10"}), answer("sorry")])
    finally:
        logger.removeHandler(caplog.handler)
    assert body["status"] == "completed" and body["answer"] == "sorry" and body["evidence"] == []
    assert body["steps"][0]["result"] == '{"error": "tool failed: RuntimeError"}'
    for text in (json.dumps(body), json.dumps(model.seen[1]["messages"]), caplog.text):
        assert "secret-detail" not in text
    assert "error=RuntimeError" in caplog.text


def test_one_business_never_gets_anothers_expenses_or_anomalies(client, conn):
    a, b = new_business(conn), new_business(conn)
    seed_expenses(conn, b)
    anomaly_b = seed_anomaly(conn, b)
    body, model = ask(client, conn, a, [
        call("get_expense_category_summary", {"month": "2026-10"}),
        call("get_unusual_expense_increases", {"month": "2026-10"}),
        call("get_expense_category_entries", {"category": "rent", "month": "2026-10"}),
        call("get_anomalies"), call("get_anomaly_detail", {"anomaly_id": anomaly_b}), answer("done"),
    ])
    seen = json.dumps(model.seen[-1]["messages"]) + json.dumps(body)
    assert "SecretOctober" not in seen and "10000" not in seen
    assert "Anomaly not found" in body["steps"][4]["result"]
