-- 004 (P2-07): tenant-safe foreign keys and checks compatible with the JSONB schema.
-- Depends on 001, 002, and 003.
BEGIN;

-- These unique indexes are referenced by the composite foreign keys below.
CREATE UNIQUE INDEX uq_ingestion_jobs_business_job
    ON ingestion_jobs (business_id, job_id);
CREATE UNIQUE INDEX uq_customers_business_customer_id
    ON customers (business_id, customer_id);
CREATE UNIQUE INDEX uq_products_business_product_id
    ON products (business_id, product_id);

ALTER TABLE expenses
    ADD CONSTRAINT fk_expenses_business_job
        FOREIGN KEY (business_id, job_id)
        REFERENCES ingestion_jobs (business_id, job_id),
    ADD CONSTRAINT chk_expenses_amount
        CHECK (amount > 0 AND amount <> 'NaN'::NUMERIC),
    ADD CONSTRAINT chk_expenses_category
        CHECK (length(btrim(category)) > 0);

ALTER TABLE feedback
    ADD CONSTRAINT fk_feedback_business_job
        FOREIGN KEY (business_id, job_id)
        REFERENCES ingestion_jobs (business_id, job_id),
    ADD CONSTRAINT fk_feedback_business_customer
        FOREIGN KEY (business_id, customer_id)
        REFERENCES customers (business_id, customer_id),
    ADD CONSTRAINT fk_feedback_business_product
        FOREIGN KEY (business_id, product_id)
        REFERENCES products (business_id, product_id),
    ADD CONSTRAINT chk_feedback_rating
        CHECK (rating IS NULL OR rating BETWEEN 1 AND 5);

ALTER TABLE rejected_rows
    ADD CONSTRAINT fk_rejected_rows_business_job
        FOREIGN KEY (business_id, job_id)
        REFERENCES ingestion_jobs (business_id, job_id),
    ADD CONSTRAINT uq_rejected_rows_job_row_column_reason
        UNIQUE (job_id, row_number, column_name, reason),
    ADD CONSTRAINT chk_rejected_row_number
        CHECK (row_number > 0),
    ADD CONSTRAINT chk_rejected_rows_row_data
        CHECK (jsonb_typeof(row_data) = 'object'),
    ADD CONSTRAINT chk_rejected_rows_column
        CHECK (column_name IS NULL OR length(btrim(column_name)) > 0),
    ADD CONSTRAINT chk_rejected_rows_reason
        CHECK (length(btrim(reason)) > 0);

COMMIT;
