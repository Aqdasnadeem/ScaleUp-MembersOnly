-- P2-33 migration 008 rollback. Keep the vector extension installed: other database objects may use it.
BEGIN;

DROP INDEX IF EXISTS idx_feedback_embedding_hnsw;
ALTER TABLE feedback DROP COLUMN embedding;

COMMIT;
