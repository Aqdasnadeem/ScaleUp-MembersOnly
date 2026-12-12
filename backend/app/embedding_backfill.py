"""Resumable, batched embedding backfill for existing feedback rows."""
import argparse
import logging

from psycopg2.extras import execute_values

from .db import connect
from .embeddings import EMBEDDING_DIMENSION, PERSIST_BATCH_SIZE, embed_texts, vector_literal

DEFAULT_BATCH_SIZE = PERSIST_BATCH_SIZE
logger = logging.getLogger(__name__)


class BackfillIncompleteError(RuntimeError):
    """Some missing embeddings were unavailable to this backfill run."""


def _positive_int(value):
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def backfill_feedback_embeddings(conn, batch_size=DEFAULT_BATCH_SIZE, embedder=embed_texts):
    """Embed NULL rows in committed batches so interruption is safe to resume."""
    if not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError("batch_size must be a positive integer")

    processed = 0
    batch_number = 0
    while True:
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """SELECT feedback_id, review_text
                       FROM feedback
                       WHERE embedding IS NULL
                       ORDER BY feedback_id
                       LIMIT %s
                       FOR UPDATE SKIP LOCKED""",
                    (batch_size,),
                )
                rows = cursor.fetchall()

            if not rows:
                conn.commit()
                with conn.cursor() as cursor:
                    cursor.execute(
                        "SELECT count(*) FROM feedback WHERE embedding IS NULL"
                    )
                    remaining = cursor.fetchone()[0]
                conn.commit()
                if remaining:
                    raise BackfillIncompleteError(
                        "%d feedback rows still have NULL embeddings; they may be "
                        "locked by another backfill. Rerun after it finishes."
                        % remaining
                    )
                logger.info("Embedding backfill complete: %d rows embedded", processed)
                return processed

            for feedback_id, review_text in rows:
                if not isinstance(review_text, str) or not review_text.strip():
                    raise ValueError(
                        "feedback_id %s has empty review_text; clean or remove the "
                        "invalid row before continuing" % feedback_id
                    )

            vectors = embedder([row[1] for row in rows])
            if len(vectors) != len(rows):
                raise RuntimeError("embedding model returned an unexpected vector count")
            for index, vector in enumerate(vectors):
                if len(vector) != EMBEDDING_DIMENSION:
                    raise RuntimeError(
                        "embedding %d has dimension %d; expected %d"
                        % (index, len(vector), EMBEDDING_DIMENSION)
                    )

            updates = [
                (feedback_id, vector_literal(vector))
                for (feedback_id, _), vector in zip(rows, vectors)
            ]
            with conn.cursor() as cursor:
                execute_values(
                    cursor,
                    """UPDATE feedback AS feedback_row
                       SET embedding = incoming.embedding
                       FROM (VALUES %s) AS incoming(feedback_id, embedding)
                       WHERE feedback_row.feedback_id = incoming.feedback_id
                         AND feedback_row.embedding IS NULL""",
                    updates,
                    template="(%s, %s::vector)",
                    page_size=len(updates),
                )
                if cursor.rowcount != len(rows):
                    raise RuntimeError(
                        "updated %d of %d locked feedback rows"
                        % (cursor.rowcount, len(rows))
                    )
            conn.commit()
            processed += len(rows)
            batch_number += 1
            logger.info(
                "Embedding backfill batch %d committed: %d rows (total %d)",
                batch_number,
                len(rows),
                processed,
            )
        except Exception:
            conn.rollback()
            raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--batch-size",
        type=_positive_int,
        default=DEFAULT_BATCH_SIZE,
        help="number of feedback rows per committed batch (default: %(default)s)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    conn = connect()
    try:
        backfill_feedback_embeddings(conn, batch_size=args.batch_size)
    except Exception:
        logger.exception("Feedback embedding backfill failed")
        return 1
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
