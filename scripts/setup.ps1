param([switch]$Voice, [switch]$ExtraVoices, [switch]$VieNeu)
if ($ExtraVoices) { $Voice = $true }
$ErrorActionPreference = 'Stop'
$projectDir = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $projectDir '.runtime'
$null = New-Item -ItemType Directory -Force -Path $runtime

function Get-ProjectDownload([string]$Url, [string]$Destination) {
    if (Test-Path -LiteralPath $Destination -PathType Leaf) { return }
    $partial = "$Destination.partial"
    & curl.exe --fail --location --silent --show-error --retry 2 --output $partial $Url
    if ($LASTEXITCODE -ne 0) { throw "Tai that bai $Url" }
    Move-Item -LiteralPath $partial -Destination $Destination -Force
}

$uv = Join-Path $runtime 'uv.exe'
if (-not (Test-Path -LiteralPath $uv -PathType Leaf)) {
    $zipPath = Join-Path $runtime 'uv-win-x64.zip'
    Get-ProjectDownload 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip' $zipPath
    Expand-Archive -LiteralPath $zipPath -DestinationPath $runtime -Force
}

$env:UV_PYTHON_INSTALL_DIR = Join-Path $runtime 'python'
$env:UV_CACHE_DIR = Join-Path $runtime 'uv-cache'
$env:UV_PROJECT_ENVIRONMENT = Join-Path $runtime 'venv'
$syncArgs = @('sync', '--project', $projectDir, '--locked', '--python', '3.12', '--managed-python', '--no-progress')
if ($VieNeu) { $syncArgs += @('--extra', 'vieneu') }
if ($Voice) { $syncArgs += @('--extra', 'voice') }
& $uv @syncArgs
if ($LASTEXITCODE -ne 0) { throw 'uv sync that bai' }

$python = Join-Path $env:UV_PROJECT_ENVIRONMENT 'Scripts/python.exe'
if ($Voice -or $VieNeu) {
    $vcRuntime = Join-Path $runtime 'vc-runtime'
    if (-not (Test-Path -LiteralPath (Join-Path $vcRuntime 'msvcp140.dll'))) {
        $appx = Join-Path $runtime 'Microsoft.VCLibs.x64.14.00.Desktop.appx'
        Get-ProjectDownload 'https://aka.ms/Microsoft.VCLibs.x64.14.00.Desktop.appx' $appx
        $null = New-Item -ItemType Directory -Force -Path $vcRuntime
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $archive = [IO.Compression.ZipFile]::OpenRead($appx)
        try {
            foreach ($entry in $archive.Entries) {
                if ($entry.Name -match '^[a-zA-Z0-9_.-]+\.dll$') {
                    $target = Join-Path $vcRuntime $entry.Name
                    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $true)
                }
            }
        } finally {
            $archive.Dispose()
        }
    }
}

if ($Voice) {
    $voices = Join-Path $runtime 'voices'
    $null = New-Item -ItemType Directory -Force -Path $voices
    $base = 'https://huggingface.co/rhasspy/piper-voices/resolve/main/vi/vi_VN/vais1000/medium'
    Get-ProjectDownload "$base/vi_VN-vais1000-medium.onnx" (Join-Path $voices 'vi_VN-vais1000-medium.onnx')
    Get-ProjectDownload "$base/vi_VN-vais1000-medium.onnx.json" (Join-Path $voices 'vi_VN-vais1000-medium.onnx.json')
    if ($ExtraVoices) {
        $extra = @{ '25hours_single/low' = 'vi_VN-25hours_single-low'; 'vivos/x_low' = 'vi_VN-vivos-x_low' }
        $directory = 'https://huggingface.co/rhasspy/piper-voices/resolve/main/vi/vi_VN'
        foreach ($folder in $extra.Keys) {
            foreach ($suffix in '.onnx','.onnx.json') {
                $name = $extra[$folder] + $suffix
                Get-ProjectDownload "$directory/$folder/$name" (Join-Path $voices $name)
            }
        }
    }
    Push-Location $projectDir
    try {
        & $python -c "import os; from pathlib import Path; runtime=os.add_dll_directory(str(Path('.runtime/vc-runtime').resolve())); from piper import PiperVoice; print('Piper', PiperVoice.__name__)"
        if ($LASTEXITCODE -ne 0) { throw 'Kiem tra Piper that bai' }
    } finally {
        Pop-Location
    }
}

if ($VieNeu) {
    & $python -c "import os, sys; from importlib.metadata import version; runtime=os.add_dll_directory(sys.argv[1]); import onnxruntime; from vieneu import Vieneu; print('VieNeu', version('vieneu'), 'ONNX Runtime', onnxruntime.__version__)" $vcRuntime
    if ($LASTEXITCODE -ne 0) { throw 'Kiem tra VieNeu that bai' }
}

& $python -c "import tkinter, sqlite3, imageio_ffmpeg; print('Tk', tkinter.TkVersion, 'SQLite', sqlite3.sqlite_version); print(imageio_ffmpeg.get_ffmpeg_exe())"
if ($LASTEXITCODE -ne 0) { throw 'Kiem tra runtime that bai' }
