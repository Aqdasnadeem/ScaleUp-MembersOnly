"""P2-31: feedback sentiment is persisted end-to-end through the real ingestion pipeline.
Split out from test_feedback_rules.py (which is pure-unit, no DB) rather than bent to fit it."""
from app.pipeline import process_job
from tests.helpers import new_job


def test_feedback_sentiment_is_persisted_for_all_three_classes(conn, biz):
    text = (
        "Date,Review\n"
        "03/10/2026,I absolutely love this product!\n"
        "03/10/2026,It is a product.\n"
        "03/10/2026,I hate this product. It broke immediately.\n"
    )
    result = process_job(conn, new_job(conn, biz, "feedback", text))
    cur = conn.cursor()
    cur.execute("select review_text, sentiment_label from feedback where business_id=%s", (biz,))
    labels = {review: label for review, label in cur.fetchall()}
    assert result["status"] == "completed" and result["loaded"] == 3
    assert labels == {
        "I absolutely love this product!": "Positive",
        "It is a product.": "Neutral",
        "I hate this product. It broke immediately.": "Negative",
    }


def test_feedback_sentiment_is_scoped_to_its_business(conn, biz):
    cur = conn.cursor()
    cur.execute(
        "insert into businesses(business_name,date_format) values('Other sentiment tenant','DD/MM/YYYY') returning business_id"
    )
    other_biz = cur.fetchone()[0]
    conn.commit()
    text = "Date,Review\n03/10/2026,I love this product!\n"
    process_job(conn, new_job(conn, biz, "feedback", text))
    process_job(conn, new_job(conn, other_biz, "feedback", text))
    cur.execute(
        "select business_id, sentiment_label from feedback where business_id=any(%s)",
        ([biz, other_biz],),
    )
    labels_by_business = {business_id: label for business_id, label in cur.fetchall()}
    assert labels_by_business == {biz: "Positive", other_biz: "Positive"}
