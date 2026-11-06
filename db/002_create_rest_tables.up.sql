-- 002 (P2-07): expenses, feedback, column mappings and rejected CSV rows.
BEGIN;

-- These unique indexes support tenant-consistent foreign keys from P2-07 tables.
CREATE UNIQUE INDEX uq_ingestion_jobs_business_job
    ON ingestion_jobs (business_id, job_id);
CREATE UNIQUE INDEX uq_customers_business_customer_id
    ON customers (business_id, customer_id);
CREATE UNIQUE INDEX uq_products_business_product_id
    ON products (business_id, product_id);

CREATE TABLE expenses (
    expense_id BIGINT GENERATED ALWAYS AS IDENTITY NOT NULL,
    business_id UUID NOT NULL,
    job_id UUID NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    category VARCHAR(100) NOT NULL,
    description TEXT,
    expense_date DATE NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    CONSTRAINT pk_expenses PRIMARY KEY (expense_id),
    CONSTRAINT fk_expenses_business_id FOREIGN KEY (business_id) REFERENCES businesses(business_id),
    CONSTRAINT fk_expenses_business_job FOREIGN KEY (business_id, job_id)
        REFERENCES ingestion_jobs(business_id, job_id),
    CONSTRAINT chk_expenses_amount CHECK (amount > 0 AND amount <> 'NaN'::NUMERIC),
    CONSTRAINT chk_expenses_category CHECK (length(btrim(category)) > 0)
);

CREATE TABLE feedback (
    feedback_id BIGINT GENERATED ALWAYS AS IDENTITY NOT NULL,
    business_id UUID NOT NULL,
    job_id UUID NOT NULL,
    customer_id BIGINT,
    product_id BIGINT,
    rating SMALLINT NOT NULL,
    comments TEXT,
    feedback_date DATE NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    CONSTRAINT pk_feedback PRIMARY KEY (feedback_id),
    CONSTRAINT fk_feedback_business_id FOREIGN KEY (business_id) REFERENCES businesses(business_id),
    CONSTRAINT fk_feedback_business_job FOREIGN KEY (business_id, job_id)
        REFERENCES ingestion_jobs(business_id, job_id),
    CONSTRAINT fk_feedback_business_customer FOREIGN KEY (business_id, customer_id)
        REFERENCES customers(business_id, customer_id),
    CONSTRAINT fk_feedback_business_product FOREIGN KEY (business_id, product_id)
        REFERENCES products(business_id, product_id),
    CONSTRAINT chk_feedback_rating CHECK (rating BETWEEN 1 AND 5)
);

CREATE TABLE column_mappings (
    mapping_id BIGINT GENERATED ALWAYS AS IDENTITY NOT NULL,
    business_id UUID NOT NULL,
    upload_type VARCHAR(20) NOT NULL,
    source_column VARCHAR(255) NOT NULL,
    target_column VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    CONSTRAINT pk_column_mappings PRIMARY KEY (mapping_id),
    CONSTRAINT fk_column_mappings_business_id FOREIGN KEY (business_id) REFERENCES businesses(business_id),
    CONSTRAINT uq_column_mappings_business_source
        UNIQUE (business_id, upload_type, source_column),
    CONSTRAINT chk_column_mappings_upload_type
        CHECK (upload_type IN ('sales','inventory','expenses','feedback')),
    CONSTRAINT chk_column_mappings_source CHECK (length(btrim(source_column)) > 0),
    CONSTRAINT chk_column_mappings_target CHECK (length(btrim(target_column)) > 0)
);

CREATE TABLE rejected_rows (
    rejected_row_id BIGINT GENERATED ALWAYS AS IDENTITY NOT NULL,
    business_id UUID NOT NULL,
    job_id UUID NOT NULL,
    row_number INTEGER NOT NULL,
    row_data JSONB NOT NULL,
    column_name VARCHAR(255) NOT NULL,
    reason TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    CONSTRAINT pk_rejected_rows PRIMARY KEY (rejected_row_id),
    CONSTRAINT fk_rejected_rows_business_id FOREIGN KEY (business_id) REFERENCES businesses(business_id),
    CONSTRAINT fk_rejected_rows_business_job FOREIGN KEY (business_id, job_id)
        REFERENCES ingestion_jobs(business_id, job_id),
    CONSTRAINT uq_rejected_rows_job_row_column_reason
        UNIQUE (job_id, row_number, column_name, reason),
    CONSTRAINT chk_rejected_rows_row_number CHECK (row_number > 0),
    CONSTRAINT chk_rejected_rows_row_data CHECK (jsonb_typeof(row_data) = 'object'),
    CONSTRAINT chk_rejected_rows_column CHECK (length(btrim(column_name)) > 0),
    CONSTRAINT chk_rejected_rows_reason CHECK (length(btrim(reason)) > 0)
);

COMMIT;
