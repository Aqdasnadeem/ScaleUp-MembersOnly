$env:PGHOST = 'localhost'
$env:PGPORT = '5432'
$env:PGUSER = 'postgres'
$env:PGPASSWORD = Read-Host 'postgres password (decisions 1+2 pytest run)'
Set-Location 'D:\ScaleUp-Project\backend'
py -m pytest -q -p no:cacheprovider
