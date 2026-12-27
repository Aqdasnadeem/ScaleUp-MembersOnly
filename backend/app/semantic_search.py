"""Business-scoped cosine similarity search over feedback embeddings."""
import logging
from typing import Any

import psycopg2

from .embeddings import embed_texts, vector_literal

MAX_SEARCH_LIMIT = 50
ITERATIVE_SCAN_SQL = "SET LOCAL hnsw.iterative_scan = strict_order"
logger = logging.getLogger(__name__)

SEARCH_SQL = """
SELECT feedback_id, feedback_date, review_text, rating,
       embedding <=> %s::vector AS distance
FROM feedback
WHERE business_id = %s
  AND embedding IS NOT NULL
ORDER BY embedding <=> %s::vector
LIMIT %s
"""


def _enable_iterative_scan(conn, cursor) -> None:
    """The HNSW index filters by business_id AFTER searching, so a small tenant could get fewer than LIMIT rows.
    pgvector >= 0.8.0 can keep scanning until the limit is filled. SET LOCAL lasts until the end of the current
    transaction. The savepoint means a server that refuses the setting still runs the search, as before."""
    if getattr(conn, "autocommit", False) is True:      # no transaction for SET LOCAL or a savepoint to live in
        return
    try:
        cursor.execute("SAVEPOINT hnsw_scan; " + ITERATIVE_SCAN_SQL + "; RELEASE SAVEPOINT hnsw_scan", None)
    except psycopg2.Error as exc:
        cursor.execute("ROLLBACK TO SAVEPOINT hnsw_scan; RELEASE SAVEPOINT hnsw_scan", None)
        logger.warning("hnsw.iterative_scan not available, searching without it: %s", type(exc).__name__)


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
        _enable_iterative_scan(conn, cursor)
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
        _enable_iterative_scan(conn, cursor)
        cursor.execute("EXPLAIN (ANALYZE, BUFFERS) " + SEARCH_SQL, parameters)
        return [row[0] for row in cursor.fetchall()]
    finally:
        cursor.close()
