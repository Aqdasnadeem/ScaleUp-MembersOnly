-- 003: indexes for P2-06 and P2-07 tables.
BEGIN;
CREATE INDEX idx_jobs_business_hash ON ingestion_jobs (business_id, file_hash);
CREATE INDEX idx_customers_job ON customers (job_id);
CREATE INDEX idx_products_job ON products (job_id);
CREATE INDEX idx_sales_business_date ON sales (business_id, sale_date);
CREATE INDEX idx_sales_product ON sales (product_id);
CREATE INDEX idx_sales_customer ON sales (customer_id);
CREATE INDEX idx_sales_job ON sales (job_id);
CREATE INDEX idx_inventory_job ON inventory (job_id);
CREATE INDEX idx_expenses_business_date ON expenses (business_id, expense_date);
CREATE INDEX idx_expenses_business_category_date ON expenses (business_id, category, expense_date);
CREATE INDEX idx_expenses_business_job ON expenses (business_id, job_id);
CREATE INDEX idx_feedback_business_date ON feedback (business_id, feedback_date);
CREATE INDEX idx_feedback_business_product ON feedback (business_id, product_id);
<<<<<<< HEAD
=======
CREATE INDEX idx_feedback_business_customer ON feedback (business_id, customer_id);
>>>>>>> main
CREATE INDEX idx_feedback_business_job ON feedback (business_id, job_id);
CREATE INDEX idx_rejected_rows_business_job_row ON rejected_rows (business_id, job_id, row_number);
COMMIT;
