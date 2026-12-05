param([Parameter(Mandatory)][ValidateSet('API','Workspace')][string]$Service)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not $env:RADVERIFY_API_KEY) { throw 'Set RADVERIFY_API_KEY to the same local secret in both terminals.' }
$python = '.\.venv_release\Scripts\python.exe'
if ($Service -eq 'API') {
    & $python -m uvicorn api_server:app --host 127.0.0.1 --port 8000
} else {
    & $python -m streamlit run research_workspace.py --server.address 127.0.0.1 --server.headless true
}
exit $LASTEXITCODE
