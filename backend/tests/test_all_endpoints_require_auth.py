"""P2-41 (FR-API-02): every endpoint needs a login, except the ones named in PUBLIC below.

The list of endpoints is read from the app itself, so a new route without auth fails here until someone either
protects it or adds it to PUBLIC on purpose."""
import re

import jwt
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.main import app

PUBLIC = {
    ("POST", "/auth/signup"),      # creates the account; there is no token yet
    ("POST", "/auth/login"),       # hands out the token
}
# FastAPI's own documentation pages (not part of the API itself)
PUBLIC_PAGES = {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}

UUID = "00000000-0000-0000-0000-000000000001"
VALUES = {"business_id": UUID, "user_id": UUID, "job_id": UUID, "run_id": UUID, "anomaly_id": "1", "product_id": "1",
          "upload_type": "sales", "category": "rent", "topic": "delivery", "topic_label": "delivery"}


def walk(routes):
    for route in routes:
        if hasattr(route, "original_router"):          # how this FastAPI version keeps include_router()
            yield from walk(route.original_router.routes)
        else:
            yield route


ROUTES = list(walk(app.routes))
ENDPOINTS = sorted({(method, r.path) for r in ROUTES if isinstance(r, APIRoute) for method in r.methods})
PROTECTED = [e for e in ENDPOINTS if e not in PUBLIC]


def concrete(path):
    return re.sub(r"\{(\w+)\}", lambda m: VALUES.get(m.group(1), "1"), path)


def test_the_route_list_is_complete():
    documented = {(m.upper(), p) for p, operations in app.openapi()["paths"].items() for m in operations}
    assert documented == set(ENDPOINTS)                              # nothing hidden from /docs, nothing missed here
    assert {r.path for r in ROUTES if not isinstance(r, APIRoute)} == PUBLIC_PAGES
    assert PUBLIC <= set(ENDPOINTS)


@pytest.mark.parametrize("method,path", PROTECTED, ids=["%s %s" % e for e in PROTECTED])
@pytest.mark.parametrize("header", ["none", "forged"])
def test_endpoint_refuses_a_request_without_a_valid_token(database, method, path, header):
    headers = {}
    if header == "forged":
        claims = {"sub": UUID, "business_id": UUID, "role": "super_admin"}
        headers["Authorization"] = "Bearer " + jwt.encode(claims, "not-the-server-secret-0123456789abcdef", algorithm="HS256")
    response = TestClient(app).request(method, concrete(path), headers=headers)
    assert response.status_code in (401, 403), response.text
