param(
    [string]$EnvFile = (Join-Path $PSScriptRoot '..\..\..\ScaleUp-MembersOnly\backend\.env'),
    [int]$Port = 8000
)

$ErrorActionPreference = 'Stop'
$env:SCALEUP_ENV_FILE = (Resolve-Path -LiteralPath $EnvFile).Path
$env:SCALEUP_API_PORT = "$Port"
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $ErrorActionPreference = 'Continue'
    & '.\.venv\Scripts\python.exe' -c @'
from dotenv import load_dotenv
import os
import uvicorn

if not load_dotenv(os.environ['SCALEUP_ENV_FILE']):
    raise RuntimeError('Could not load the backend environment file')
for key in list(os.environ):
    if key.startswith('PG'):
        del os.environ[key]
os.environ.update({
    'PGHOST': '127.0.0.1',
    'PGPORT': '5432',
    'PGUSER': 'postgres',
    'PGDATABASE': 'scaleup_dev',
    'CORS_ORIGINS': 'http://127.0.0.1:3000,http://localhost:3000',
})
uvicorn.run('app.main:app', host='127.0.0.1', port=int(os.environ['SCALEUP_API_PORT']))
'@
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}
