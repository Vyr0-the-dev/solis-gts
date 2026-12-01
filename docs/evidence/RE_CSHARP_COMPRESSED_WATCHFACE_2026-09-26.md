# C# Compressed Watchface Correction — 2026-09-26

## Source finding

The primary APK source `jadx/output/classes5/sources/com/yc/pedometer/dial/Rgb.java` shows that `addHeadBeForeCompress()` creates an 8-byte temporary header:

```text
30 10 width_BE height_BE 01 1b
```

`picDataCompress()` consumes that header but does not retain it in the returned wire payload. The parser reads a 4-byte value at each compressed frame cursor using `bytes4HLExchangeInt()`/`bytes4ToInt()` (little-endian), then advances by `length + 4`. Therefore the previous C# assumption that compressed wire data starts with `30 10 ...` and uses a big-endian length was incorrect.

## Correction

`KadranStudio/Watchface/WatchfaceBinaryParser.cs` now:

- Keeps the APK compressed type set.
- Uses `Math.Max(animationCount, 1)` frames.
- Reads each frame’s 4-byte little-endian block length.
- Adds `4 + blockLength` per frame.
- Rejects truncated/overflowing blocks with `WatchfaceFormatException`.
- Does not decode the compressed RLE pixel stream.

## Tests

Added source-backed in-memory tests for:

- valid single compressed frame;
- truncated compressed block;
- multiple compressed frames;
- existing raw mode and raw compressed-class rejection.

Fresh result:

```text
Passed: 63
Failed: 0
Skipped: 0
```

The four existing CS0067 `BleService.DeviceLost`/`RssiUpdated` warnings remain. No WPF, BLE, OTA, DFU, firmware, or protected artifact was changed. The firmware hash remains `1748504` bytes / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.

## Corpus validation caveat

A later read-only audit of 110 unique vendor artifacts (including 101 official store dials) found zero genuine compressed-mode files. All vendor files tile gaplessly under the raw model. Therefore `compressedMode` is an explicit per-file opt-in, not a switch that should be enabled from the device capability value alone; enabling it for ordinary vendor dials can throw or silently return truncated payloads. See `docs/RE_COMPRESSED_CORPUS_AUDIT_2026-09-26.md`.
