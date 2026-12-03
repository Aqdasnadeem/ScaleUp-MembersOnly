
"""PostgreSQL connection from the standard libpq environment variables (PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE).
No password in code or in the repository (NFR-SEC-03)."""

from typing import Iterator

import psycopg2


def connect():
    return psycopg2.connect()


def get_conn() -> Iterator:
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
