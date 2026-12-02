"""Business-scoped feedback insights: sentiment split, topic counts and per-topic reviews."""
import uuid

from fastapi import APIRouter, Depends, Query

from .auth import current_business_id
from .feedback_nlp import classify_sentiment, extract_topics
from .routes_uploads import get_conn

router = APIRouter(prefix="/analytics/feedback", tags=["analytics"])


def _load(conn, business_id):
    cur = conn.cursor()
    cur.execute(
        """SELECT feedback_id, feedback_date, review_text, rating
           FROM feedback WHERE business_id = %s
           ORDER BY feedback_date DESC, feedback_id DESC""",
        (business_id,),
    )
    return cur.fetchall()


@router.get("/summary")
def feedback_summary(business_id: uuid.UUID = Depends(current_business_id), conn=Depends(get_conn)):
    """Sentiment split and topic counts. A review can count under several topics."""
    sentiment = {"positive": 0, "neutral": 0, "negative": 0}
    topics: dict[str, int] = {}
    rows = _load(conn, business_id)
    for _id, _date, text, rating in rows:
        sentiment[classify_sentiment(rating, text)] += 1
        for topic in extract_topics(text):
            topics[topic] = topics.get(topic, 0) + 1
    ordered = sorted(topics.items(), key=lambda kv: (-kv[1], kv[0]))
    return {
        "total": len(rows),
        "sentiment": sentiment,
        "topics": [{"topic": t, "count": c} for t, c in ordered],
    }


@router.get("/topics/{topic}")
def feedback_by_topic(
    topic: str,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    business_id: uuid.UUID = Depends(current_business_id),
    conn=Depends(get_conn),
):
    """Reviews tagged with the topic, newest first; `total` is the full match count."""
    matches = [
        {
            "feedback_id": fid,
            "feedback_date": fdate.isoformat(),
            "review_text": text,
            "rating": rating,
            "sentiment": classify_sentiment(rating, text),
        }
        for fid, fdate, text, rating in _load(conn, business_id)
        if topic in extract_topics(text)
    ]
    return {"topic": topic, "total": len(matches), "items": matches[offset:offset + limit]}
