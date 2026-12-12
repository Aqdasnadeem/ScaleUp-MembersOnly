from fastapi.testclient import TestClient

from app.main import app
from app.pipeline import process_job
from tests.conftest import make_token
from tests.helpers import new_job


def test_feedback_summary_and_topic_rows_use_business_data(conn, biz):
    csv = (
        "Date,Review,Rating\n"
        "01/10/2026,Great delivery,5\n"
        "02/10/2026,Late delivery,1\n"
        "03/10/2026,Just okay,3\n"
    )
    process_job(conn, new_job(conn, biz, "feedback", csv))
    client = TestClient(app)
    headers = {"Authorization": "Bearer " + make_token(conn, biz)}

    # Stored sentiment_label (app/sentiment.py, VADER) and topic_label (app/topics.py, P2-32
    # keyword vocabulary) for these three reviews: "Great delivery" -> Positive/Delivery,
    # "Late delivery" -> Neutral/Delivery, "Just okay" -> Positive/Other.
    summary = client.get("/analytics/feedback/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json() == {
        "total": 3,
        "sentiment": {"positive": 2, "neutral": 1, "negative": 0},
        "topics": [
            {"topic": "Delivery", "count": 2},
            {"topic": "Other", "count": 1},
        ],
    }

    rows = client.get(
        "/analytics/feedback/topic/Delivery?limit=1&offset=1",
        headers=headers,
    )
    assert rows.status_code == 200
    payload = rows.json()
    assert payload["topic"] == "Delivery"
    assert payload["total"] == 2
    assert len(payload["items"]) == 1
    assert payload["items"][0]["review_text"] == "Great delivery"
    assert payload["items"][0]["sentiment"] == "positive"


def test_empty_feedback_returns_zero_counts_and_empty_topics(conn, biz):
    client = TestClient(app)
    headers = {"Authorization": "Bearer " + make_token(conn, biz)}

    response = client.get("/analytics/feedback/summary", headers=headers)

    assert response.status_code == 200
    assert response.json() == {
        "total": 0,
        "sentiment": {"positive": 0, "neutral": 0, "negative": 0},
        "topics": [],
    }
