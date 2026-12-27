"""P2-35 + P2-38: the feedback search tool through the agent's registry, graph and POST /agent/ask.
No network and no embedding model: the model and the embeddings are faked; the SQL (pgvector) is real.
Needs the same PostgreSQL test database as the rest of the suite."""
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

TOOL = "search_relevant_feedback"
LONG = "Delivery was very late and the box was open. " * 10


def fake_embed(texts, model=None):
    return [[1.0] + [0.0] * 383 for _ in texts]


@pytest.fixture(autouse=True)
def no_embedding_model(monkeypatch):
    monkeypatch.setattr("app.loader.embed_texts", fake_embed)
    monkeypatch.setattr("app.semantic_search.embed_texts", fake_embed)


@pytest.fixture()
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def seed_reviews(conn, business_id, marker):
    job = new_job(conn, business_id, "feedback",
                  "Date,Review_Text,Rating\n"
                  "01/10/2026,%s %s,2\n"
                  "02/10/2026,%s prices are too high,1\n" % (marker, LONG.strip(), marker))
    assert process_job(conn, job)["status"] == "completed"


def ids_of(conn, business_id):
    cur = conn.cursor()
    cur.execute("select feedback_id from feedback where business_id = %s", (business_id,))
    return {"feedback:%d" % row[0] for row in cur.fetchall()}


def ask(client, conn, business_id, script, extra=None):
    model = FakeModel(script)
    app.dependency_overrides[get_agent_model] = lambda: model
    r = client.post("/agent/ask", json={"question": "q", **(extra or {})},
                    headers={"Authorization": "Bearer " + make_token(conn, business_id)})
    assert r.status_code == 200, r.text
    return r.json(), model


def test_the_real_tool_is_registered_and_the_stub_is_gone():
    assert TOOL in T.REGISTRY and "search_stub_feedback" not in T.REGISTRY
    assert "business_id" not in T.REGISTRY[TOOL].args_model.model_fields
    declaration = {d["name"]: gemini._declaration(d) for d in T.tool_declarations()}[TOOL]
    assert "business_id" not in json.dumps(declaration)
    assert set(declaration["parameters"]["properties"]) == {"query", "limit"}
    assert declaration["parameters"]["required"] == ["query"]
    for node in _walk(declaration["parameters"]):
        assert not {"additionalProperties", "title", "default", "maxLength", "minLength", "$ref"} & set(node)


def test_search_relevant_feedback_cites_the_rows_it_returned(client, conn, biz):
    seed_reviews(conn, biz, "OURS")
    body, model = ask(client, conn, biz, [call(TOOL, {"query": "delivery"}), answer("ok")])
    assert body["status"] == "completed"
    evidence = body["evidence"]
    assert {e["id"] for e in evidence} == ids_of(conn, biz) == set(body["steps"][0]["evidence_ids"])
    returned = model.seen[1]["messages"][-1]["parts"][0]["functionResponse"]["response"]["data"]
    assert [e["feedback_id"] for e in evidence] == [i["feedback_id"] for i in returned["data"]["items"]]
    assert "answer" not in returned["data"] and "found" not in returned["data"]
    for e in evidence:
        assert e["source"] == "feedback" and e["id"] == "feedback:%d" % e["feedback_id"]
        rating, excerpt = e["text"].split(": ", 1)
        assert rating == "rating %d" % e["rating"] and 0 < len(excerpt) <= 200
        assert "review_text" not in e
    assert any(e["text"].endswith("...") for e in evidence)
    for text in (json.dumps(model.seen[1]["messages"]), json.dumps(body)):
        assert str(biz) not in text and "business_id" not in text


def test_a_blank_query_goes_back_to_the_model(client, conn, biz):
    body, model = ask(client, conn, biz, [call(TOOL, {"query": "   "}), answer("need a topic")])
    assert body["status"] == "completed" and body["evidence"] == []
    assert "search query must not be empty" in body["steps"][0]["result"]
    assert "search query must not be empty" in json.dumps(model.seen[1]["messages"])


@pytest.mark.parametrize("error", [RuntimeError, OSError])
def test_an_embedding_failure_is_a_failed_step_not_a_500(client, conn, biz, monkeypatch, caplog, error):
    def broken(*a, **k):
        raise error("secret-detail")
    monkeypatch.setattr("app.semantic_search.embed_texts", broken)
    logger = logging.getLogger("app.agent")
    logger.addHandler(caplog.handler)
    try:
        body, model = ask(client, conn, biz, [call(TOOL, {"query": "late"}), answer("sorry")])
    finally:
        logger.removeHandler(caplog.handler)
    assert body["status"] == "completed" and body["answer"] == "sorry" and body["evidence"] == []
    assert body["steps"][0]["result"] == '{"error": "tool failed: %s"}' % error.__name__
    for text in (json.dumps(body), json.dumps(model.seen[1]["messages"]), caplog.text):
        assert "secret-detail" not in text
    assert "error=%s" % error.__name__ in caplog.text


def test_only_the_tokens_business_is_searched(client, conn):
    a, b = new_business(conn), new_business(conn)
    seed_reviews(conn, a, "ALPHA")
    seed_reviews(conn, b, "BRAVO")
    search = [call(TOOL, {"query": "delivery", "limit": 50}), answer("done")]
    for mine, theirs, marker, other in ((a, b, "ALPHA", "BRAVO"), (b, a, "BRAVO", "ALPHA")):
        body, model = ask(client, conn, mine, list(search), extra={"business_id": str(theirs)})   # body is ignored
        seen = json.dumps(body) + json.dumps(model.seen[1]["messages"])
        assert marker in seen and other not in seen
        assert {e["id"] for e in body["evidence"]} == ids_of(conn, mine)


def test_the_model_cannot_pass_a_business_id(client, conn):
    a, b = new_business(conn), new_business(conn)
    seed_reviews(conn, b, "BRAVO")
    body, _ = ask(client, conn, a, [call(TOOL, {"query": "delivery", "business_id": str(b)}), answer("no")])
    assert "invalid arguments" in body["steps"][0]["result"] and body["evidence"] == []
