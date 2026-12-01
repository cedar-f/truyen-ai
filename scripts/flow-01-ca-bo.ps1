[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Story,
    [string]$Manifest,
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
$cliOptions = @()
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

if ($Manifest) {
    $manifestPath = (Resolve-Path -LiteralPath $Manifest).Path
    $manifestFolder = Split-Path -Parent $manifestPath
    $catalog = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($catalog.story -cne $Story -or [string]::IsNullOrWhiteSpace($catalog.title)) {
        throw 'Mục lục cần trường story khớp -Story và title là tên bộ truyện.'
    }

    $stories = ConvertFrom-Json -InputObject ((Invoke-TruyenAi list) -join [Environment]::NewLine)
    $existing = $stories | Where-Object id -CEQ $Story | Select-Object -First 1
    $imported = @($existing.chapters | ForEach-Object { $_.number })
    $seen = [Collections.Generic.HashSet[int]]::new()

    $toImport = foreach ($entry in $catalog.chapters) {
        $number = 0
        if (-not [int]::TryParse([string]$entry.number, [ref]$number) -or $number -lt 1) {
            throw 'Mỗi chương trong mục lục cần number là số nguyên dương.'
        }
        if (-not $seen.Add($number)) { throw "Mục lục có trùng chương $number." }
        if ($number -in $imported) { continue }
        if ([string]::IsNullOrWhiteSpace($entry.title) -or [string]::IsNullOrWhiteSpace($entry.file)) {
            throw "Chương $number cần title và file."
        }
        $source = $entry.file
        if (-not [IO.Path]::IsPathRooted($source)) { $source = Join-Path $manifestFolder $source }
        if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
            throw "Chương $number thiếu tệp nguồn $source."
        }
        [pscustomobject]@{
            Number = $number
            Title = [string]$entry.title
            Source = (Resolve-Path -LiteralPath $source).Path
            SourceUrl = [string]$entry.source_url
        }
    }

    if (-not $existing) {
        $storyArgs = @('add-story', $Story, [string]$catalog.title)
        if ($catalog.style) { $storyArgs += @('--style', [string]$catalog.style) }
        Invoke-TruyenAi @storyArgs
        Write-Host "Đã thêm bộ $Story."
    }
    foreach ($entry in ($toImport | Sort-Object Number)) {
        $chapterArgs = @('add-chapter', $Story, $entry.Number, $entry.Title, $entry.Source)
        if ($entry.SourceUrl) { $chapterArgs += @('--source-url', $entry.SourceUrl) }
        Invoke-TruyenAi @chapterArgs
        Write-Host "Đã nhập chương $($entry.Number) · $($entry.Title)"
    }
}

$progressBefore = ConvertFrom-Json -InputObject ((Invoke-TruyenAi next $Story) -join [Environment]::NewLine)
if ($null -eq $progressBefore.next) {
    Write-Host "Bộ $Story đã hết chương chờ xử lý trong mục lục."
    return
}

$chapterNumber = $progressBefore.next
$chapterScript = Join-Path $PSScriptRoot 'flow-02-tung-chuong.ps1'
$options = @{
    Story = $Story
    Chapter = $chapterNumber
    Data = $Data
    Codex = $Codex
    Effort = $Effort
    ChunkChars = $ChunkChars
    ScenesPerSegment = $ScenesPerSegment
    Audio = $Audio
    LocalPrompts = $LocalPrompts
}
Write-Host "Flow 1 gọi Flow 2 · $Story · chương $chapterNumber"
& $chapterScript @options

$chapterStatus = Invoke-TruyenAi status $Story $chapterNumber
if ($chapterStatus -ne 'Đã xuất video') {
    Write-Host "Chạy lại Flow 1 sau khi hoàn tất bước chờ của chương $chapterNumber."
} else {
    Write-Host "Chương $chapterNumber đã xuất. Xem video và bản bàn giao trước khi tiếp tục."
    $progressAfter = ConvertFrom-Json -InputObject ((Invoke-TruyenAi next $Story) -join [Environment]::NewLine)
    if ($null -ne $progressAfter.next) {
        Write-Host "Lần chạy sau sẽ chọn chương $($progressAfter.next)."
    }
}
