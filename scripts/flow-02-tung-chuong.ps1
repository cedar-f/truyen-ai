[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Story,
    [Parameter(Mandatory)][ValidateRange(1, [int]::MaxValue)][int]$Chapter,
    [string]$Data,
    [string]$Codex = 'codex',
    [ValidateSet('low', 'medium', 'high')][string]$Effort = 'medium',
    [ValidateRange(120, [int]::MaxValue)][int]$ChunkChars = 1600,
    [ValidateRange(1, 8)][int]$ScenesPerSegment = 4,
    [ValidateSet('Local', 'Manual')][string]$Audio = 'Local',
    [switch]$LocalPrompts
)

$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot 'run.ps1'
$cliOptions = @('--codex', $Codex, '--effort', $Effort)
if ($Data) { $cliOptions += @('--data', $Data) }

function Invoke-TruyenAi {
    $encoding = [Console]::OutputEncoding
    try {
        [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
        & $launcher @cliOptions @args
        if ($LASTEXITCODE -ne 0) {
            throw "Lệnh $($args[0]) dừng với mã $LASTEXITCODE."
        }
    } finally {
        [Console]::OutputEncoding = $encoding
    }
}

$manualCommand = '.\scripts\run.ps1'
if ($Data) { $manualCommand += " --data '$($Data.Replace("'", "''"))'" }

$status = Invoke-TruyenAi status $Story $Chapter
Write-Host "Chương $Chapter · $status"
if ($status -eq 'Chưa dựng') {
    Invoke-TruyenAi draft $Story $Chapter '--chunk-chars' $ChunkChars '--scenes-per-segment' $ScenesPerSegment
}
if ($status -in @('Chưa dựng', 'Chờ duyệt kịch bản')) {
    Write-Host 'Đọc script.json và review.json trong thư mục chương.'
    Write-Host "Nếu đã sửa kịch bản hoặc thiếu báo cáo, chạy $manualCommand review $Story $Chapter"
    Write-Host "Để duyệt, chạy $manualCommand approve $Story $Chapter rồi chạy lại flow."
    return
}

if ($status -eq 'Chờ chuẩn bị hình') {
    $prepareArgs = @('prepare', $Story, $Chapter)
    if ($LocalPrompts) { $prepareArgs += '--local-prompts' }
    Invoke-TruyenAi @prepareArgs
}

$jobs = ConvertFrom-Json -InputObject ((Invoke-TruyenAi jobs $Story $Chapter) -join [Environment]::NewLine)
$pendingImages = @($jobs | Where-Object status -NE 'Đã duyệt')
if ($pendingImages.Count -gt 0) {
    Write-Host 'Việc ảnh đang chờ'
    $pendingImages | Sort-Object kind, id | Format-Table id, status, title -AutoSize | Out-Host
    Write-Host 'Duyệt ảnh mẫu và bối cảnh trước. Xuất prompt cho các việc Chờ ảnh hoặc Cần tạo lại.'
    $readyJob = $pendingImages | Where-Object status -In @('Chờ ảnh', 'Cần tạo lại') |
        Sort-Object kind, id | Select-Object -First 1
    if ($readyJob) {
        Write-Host "Xuất bộ tệp bằng $manualCommand export-job $Story $Chapter $($readyJob.id)"
    }
}

$missingAudio = @()
if ($Audio -eq 'Local') {
    Invoke-TruyenAi tts $Story $Chapter
} else {
    $lines = ConvertFrom-Json -InputObject ((Invoke-TruyenAi lines $Story $Chapter) -join [Environment]::NewLine)
    $missingAudio = @($lines | Where-Object { -not $_.has_audio })
    if ($missingAudio.Count -gt 0) {
        $bundle = Invoke-TruyenAi export-vbee $Story $Chapter
        Write-Host "Bộ lời Vbee tại $bundle"
        Write-Host ("Lượt lời còn thiếu " + ($missingAudio.id -join ', '))
    }
}

if ($pendingImages.Count -gt 0 -or $missingAudio.Count -gt 0) {
    Write-Host 'Chạy lại flow sau khi đã nhập và duyệt ảnh hoặc bổ sung tiếng còn thiếu.'
    return
}

Invoke-TruyenAi render $Story $Chapter '--hide-scene-labels'
