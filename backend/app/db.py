"""PostgreSQL connection from the standard libpq environment variables (PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE).
No password in code or in the repository (NFR-SEC-03)."""
<<<<<<< HEAD
from typing import Iterator

=======
>>>>>>> main
import psycopg2
import psycopg2.extras

psycopg2.extras.register_uuid()          # uuid.UUID values go in and come out as UUID objects

def connect():
    return psycopg2.connect()

<<<<<<< HEAD
def get_conn() -> Iterator:
=======
def get_conn():
    """get_conn: request connection helper, used by the auth routes."""
>>>>>>> main
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
