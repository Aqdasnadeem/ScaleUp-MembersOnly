import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import make_token


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture()
def auth(conn, biz):
    return {"Authorization": "Bearer " + make_token(conn, biz)}


def insert_feedback(conn, business_id, topic_label, review_text):
    """Insert a valid ingestion job and its feedback row."""
    cur = conn.cursor()
    job_id = uuid.uuid4()
    unique_hash = uuid.uuid4().hex * 2

    cur.execute(
        """
        INSERT INTO ingestion_jobs (
            job_id, business_id, upload_type, file_name,
            file_hash, status
        )
        VALUES (%s, %s, 'feedback', 'topic-test.csv', %s, 'completed')
        """,
        (job_id, business_id, unique_hash),
    )

    cur.execute(
        """
        INSERT INTO feedback (
            business_id, job_id, feedback_date, review_text,
            rating, review_id, row_hash, sentiment_label, topic_label
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING feedback_id
        """,
        (
            business_id,
            job_id,
            date(2026, 10, 3),
            review_text,
            5,
            "review-" + uuid.uuid4().hex,
            uuid.uuid4().hex * 2,
            "Positive",
            topic_label,
        ),
    )
    feedback_id = cur.fetchone()[0]
    conn.commit()
    return feedback_id


def create_other_business(conn):
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO businesses (business_name, date_format)
        VALUES ('Other topic API business', 'DD/MM/YYYY')
        RETURNING business_id
        """
    )
    other_business_id = cur.fetchone()[0]
    conn.commit()
    return other_business_id


def test_topic_counts_are_returned_for_authenticated_business(conn, biz, client, auth):
    insert_feedback(conn, biz, "Delivery", "Delivery arrived late.")
    insert_feedback(conn, biz, "Delivery", "Shipping was delayed.")
    insert_feedback(conn, biz, "Price", "The price is expensive.")
    insert_feedback(conn, biz, None, "An old unclassified review.")

    response = client.get("/analytics/feedback/topics", headers=auth)

    assert response.status_code == 200
    topics = {
        item["topic_label"]: item["count"]
        for item in response.json()["topics"]
    }

    assert topics["Delivery"] == 2
    assert topics["Price"] == 1
    assert topics["Unclassified"] == 1
    assert topics["Quality"] == 0
    assert topics["Other"] == 0


def test_topic_counts_are_scoped_to_authenticated_business(conn, biz, client, auth):
    other_business_id = create_other_business(conn)

    insert_feedback(conn, biz, "Delivery", "My business delivery review.")
    insert_feedback(
        conn,
        other_business_id,
        "Delivery",
        "Another business delivery review.",
    )

    response = client.get("/analytics/feedback/topics", headers=auth)

    assert response.status_code == 200
    topics = {
        item["topic_label"]: item["count"]
        for item in response.json()["topics"]
    }
    assert topics["Delivery"] == 1


def test_topic_detail_returns_only_matching_business_feedback(conn, biz, client, auth):
    feedback_id = insert_feedback(
        conn,
        biz,
        "Delivery",
        "My delivery arrived late.",
    )
    other_business_id = create_other_business(conn)
    insert_feedback(
        conn,
        other_business_id,
        "Delivery",
        "Another business delivery review.",
    )

    response = client.get(
        "/analytics/feedback/topics/Delivery",
        headers=auth,
    )

    assert response.status_code == 200
    body = response.json()

    assert body["topic_label"] == "Delivery"
    assert body["count"] == 1
    assert len(body["feedback"]) == 1
    assert body["feedback"][0]["feedback_id"] == feedback_id
    assert body["feedback"][0]["review_text"] == "My delivery arrived late."
    assert body["feedback"][0]["feedback_date"] == "2026-10-03"
    assert body["feedback"][0]["sentiment_label"] == "Positive"
    assert body["feedback"][0]["topic_label"] == "Delivery"


def test_unclassified_topic_returns_rows_with_null_topic_label(conn, biz, client, auth):
    feedback_id = insert_feedback(
        conn,
        biz,
        None,
        "Historical feedback without a topic.",
    )

    response = client.get(
        "/analytics/feedback/topics/Unclassified",
        headers=auth,
    )

    assert response.status_code == 200
    body = response.json()

    assert body["topic_label"] == "Unclassified"
    assert body["count"] == 1
    assert body["feedback"][0]["feedback_id"] == feedback_id
    assert body["feedback"][0]["topic_label"] == "Unclassified"


def test_unknown_topic_returns_404(client, auth):
    response = client.get(
        "/analytics/feedback/topics/UnknownTopic",
        headers=auth,
    )

    assert response.status_code == 404


def test_topic_counts_require_authentication(client):
    response = client.get("/analytics/feedback/topics")

    assert response.status_code == 401
