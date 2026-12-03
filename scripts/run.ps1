$ErrorActionPreference = 'Stop'
$projectDir = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = if ($env:TRUYEN_AI_PYTHON) { $env:TRUYEN_AI_PYTHON } else {
    Join-Path $projectDir '.runtime/venv/Scripts/python.exe'
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Chay .\scripts\setup.ps1 truoc.'
}
if (-not $env:HF_HUB_CACHE) { $env:HF_HUB_CACHE = Join-Path $projectDir '.runtime/hf-cache' }
$arguments = $args
if ($arguments.Count -eq 0) { $arguments = @('gui') }
$previousPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = Join-Path $projectDir 'src'
if ($previousPythonPath) { $env:PYTHONPATH += [IO.Path]::PathSeparator + $previousPythonPath }
try {
    & $python -u -m truyen_ai --project $projectDir @arguments
    $status = $LASTEXITCODE
} finally {
    $env:PYTHONPATH = $previousPythonPath
}
exit $status
