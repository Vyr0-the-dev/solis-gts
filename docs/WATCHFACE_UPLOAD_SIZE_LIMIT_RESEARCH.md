# Watchface Upload Size Limit Research

Date: 2026-06-08

## Conclusion

The watch reports a maximum online dial/watchface data size of:

```text
1,048,576 bytes = 0x00100000 = 1 MiB
```

This comes from the firmware/device capability response to `26 01`, parsed exactly the same way by the official APK.

For FaceLab/Kadran Studio, use:

- Hard reject: `> 1,048,576 bytes`
- Warning zone: `900 KiB - 1 MiB`
- Comfortable safe target: `< 900 KiB`

Update from official-app upload capture:

- Official QCY app uploaded `Blue Dial.bin` successfully.
- Size: `1,017,742` bytes.
- SHA256:
  `566ADCD58545ADADD4E1021FEC103EAC2DBC1F4A30D9692F4D52C953C0E2A0AE`
- Capture:
  `recon/snoop_sessions/20260609_002616_official_dial_upload_small`

This proves files very close to the `1 MiB` reported limit can work when the
file format and transfer pacing are official-compatible. Keep the warning zone
for generated faces because compiler layout, CRC, entry mix, and upload pacing
can still fail before the hard limit.

## Evidence

### APK parser

Official APK parser:

- `jadx/output/classes5/sources/com/yc/pedometer/dial/OnlineDialUtil.java`
- `getDialMaxDataSize(byte[] bArr)` at line 55
- `parsingDdialInformation(...)` stores it at line 188

The APK reads bytes `11..14` from the `26 01` response as a 32-bit big-endian integer:

```java
private int getDialMaxDataSize(byte[] bArr) {
    return ((bArr[11] << 24) & (-16777216))
        | (bArr[14] & UByte.MAX_VALUE)
        | ((bArr[13] << 8) & 65280)
        | ((bArr[12] << GlobalVariable.THURSDAY) & 16711680);
}
```

### Live watch response

Read-only query run:

```text
TX bind: 33 01
RX:      33 04 01
TX time: A3 ...
RX:      A3 ...
TX:      26 01
RX:      26 01 00 00 00 00 00 f0 01 18 01 00 10 00 00 02 01 00 00 00
```

Parsed fields:

```text
dial_no=0x00000000
width=240
height=280
screen=1
max_size=1048576
compat=2
watchface_count=1
```

Relevant max-size bytes:

```text
offset 11..14 = 00 10 00 00
big-endian    = 0x00100000
decimal       = 1,048,576
```

### Practical upload behavior

Observed successful uploads:

- `1,017,742 bytes` official `Blue Dial.bin`: success, official app capture,
  BLE stream reconstructed exactly from snoop
- `806,450 bytes` GIF watchface: success
- `268,850 bytes` GIF watchface: success
- `155,978 bytes` firmware experiment: success
- Stock/rebuilt dials around `361,472 bytes`: success

Prior experiment notes show generated/custom failures become likely around or
above `1 MiB`; one `~1126 KiB` build failed around upload progress `~86%`.
The official `Blue Dial.bin` result narrows this: the watch accepts at least
`1,017,742` bytes, but still advertises a hard `1,048,576` byte max.

## Firmware/partition caveat

Read-only `d0ff/fff4` partition descriptors include entries such as:

- `0x95 = 0x00060000 = 384 KiB`, likely dial/resource partition
- `0x9c = 0x0001a000 = 104 KiB`, likely user data/downloaded dials

These do not directly equal the online dial upload max. The authoritative limit for the BLE online dial protocol is the `26 01` capability value.

Raw firmware search finds many occurrences of byte patterns related to `0x00100000`, so a simple binary grep is not enough to identify the exact firmware handler. The strongest evidence is the firmware capability response and the official APK parser.

## FaceLab sizing math

The watchface format stores pixels as uncompressed RGB565:

```text
bytes_per_frame = width * height * 2
```

For full-screen `240x280` animation:

```text
240 * 280 * 2 = 134,400 bytes per frame
```

Maximum by hard limit, ignoring small headers:

```text
1,048,576 / 134,400 = 7.8 full-screen frames
```

Practical safe full-screen animation:

- 6 frames: about `806 KiB`, tested good
- 7 frames: about `941 KiB`, warning zone
- 8 frames: about `1,075 KiB`, above hard limit, reject

FaceLab should compute exact binary size before upload and use the device-reported `max_size` from `26 01` when available.
