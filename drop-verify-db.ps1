$env:PGHOST = "localhost"; $env:PGPORT = "5432"; $env:PGUSER = "postgres"
$env:PGPASSWORD = Read-Host "postgres password (drop ONLY scaleup_verify)"
psql -d postgres -c "drop database if exists scaleup_verify;"
psql -d postgres -c "select datname from pg_database where datname in ('scaleup_verify','scaleup_dev');"
