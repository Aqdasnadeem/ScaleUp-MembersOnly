"""P2-41: the whole login path with nothing faked: sign up, log in (app.auth.create_token signs the token) and use it on
business endpoints (app.auth.current_business_id / current_user_id check it). No dependency override and no patched
secret, so a `jwt_secret` that is not callable (as on `main`) would fail here."""
import uuid

from fastapi.testclient import TestClient

from app import auth, config
from app.main import app


def test_login_token_works_on_business_endpoints(database):
    assert callable(config.jwt_secret) and auth.jwt_secret is config.jwt_secret
    client = TestClient(app)
    email, password = "real-%s@example.com" % uuid.uuid4().hex, "test-password-%s" % uuid.uuid4().hex[:8]
    signup = client.post("/auth/signup", json={"email": email, "password": password, "business_name": "Real Login Co"})
    assert signup.status_code == 201, signup.text
    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}

    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["business_id"] == login.json()["business_id"]
    assert client.get("/analytics/sales/kpis", headers=headers).status_code == 200
    assert client.get("/agent/history", headers=headers).json()["items"] == []
    assert client.post("/auth/login", json={"email": email, "password": "wrong-" + password}).status_code == 401
    assert client.get("/admin/overview", headers=headers).status_code == 403
