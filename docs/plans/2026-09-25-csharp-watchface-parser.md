# C# Watchface Binary Parser Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a pure, UI-independent C# reader for the verified 24/24/2 watchface container, including CRC validation, raw/compressed mode selection, and shared payload addresses.

**Architecture:** `KadranStudio.Watchface` contains only immutable models and a `WatchfaceBinReader` over `ReadOnlyMemory<byte>`. The reader has no WPF, FFI, BLE, firmware, or filesystem dependency. Tests construct small in-memory watchfaces that mirror the APK/RealSil evidence; untracked firmware/recon corpora are not required for the unit suite.

**Tech Stack:** C#/.NET 8, `System.Buffers.Binary`, xUnit; no new dependency.

---

## File map

- Create: `kadran-studio-x/KadranStudio/Watchface/WatchfaceBinModels.cs`
- Create: `kadran-studio-x/KadranStudio/Watchface/WatchfaceBinReader.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Watchface/WatchfaceBinReaderTests.cs`
- Create after verification: `docs/RE_CSHARP_WATCHFACE_PARSER_2026-09-25.md`
- This plan is included in the feature commit.

## Task 1: Write red tests for the verified container

- [x] Build an in-memory 240x280 watchface with a 24-byte LE header, one or more 24-byte entries, a 2-byte separator, RGB565-BE payload, and CRC32 over bytes 24..EOF.
- [x] Test header fields (`fileSize`, width/height, screenType, hasBg, isWatchVaild, snNo, reserved tail) and entry fields (`type`, width, height, x/y, animationTime, animationCount, reserved).
- [x] Test the first payload offset formula `24 + entryCount * 24 + 2` for N entries excluding the header.
- [x] Test CRC mismatch and truncated header/table/payload errors.
- [x] Test that `fileSize` is the payload length (`fileLength - 24`) for the known format.

## Task 2: Add raw-mode and shared-payload tests

- [x] Test raw payload sizing as `width * height * 2 * max(animationCount, 1)`.
- [x] Test two entries with the same `picStartAddress` reuse one payload range without advancing the cursor.
- [x] Test entry ordering and sequential non-overlapping raw ranges.
- [x] Test that a zero type after the header terminates the entry table and rejects trailing table bytes.
- [x] Run the tests before the reader and confirm the intended missing-type failure.

## Task 3: Add conditional compressed-mode tests

- [x] Test `compressedMode == false` keeps IDs 1–3/35+ as raw RGB565.
- [x] Test `compressedMode == true` uses the source-backed length table for compressed IDs 1–3, 35–37, 38–42, 43–46, 52–56, 57–70.
- [x] Test compressed size uses the big-endian block length at the payload offset and rejects an out-of-range/short block.
- [x] Test unknown type IDs are preserved as unknown metadata rather than guessed.
- [x] Test the APK preheader bytes `30 10 width_BE height_BE 01 1b` when a compressed fixture is supplied.

## Task 4: Implement the pure reader

- [x] Define immutable header, entry, payload, and parse-error models with explicit unknown fields.
- [x] Implement little-endian readers for header/entry fields and the 2-byte separator.
- [x] Implement CRC32 with initial `0xffffffff`, bytes 24..EOF, and final complement; compare against the header value.
- [x] Implement `Read(ReadOnlyMemory<byte> watchfaceBytes, bool compressedMode = false)`.
- [x] Preserve the exact entry count and expose a separate `HeaderEntryCount` so callers can distinguish the header block from entries.
- [x] Accept zero/0xFF padding only where the RealSil/MP source behavior requires it; do not silently accept arbitrary gaps in watchface entries.
- [x] Keep all error paths explicit with file-relative offsets and expected/actual values.
- [x] Run the tests and confirm all reader tests pass.

## Task 5: Verify and document

- [x] Run a clean build and the full C# test project; require zero failures and record existing CS0067 warnings.
- [x] Verify the raw firmware hash remains `1748504` bytes and SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
- [x] Document the evidence boundary: APK/RealSil format facts are verified, CPU/SoC and auth/DFU semantics remain unknown, and this slice performs no BLE/firmware writes.
- [x] Stage exactly the four approved files (two production files, tests, plan, report as applicable) and commit separately.

## Verification command

From `kadran-studio-x/KadranStudio`:

```powershell
& 'C:\Program Files\dotnet\dotnet.exe' clean '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
& 'C:\Program Files\dotnet\dotnet.exe' test '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
```
