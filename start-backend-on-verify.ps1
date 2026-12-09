$env:PGHOST = "localhost"; $env:PGPORT = "5432"; $env:PGUSER = "postgres"; $env:PGDATABASE = "scaleup_verify"
$sec = Read-Host "Postgres password (start backend on scaleup_verify)" -AsSecureString
$env:PGPASSWORD = [System.Net.NetworkCredential]::new("", $sec).Password
$env:JWT_SECRET = [Environment]::GetEnvironmentVariable("JWT_SECRET", "User")
$env:CORS_ORIGINS = "http://localhost:3000"
Set-Location 'D:\ScaleUp-Project\backend'
py -m uvicorn app.main:app --port 8002
