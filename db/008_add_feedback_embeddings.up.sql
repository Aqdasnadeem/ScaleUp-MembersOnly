-- P2-33 migration 008: normalized Sentence Transformers embeddings for semantic feedback search.
BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;

ALTER TABLE feedback
    ADD COLUMN embedding vector(384);

CREATE INDEX idx_feedback_embedding_hnsw
    ON feedback USING hnsw (embedding vector_cosine_ops);

COMMIT;
