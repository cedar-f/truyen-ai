$ErrorActionPreference = 'Stop'
$projectDir = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtimePython = '.runtime/venv/Scripts/python.exe'
$python = if ($env:TRUYEN_AI_PYTHON) {
    $env:TRUYEN_AI_PYTHON
} elseif (Test-Path -LiteralPath (Join-Path $projectDir $runtimePython) -PathType Leaf) {
    Join-Path $projectDir $runtimePython
} else {
    # A worktree can share the original installation while loading its own sources and data.
    $shared = Join-Path (Split-Path -Parent $projectDir) "truyen-ai/$runtimePython"
    if (-not (Test-Path -LiteralPath $shared) -and (Get-Command git -ErrorAction SilentlyContinue)) {
        $common = git -C $projectDir rev-parse --path-format=absolute --git-common-dir
        if ($common) { $shared = Join-Path (Split-Path -Parent $common) $runtimePython }
    }
    $shared
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Chay .\scripts\setup.ps1 truoc.'
}
if (-not $env:HF_HUB_CACHE) { $env:HF_HUB_CACHE = Join-Path (Split-Path -Parent $python) '../../hf-cache' }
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
