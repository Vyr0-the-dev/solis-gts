# C# Watchface Parser Evidence — 2026-09-25

## Scope

This slice adds a pure, UI-independent watchface binary reader under `KadranStudio/Watchface`:

- `WatchfaceBinaryParserModels.cs`
- `WatchfaceBinaryParser.cs`
- `KadranStudio.Tests/Watchface/WatchfaceBinaryParserTests.cs`

No WPF UI, BLE, OTA, DFU, firmware, or protected binary paths were changed.

## Implemented contract

- 24-byte little-endian header (`snNo`, `fileSize`, CRC, width, height, screen type, background/valid flags).
- N 24-byte entries followed by a 2-byte separator.
- Payload base `24 + N * 24 + 2`.
- CRC32 over bytes `24..EOF`, initial `0xffffffff`, final complement, compared with header CRC.
- Raw payload sizing `width * height * 2 * max(animationCount, 1)`.
- Shared payload addresses are reused and reported once.
- Entry metadata includes type, width, address, height, x, y, animation time, and animation count.
- Conditional compressed-mode sizing for APK compressed classes (1–3, 35–37, 38–42, 43–46, 52–56, 57–70) reads each frame’s 4-byte little-endian block length; the temporary `30 10 ...` compressor input header is not part of the wire payload.
- `WatchfaceFormatException` reports truncation, CRC mismatch, and format/compressed-preheader errors.

The reader does not decode compressed image rows or render pixels; it validates and exposes the container/payload ranges.

## Verification

Clean verification completed:

```text
Passed: 60
Failed: 0
Skipped: 0
```

The four existing CS0067 `BleService.DeviceLost`/`RssiUpdated` warnings remain. Firmware length/hash stayed `1748504` / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`. Commit: `0f59dad feat: add C# watchface binary parser`; no BLE, firmware, or protected artifact was changed.

> Follow-up correction: the compressed wire interpretation was corrected in `docs/RE_CSHARP_COMPRESSED_WATCHFACE_2026-09-26.md`; the current suite contains 63 tests.
