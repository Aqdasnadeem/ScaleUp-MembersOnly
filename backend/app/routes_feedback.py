"""Business-scoped feedback insights: sentiment split, topic counts and per-topic reviews.
Reads the stored sentiment_label (app/sentiment.py) and topic_label (app/topics.py, P2-32
vocabulary) columns rather than recomputing them live, so these numbers always match what
/analytics/feedback/topics and /analytics/feedback/topics/{topic_label} report (M5 consistency
fix, Option A)."""
import uuid

from fastapi import APIRouter, Depends, Query

from .auth import current_business_id
from .routes_uploads import get_conn

from .api_docs import api
from .api_examples.routes_feedback import FEEDBACK_SUMMARY_EXAMPLE, FEEDBACK_TOPIC_EXAMPLE

router = APIRouter(prefix="/analytics/feedback", tags=["analytics"])


@router.get("/summary", **api("Sentiment and topic summary", FEEDBACK_SUMMARY_EXAMPLE))
def feedback_summary(business_id: uuid.UUID = Depends(current_business_id), conn=Depends(get_conn)):
    """Sentiment split and topic counts, both from the stored columns. A review counts under
    at most one topic (topic_label is a single value, not a list)."""
    cur = conn.cursor()
    cur.execute("SELECT count(*) FROM feedback WHERE business_id = %s", (business_id,))
    total = cur.fetchone()[0]

    cur.execute(
        """SELECT sentiment_label, count(*) FROM feedback
           WHERE business_id = %s AND sentiment_label IS NOT NULL
           GROUP BY sentiment_label""",
        (business_id,),
    )
    sentiment_counts = dict(cur.fetchall())
    sentiment = {
        "positive": sentiment_counts.get("Positive", 0),
        "neutral": sentiment_counts.get("Neutral", 0),
        "negative": sentiment_counts.get("Negative", 0),
    }

    cur.execute(
        """SELECT topic_label, count(*) FROM feedback
           WHERE business_id = %s AND topic_label IS NOT NULL
           GROUP BY topic_label""",
        (business_id,),
    )
    ordered = sorted(cur.fetchall(), key=lambda kv: (-kv[1], kv[0]))
    return {
        "total": total,
        "sentiment": sentiment,
        "topics": [{"topic": t, "count": c} for t, c in ordered],
    }


@router.get("/topic/{topic}", **api("Reviews of one topic (paged)", FEEDBACK_TOPIC_EXAMPLE))
def feedback_by_topic(
    topic: str,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    business_id: uuid.UUID = Depends(current_business_id),
    conn=Depends(get_conn),
):
    """Reviews whose stored topic_label matches, newest first; `total` is the full match count."""
    cur = conn.cursor()
    cur.execute(
        "SELECT count(*) FROM feedback WHERE business_id = %s AND topic_label = %s",
        (business_id, topic),
    )
    total = cur.fetchone()[0]

    cur.execute(
        """SELECT feedback_id, feedback_date, review_text, rating, sentiment_label
           FROM feedback WHERE business_id = %s AND topic_label = %s
           ORDER BY feedback_date DESC, feedback_id DESC
           LIMIT %s OFFSET %s""",
        (business_id, topic, limit, offset),
    )
    items = [
        {
            "feedback_id": fid,
            "feedback_date": fdate.isoformat(),
            "review_text": text,
            "rating": rating,
            "sentiment": sentiment_label.lower() if sentiment_label else None,
        }
        for fid, fdate, text, rating, sentiment_label in cur.fetchall()
    ]
    return {"topic": topic, "total": total, "items": items}
