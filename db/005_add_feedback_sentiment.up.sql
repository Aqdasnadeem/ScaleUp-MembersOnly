-- P2-31: retain historical rows as unclassified instead of inventing labels.
BEGIN;

ALTER TABLE feedback
    ADD COLUMN sentiment_label VARCHAR(8),
    ADD CONSTRAINT chk_feedback_sentiment_label
        CHECK (sentiment_label IS NULL OR sentiment_label IN ('Positive', 'Neutral', 'Negative'));

COMMENT ON COLUMN feedback.sentiment_label IS
    'P2-31 VADER prediction; NULL means this historical row has not been classified.';

COMMIT;
