param([switch]$Cuda)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$environment = '.venv_release'
$torchIndex = 'https://download.pytorch.org/whl/cpu'
if ($Cuda) {
    $environment = '.venv_gpu_release'
    $torchIndex = 'https://download.pytorch.org/whl/cu128'
}
$python = ".\$environment\Scripts\python.exe"
if (-not (Test-Path $python)) {
    py -3.12 -m venv $environment
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
& $python -m pip install -r requirements-release.txt
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $python -m pip install torch==2.11.0 torchvision==0.26.0 --index-url $torchIndex
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $python -m pip check
exit $LASTEXITCODE
