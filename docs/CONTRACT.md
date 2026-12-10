# Database contract (current application schema)

The current application uses `db/002_create_data_tables.up.sql`, followed by
`db/003_create_indexes.up.sql`, `db/004_constraints.up.sql`, and the forward
migration `db/005_add_feedback_sentiment.up.sql`.

## Conventions inherited from P2-06

- `businesses.business_id`, `users.user_id`, and `ingestion_jobs.job_id` are
  UUIDs. Other entity primary keys use `BIGINT GENERATED ALWAYS AS IDENTITY`.
- Business-owned data carries a non-null `business_id` referencing `businesses`.
- Upload-generated records carry `job_id`; job relationships must match the
  same business.
- Upload types are `sales`, `inventory`, `expenses`, and `feedback`.
- P2-06 creates `customers`, `products`, and `ingestion_jobs` before this
  migration.

## P2-07 entities

### `expenses`

`expense_id`, `business_id`, `job_id`, `expense_date`, `category`,
`amount NUMERIC(14,2)`, nullable `description`, `row_hash`, and `created_at`.
Amount must be positive and category cannot be blank. Each row belongs to an
ingestion job for the same business.

### `feedback`

`feedback_id`, `business_id`, `job_id`, nullable `customer_id`, nullable
`product_id`, `feedback_date`, `review_text`, nullable `rating`, nullable
`review_id`, nullable `sentiment_label`, `row_hash`, and `created_at`. Rating,
when supplied, is 1–5. Sentiment labels are `Positive`, `Neutral`, or
`Negative`; `NULL` means a historical row has not been classified. Customer,
product, and job references must belong to the same business.

### `column_mappings`

`mapping_id`, `business_id`, `upload_type`, JSONB `mapping`, and `updated_at`.
There is one saved mapping per business and upload type. The mapping JSON uses
application fields as keys and source CSV headers as values.

### `rejected_rows`

`rejected_id`, `business_id`, `job_id`, one-based `row_number`, JSONB
`row_data` containing the source row object, nullable `column_name`, `reason`,
and `created_at`. This implements the P2-12 error shape `{row, column, reason}`
while retaining the source values. Job and business must match.

## Tenant access and integrity

The P2-08 auth convention puts `business_id` in a verified JWT; business-owned
queries must use that verified value in a `business_id` predicate, not accept a
business identifier from the request body or URL. Composite foreign keys in
this migration prevent records from linking to another business's job,
customer, or product. They do **not** restrict `SELECT` access on their own;
application query scoping remains required. The schema does not add row-level security or a
new authorization mechanism.
