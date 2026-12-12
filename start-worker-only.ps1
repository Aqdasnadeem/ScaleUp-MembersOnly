$env:PGHOST = 'localhost'
$env:PGPORT = '5432'
$env:PGUSER = 'postgres'
$env:PGPASSWORD = Read-Host 'postgres password (to restart the worker with the Part 1 auto-trigger code)'
$env:PGDATABASE = 'scaleup_dev'
Set-Location 'D:\ScaleUp-Project\backend'
py -m app.worker
