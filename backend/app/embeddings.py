"""Sentence embedding generation shared by ingestion, backfill, and search."""
import math
from functools import lru_cache
from typing import Any, Sequence

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
EMBEDDING_DIMENSION = 384
ENCODE_BATCH_SIZE = 32
PERSIST_BATCH_SIZE = 128


def _load_model():
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION)
    dimension = model.get_sentence_embedding_dimension()
    if dimension != EMBEDDING_DIMENSION:
        raise RuntimeError(
            "%s returned embedding dimension %s; expected %d"
            % (MODEL_NAME, dimension, EMBEDDING_DIMENSION)
        )
    return model


@lru_cache(maxsize=1)
def get_embedding_model():
    """Load one model per process; Sentence Transformers also caches its downloaded files."""
    return _load_model()


def vector_literal(values: Sequence[float]) -> str:
    """pgvector's text input format (e.g. "[0.1,0.2,0.3]"), sent as a plain string so psycopg2
    needs no extra adapter registered on the connection; the SQL's own ::vector cast parses it."""
    return "[" + ",".join(repr(float(component)) for component in values) + "]"


def embed_texts(texts: Sequence[str], model: Any = None) -> list[list[float]]:
    """Encode non-empty texts as finite, L2-normalized 384-dimensional vectors."""
    values = list(texts)
    if not values:
        return []
    for index, text in enumerate(values):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("text at position %d is empty or not a string" % index)

    encoder = model if model is not None else get_embedding_model()
    encoded = encoder.encode(
        values,
        batch_size=ENCODE_BATCH_SIZE,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    if hasattr(encoded, "tolist"):
        encoded = encoded.tolist()
    if len(encoded) != len(values):
        raise RuntimeError("embedding model returned an unexpected number of vectors")

    vectors = []
    for index, raw_vector in enumerate(encoded):
        if hasattr(raw_vector, "tolist"):
            raw_vector = raw_vector.tolist()
        try:
            vector = [float(component) for component in raw_vector]
        except (TypeError, ValueError) as exc:
            raise RuntimeError("embedding %d is not a numeric vector" % index) from exc
        if len(vector) != EMBEDDING_DIMENSION:
            raise RuntimeError(
                "embedding %d has dimension %d; expected %d"
                % (index, len(vector), EMBEDDING_DIMENSION)
            )
        if not all(math.isfinite(component) for component in vector):
            raise RuntimeError("embedding %d contains a non-finite value" % index)
        norm = math.sqrt(sum(component * component for component in vector))
        if not math.isclose(norm, 1.0, rel_tol=1e-3, abs_tol=1e-3):
            raise RuntimeError("embedding %d is not L2-normalized" % index)
        vectors.append(vector)
    return vectors
