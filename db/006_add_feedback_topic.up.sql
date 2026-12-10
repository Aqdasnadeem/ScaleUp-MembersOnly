-- P2-32: persist readable feedback topic predictions.
BEGIN;

ALTER TABLE feedback
    ADD COLUMN topic_label VARCHAR(40),
    ADD CONSTRAINT chk_feedback_topic_label
        CHECK (
            topic_label IS NULL OR
            topic_label IN (
                'Delivery',
                'Price',
                'Quality',
                'Customer Service',
                'Packaging',
                'Product',
                'Other'
            )
        );

CREATE INDEX idx_feedback_business_topic
    ON feedback (business_id, topic_label, feedback_date, feedback_id);

COMMENT ON COLUMN feedback.topic_label IS
    'P2-32 topic prediction; NULL means this historical row has not been classified.';

COMMIT;
