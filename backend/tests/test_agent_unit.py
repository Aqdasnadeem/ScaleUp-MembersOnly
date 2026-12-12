import datetime as dt
import uuid
from decimal import Decimal

import jwt
import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app import agent, routes_agent


def test_agent_records_multiple_tools_and_real_evidence(monkeypatch):
    class Model:
        def __init__(self, **kwargs):
            pass

        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            if not any(message.type == "tool" for message in messages):
                return AIMessage(content="", tool_calls=[
                    {"name": "sales", "args": {"start_date": "2026-01-01", "end_date": "2026-01-31"}, "id": "a"},
                    {"name": "inventory", "args": {}, "id": "b"},
                ])
            return AIMessage(content="Sales and stock are shown in [E1] and [E2].")

    business = uuid.uuid4()
    connection = object()
    monkeypatch.setattr(agent, "ChatOllama", Model)
    monkeypatch.setattr(agent.routes_analytics, "sales_analytics",
                        lambda start, end, interval, biz, conn: {"metrics": {"gross_revenue": 123}, "trend": []}
                        if biz == business and conn is connection else pytest.fail("Wrong business or connection"))
    monkeypatch.setattr(agent.routes_inventory_alerts, "inventory_alerts",
                        lambda biz, conn: {"alerts": [{"product_name": "Widget"}]}
                        if biz == business and conn is connection else pytest.fail("Wrong business or connection"))
    result = agent.run_agent("Compare sales and stock", business, connection)
    assert [step["tool"] for step in result["steps"]] == ["sales", "inventory"]
    assert [item["id"] for item in result["evidence"]] == ["E1", "E2"]
    assert result["evidence"][0]["data"]["metrics"]["gross_revenue"] == 123
    assert "[E2]" in result["answer"]


def test_agent_filters_and_serializes_anomaly_evidence(monkeypatch):
    class Model:
        def __init__(self, **kwargs):
            pass

        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            if not any(message.type == "tool" for message in messages):
                return AIMessage(content="", tool_calls=[
                    {"name": "anomalies", "args": {"start_date": "2026-01-01", "end_date": "2026-01-31"}, "id": "a"},
                ])
            return AIMessage(content="An anomaly was recorded [E1].")

    business, connection = uuid.uuid4(), object()
    monkeypatch.setattr(agent, "ChatOllama", Model)
    def list_anomalies(anomaly_type, conn, biz):
        assert anomaly_type is None and conn is connection and biz == business
        return {"anomalies": [
            {"metric_date": dt.date(2026, 1, 15), "observed_value": Decimal("12.5")},
            {"metric_date": dt.date(2026, 2, 1), "observed_value": Decimal("20")},
        ]}
    monkeypatch.setattr(agent.routes_anomalies, "list_anomalies", list_anomalies)
    result = agent.run_agent("January anomalies", business, connection)
    assert result["evidence"][0]["source"] == "/anomalies"
    assert result["evidence"][0]["data"]["anomalies"] == [
        {"metric_date": "2026-01-15", "observed_value": 12.5}
    ]


def test_identity_rejects_missing_or_invalid_user(monkeypatch):
    secret = "agent-unit-test-secret-at-least-32-bytes"
    monkeypatch.setattr(routes_agent.config, "jwt_secret", lambda: secret)
    token = jwt.encode({"business_id": str(uuid.uuid4()), "sub": "not-a-uuid"}, secret, algorithm="HS256")
    with pytest.raises(HTTPException) as exc:
        routes_agent.identity(f"Bearer {token}")
    assert exc.value.status_code == 401


def test_agent_rejects_an_answer_without_retrieved_evidence(monkeypatch):
    class Model:
        def __init__(self, **kwargs):
            pass

        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return AIMessage(content="An unsupported answer [E99].")

    monkeypatch.setattr(agent, "ChatOllama", Model)
    with pytest.raises(agent.AgentFailure):
        agent.run_agent("Question", uuid.uuid4(), object())


@pytest.mark.parametrize("revised, succeeds", [
    ("Revenue is 123 [E1].", True),
    ("Revenue is 123 [E99].", False),
    ("Revenue is 123.", False),
])
def test_agent_retries_missing_citations_only_with_real_evidence(monkeypatch, revised, succeeds):
    class Model:
        def __init__(self, **kwargs):
            self.calls = 0

        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            self.calls += 1
            if self.calls == 1:
                return AIMessage(content="", tool_calls=[
                    {"name": "sales", "args": {"start_date": "2026-01-01", "end_date": "2026-01-31"}, "id": "a"},
                ])
            return AIMessage(content="Revenue is 123." if self.calls == 2 else revised)

    monkeypatch.setattr(agent, "ChatOllama", Model)
    monkeypatch.setattr(agent.routes_analytics, "sales_analytics",
                        lambda *args: {"metrics": {"gross_revenue": 123}, "trend": []})
    if succeeds:
        result = agent.run_agent("Sales?", uuid.uuid4(), object())
        assert result["answer"] == revised
        assert result["evidence"][0]["id"] == "E1"
    else:
        with pytest.raises(agent.AgentFailure):
            agent.run_agent("Sales?", uuid.uuid4(), object())


def test_history_queries_both_user_and_business():
    class Cursor:
        def __init__(self):
            self.calls = []

        def execute(self, query, params):
            self.calls.append((query, params))

        def fetchone(self):
            return (1,)

        def fetchall(self):
            return []

    cursor = Cursor()

    class Connection:
        def cursor(self):
            return cursor

    owner = (uuid.uuid4(), uuid.uuid4())
    assert routes_agent.history(limit=50, owner=owner, conn=Connection()) == {"items": []}
    assert cursor.calls[0][1] == owner
    assert cursor.calls[1][1] == (*owner, 50)
    assert "business_id = %s AND user_id = %s" in cursor.calls[1][0]


def test_history_rejects_user_from_another_business():
    class Cursor:
        def execute(self, query, params):
            pass

        def fetchone(self):
            return None

    class Connection:
        def cursor(self):
            return Cursor()

    with pytest.raises(HTTPException) as exc:
        routes_agent.history(limit=50, owner=(uuid.uuid4(), uuid.uuid4()), conn=Connection())
    assert exc.value.status_code == 401


def test_model_timeout_returns_a_retryable_error_without_saving(monkeypatch):
    class Cursor:
        def execute(self, query, params):
            assert query.startswith("SELECT 1 FROM users")

        def fetchone(self):
            return (1,)

    class Connection:
        def cursor(self):
            return Cursor()

    def timeout(*args):
        raise httpx.ReadTimeout("model unavailable")

    monkeypatch.setattr(routes_agent, "run_agent", timeout)
    with pytest.raises(HTTPException) as exc:
        routes_agent.ask(routes_agent.Question(question="Question"), (uuid.uuid4(), uuid.uuid4()), Connection())
    assert exc.value.status_code == 503
    assert "try again" in exc.value.detail.lower()


def test_http_question_returns_saved_answer_and_evidence(monkeypatch):
    import datetime as dt
    from app.main import app

    owner = (uuid.uuid4(), uuid.uuid4())
    item_id = uuid.uuid4()

    class Cursor:
        def execute(self, query, params):
            self.query = query
            self.params = params

        def fetchone(self):
            if self.query.startswith("SELECT 1"):
                return (1,)
            assert self.params[:2] == owner
            return (item_id, dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc))

    class Connection:
        committed = False

        def cursor(self):
            return Cursor()

        def commit(self):
            self.committed = True

    connection = Connection()
    result = {"answer": "Sales [E1]", "steps": [{"tool": "sales", "input": {}, "evidence_id": "E1"}],
              "evidence": [{"id": "E1", "label": "Sales", "source": "/analytics/sales", "data": {"total": 5}}]}
    monkeypatch.setattr(routes_agent, "run_agent", lambda question, biz, conn: result)
    app.dependency_overrides[routes_agent.identity] = lambda: owner
    app.dependency_overrides[routes_agent.get_conn] = lambda: connection
    try:
        response = TestClient(app).post("/agent/questions", json={"question": "Sales?"})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["id"] == str(item_id)
    assert response.json()["evidence"] == result["evidence"]
    assert connection.committed
