$env:PGHOST = 'localhost'
$env:PGPORT = '5432'
$env:PGUSER = 'postgres'
$env:PGDATABASE = 'scaleup_dev'
$env:PGPASSWORD = Read-Host 'postgres password (EXPLAIN ANALYZE check)'

Write-Host "--- sales trend query (generate_series + LEFT JOIN) ---"
psql -P pager=off -c "EXPLAIN ANALYZE SELECT periods.period, COALESCE(totals.revenue, 0) FROM (SELECT generate_series('2026-01-01'::date, '2026-04-30'::date, interval '1 day')::date AS period) periods LEFT JOIN (SELECT sale_date AS period, SUM(total_amount) AS revenue FROM sales WHERE business_id = (SELECT business_id FROM businesses WHERE business_name = 'M4 Verify Co') AND sale_date >= '2026-01-01' AND sale_date <= '2026-04-30' GROUP BY sale_date) totals ON totals.period = periods.period ORDER BY periods.period;"

Write-Host ""
Write-Host "--- product ranking query (self-join current/previous period) ---"
psql -P pager=off -c "EXPLAIN ANALYZE SELECT p.product_id FROM products p LEFT JOIN sales cs ON cs.product_id = p.product_id AND cs.business_id = p.business_id AND cs.sale_date >= '2026-01-01' AND cs.sale_date <= '2026-04-30' WHERE p.business_id = (SELECT business_id FROM businesses WHERE business_name = 'M4 Verify Co') GROUP BY p.product_id;"

Write-Host ""
Write-Host "--- table row counts (how large is 'large' here) ---"
psql -P pager=off -c "SELECT 'sales' AS t, count(*) FROM sales UNION ALL SELECT 'inventory', count(*) FROM inventory UNION ALL SELECT 'expenses', count(*) FROM expenses UNION ALL SELECT 'products', count(*) FROM products;"
