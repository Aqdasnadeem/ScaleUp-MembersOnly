"""P2-40: Agent history is private to the authenticated user."""

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg2.extras import register_uuid

register_uuid()

from app.auth import create_token
from app.routes_uploads import get_conn
from app.routes_agent_history import router


@pytest.fixture
def client(conn):
    test_app = FastAPI()
    test_app.include_router(router)

    def override_get_conn():
        yield conn

    test_app.dependency_overrides[get_conn] = override_get_conn

    with TestClient(test_app) as test_client:
        yield test_client


def create_user(conn, business_id):
    user_id = uuid.uuid4()
    email = f"{user_id.hex}@example.com"

    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO users (user_id, business_id, email, password_hash)
        VALUES (%s, %s, %s, %s)
        """,
        (user_id, business_id, email, "!test-only"),
    )
    conn.commit()

    return user_id


def auth_headers(user_id, business_id):
    token = create_token(user_id, business_id)
    return {"Authorization": f"Bearer {token}"}


def test_save_and_get_agent_history(client, conn, biz):
    user_id = create_user(conn, biz)
    headers = auth_headers(user_id, biz)

    payload = {
        "question": "Why are sales down?",
        "tool_calls": [{"tool": "sales_summary", "input": {"days": 30}}],
        "evidence": [{"source": "sales", "total": 120}],
        "answer": "Sales decreased compared with the previous period.",
    }

    saved = client.post("/agent/history", json=payload, headers=headers)

    assert saved.status_code == 200
    saved_data = saved.json()
    assert saved_data["question"] == payload["question"]
    assert saved_data["tool_calls"] == payload["tool_calls"]
    assert saved_data["evidence"] == payload["evidence"]
    assert saved_data["answer"] == payload["answer"]

    run_id = saved_data["run_id"]

    history = client.get("/agent/history", headers=headers)
    assert history.status_code == 200
    assert len(history.json()["items"]) == 1
    assert history.json()["items"][0]["run_id"] == run_id

    detail = client.get(f"/agent/history/{run_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["answer"] == payload["answer"]


def test_user_cannot_see_another_users_history(client, conn, biz):
    user_one = create_user(conn, biz)
    user_two = create_user(conn, biz)

    headers_one = auth_headers(user_one, biz)
    headers_two = auth_headers(user_two, biz)

    saved = client.post(
        "/agent/history",
        json={
            "question": "Private question",
            "tool_calls": [],
            "evidence": [],
            "answer": "Private answer",
        },
        headers=headers_one,
    )
    assert saved.status_code == 200

    other_history = client.get("/agent/history", headers=headers_two)
    assert other_history.status_code == 200
    assert other_history.json()["items"] == []

    run_id = saved.json()["run_id"]
    other_detail = client.get(
        f"/agent/history/{run_id}",
        headers=headers_two,
    )
    assert other_detail.status_code == 404


def test_history_requires_authentication(client):
    assert client.get("/agent/history").status_code == 401
    assert client.post(
        "/agent/history",
        json={"question": "Q", "answer": "A"},
    ).status_code == 401


def test_invalid_history_payload_returns_422(client, conn, biz):
    user_id = create_user(conn, biz)
    headers = auth_headers(user_id, biz)

    response = client.post(
        "/agent/history",
        json={"question": "", "answer": "A"},
        headers=headers,
    )
    assert response.status_code == 422


def test_user_cannot_access_another_business_history(client, conn, biz):
    user_one = create_user(conn, biz)

    other_business = uuid.uuid4()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO businesses (business_id, business_name)
        VALUES (%s, %s)
        """,
        (other_business, "Other test business"),
    )
    conn.commit()

    other_user = create_user(conn, other_business)

    saved = client.post(
        "/agent/history",
        json={
            "question": "Business one question",
            "tool_calls": [],
            "evidence": [],
            "answer": "Business one answer",
        },
        headers=auth_headers(user_one, biz),
    )
    assert saved.status_code == 200

    response = client.get(
        "/agent/history",
        headers=auth_headers(other_user, other_business),
    )
    assert response.status_code == 200
    assert response.json()["items"] == []
