import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app import config, loader, worker
from app.embedding_backfill import backfill_feedback_embeddings
from app.routes_uploads import get_conn
from app.main import app
from app.pipeline import process_job
from app.semantic_search import explain_feedback_search, search_feedback
from tests.conftest import make_token
from tests.helpers import new_job

DIMENSION = 384


def _basis(index=0, sign=1.0):
    values = [0.0] * DIMENSION
    values[index] = sign
    return values


def _vector(values):
    from pgvector import Vector

    return Vector(values)


def _insert_feedback(conn, business_id, job_id, text, row_hash, vector=None):
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO feedback
             (business_id, job_id, feedback_date, review_text, row_hash, embedding)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (
            business_id,
            job_id,
            dt.date(2026, 9, 3),
            text,
            row_hash,
            _vector(vector) if vector is not None else None,
        ),
    )


def test_migration_adds_vector_column_and_matching_hnsw_index(conn):
    cursor = conn.cursor()
    cursor.execute(
        """SELECT udt_name
           FROM information_schema.columns
           WHERE table_name='feedback' AND column_name='embedding'"""
    )
    assert cursor.fetchone() == ("vector",)
    cursor.execute(
        "SELECT indexdef FROM pg_indexes WHERE indexname='idx_feedback_embedding_hnsw'"
    )
    index_definition = cursor.fetchone()[0].lower()
    assert "using hnsw" in index_definition
    assert "vector_cosine_ops" in index_definition


def test_ingestion_persists_embeddings_and_duplicate_rows_skip_model(conn, biz, monkeypatch):
    calls = []

    def fake_embed(texts):
        calls.append(list(texts))
        return [_basis() for _ in texts]

    monkeypatch.setattr(loader, "embed_texts", fake_embed)
    today = config.today_local().strftime("%d/%m/%Y")
    text = "Date,Review\n%s,The service was helpful\n" % today

    first = process_job(conn, new_job(conn, biz, "feedback", text))
    cursor = conn.cursor()
    cursor.execute(
        "SELECT embedding IS NOT NULL FROM feedback WHERE business_id=%s", (biz,)
    )
    assert first["loaded"] == 1 and cursor.fetchone()[0] is True

    second = process_job(conn, new_job(conn, biz, "feedback", text))
    assert second["loaded"] == 0
    assert calls == [["The service was helpful"]]


def test_worker_ingestion_persists_embedding(conn, biz, monkeypatch):
    today = config.today_local().strftime("%d/%m/%Y")
    job = new_job(
        conn,
        biz,
        "feedback",
        "Date,Review\n%s,worker review\n" % today,
    )
    monkeypatch.setattr(loader, "embed_texts", lambda texts: [_basis() for _ in texts])
    monkeypatch.setattr(worker, "recover_stuck_jobs", lambda _: 0)
    monkeypatch.setattr(worker, "take_next_job", lambda _: job)

    result = worker.run_once(sleep=lambda _: pytest.fail("worker should not retry"))

    assert str(result["job_id"]) == str(job) and result["status"] == "completed"
    cursor = conn.cursor()
    cursor.execute(
        "SELECT embedding IS NOT NULL FROM feedback WHERE job_id=%s", (job,)
    )
    assert cursor.fetchone()[0] is True


def test_ingestion_encodes_and_persists_feedback_in_bounded_batches(
    conn, biz, monkeypatch
):
    today = config.today_local().strftime("%d/%m/%Y")
    text = "Date,Review\n" + "".join(
        "%s,review %d\n" % (today, index) for index in range(257)
    )
    batches = []

    def fake_embed(texts):
        batches.append(len(texts))
        return [_basis(index % DIMENSION) for index, _ in enumerate(texts)]

    monkeypatch.setattr(loader, "embed_texts", fake_embed)
    result = process_job(conn, new_job(conn, biz, "feedback", text))

    cursor = conn.cursor()
    cursor.execute(
        """SELECT count(*) FROM feedback
           WHERE business_id=%s AND embedding IS NOT NULL""",
        (biz,),
    )
    assert result["loaded"] == 257
    assert batches == [128, 128, 1]
    assert cursor.fetchone()[0] == 257


def test_embedding_failure_rolls_back_feedback_and_fails_job(conn, biz, monkeypatch):
    today = config.today_local().strftime("%d/%m/%Y")
    job = new_job(
        conn,
        biz,
        "feedback",
        "Date,Review\n%s,review whose embedding fails\n" % today,
    )

    def fail_embedding(_):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(loader, "embed_texts", fail_embedding)
    result = process_job(conn, job)

    cursor = conn.cursor()
    cursor.execute("SELECT status FROM ingestion_jobs WHERE job_id=%s", (job,))
    assert result["status"] == "failed" and cursor.fetchone()[0] == "failed"
    cursor.execute("SELECT count(*) FROM feedback WHERE job_id=%s", (job,))
    assert cursor.fetchone()[0] == 0


def test_backfill_commits_batches_and_resumes_after_failure(conn, biz):
    job = new_job(conn, biz, "feedback", "Date,Review\n03/09/2026,job\n")
    for index in range(4):
        _insert_feedback(
            conn,
            biz,
            job,
            "legacy review %d" % index,
            ("%064x" % (index + 1)),
            _basis(7) if index == 0 else None,
        )
    conn.commit()
    calls = []

    def fail_after_first_batch(texts):
        calls.append(list(texts))
        if len(calls) == 2:
            raise RuntimeError("simulated interruption")
        return [_basis(1) for _ in texts]

    with pytest.raises(RuntimeError, match="simulated interruption"):
        backfill_feedback_embeddings(conn, batch_size=2, embedder=fail_after_first_batch)
    assert [len(batch) for batch in calls] == [2, 1]

    cursor = conn.cursor()
    cursor.execute(
        "SELECT count(*) FROM feedback WHERE business_id=%s AND embedding IS NOT NULL",
        (biz,),
    )
    assert cursor.fetchone()[0] == 3
    assert backfill_feedback_embeddings(
        conn, batch_size=1, embedder=lambda texts: [_basis(2) for _ in texts]
    ) == 1
    assert backfill_feedback_embeddings(
        conn, batch_size=2, embedder=lambda texts: pytest.fail("no NULL rows remain")
    ) == 0

    cursor.execute(
        "SELECT count(*) FROM feedback WHERE business_id=%s AND embedding IS NULL",
        (biz,),
    )
    assert cursor.fetchone()[0] == 0
    cursor.execute(
        "SELECT embedding <=> %s::vector FROM feedback WHERE row_hash=%s",
        (_vector(_basis(7)), "%064x" % 1),
    )
    assert cursor.fetchone()[0] == pytest.approx(0.0)


def test_backfill_embeds_every_synthetic_feedback_row_with_384_dimensions(conn, biz):
    job = new_job(conn, biz, "feedback", "Date,Review\n03/09/2026,backfill\n")
    for index in range(5):
        _insert_feedback(
            conn,
            biz,
            job,
            "synthetic backfill review %d" % index,
            ("%064x" % (index + 101)),
        )
    conn.commit()

    processed = backfill_feedback_embeddings(
        conn,
        batch_size=2,
        embedder=lambda texts: [_basis(index % DIMENSION) for index, _ in enumerate(texts)],
    )

    cursor = conn.cursor()
    cursor.execute(
        """SELECT count(*), count(embedding),
                  count(*) FILTER (WHERE vector_dims(embedding) = %s)
           FROM feedback
           WHERE job_id=%s""",
        (DIMENSION, job),
    )
    total, embedded, correct_dimension = cursor.fetchone()
    assert processed == 5
    assert (total, embedded, correct_dimension) == (5, 5, 5)


def test_backfill_rejects_empty_legacy_review_without_persisting(conn, biz):
    job = new_job(conn, biz, "feedback", "Date,Review\n03/09/2026,job\n")
    _insert_feedback(conn, biz, job, "   ", "%064x" % 11)
    conn.commit()

    with pytest.raises(ValueError, match="empty review_text"):
        backfill_feedback_embeddings(
            conn, embedder=lambda _: pytest.fail("empty review must not be embedded")
        )

    cursor = conn.cursor()
    cursor.execute(
        "SELECT embedding FROM feedback WHERE business_id=%s", (biz,)
    )
    assert cursor.fetchone()[0] is None


def test_search_ranks_results_and_is_business_scoped(conn, biz, monkeypatch):
    job = new_job(conn, biz, "feedback", "Date,Review\n03/09/2026,job\n")
    other_cursor = conn.cursor()
    other_cursor.execute(
        "INSERT INTO businesses(business_name) VALUES('search-other') RETURNING business_id"
    )
    other_business = other_cursor.fetchone()[0]
    conn.commit()
    other_job = new_job(conn, other_business, "feedback", "Date,Review\n03/09/2026,job\n")
    _insert_feedback(conn, biz, job, "closest", "%064x" % 21, _basis())
    _insert_feedback(conn, biz, job, "next", "%064x" % 22, _basis(1))
    _insert_feedback(conn, other_business, other_job, "other tenant", "%064x" % 23, _basis())
    conn.commit()
    monkeypatch.setattr("app.semantic_search.embed_texts", lambda _: [_basis()])

    results = search_feedback(conn, biz, "closest", limit=10)

    assert [row["review_text"] for row in results] == ["closest", "next"]
    assert results[0]["distance"] == pytest.approx(0.0)
    assert results[0]["similarity"] == pytest.approx(1.0)
    assert all(row["review_text"] != "other tenant" for row in results)


def test_authenticated_search_returns_only_authenticated_business_feedback(
    conn, biz, monkeypatch
):
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO businesses(business_name) VALUES('authenticated-search-other') "
        "RETURNING business_id"
    )
    other_business = cursor.fetchone()[0]
    conn.commit()

    own_job = new_job(conn, biz, "feedback", "Date,Review\n03/09/2026,own\n")
    other_job = new_job(
        conn, other_business, "feedback", "Date,Review\n03/09/2026,other\n"
    )
    _insert_feedback(
        conn, biz, own_job, "own business review", "%064x" % 501, _basis()
    )
    _insert_feedback(
        conn,
        other_business,
        other_job,
        "other business review",
        "%064x" % 502,
        _basis(1),
    )
    conn.commit()
    monkeypatch.setattr("app.semantic_search.embed_texts", lambda _: [_basis()])

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_conn] = lambda: conn
    try:
        response = TestClient(app).post(
            "/analytics/feedback/search",
            headers={"Authorization": "Bearer " + make_token(conn, biz)},
            json={
                "query": "find feedback",
                "limit": 10,
                "business_id": str(other_business),
            },
        )
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)

    assert response.status_code == 200
    assert [item["review_text"] for item in response.json()["items"]] == [
        "own business review"
    ]


def test_hnsw_index_is_selected_for_large_disposable_fixture(conn, biz, monkeypatch):
    job = new_job(conn, biz, "feedback", "Date,Review\n03/09/2026,fixture\n")
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO feedback
             (business_id, job_id, feedback_date, review_text, row_hash, embedding)
           SELECT %s, %s, DATE '2026-09-03', 'synthetic planner fixture ' || i,
                  lpad(md5(i::text), 64, '0'), %s::vector
           FROM generate_series(1, 20000) AS generated(i)""",
        (biz, job, "[" + ",".join(["1"] + ["0"] * (DIMENSION - 1)) + "]"),
    )
    cursor.execute("ANALYZE feedback")
    conn.commit()
    monkeypatch.setattr("app.semantic_search.embed_texts", lambda _: [_basis()])

    plan = explain_feedback_search(conn, biz, "planner fixture", limit=10)
    output = "\n".join(plan)
    print("\nEXPLAIN (ANALYZE, BUFFERS):\n" + output)
    assert "idx_feedback_embedding_hnsw" in output
