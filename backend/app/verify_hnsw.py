"""Print the actual execution plan for the production semantic search query."""
import argparse
import logging
import uuid

from .db import connect
from .semantic_search import explain_feedback_search

INDEX_NAME = "idx_feedback_embedding_hnsw"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("business_id", type=uuid.UUID)
    parser.add_argument("query", help="search text to embed")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    conn = connect()
    try:
        plan = explain_feedback_search(
            conn, args.business_id, args.query, limit=args.limit
        )
    finally:
        conn.close()

    output = "\n".join(plan)
    print(output)
    index_used = INDEX_NAME in output
    print("HNSW index selected: %s" % ("yes" if index_used else "no"))
    if not index_used:
        logging.error(
            "The planner did not select the HNSW index. A small or highly selective "
            "dataset may favor a sequential scan; verify with representative data."
        )
        return 1
    logging.info("The semantic search query used %s", INDEX_NAME)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
