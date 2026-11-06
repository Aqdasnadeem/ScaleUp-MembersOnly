-- Development/demo data only. Both demo users use the password: DemoOnly!2026
-- Do not use these accounts in a deployed environment.
BEGIN;

INSERT INTO businesses (business_id, business_name)
VALUES
    ('00000000-0000-4000-8000-000000000001', 'Cedar & Loom Boutique'),
    ('00000000-0000-4000-8000-000000000002', 'Karachi Coffee Roasters')
ON CONFLICT (business_id) DO NOTHING;

INSERT INTO users (user_id, business_id, email, password_hash)
VALUES
    ('10000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001',
     'demo.cedar@scaleup.local',
     'scrypt$16384$8$1$XRIqGkpEII2JSks3LAnDjg==$qyksATZY1YYpAmad1YYwUn4t3vpPex/d+6AOhTjDBNE='),
    ('10000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002',
     'demo.coffee@scaleup.local',
     'scrypt$16384$8$1$No//yEUIniyMpHh2K4bxzA==$st8lBIIVp3c7tDIoF6ovW63bct+zGpBcslY8dc9hDZ8=')
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO ingestion_jobs (
    job_id, business_id, upload_type, file_name, file_hash, status,
    total_rows, loaded_rows, rejected_rows
)
VALUES
    ('20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001',
     'sales', 'cedar_sales_oct_2026.csv', '153349cbb7cc3a8644c206f32310eb3193d20427a721752b5b0aa2f0c129f531',
     'completed', 2, 2, 0),
    ('20000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001',
     'expenses', 'cedar_expenses_oct_2026.csv', 'ca7c8c3a4c7e0c39b3973b99f223651bdaa3dbcbe1c7607865a1c2e2bede06a9',
     'completed_with_warnings', 3, 2, 1),
    ('20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000001',
     'feedback', 'cedar_feedback_oct_2026.csv', '4a4ebea5c84edf274601b6a14a3f05fa52f8f18538d486d2414d689e3b19c143',
     'completed', 2, 2, 0),
    ('20000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000002',
     'sales', 'karachi_sales_oct_2026.csv', '3e1f0097493a7e11494355e8aa61236e8df085ce6ca41dae452f971c1639b85c',
     'completed', 2, 2, 0),
    ('20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002',
     'expenses', 'karachi_expenses_oct_2026.csv', 'a5c84050a5e6d444d73e61879cb95ff8bb99cb5af15bbc93c0be4e116af7adcd',
     'completed_with_warnings', 3, 2, 1),
    ('20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000002',
     'feedback', 'karachi_feedback_oct_2026.csv', 'b80db4ee766d960d31f513587518fcf51bd5dd16246be44ff343629db25010b4',
     'completed', 2, 2, 0)
ON CONFLICT (job_id) DO NOTHING;

INSERT INTO customers (business_id, job_id, customer_key)
VALUES
    ('00000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001', 'CEDAR-CUST-001'),
    ('00000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001', 'CEDAR-CUST-002'),
    ('00000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000004', 'KCR-CUST-001'),
    ('00000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000004', 'KCR-CUST-002')
ON CONFLICT (business_id, customer_key) DO NOTHING;

INSERT INTO products (business_id, job_id, product_key, product_name, category, cost_price)
VALUES
    ('00000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001',
     'CEDAR-SCARF-01', 'Handwoven Cotton Scarf', 'Accessories', 1250.00),
    ('00000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001',
     'CEDAR-TOTE-02', 'Natural Canvas Tote', 'Bags', 900.00),
    ('00000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000004',
     'KCR-BEAN-01', 'House Blend Coffee Beans 500g', 'Coffee', 1450.00),
    ('00000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000004',
     'KCR-MUG-02', 'Ceramic Coffee Mug', 'Merchandise', 600.00)
ON CONFLICT (business_id, product_key) DO NOTHING;

INSERT INTO expenses (business_id, job_id, amount, category, description, expense_date)
SELECT v.business_id, v.job_id, v.amount, v.category, v.description, v.expense_date
FROM (VALUES
    ('00000000-0000-4000-8000-000000000001'::UUID, '20000000-0000-4000-8000-000000000002'::UUID,
     18500.00::NUMERIC, 'Rent', 'October studio rent', DATE '2026-10-01'),
    ('00000000-0000-4000-8000-000000000001'::UUID, '20000000-0000-4000-8000-000000000002'::UUID,
     4200.00::NUMERIC, 'Packaging', 'Recycled gift boxes and tissue', DATE '2026-10-12'),
    ('00000000-0000-4000-8000-000000000002'::UUID, '20000000-0000-4000-8000-000000000005'::UUID,
     32000.00::NUMERIC, 'Rent', 'Roastery and cafe rent', DATE '2026-10-01'),
    ('00000000-0000-4000-8000-000000000002'::UUID, '20000000-0000-4000-8000-000000000005'::UUID,
     7600.00::NUMERIC, 'Utilities', 'Electricity and water bill', DATE '2026-10-18')
) AS v (business_id, job_id, amount, category, description, expense_date)
WHERE NOT EXISTS (
    SELECT 1
    FROM expenses e
    WHERE e.business_id = v.business_id
      AND e.job_id = v.job_id
      AND e.amount = v.amount
      AND e.category = v.category
      AND e.description = v.description
      AND e.expense_date = v.expense_date
);

INSERT INTO feedback (business_id, job_id, customer_id, product_id, rating, comments, feedback_date)
SELECT v.business_id, v.job_id, c.customer_id, p.product_id, v.rating, v.comments, v.feedback_date
FROM (VALUES
    ('00000000-0000-4000-8000-000000000001'::UUID, '20000000-0000-4000-8000-000000000003'::UUID,
     'CEDAR-CUST-001', 'CEDAR-SCARF-01', 5::SMALLINT, 'Soft fabric and careful stitching.', DATE '2026-10-20'),
    ('00000000-0000-4000-8000-000000000001'::UUID, '20000000-0000-4000-8000-000000000003'::UUID,
     'CEDAR-CUST-002', 'CEDAR-TOTE-02', 4::SMALLINT, 'Useful size; delivery was prompt.', DATE '2026-10-25'),
    ('00000000-0000-4000-8000-000000000002'::UUID, '20000000-0000-4000-8000-000000000006'::UUID,
     'KCR-CUST-001', 'KCR-BEAN-01', 5::SMALLINT, 'Fresh roast with a balanced flavour.', DATE '2026-10-22'),
    ('00000000-0000-4000-8000-000000000002'::UUID, '20000000-0000-4000-8000-000000000006'::UUID,
     'KCR-CUST-002', 'KCR-MUG-02', 4::SMALLINT, 'Good quality mug and secure packaging.', DATE '2026-10-26')
) AS v (business_id, job_id, customer_key, product_key, rating, comments, feedback_date)
JOIN customers c
  ON c.business_id = v.business_id AND c.customer_key = v.customer_key
JOIN products p
  ON p.business_id = v.business_id AND p.product_key = v.product_key
WHERE NOT EXISTS (
    SELECT 1
    FROM feedback f
    WHERE f.business_id = v.business_id
      AND f.job_id = v.job_id
      AND f.customer_id = c.customer_id
      AND f.product_id = p.product_id
      AND f.rating = v.rating
      AND f.comments = v.comments
      AND f.feedback_date = v.feedback_date
);

INSERT INTO column_mappings (business_id, upload_type, source_column, target_column)
VALUES
    ('00000000-0000-4000-8000-000000000001', 'expenses', 'Date', 'expense_date'),
    ('00000000-0000-4000-8000-000000000001', 'expenses', 'Expense Type', 'category'),
    ('00000000-0000-4000-8000-000000000001', 'expenses', 'Amount (PKR)', 'amount'),
    ('00000000-0000-4000-8000-000000000001', 'expenses', 'Details', 'description'),
    ('00000000-0000-4000-8000-000000000001', 'feedback', 'Customer Ref', 'customer_key'),
    ('00000000-0000-4000-8000-000000000001', 'feedback', 'SKU', 'product_key'),
    ('00000000-0000-4000-8000-000000000001', 'feedback', 'Stars', 'rating'),
    ('00000000-0000-4000-8000-000000000001', 'feedback', 'Review', 'comments'),
    ('00000000-0000-4000-8000-000000000002', 'expenses', 'Transaction Date', 'expense_date'),
    ('00000000-0000-4000-8000-000000000002', 'expenses', 'Category', 'category'),
    ('00000000-0000-4000-8000-000000000002', 'expenses', 'Cost (PKR)', 'amount'),
    ('00000000-0000-4000-8000-000000000002', 'expenses', 'Memo', 'description'),
    ('00000000-0000-4000-8000-000000000002', 'feedback', 'Buyer Code', 'customer_key'),
    ('00000000-0000-4000-8000-000000000002', 'feedback', 'Product Code', 'product_key'),
    ('00000000-0000-4000-8000-000000000002', 'feedback', 'Rating', 'rating'),
    ('00000000-0000-4000-8000-000000000002', 'feedback', 'Comments', 'comments')
ON CONFLICT (business_id, upload_type, source_column) DO NOTHING;

INSERT INTO rejected_rows (business_id, job_id, row_number, row_data, column_name, reason)
VALUES
    ('00000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000002',
     4, '{"Date":"2026-10-29","Expense Type":"Supplies","Amount (PKR)":"0","Details":"Invalid zero amount"}',
     'Amount (PKR)', 'amount must be greater than zero'),
    ('00000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000005',
     4, '{"Transaction Date":"2026-10-30","Category":"Repairs","Cost (PKR)":"not-a-number","Memo":"Grinder service"}',
     'Cost (PKR)', 'amount must be a valid positive number')
ON CONFLICT (job_id, row_number, column_name, reason) DO NOTHING;

COMMIT;
