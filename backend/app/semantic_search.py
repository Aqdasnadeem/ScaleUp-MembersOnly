"""Business-scoped cosine similarity search over feedback embeddings."""
from typing import Any

from .embeddings import embed_texts, vector_literal

MAX_SEARCH_LIMIT = 50

SEARCH_SQL = """
SELECT feedback_id, feedback_date, review_text, rating,
       embedding <=> %s::vector AS distance
FROM feedback
WHERE business_id = %s
  AND embedding IS NOT NULL
ORDER BY embedding <=> %s::vector
LIMIT %s
"""


def _vector_parameter(values: list[float]):
    return vector_literal(values)


def _search_parameters(business_id: Any, query: str, limit: int):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("search query must not be empty")
    if not isinstance(limit, int) or not 1 <= limit <= MAX_SEARCH_LIMIT:
        raise ValueError("limit must be between 1 and %d" % MAX_SEARCH_LIMIT)
    vector = _vector_parameter(embed_texts([query])[0])
    return vector, business_id, vector, limit


def _result(row):
    feedback_id, feedback_date, review_text, rating, distance = row
    distance = float(distance)
    return {
        "feedback_id": feedback_id,
        "feedback_date": feedback_date.isoformat(),
        "review_text": review_text,
        "rating": rating,
        "distance": distance,
        "similarity": 1.0 - distance,
    }


def search_feedback(conn, business_id: Any, query: str, limit: int = 10):
    """Return nearest feedback rows; the tenant identifier is always supplied separately."""
    parameters = _search_parameters(business_id, query, limit)
    cursor = conn.cursor()
    try:
        cursor.execute(SEARCH_SQL, parameters)
        return [_result(row) for row in cursor.fetchall()]
    finally:
        cursor.close()


def explain_feedback_search(
    conn, business_id: Any, query: str, limit: int = 10
) -> list[str]:
    """Run the exact search query with EXPLAIN ANALYZE and return the planner output."""
    parameters = _search_parameters(business_id, query, limit)
    cursor = conn.cursor()
    try:
        cursor.execute("EXPLAIN (ANALYZE, BUFFERS) " + SEARCH_SQL, parameters)
        return [row[0] for row in cursor.fetchall()]
    finally:
        cursor.close()
