$env:PGHOST = 'localhost'
$env:PGPORT = '5432'
$env:PGUSER = 'postgres'
$env:PGPASSWORD = Read-Host 'postgres password (pytest after connection pooling)'
Set-Location 'D:\ScaleUp-Project\backend'
py -m pytest -q -p no:cacheprovider
