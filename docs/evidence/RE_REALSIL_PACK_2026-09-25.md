# RealSil Pack Evidence — 2026-09-25

## Scope

This report records the read-only reverse-engineering result for `firmware/firmware_downloaded.bin` and the C# parser slice implemented under `KadranStudio/Firmware/RealSil`.

No BLE write, OTA, DFU, upload, erase, reset, or factory-reset command was sent. The firmware artifact was only read and hashed.

## Primary source chain

The parser design is based on the APK sources, not the older hand-written firmware section map:

- Pack header and subfile records: `jadx/output/classes4/sources/com/realsil/sdk/dfu/f/a.java`
- MP/DFU stream framing: `jadx/output/classes4/sources/com/realsil/sdk/dfu/image/stream/BaseBinInputStream.java`
- MP TLV parser: `jadx/output/classes4/sources/com/realsil/sdk/dfu/g/a.java`
- IC-specific DFU header selection: `jadx/output/classes4/sources/com/realsil/sdk/dfu/h/a.java`
- Image stream dispatch: `jadx/output/classes4/sources/com/realsil/sdk/dfu/k/a.java`
- Device metadata: `jadx/output/classes4/sources/com/realsil/sdk/dfu/model/DeviceInfo.java`

The historical `FIRMWARE_MAP.md` addresses are not treated as validated absolute file offsets.

## Confirmed container layout

For the repository artifact:

- File size: `1,748,504` bytes
- Signature: little-endian `0x4D47`
- Pack options: `0x0B43`
- Pack version: `3`
- Target IC type: `11`
- Header bytes `0..39`: signature, size field, separate 32-byte header extension, options
- Enabled-subfile indicator: bytes `40..71`
- Subfile record table: starts at byte `72`
- Ten enabled bits: `3, 5, 6, 7, 8, 9, 10, 17, 18, 21`
- Sequential subfile data ends at byte `1,741,812`
- Manifest/tail length: `6,692` bytes

The 32 bytes at `6..37` are preserved as `HeaderExtension`; they are not the enabled-subfile indicator. This distinction was found through a failing characterization test and confirmed against `f/a.java`.

## Subfiles

| Bit | Part number | Record size | MP data length | Ota version | Image ID |
|---:|---|---:|---:|---:|---:|
| 3 | RTL8773E | 3,584 | 3,072 | 2 | `0x2791` |
| 5 | RTL8763E | 1,276,380 | 1,275,868 | 2 | `0x2793` |
| 6 | RTL8763EO | 54,224 | 53,712 | 1 | `0x2794` |
| 7 | RTL8763EO | 102,908 | 102,396 | 1 | `0x2795` |
| 8 | RTL8763EWE | 6,968 | 6,456 | 2 | `0x2797` |
| 9 | RTL8763EWE | 8,704 | 8,192 | 1 | `0x2796` |
| 10 | RTL8763EWE | 159,992 | 159,480 | 1 | `0x2798` |
| 17 | RTL8773E | 51,776 | 51,264 | 2 | `0x279c` |
| 18 | RTL8773 | 46,592 | 46,080 | 2 | `0x279d` |
| 21 | RTL8773E | 30,492 | 29,980 | 255/legacy | unavailable in ordinary TLVs |

For every record:

```text
record_size = 512 + MP_data_length
```

## MP and DFU headers

Each subfile begins with a 512-byte MP header. MP TLVs use:

```text
type:   u16 little-endian
length: u8
value:  length bytes
```

Recognized TLVs include:

- `1` bin ID
- `2` bin version
- `3` part number/chip string
- `4` MP data length
- `17` OTA version
- `18` image ID
- `19` flash address
- `20` MP image size
- `21` secure version
- `22` image version
- `254` appears in the legacy bit-21 header

RealSil treats an all-zero or all-`0xFF` remainder as MP padding. The C# reader implements both cases; this was required for bit 9 and confirmed against `g/a.java`.

The normal DFU header is read at subfile offset:

```text
512-byte MP header + 304-byte auth/header region = offset 816
```

The parser preserves the raw 12-byte DFU header and its observed IC byte. It does not guess CRC, SHA, auth, or final CPU semantics.

## Manifest/tail

The tail contains ten UTF-16LE filename entries. Each entry is:

```text
|` + UTF-16LE filename + `:` + 512-byte MP header
```

The MP header in each manifest entry is byte-for-byte identical to the corresponding subfile MP header.

One entry has an additional opaque binary prefix:

- Prefix offset: `1,745,130`
- Prefix length: `88` bytes
- APP_Config manifest marker: `1,745,218`
- APP_Config filename text begins at `1,745,220`: `APP_Config_RH303LD-fd4e428b1d36abd72167dcc923446e2e.bin`
- The 512-byte header ends exactly at `1,745,844`

The prefix begins with bytes resembling:

```text
55 aa ff ff 58 00 00 00 11 00 00 00 ...
```

Its source-level semantics are unresolved. The parser preserves it as `OpaquePrefix` and does not assign it a guessed name or structure.

The ten manifest roles, in subfile order, are:

1. `fsbl_bank0`
2. `app`
3. `dsp_sys_image`
4. `dsp_app_image`
5. `KW215_dsp_config_image`
6. `APP_Config_RH303LD`
7. `VPData_RH303LD`
8. `sys_patch_bank0`
9. `stack_patch_4m_bank0`
10. `platform_ext_image`

## C# implementation and tests

Implemented:

- `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilPackModels.cs`
- `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilPackReader.cs`
- `kadran-studio-x/KadranStudio.Tests/Firmware/RealSilPackReaderTests.cs`

The test suite covers the real artifact plus in-memory malformed variants. The final test run was:

```text
Başarısız: 0
Başarılı: 20
Atlanan: 0
Toplam: 20
```

The WPF project and `facelab_core.dll` built/copy step completed. The final clean test run reported the existing four CS0067 warnings for unused `BleService.DeviceLost` and `BleService.RssiUpdated`; these warnings are outside this slice.

## Unresolved questions

- Exact CPU core and the meaning of every chip-string variant
- Auth bytes at subfile offsets `512..815`
- Full bit-21 legacy MP/DFU semantics
- CRC/SHA validation semantics
- The 88-byte opaque manifest prefix format
- Bank-selection rules for other `protocolType`/IC combinations
- Runtime mapping from each RealSil subfile to the active watch image

These remain explicit unknowns; the parser does not fill them with guesses.
