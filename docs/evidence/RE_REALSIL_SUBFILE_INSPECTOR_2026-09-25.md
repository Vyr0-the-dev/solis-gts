# RealSil Subfile Inspector — 2026-09-25

## Scope

This slice adds a read-only C# inspector on top of `RealSilPackReader`.

It does not decode post-DFU payloads, write extracted files, send BLE commands, perform OTA/DFU, or modify the firmware artifact. It is an evidence/range inspection layer only.

## Implemented files

- `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilSubfileInspectorModels.cs`
- `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilSubfileInspector.cs`
- `kadran-studio-x/KadranStudio.Tests/Firmware/RealSilSubfileInspectorTests.cs`

## Exposed ranges

For each parsed subfile, the inspector exposes four bounded ranges relative to the subfile file offset:

| Name | Relative offset | Length | Meaning |
|---|---:|---:|---|
| `MP header` | 0 | 512 | RealSil MP header/TLV container |
| `Auth/header` | 512 | 304 | Auth/header region; semantics unresolved |
| `DFU header` | 816 | 12 | Raw DFU header bytes |
| `Post-DFU data` | 828 | remaining record bytes | Raw remainder; not claimed to be an image |

For the first repository artifact subfile, the absolute ranges begin at file offsets `192`, `704`, `1008`, and `1020`; the final post-DFU range is 2,756 bytes.

The inspector validates every range against the subfile’s `[FileOffset, FileOffset + RecordSize)` bounds. It exposes raw offsets and lengths only; it never writes or interprets post-DFU data.

## Metadata

Each descriptor carries the existing pack-derived fields:

- bit number
- file offset
- download address
- record size
- part number/chip string
- MP data/image sizes
- OTA/image identifiers
- alternate-header/legacy flag
- manifest prefix/name/header

The descriptor explicitly lists unresolved semantics:

- `AuthHeaderSemantics`
- `DfuHeaderCrcAndSha`
- `PostDfuDataMeaning`
- `BankSelection`

These labels are intentional. The current RealSil/APK evidence does not justify assigning a stronger interpretation.

## Tests

The first implementation test run passed:

```text
Başarısız: 0
Başarılı: 25
Atlanan: 0
Toplam: 25
```

The five inspector tests cover:

- ten descriptors from the real artifact;
- exact first-subfile ranges and bounds;
- all descriptors’ range bounds;
- bit21 legacy/unresolved metadata;
- malformed input rejection.

Tests read `firmware/firmware_downloaded.bin` read-only and mutate only in-memory copies.

## Verification status

The WPF project and test project built successfully. The existing four `CS0067` warnings for unused `BleService.DeviceLost` and `BleService.RssiUpdated` remain; no new warning class was introduced.

Final clean verification and protected firmware hash comparison completed successfully. The five inspector files are included in a separate local feature commit; no BLE, OTA, or firmware write was performed.
