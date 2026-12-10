param(
    [Parameter(Mandatory)][ValidateSet('API','Frontend','Workspace')][string]$Service,
    [ValidateSet('CPU','CUDA')][string]$Device = 'CPU',
    [ValidateRange(0,65535)][int]$Port = 0,
    [string]$EnvironmentPath
)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not $env:RADVERIFY_API_KEY) { throw 'Set RADVERIFY_API_KEY to the same local secret in both terminals.' }
$environment = '.venv_release'
if ($Device -eq 'CUDA') { $environment = '.venv_gpu_release' }
if ($EnvironmentPath) { $environment = $EnvironmentPath }
$python = Join-Path $environment "Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Environment $environment is missing. Run scripts/setup_research.ps1 with the matching device option." }
$env:RADVERIFY_DEVICE = $Device.ToLower()
if ($Service -ne 'Workspace') {
    if ($Port -eq 0) { $Port = 8000 }
    & $python -m uvicorn api_server:app --host 127.0.0.1 --port $Port
} else {
    if ($Port -eq 0) { $Port = 8501 }
    & $python -m streamlit run research_workspace.py --server.address 127.0.0.1 --server.port $Port --server.headless true --browser.gatherUsageStats false
}
exit $LASTEXITCODE
