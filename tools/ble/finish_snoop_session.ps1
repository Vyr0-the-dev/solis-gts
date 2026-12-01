param(
    [Parameter(Mandatory = $true)]
    [string]$Session,

    [string]$Adb
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
if ([System.IO.Path]::IsPathRooted($Session)) {
    $SessionPath = $Session
} else {
    $SessionPath = Join-Path $RepoRoot $Session
}
$SessionPath = (Resolve-Path -LiteralPath $SessionPath).Path

if ([string]::IsNullOrWhiteSpace($Adb)) {
    $AdbPath = Join-Path $RepoRoot "platform-tools\adb.exe"
} else {
    $AdbPath = (Resolve-Path -LiteralPath $Adb).Path
}

if (-not (Test-Path -LiteralPath $AdbPath)) {
    throw "adb not found: $AdbPath"
}

$collectLog = Join-Path $SessionPath "collection.txt"
$commands = Join-Path $SessionPath "commands.txt"

function Add-Log {
    param([string]$Text)
    $Text | Out-File -FilePath $collectLog -Append -Encoding utf8
}

function Invoke-AdbOptional {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$AdbArgs
    )

    Add-Log ""
    Add-Log "## adb $($AdbArgs -join ' ')"
    "adb $($AdbArgs -join ' ')" | Out-File -FilePath $commands -Append -Encoding utf8
    $oldErrorActionPreference = $ErrorActionPreference
    $nativePreference = Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue
    $oldNativePreference = $null
    if ($null -ne $nativePreference) {
        $oldNativePreference = $nativePreference.Value
        Set-Variable -Name PSNativeCommandUseErrorActionPreference -Value $false
    }
    $ErrorActionPreference = "Continue"
    try {
        $output = & $AdbPath @AdbArgs 2>&1
        $exitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $oldErrorActionPreference
        if ($null -ne $nativePreference) {
            Set-Variable -Name PSNativeCommandUseErrorActionPreference -Value $oldNativePreference
        }
    }
    $output | Out-File -FilePath $collectLog -Append -Encoding utf8
    Add-Log "exit_code=$exitCode"
}

Add-Log "# Collection started $(Get-Date -Format o)"

$pidFile = Join-Path $SessionPath "logcat.pid"
if (Test-Path -LiteralPath $pidFile) {
    $pidText = (Get-Content -LiteralPath $pidFile -Raw).Trim()
    if ($pidText -match "^\d+$") {
        $logcatProcess = Get-Process -Id ([int]$pidText) -ErrorAction SilentlyContinue
        if ($null -ne $logcatProcess) {
            Stop-Process -Id $logcatProcess.Id -Force
            Add-Log "Stopped logcat process $pidText"
        } else {
            Add-Log "Logcat process $pidText was not running"
        }
    }
}

$bugreportPath = Join-Path $SessionPath "bugreport"
New-Item -ItemType Directory -Force -Path $bugreportPath | Out-Null
Invoke-AdbOptional -AdbArgs @("bugreport", $bugreportPath)

Invoke-AdbOptional -AdbArgs @("pull", "/sdcard/btsnoop_hci.log", $SessionPath)
Invoke-AdbOptional -AdbArgs @("pull", "/data/misc/bluetooth/logs", (Join-Path $SessionPath "bt_logs"))
Invoke-AdbOptional -AdbArgs @("pull", "/data/log/bt", (Join-Path $SessionPath "bt_logs_samsung"))
Invoke-AdbOptional -AdbArgs @("pull", "/sdcard/Android/data/com.qcymall.googleearphonesetup/files", (Join-Path $SessionPath "qcy_files_after"))

$python = Join-Path $RepoRoot "venv\Scripts\python.exe"
$parser = Join-Path $RepoRoot "tools\parse_btsnoop.py"
$summarizer = Join-Path $RepoRoot "tools\summarize_decoded_att.py"
$normalizer = Join-Path $RepoRoot "tools\normalize_btsnoop.py"
$decoded = Join-Path $SessionPath "decoded_att.txt"
$attSummary = Join-Path $SessionPath "att_summary.md"
$normalized = Join-Path $SessionPath "btsnoop_hci_normalized.log"
$candidate = $null

if ((Test-Path -LiteralPath $python) -and (Test-Path -LiteralPath $normalizer)) {
    $bugreportZip = Get-ChildItem -LiteralPath $bugreportPath -Recurse -File -Filter "*.zip" |
        Sort-Object Length -Descending |
        Select-Object -First 1
    if ($null -ne $bugreportZip) {
        Add-Log "Normalizing BTSnoop from bugreport: $($bugreportZip.FullName)"
        & $python $normalizer $bugreportZip.FullName $normalized 2>&1 |
            Out-File -LiteralPath $collectLog -Append -Encoding utf8
        if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $normalized)) {
            $candidate = Get-Item -LiteralPath $normalized
        }
    }
}

if ($null -eq $candidate) {
    $candidate = Get-ChildItem -LiteralPath $SessionPath -Recurse -File |
        Where-Object { $_.Name -match "btsnoop.*\.log$" -or $_.Name -match "snoop.*\.log$" } |
        Sort-Object @{
            Expression = {
                $base = $_.Name.ToLowerInvariant()
                if ($base -eq "btsnoop_hci.log") {
                    0
                } elseif ($base -eq "btsnooz_hci.log") {
                    1
                } elseif ($base.EndsWith(".last")) {
                    3
                } else {
                    2
                }
            }
        }, @{
            Expression = { $_.Length }
            Descending = $true
        } |
        Select-Object -First 1
}

if ($null -ne $candidate -and (Test-Path -LiteralPath $python) -and (Test-Path -LiteralPath $parser)) {
    Add-Log "Decoding BTSnoop candidate: $($candidate.FullName)"
    & $python $parser $candidate.FullName 2>&1 |
        Out-File -LiteralPath $decoded -Encoding utf8
    Add-Log "Decoded output: $decoded"
    $decodedText = Get-Content -LiteralPath $decoded -Raw
    if ($decodedText -notmatch "WREQ|WCMD|NOTIFY|INDICATE|ATT ReadRsp") {
        Add-Log "WARNING: decoded output contains no ATT writes/notifications. Check whether active snoop was full at Bluetooth stack enable."
    }
    if (Test-Path -LiteralPath $summarizer) {
        Add-Log "Summarizing decoded ATT: $attSummary"
        & $python $summarizer $decoded --out $attSummary --quiet 2>&1 |
            Out-File -LiteralPath $collectLog -Append -Encoding utf8
    }
} else {
    Add-Log "No plain btsnoop log decoded. Check bugreport for btsnooz or protected BT logs."
}

$hashPath = Join-Path $SessionPath "SHA256SUMS.txt"
Get-ChildItem -LiteralPath $SessionPath -Recurse -File |
    Where-Object { $_.FullName -ne $hashPath } |
    Get-FileHash -Algorithm SHA256 |
    Sort-Object Path |
    ForEach-Object { "$($_.Hash) $($_.Path)" } |
    Set-Content -Path $hashPath -Encoding ascii

Add-Log "# Collection finished $(Get-Date -Format o)"

Write-Host "Snoop session finished:"
Write-Host $SessionPath
Write-Host "Collection log: $collectLog"
Write-Host "Hashes: $hashPath"
if (Test-Path -LiteralPath $decoded) {
    Write-Host "Decoded ATT: $decoded"
}
if (Test-Path -LiteralPath $attSummary) {
    Write-Host "ATT summary: $attSummary"
}
