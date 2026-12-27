"""P2-40 integration: POST /agent/ask stores each answered run, and GET /agent/history shows it only to the user who
asked. The model is faked; the database is the same PostgreSQL test database as the rest of the suite."""
import logging
import uuid

import pytest
from fastapi.testclient import TestClient

from app.agent import tools as T
from app.auth import create_token
from app.main import app
from app.routes_agent import get_agent_model
from tests.test_agent_real_tools import new_business
from tests.test_agent_skeleton import FakeModel, StubSalesArgs, answer, call

QUESTION = "How were sales this week?"


@pytest.fixture(autouse=True)
def stub_sales_tool():
    T.register("get_stub_sales", "test stub", StubSalesArgs)(lambda conn, business_id, args: {
        "total_revenue": 125000, "evidence": [{"source": "stub_sales", "id": "stub-sales-1", "text": "Sales"}]})
    yield
    T.unregister("get_stub_sales")


@pytest.fixture()
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def user(conn, business_id):
    """One user with a real token; the same token is reused so the user stays the same across requests."""
    cur = conn.cursor()
    cur.execute("insert into users(business_id, email, password_hash) values (%s, %s, '!test-only') returning user_id",
                (business_id, "h-%s@test.invalid" % uuid.uuid4().hex))
    user_id = cur.fetchone()[0]
    conn.commit()
    return {"Authorization": "Bearer " + create_token(user_id, business_id)}


def ask(client, headers, script, question=QUESTION, extra=None):
    app.dependency_overrides[get_agent_model] = lambda: FakeModel(script)
    r = client.post("/agent/ask", json={"question": question, **(extra or {})}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def history(client, headers):
    r = client.get("/agent/history", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()["items"]


SCRIPT = [call("get_stub_sales"), answer("Sales were 125,000.")]


def test_an_answered_run_is_saved_with_the_four_things(client, conn, biz):
    me = user(conn, biz)
    body = ask(client, me, list(SCRIPT))
    assert set(body) == {"answer", "steps", "evidence", "status"}                  # response shape unchanged
    [run] = history(client, me)
    assert run["question"] == QUESTION and run["answer"] == body["answer"]
    assert run["tool_calls"] == body["steps"] and run["evidence"] == body["evidence"]
    assert run["tool_calls"][0]["tool"] == "get_stub_sales" and run["tool_calls"][0]["evidence_ids"] == ["stub-sales-1"]
    detail = client.get("/agent/history/%s" % run["run_id"], headers=me)
    assert detail.status_code == 200 and detail.json() == run


def test_a_max_steps_run_with_an_answer_is_saved(client, conn, biz):
    me = user(conn, biz)
    body = ask(client, me, [call("get_stub_sales")] * 30)
    assert body["status"] == "max_steps"
    [run] = history(client, me)
    assert run["answer"] == body["answer"]


def test_another_user_of_the_same_business_sees_nothing(client, conn, biz):
    first, second = user(conn, biz), user(conn, biz)
    ask(client, first, list(SCRIPT))
    run_id = history(client, first)[0]["run_id"]
    assert history(client, second) == []
    assert client.get("/agent/history/%s" % run_id, headers=second).status_code == 404


def test_another_business_sees_nothing_and_the_body_cannot_choose_the_owner(client, conn):
    a, b = new_business(conn), new_business(conn)
    mine, theirs = user(conn, a), user(conn, b)
    ask(client, mine, list(SCRIPT), extra={"business_id": str(b), "user_id": str(uuid.uuid4())})
    [run] = history(client, mine)
    assert history(client, theirs) == []
    assert client.get("/agent/history/%s" % run["run_id"], headers=theirs).status_code == 404


@pytest.mark.parametrize("error", [RuntimeError, ValueError])
def test_a_failed_save_still_returns_the_answer(client, conn, biz, monkeypatch, caplog, error):
    def broken(*a, **k):
        raise error("secret-detail")
    monkeypatch.setattr("app.routes_agent.save_agent_run", broken)
    me = user(conn, biz)
    logger = logging.getLogger("app.agent")
    logger.addHandler(caplog.handler)
    try:
        body = ask(client, me, list(SCRIPT), question="a private question")
    finally:
        logger.removeHandler(caplog.handler)
    assert body["status"] == "completed" and body["answer"] == "Sales were 125,000."
    assert "agent history save failed" in caplog.text and error.__name__ in caplog.text
    for secret in ("secret-detail", "a private question", "125,000"):
        assert secret not in caplog.text
    assert history(client, me) == []


def test_a_real_database_error_on_save_is_rolled_back(client, conn, biz):
    me = user(conn, biz)
    body = ask(client, me, [answer("bad \u0000 byte")])                           # jsonb/text refuse a NUL character
    assert body["status"] == "completed"
    assert history(client, me) == []
    ask(client, me, list(SCRIPT))                                                 # the pooled connection still works
    assert len(history(client, me)) == 1


def test_a_failed_run_is_not_saved(client, conn, biz):
    class Broken:
        def next_turn(self, *a, **k):
            raise RuntimeError("model down")

    me = user(conn, biz)
    app.dependency_overrides[get_agent_model] = Broken
    r = client.post("/agent/ask", json={"question": QUESTION}, headers=me)
    assert r.status_code == 200 and r.json()["status"] == "failed"
    assert history(client, me) == []
