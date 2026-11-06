-- Down (P2-06): drops the P2-06 tables in dependency order. P2-07 extends this file for its tables.
BEGIN;
DROP TABLE IF EXISTS inventory;
DROP TABLE IF EXISTS sales;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS ingestion_jobs;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS businesses;
COMMIT;
