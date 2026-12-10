param(
    [Parameter(Mandatory)][string]$SourcePath,
    [ValidateSet('phase3','legacy','phase4-encoder','phase4-gate','hc-primary','hc-secondary')]
    [string]$Model = 'phase3'
)
$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'restore_model.py'
py -3.12 $script --model $Model --source $SourcePath
exit $LASTEXITCODE
