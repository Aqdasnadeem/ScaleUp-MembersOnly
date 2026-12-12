$env:PGHOST = 'localhost'
$env:PGPORT = '5432'
$env:PGUSER = 'postgres'
$env:PGPASSWORD = Read-Host 'postgres password (Part 1: clean-install proof on scaleup_verify)'

Write-Host "--- creating scaleup_verify ---"
psql -d postgres -c "drop database if exists scaleup_verify;"
psql -d postgres -c "create database scaleup_verify;"

$migrations = @(
  "001_create_core_tables.up.sql",
  "002_create_data_tables.up.sql",
  "003_create_indexes.up.sql",
  "004_create_indexes_rest.up.sql",
  "005_admin_and_plans.up.sql",
  "006_create_anomalies.up.sql"
)
foreach ($m in $migrations) {
  Write-Host "--- applying $m ---"
  psql -d scaleup_verify -v ON_ERROR_STOP=1 -f "D:\ScaleUp-Project\db\$m"
  if ($LASTEXITCODE -ne 0) { Write-Host "FAILED at $m"; exit 1 }
}
Write-Host "--- all migrations applied cleanly ---"
