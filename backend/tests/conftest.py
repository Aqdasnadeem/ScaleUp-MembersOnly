
"""Test setup. Needs PostgreSQL and the libpq variables PGHOST, PGPORT, PGUSER, PGPASSWORD.
Creates a uniquely named disposable database from the migrations in ../db and drops only that database."""

import os
import sys
import uuid
import pathlib

import pytest
import psycopg2


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app.db  # noqa: E402,F401

# A test-only key prevents the suite from inheriting a caller-provided secret.
os.environ["JWT_SECRET"] = "7f5a1d9c3e8b6a2f4d0c9b7e1a5f3d8c"

TEST_DB = "scaleup_backend_test_" + uuid.uuid4().hex
MIGRATIONS = ROOT.parent / "db"

UP = [
    "001_create_core_tables.up.sql",
    "002_create_data_tables.up.sql",
    "003_create_indexes.up.sql",
    "004_constraints.up.sql",
    "005_add_feedback_sentiment.up.sql",
    "006_add_feedback_topic.up.sql",
]


@pytest.fixture(scope="session", autouse=True)
def database(tmp_path_factory):
    os.environ.pop("PGDATABASE", None)

    admin = psycopg2.connect(dbname="postgres")
    admin.autocommit = True

    try:
        admin.cursor().execute("create database " + TEST_DB)
    finally:
        admin.close()

    try:
        conn = psycopg2.connect(dbname=TEST_DB)
        conn.autocommit = True

        try:
            for migration in UP:
                sql = (MIGRATIONS / migration).read_text(encoding="utf-8")
                conn.cursor().execute(sql)
        finally:
            conn.close()

        os.environ["PGDATABASE"] = TEST_DB
        os.environ["UPLOAD_DIR"] = str(
            tmp_path_factory.mktemp("uploads")
        )

        from app import config
        config.UPLOAD_DIR = os.environ["UPLOAD_DIR"]

        yield

    finally:
        os.environ.pop("PGDATABASE", None)

        admin = psycopg2.connect(dbname="postgres")
        admin.autocommit = True

        try:
            admin.cursor().execute(
                "drop database " + TEST_DB + " with (force)"
            )
        finally:
            admin.close()


@pytest.fixture()
def conn(database):
    connection = psycopg2.connect(dbname=TEST_DB)
    try:
        yield connection
    finally:
        connection.close()


@pytest.fixture()
def biz(conn):
    """A fresh business per test, so tests never see each other's rows."""
    try:
        cur = conn.cursor()
        cur.execute(
            """
            insert into businesses(business_name, date_format)
            values(%s, 'DD/MM/YYYY')
            returning business_id
            """,
            ("T-" + uuid.uuid4().hex[:8],),
        )
        business_id = cur.fetchone()[0]
        conn.commit()
        return business_id
    except Exception:
        conn.rollback()
        return uuid.uuid4()


def make_token(business_id):
    import jwt

    return jwt.encode(
        {
            "business_id": str(business_id),
            "sub": "test-user",
        },
        os.environ["JWT_SECRET"],
        algorithm="HS256",
    )
