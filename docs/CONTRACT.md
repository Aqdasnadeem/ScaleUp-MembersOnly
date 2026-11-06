# Database contract (P2-07 proposal)

> **Draft — not team-approved.** `docs/CONTRACT.md` was absent from the P2-07
> checkout. This proposal is based on the P2-06 schema and the P2-07/P2-12
> ticket requirements. The project team/advisor and database reviewer must
> approve these shapes before downstream upload/API work treats them as final.

## Conventions inherited from P2-06

- `businesses.business_id`, `users.user_id`, and `ingestion_jobs.job_id` are
  UUIDs. Other entity primary keys use `BIGINT GENERATED ALWAYS AS IDENTITY`.
- Business-owned data carries a non-null `business_id` referencing `businesses`.
- Upload-generated records carry `job_id`; job relationships must match the
  same business.
- Upload types are `sales`, `inventory`, `expenses`, and `feedback`.
- P2-06 creates `customers`, `products`, and `ingestion_jobs` before this
  migration.

## Proposed P2-07 entities

### `expenses`

`expense_id`, `business_id`, `job_id`, `amount NUMERIC(12,2)`, `category`,
nullable `description`, `expense_date`, and `created_at`. Amount must be
positive; category cannot be blank. Each row belongs to an expense ingestion job
for the same business.

### `feedback`

`feedback_id`, `business_id`, `job_id`, nullable `customer_id`, nullable
`product_id`, `rating SMALLINT`, nullable `comments`, `feedback_date`, and
`created_at`. Rating is 1–5. Customer and product references, when supplied,
must belong to the same business. Nullable references allow feedback without a
known customer or a product-specific review.

### `column_mappings`

`mapping_id`, `business_id`, `upload_type`, `source_column`, `target_column`,
and `created_at`. A source header has at most one mapping per business and
upload type. Mapping targets are stored as names; the upload implementation
must validate them against its allowed target fields before using them.

### `rejected_rows`

`rejected_row_id`, `business_id`, `job_id`, one-based `row_number`, JSONB
`row_data` containing the source row object, `column_name`, `reason`, and
`created_at`. This implements the P2-12 error shape `{row, column, reason}`
while retaining the source values. Job and business must match.

## Tenant access and integrity

The P2-08 auth convention puts `business_id` in a verified JWT; business-owned
queries must use that verified value in a `business_id` predicate, not accept a
business identifier from the request body or URL. Composite foreign keys in
this migration prevent records from linking to another business's job,
customer, or product. They do **not** restrict `SELECT` access on their own;
application query scoping remains required. This proposal does not add
row-level security or a new authorization mechanism.

## Approval required

The table/column choices above are proposals because the expected contract and
ERD were not present in the checkout. Obtain approval from the project
team/advisor and the P2-07 database reviewer (suggested reviewer: Alishba in
issue #3) before considering the contract settled.
