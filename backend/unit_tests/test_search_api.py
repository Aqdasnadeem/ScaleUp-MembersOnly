import os
import uuid

import jwt
from fastapi.testclient import TestClient

from app.auth import current_business_id
from app.routes_uploads import get_conn
from app.main import app


def _test_token(business_id, role="business_user"):
    """Build the JWT by hand with the same claims current_business_id reads (sub, business_id,
    role), using the test JWT secret already set in the environment -- no DB involved, unlike
    tests.conftest.make_token (which mints a real users row)."""
    claims = {"sub": str(uuid.uuid4()), "business_id": str(business_id), "role": role}
    return jwt.encode(claims, os.environ["JWT_SECRET"], algorithm="HS256")


def test_search_endpoint_uses_authenticated_business_not_request_business(
    monkeypatch,
):
    business_id = uuid.UUID("00000000-0000-0000-0000-000000000001")
    captured = {}

    def fake_search(connection, selected_business_id, query, limit):
        captured.update(
            connection=connection,
            business_id=selected_business_id,
            query=query,
            limit=limit,
        )
        return []

    sentinel_connection = object()
    monkeypatch.setattr("app.routes_embedding_search.search_feedback", fake_search)
    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_conn] = lambda: sentinel_connection
    # Our target's current_business_id (unlike P2-33's own DB-free version) looks up a real
    # users/businesses row. This is a unit test for the route, not for current_business_id's own
    # DB check (that's covered elsewhere), so it's overridden the same way get_conn already is
    # above -- test-only, no production code or conftest.py touched.
    app.dependency_overrides[current_business_id] = lambda: business_id
    try:
        response = TestClient(app).post(
            "/analytics/feedback/search",
            headers={"Authorization": "Bearer " + _test_token(business_id)},
            json={
                "query": "customer experience",
                "limit": 4,
                "business_id": "00000000-0000-0000-0000-000000000099",
            },
        )
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)

    assert response.status_code == 200 and response.json() == {"items": []}
    assert captured == {
        "connection": sentinel_connection,
        "business_id": business_id,
        "query": "customer experience",
        "limit": 4,
    }
