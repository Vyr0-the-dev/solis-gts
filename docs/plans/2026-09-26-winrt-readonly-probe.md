# WinRT Read-Only GATT Probe Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a separate Windows-platform console probe that uses WinRT Bluetooth GATT for read-only device/service discovery, without changing the active WPF TFM or sending any BLE write.

**Architecture:** Add a portable `WinRtGattProbe.Core` (`net8.0`) for options/report models and a standalone `WinRtGattProbe` (`net8.0-windows10.0.19041.0`) executable for WinRT device/GATT access. The executable resolves the exact watch address through WinRT, enumerates GATT services/characteristics, optionally reads safe identity/battery characteristics, and prints a stable text/JSON summary. All write/CCCD/handshake/upload code is explicitly out of scope. The existing WPF/test TFMs remain unchanged.

**Tech Stack:** C#/.NET 8 Windows platform TFM, WinRT `Windows.Devices.Bluetooth`/`Windows.Devices.Enumeration`, xUnit for pure argument/UUID tests.

---

## File map

- Create: `kadran-studio-x/WinRtGattProbe.Core/WinRtGattProbe.Core.csproj`
- Create: `kadran-studio-x/WinRtGattProbe.Core/WinRtProbeOptions.cs`
- Create: `kadran-studio-x/WinRtGattProbe.Core/WinRtProbeReport.cs`
- Create: `kadran-studio-x/WinRtGattProbe/WinRtGattProbe.csproj`
- Create: `kadran-studio-x/WinRtGattProbe/Program.cs`
- Create: `kadran-studio-x/WinRtGattProbe/WinRtGattSession.cs`
- Modify: `kadran-studio-x/KadranStudio.Tests/KadranStudio.Tests.csproj` (reference Core only)
- Create: `kadran-studio-x/KadranStudio.Tests/WinRtGattProbe/WinRtProbeOptionsTests.cs`
- Create: `docs/RE_WINRT_READONLY_PROBE_2026-09-26.md`

The existing WPF/test projects and their TFMs remain unchanged in this slice.

## Task 1: Write pure option tests

- [x] **Step 1: Test exact MAC parsing**

Parse `78:02:B7:E1:28:10` into a `ulong` address; reject malformed input with a clear `ArgumentException`.

- [x] **Step 2: Test default scan timeout**

An omitted timeout uses a bounded default (10 seconds); invalid/negative values are rejected.

- [x] **Step 3: Test read-only flag defaults**

The probe exposes no write/handshake mode. Options contain only MAC, timeout, and optional identity read.

- [x] **Step 4: Run red tests**

```powershell
& "C:\Program Files\dotnet\dotnet.exe" test "kadran-studio-x\KadranStudio.Tests\KadranStudio.Tests.csproj" --nologo
```

Expected before implementation: option types do not exist.

## Task 2: Implement the standalone WinRT probe

- [x] **Step 1: Create the portable Core and platform executable projects**

`WinRtGattProbe.Core` targets `net8.0` and contains no Windows APIs. `WinRtGattProbe` targets `net8.0-windows10.0.19041.0`, references Core, and contains all WinRT code. The test project references Core only. Do not reference the WPF project, Rust DLL, or Tauri code.

- [x] **Step 2: Implement option parsing**

Parse MAC, timeout, and `--read-identity`; reject unknown flags and missing MAC. Do not add upload/handshake flags.

- [x] **Step 3: Implement read-only session**

Use `BluetoothLEDevice.FromBluetoothAddressAsync` if available (compile-probe verified before use), enumerate `GetGattServicesAsync(BluetoothCacheMode.Uncached)`, and list service/characteristic UUIDs, properties, and handles. Do not write values, write descriptors, subscribe CCCDs, or send `26 01/26 02/0x27/26 03 00`.

- [x] **Step 4: Implement safe identity reads**

Only when `--read-identity` is supplied, read `2A00`/`2A01` and optionally `2A19`; label `2A19` unreliable. No proprietary write/query commands are sent.

- [x] **Step 5: Implement deterministic report/exit codes**

Return 0 for a successful read-only probe, 2 for invalid arguments, 3 for device/ GATT failure. Never retry-write or mutate device state.

## Task 3: Verify and document

- [x] **Step 1: Build the standalone project**

```powershell
& "C:\Program Files\dotnet\dotnet.exe" build "kadran-studio-x\WinRtGattProbe\WinRtGattProbe.csproj" --nologo
```

Expected: 0 errors; no WPF project change.

- [x] **Step 2: Run the full C# suite**

Run the existing WPF test project and require all tests green.

- [x] **Step 3: Write the evidence report**

Document the platform TFM, APIs used, explicit no-write boundary, compile result, and that no live run is performed in this slice.

- [x] **Step 4: Commit separately**

Stage exactly the project, tests, report, and plan; run `git diff --cached --check`; commit as `feat: add read-only WinRT GATT probe`.

## Safety constraints

- No `26 02`, no `33 01` bind, no time sync, no CCCD writes, no OTA/DFU, no upload.
- The probe is a separate tool and is not wired into `BleService` or the UI.
- A later write-capable transport requires a separate plan and explicit live approval.

## Self-review

- No active WPF TFM or layout change.
- No hardware I/O during tests/build.
- The first real WinRT code is isolated from portable protocol/compiler code.
- All device state changes are out of scope.

@1902@
