"""Regression test for the pgvector adapter bug (Option A fix, vector-fix task), reworked so it
actually catches it: the pool-path check runs in a SEPARATE Python subprocess, launched fresh
for this test, so no register_vector() call made anywhere in this pytest process (for example
by the `conn`/`biz` fixtures in conftest.py) can leak into it. psycopg2/pgvector's
register_adapter() is process-global, not connection-scoped, so running the check in-process
(the original version of this test) let an earlier register_vector() call mask the bug entirely
-- confirmed by reproducing that exact masking in the regression-and-isolation-report task.
Before the fix this subprocess fails with `psycopg2.ProgrammingError: can't adapt type 'Vector'`;
the fix sends each vector as pgvector's text literal instead, so no adapter registration is
needed anywhere -- this test file, and the subprocess script below, never import pgvector."""
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

SUBPROCESS_SCRIPT = """
import datetime as dt
import hashlib

from app import loader
from app.db import pool_connect, pool_release

conn = pool_connect()
cur = conn.cursor()
biz = job_id = None
try:
    cur.execute(
        "insert into businesses(business_name, date_format) values (%s, 'DD/MM/YYYY') returning business_id",
        ("T-pool-path-subprocess",),
    )
    biz = cur.fetchone()[0]

    row_hash = hashlib.sha256(("pool-path-subprocess-" + str(biz)).encode()).hexdigest()
    cur.execute(
        "insert into ingestion_jobs(business_id, upload_type, file_name, file_hash, status, file_key) "
        "values (%s, 'feedback', 'pool-path-subprocess.csv', %s, 'processing', %s) returning job_id",
        (biz, row_hash, "pool-path-subprocess.csv"),
    )
    job_id = cur.fetchone()[0]
    conn.commit()

    row = dict(
        d=dt.date(2026, 12, 4),
        txt="pool path subprocess regression test review, a realistic sentence",
        rt=5,
        rid=None,
        pn=None,
        sentiment_label="Positive",
        topic_label=None,
        hash=row_hash,
    )
    loader.bulk_load(cur, biz, job_id, "feedback", [row])
    conn.commit()

    cur.execute("select vector_dims(embedding) from feedback where job_id = %s", (job_id,))
    dims = cur.fetchone()[0]
    assert dims == 384, "expected 384 dims, got %r" % (dims,)

    print("POOL_PATH_OK")
finally:
    try:
        if job_id is not None:
            cur.execute("delete from feedback where job_id = %s", (job_id,))
            cur.execute("delete from ingestion_jobs where job_id = %s", (job_id,))
        if biz is not None:
            cur.execute("delete from businesses where business_id = %s", (biz,))
        conn.commit()
    except Exception:
        conn.rollback()
    pool_release(conn)
"""


def test_embedding_hook_persists_through_the_real_connection_pool(database):
    """`database` is only requested to guarantee the test database exists and is migrated
    (the fixture is session-scoped and autouse anyway) -- it never calls register_vector(), so
    requesting it does not contaminate anything. Deliberately NOT requesting `conn` or `biz`:
    those fixtures call register_vector() on their own connection, and because that registration
    is process-global, it would mask the exact bug this test exists to catch."""
    result = subprocess.run(
        [sys.executable, "-c", SUBPROCESS_SCRIPT],
        cwd=str(ROOT),
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0 or "POOL_PATH_OK" not in result.stdout:
        print("subprocess stdout:\n" + result.stdout)
        print("subprocess stderr:\n" + result.stderr)
    assert result.returncode == 0, result.stderr
    assert "POOL_PATH_OK" in result.stdout
