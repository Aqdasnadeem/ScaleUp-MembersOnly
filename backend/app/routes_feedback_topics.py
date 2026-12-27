"""P2-32: business-scoped feedback topic analytics."""

import uuid

from fastapi import APIRouter, Depends, HTTPException

from .auth import current_business_id
from .routes_uploads import get_conn
from .topics import TOPIC_LABELS, UNCLASSIFIED_LABEL

from .api_docs import api
from .api_examples.routes_feedback_topics import TOPIC_COUNTS_EXAMPLE, TOPIC_ROWS_EXAMPLE

router = APIRouter(prefix="/analytics/feedback", tags=["feedback analytics"])


@router.get("/topics", **api("Review counts per topic", TOPIC_COUNTS_EXAMPLE))
def feedback_topic_counts(
    business_id: uuid.UUID = Depends(current_business_id),
    conn=Depends(get_conn),
):
    """Return topic counts for the authenticated business."""
    cursor = conn.cursor()
    cursor.execute(
        """SELECT topic_label, COUNT(*)
           FROM feedback
           WHERE business_id = %s
           GROUP BY topic_label""",
        (business_id,),
    )
    found = dict(cursor.fetchall())

    topics = [
        {"topic_label": label, "count": int(found.get(label, 0))}
        for label in TOPIC_LABELS
    ]

    unclassified_count = int(found.get(None, 0))
    if unclassified_count:
        topics.append({
            "topic_label": UNCLASSIFIED_LABEL,
            "count": unclassified_count,
        })

    return {"topics": topics}


@router.get("/topics/{topic_label}", **api("All reviews of one topic", TOPIC_ROWS_EXAMPLE, errors=(401, 403, 404)))
def feedback_rows_by_topic(
    topic_label: str,
    business_id: uuid.UUID = Depends(current_business_id),
    conn=Depends(get_conn),
):
    """Return feedback rows for one topic and the authenticated business."""
    if topic_label not in TOPIC_LABELS and topic_label != UNCLASSIFIED_LABEL:
        raise HTTPException(status_code=404, detail="feedback topic not found")

    cursor = conn.cursor()

    if topic_label == UNCLASSIFIED_LABEL:
        cursor.execute(
            """SELECT feedback_id, feedback_date, review_text, rating,
                      review_id, sentiment_label, topic_label
               FROM feedback
               WHERE business_id = %s AND topic_label IS NULL
               ORDER BY feedback_date DESC, feedback_id DESC""",
            (business_id,),
        )
    else:
        cursor.execute(
            """SELECT feedback_id, feedback_date, review_text, rating,
                      review_id, sentiment_label, topic_label
               FROM feedback
               WHERE business_id = %s AND topic_label = %s
               ORDER BY feedback_date DESC, feedback_id DESC""",
            (business_id, topic_label),
        )

    rows = []
    for row in cursor.fetchall():
        feedback_id, feedback_date, review_text, rating, review_id, sentiment_label, stored_topic = row
        rows.append({
            "feedback_id": feedback_id,
            "feedback_date": feedback_date.isoformat(),
            "review_text": review_text,
            "rating": rating,
            "review_id": review_id,
            "sentiment_label": sentiment_label,
            "topic_label": stored_topic or UNCLASSIFIED_LABEL,
        })

    return {
        "topic_label": topic_label,
        "count": len(rows),
        "feedback": rows,
    }
