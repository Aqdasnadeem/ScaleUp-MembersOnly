"""P2-41: the two anomaly endpoints that had no successful request in the suite: POST /anomalies/run and
GET /anomalies/{anomaly_id}. (Refusal without a token is covered in test_all_endpoints_require_auth.py.)"""
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import make_token
from tests.test_anomalies import add_sales_history


def test_run_detection_then_read_one_anomaly(conn, biz):
    add_sales_history(conn, biz, days=14)                     # 14 quiet days, then one big sale
    client = TestClient(app)
    headers = {"Authorization": "Bearer " + make_token(conn, biz)}

    run = client.post("/anomalies/run", headers=headers)
    assert run.status_code == 200, run.text
    assert run.json() == {"status": "completed", "sales": 1, "inventory": 0, "expense": 0, "total": 1}

    listed = client.get("/anomalies", headers=headers).json()["anomalies"]
    one = client.get("/anomalies/%d" % listed[0]["anomaly_id"], headers=headers)
    assert one.status_code == 200, one.text
    assert one.json() == listed[0] and one.json()["type"] == "sales" and float(one.json()["observed_value"]) == 1000
