$ErrorActionPreference = 'Stop'
$projectDir = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $projectDir '.runtime/venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Chay .\scripts\setup.ps1 truoc.'
}
if (-not $env:HF_HUB_CACHE) { $env:HF_HUB_CACHE = Join-Path $projectDir '.runtime/hf-cache' }
$arguments = $args
if ($arguments.Count -eq 0) { $arguments = @('gui') }
& $python -u -m truyen_ai --project $projectDir @arguments
exit $LASTEXITCODE
