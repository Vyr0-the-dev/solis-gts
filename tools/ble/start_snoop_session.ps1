param(
    [Parameter(Mandatory = $true)]
    [string]$Scenario,

    [string]$Adb,

    [switch]$ClearLogcat,

    [switch]$NoEnableSnoop,

    [switch]$RestartBluetoothForSnoop,

    [switch]$AllowInactiveSnoop,

    [switch]$NoAppFilesBefore,

    [switch]$PreflightOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($Adb)) {
    $AdbPath = Join-Path $RepoRoot "platform-tools\adb.exe"
} else {
    $AdbPath = (Resolve-Path -LiteralPath $Adb).Path
}

if (-not (Test-Path -LiteralPath $AdbPath)) {
    throw "adb not found: $AdbPath"
}

$slug = $Scenario.ToLowerInvariant() -replace "[^a-z0-9_-]+", "_"
$slug = $slug.Trim("_")
if ([string]::IsNullOrWhiteSpace($slug)) {
    throw "Scenario must contain at least one letter or number."
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$SessionPath = Join-Path $RepoRoot "recon\snoop_sessions\$($stamp)_$slug"
New-Item -ItemType Directory -Force -Path $SessionPath | Out-Null

$preflight = Join-Path $SessionPath "01_preflight.txt"
$commands = Join-Path $SessionPath "commands.txt"
$events = Join-Path $SessionPath "events.csv"
$watchNotes = Join-Path $SessionPath "watch_observation.md"
$manifest = Join-Path $SessionPath "00_manifest.md"

function Write-Section {
    param(
        [string]$Title,
        [string]$Path = $preflight
    )
    "`r`n## $Title`r`n" | Out-File -FilePath $Path -Append -Encoding utf8
}

function Invoke-AdbCapture {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$AdbArgs,
        [string]$Path = $preflight,
        [switch]$Optional
    )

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
    $output | Out-File -FilePath $Path -Append -Encoding utf8
    "exit_code=$exitCode" | Out-File -FilePath $Path -Append -Encoding utf8

    if ($exitCode -ne 0 -and -not $Optional) {
        throw "adb failed: $($AdbArgs -join ' ')"
    }
}

"local_time,event,app_screen,watch_state,notes" | Set-Content -Path $events -Encoding utf8
"# Watch observation`r`n`r`n- Scenario: $Scenario`r`n- Start: $(Get-Date -Format o)`r`n" |
    Set-Content -Path $watchNotes -Encoding utf8

$finishCommand = 'powershell -ExecutionPolicy Bypass -File tools\finish_snoop_session.ps1 -Session "{0}"' -f $SessionPath
$manifestLines = @(
    "# Snoop session",
    "",
    "Scenario: $Scenario",
    "",
    "Session path:",
    "",
    $SessionPath,
    "",
    "Start time: $(Get-Date -Format o)",
    "",
    "Clean capture note:",
    "",
    "If this session was started without -RestartBluetoothForSnoop, Samsung bugreport btsnoop may include older traffic from the same Bluetooth stack lifetime.",
    "For clean byte-level scenarios either start with -RestartBluetoothForSnoop, or summarize only appended traffic with:",
    "",
    'venv\Scripts\python.exe tools\summarize_decoded_att.py "<new_session>" --since "<previous_session>" --out "<new_session>\att_summary_delta.md"',
    "",
    "During capture:",
    "",
    "1. Wait 15-30 seconds with the QCY app connected.",
    "2. Perform exactly one app/watch action.",
    "3. Wait 15-30 seconds again.",
    "4. Finish with:",
    "",
    $finishCommand
)
$manifestLines | Set-Content -Path $manifest -Encoding utf8

Write-Section "ADB devices"
Invoke-AdbCapture -AdbArgs @("devices", "-l")

Write-Section "Phone properties"
Invoke-AdbCapture -AdbArgs @("shell", "getprop", "ro.product.model")
Invoke-AdbCapture -AdbArgs @("shell", "getprop", "ro.product.device")
Invoke-AdbCapture -AdbArgs @("shell", "getprop", "ro.build.version.release")
Invoke-AdbCapture -AdbArgs @("shell", "getprop", "ro.build.fingerprint")

Write-Section "Bluetooth snoop mode before"
Invoke-AdbCapture -AdbArgs @("shell", "settings", "get", "global", "bluetooth_btsnoop_default_mode")

if (-not $NoEnableSnoop) {
    Write-Section "Enable Bluetooth snoop"
    Invoke-AdbCapture -AdbArgs @("shell", "settings", "put", "global", "bluetooth_btsnoop_default_mode", "full")
    Invoke-AdbCapture -AdbArgs @("shell", "settings", "put", "global", "bluetooth_btsnoop_log", "1")
    Invoke-AdbCapture -AdbArgs @("shell", "settings", "put", "global", "bluetooth_hci_log", "1")
    Invoke-AdbCapture -AdbArgs @("shell", "settings", "put", "global", "bluetooth_btsnoop_log_path", "/sdcard/btsnoop_hci.log")
    Invoke-AdbCapture -AdbArgs @("shell", "settings", "get", "global", "bluetooth_btsnoop_default_mode")
    Invoke-AdbCapture -AdbArgs @("shell", "settings", "get", "global", "bluetooth_btsnoop_log")
    Invoke-AdbCapture -AdbArgs @("shell", "settings", "get", "global", "bluetooth_hci_log")
    Invoke-AdbCapture -AdbArgs @("shell", "settings", "get", "global", "bluetooth_btsnoop_log_path")

    if ($RestartBluetoothForSnoop) {
        Write-Section "Restart Bluetooth for active snoop"
        Invoke-AdbCapture -AdbArgs @("shell", "svc", "bluetooth", "disable") -Optional
        Start-Sleep -Seconds 4
        Invoke-AdbCapture -AdbArgs @("shell", "svc", "bluetooth", "enable") -Optional
        Start-Sleep -Seconds 8
    }
}

Write-Section "Bluetooth manager"
Invoke-AdbCapture -AdbArgs @("shell", "dumpsys", "bluetooth_manager")

if (-not $NoEnableSnoop -and -not $AllowInactiveSnoop) {
    $preflightText = Get-Content -LiteralPath $preflight -Raw
    $activeSnoop = $null
    if ($preflightText -match "mSnoopLogSettingAtEnable\s*=\s*(\S+)") {
        $activeSnoop = $Matches[1]
    }

    if ($activeSnoop -ne "full") {
        $message = @(
            "Bluetooth snoop is not active in the running stack.",
            "Expected: mSnoopLogSettingAtEnable = full",
            "Actual  : mSnoopLogSettingAtEnable = $activeSnoop",
            "",
            "Re-run with -RestartBluetoothForSnoop, then reopen/reconnect the QCY app before performing the action.",
            "Use -AllowInactiveSnoop only for logcat-only experiments."
        ) -join "`r`n"
        $message | Out-File -FilePath $manifest -Append -Encoding utf8
        throw $message
    }
}

if ($ClearLogcat) {
    Write-Section "Clear logcat"
    Invoke-AdbCapture -AdbArgs @("logcat", "-G", "16M") -Optional
    Invoke-AdbCapture -AdbArgs @("logcat", "-c") -Optional
}

if (-not $NoAppFilesBefore) {
    Write-Section "Pull QCY files before"
    $beforePath = Join-Path $SessionPath "qcy_files_before"
    Invoke-AdbCapture -AdbArgs @("pull", "/sdcard/Android/data/com.qcymall.googleearphonesetup/files", $beforePath) -Optional
}

if ($PreflightOnly) {
    Write-Host "Preflight-only snoop session prepared:"
    Write-Host $SessionPath
    Write-Host "No logcat process was started."
    exit 0
}

$logcatPath = Join-Path $SessionPath "phone_logcat_all.txt"
$logcatErrPath = Join-Path $SessionPath "phone_logcat_all.stderr.txt"
$logcatProcess = Start-Process `
    -FilePath $AdbPath `
    -ArgumentList @("logcat", "-b", "all", "-v", "threadtime") `
    -RedirectStandardOutput $logcatPath `
    -RedirectStandardError $logcatErrPath `
    -PassThru `
    -WindowStyle Hidden

$logcatProcess.Id | Set-Content -Path (Join-Path $SessionPath "logcat.pid") -Encoding ascii

Write-Host "Snoop session started:"
Write-Host $SessionPath
Write-Host ""
Write-Host "Logcat PID: $($logcatProcess.Id)"
Write-Host "Now perform ONE app/watch action, then run:"
Write-Host "powershell -ExecutionPolicy Bypass -File tools\finish_snoop_session.ps1 -Session `"$SessionPath`""
