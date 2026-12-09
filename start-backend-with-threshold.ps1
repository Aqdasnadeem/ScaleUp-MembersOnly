# Part 4 live-check only: EXPENSE_RUPEE_THRESHOLD=1000 is Aqdas's own test-only placeholder
# (see app/expense_flags.py comment and tests/test_expenses_api.py). Not an approved production
# value - advisor confirmation is still required before this ships. Restarts the API (8001) and
# worker only; the frontend window started by start-dev.ps1 is left running.
$env:PGHOST = "localhost"; $env:PGPORT = "5432"; $env:PGUSER = "postgres"; $env:PGDATABASE = "scaleup_dev"
$sec = Read-Host "Postgres password" -AsSecureString
$env:PGPASSWORD = [System.Net.NetworkCredential]::new("", $sec).Password

$env:JWT_SECRET = [Environment]::GetEnvironmentVariable("JWT_SECRET", "User")
if (-not $env:JWT_SECRET -or $env:JWT_SECRET.Length -lt 32) {
    throw "JWT_SECRET missing or shorter than 32 chars."
}
$env:CORS_ORIGINS = "http://localhost:3000"
$env:EXPENSE_RUPEE_THRESHOLD = "1000"

Start-Process powershell -ArgumentList '-NoExit','-Command','cd D:\ScaleUp-Project\backend; py -m uvicorn app.main:app --port 8001 --reload'
Start-Process powershell -ArgumentList '-NoExit','-Command','cd D:\ScaleUp-Project\backend; py -m app.worker'
Write-Host "Backend + worker restarted with EXPENSE_RUPEE_THRESHOLD=1000 (test-only placeholder)."
