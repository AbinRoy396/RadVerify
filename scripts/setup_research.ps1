param([switch]$Cuda)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
py -3.12 -m venv .venv_release
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$python = '.\.venv_release\Scripts\python.exe'
& $python -m pip install -r requirements-release.txt
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$torchIndex = 'https://download.pytorch.org/whl/cpu'
if ($Cuda) { $torchIndex = 'https://download.pytorch.org/whl/cu128' }
& $python -m pip install torch==2.11.0 torchvision==0.26.0 --index-url $torchIndex
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $python -m pip check
exit $LASTEXITCODE
