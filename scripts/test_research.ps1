$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
& .\.venv_release\Scripts\python.exe -m pytest -q @args
exit $LASTEXITCODE
