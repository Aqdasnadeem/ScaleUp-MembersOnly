import sys
from types import SimpleNamespace

import pytest

from app import embeddings
from app.semantic_search import (
    SEARCH_SQL,
    explain_feedback_search,
    search_feedback,
)


class FakeEncoder:
    def __init__(self, vector=None):
        self.calls = []
        self.vector = vector or [1.0] + [0.0] * (embeddings.EMBEDDING_DIMENSION - 1)

    def encode(self, texts, **kwargs):
        self.calls.append((list(texts), kwargs))
        return [self.vector[:] for _ in texts]


def test_embedding_generation_returns_normalized_expected_dimension():
    model = FakeEncoder()

    vectors = embeddings.embed_texts(["A clear review"], model=model)

    assert len(vectors) == 1
    assert len(vectors[0]) == embeddings.EMBEDDING_DIMENSION
    assert vectors[0][0] == 1.0
    assert model.calls[0][1]["normalize_embeddings"] is True
    assert model.calls[0][1]["batch_size"] == embeddings.ENCODE_BATCH_SIZE


def test_empty_batch_does_not_initialize_or_call_model():
    assert embeddings.embed_texts([]) == []


@pytest.mark.parametrize("text", ["", "  ", "\t"])
def test_empty_text_is_rejected(text):
    with pytest.raises(ValueError, match="empty"):
        embeddings.embed_texts([text], model=FakeEncoder())


def test_model_is_cached_and_loaded_only_once(monkeypatch):
    embeddings.get_embedding_model.cache_clear()
    created = []
    model = FakeEncoder()
    monkeypatch.setattr(embeddings, "_load_model", lambda: (created.append(model), model)[1])

    try:
        assert embeddings.get_embedding_model() is model
        assert embeddings.get_embedding_model() is model
        assert created == [model]
    finally:
        embeddings.get_embedding_model.cache_clear()


def test_model_dimension_is_checked_at_initialization(monkeypatch):
    class Model:
        def __init__(self, dimension):
            self.dimension = dimension

        def get_sentence_embedding_dimension(self):
            return self.dimension

    loaded = []

    def factory(name, revision):
        loaded.append((name, revision))
        return Model(embeddings.EMBEDDING_DIMENSION)

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(SentenceTransformer=factory),
    )
    assert embeddings._load_model().get_sentence_embedding_dimension() == 384
    assert loaded == [(embeddings.MODEL_NAME, embeddings.MODEL_REVISION)]

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(SentenceTransformer=lambda name, revision: Model(12)),
    )
    with pytest.raises(RuntimeError, match="expected 384"):
        embeddings._load_model()


def test_invalid_model_output_is_rejected():
    with pytest.raises(RuntimeError, match="dimension"):
        embeddings.embed_texts(["review"], model=FakeEncoder([1.0, 0.0]))

    with pytest.raises(RuntimeError, match="L2-normalized"):
        embeddings.embed_texts(
            ["review"],
            model=FakeEncoder([0.5] + [0.0] * (embeddings.EMBEDDING_DIMENSION - 1)),
        )


def test_search_uses_bound_parameters_and_rejects_blank_query(monkeypatch):
    class Cursor:
        def execute(self, query, params):
            self.query = query
            self.params = params

        def fetchall(self):
            return []

        def close(self):
            pass

    class Connection:
        def cursor(self):
            self.created_cursor = Cursor()
            return self.created_cursor

    monkeypatch.setitem(
        sys.modules, "pgvector", SimpleNamespace(Vector=lambda values: values)
    )
    monkeypatch.setattr("app.semantic_search.embed_texts", lambda _: [[1.0] + [0.0] * 383])
    connection = Connection()
    search_feedback(connection, "tenant-id", "do not interpolate this", limit=4)
    assert "%s" in connection.created_cursor.query
    assert "do not interpolate this" not in connection.created_cursor.query
    params = connection.created_cursor.params
    assert params[0] == params[2]
    assert params[1] == "tenant-id" and params[3] == 4
    assert SEARCH_SQL.count("%s") == 4

    with pytest.raises(ValueError, match="must not be empty"):
        search_feedback(connection, "tenant-id", "  ")


def test_explain_uses_parameterized_production_search_shape(monkeypatch):
    class Cursor:
        def execute(self, query, params):
            self.query = query
            self.params = params

        def fetchall(self):
            return [("Seq Scan on feedback",)]

        def close(self):
            pass

    class Connection:
        def cursor(self):
            self.created_cursor = Cursor()
            return self.created_cursor

    vector = [1.0] + [0.0] * (embeddings.EMBEDDING_DIMENSION - 1)
    monkeypatch.setattr("app.semantic_search.embed_texts", lambda _: [vector])
    connection = Connection()

    plan = explain_feedback_search(connection, "tenant-id", "search terms", limit=7)

    assert plan == ["Seq Scan on feedback"]
    assert connection.created_cursor.query == (
        "EXPLAIN (ANALYZE, BUFFERS) " + SEARCH_SQL
    )
    # Vector-fix (Option A): the vector parameter is now pgvector's text literal, not a
    # pgvector.Vector object, so no adapter registration is needed on the connection.
    literal = embeddings.vector_literal(vector)
    assert connection.created_cursor.params == (literal, "tenant-id", literal, 7)
