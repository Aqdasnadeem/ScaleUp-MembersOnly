"""HNSW iterative scan is switched on for the search, and a server without it still searches."""
import datetime as dt

import psycopg2
import pytest

from app import semantic_search

ROW = (1, dt.date(2026, 10, 1), "late", 2, 0.25)
BASIS = [1.0] + [0.0] * 383


@pytest.fixture(autouse=True)
def fake_embedding(monkeypatch):
    monkeypatch.setattr(semantic_search, "embed_texts", lambda _: [BASIS])


class Cursor:
    def __init__(self, refuse):
        self.refuse, self.executed = refuse, []

    def execute(self, query, params=None):
        self.executed.append(query)
        if self.refuse and "SET LOCAL" in query:
            raise psycopg2.ProgrammingError('unrecognized configuration parameter "hnsw.iterative_scan"')

    def fetchall(self):
        return [ROW]

    def close(self):
        pass


class Connection:
    def __init__(self, refuse=False, autocommit=False):
        self.autocommit, self.made = autocommit, Cursor(refuse)

    def cursor(self):
        return self.made


def test_setting_is_applied_before_the_search():
    conn = Connection()
    semantic_search.search_feedback(conn, "tenant", "late")
    assert "SET LOCAL hnsw.iterative_scan = strict_order" in conn.made.executed[0]
    assert conn.made.executed[1] == semantic_search.SEARCH_SQL


def test_search_still_works_when_the_setting_fails(caplog):
    conn = Connection(refuse=True)
    result = semantic_search.search_feedback(conn, "tenant", "late")
    assert [r["review_text"] for r in result] == ["late"]
    assert conn.made.executed[1].startswith("ROLLBACK TO SAVEPOINT hnsw_scan")
    assert conn.made.executed[-1] == semantic_search.SEARCH_SQL
    assert "searching without it: ProgrammingError" in caplog.text


def test_autocommit_connection_searches_without_a_savepoint():
    conn = Connection(autocommit=True)
    semantic_search.search_feedback(conn, "tenant", "late")
    assert conn.made.executed == [semantic_search.SEARCH_SQL]


def _setting(conn):
    cur = conn.cursor()
    cur.execute("select current_setting('hnsw.iterative_scan', true)")
    return cur.fetchone()[0]


def test_real_database_setting_lasts_only_for_the_transaction(conn, biz):
    semantic_search.search_feedback(conn, biz, "late")
    assert _setting(conn) == "strict_order"
    conn.rollback()
    assert _setting(conn) != "strict_order"


def test_real_database_refusal_leaves_the_transaction_usable(conn, biz, monkeypatch):
    """A real server error inside the transaction must not abort it."""
    cur = conn.cursor()
    cur.execute("insert into businesses(business_name) values ('kept') returning business_id")
    kept = cur.fetchone()[0]
    monkeypatch.setattr(semantic_search, "ITERATIVE_SCAN_SQL", "SET LOCAL hnsw.iterative_scan = no_such_value")
    assert semantic_search.search_feedback(conn, biz, "late") == []
    cur.execute("select count(*) from businesses where business_id=%s", (kept,))
    assert cur.fetchone()[0] == 1                      # earlier work of the transaction is still there
