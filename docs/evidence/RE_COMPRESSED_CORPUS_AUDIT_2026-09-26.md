# Compressed Watchface Corpus Audit — 2026-09-26

**Scope:** read-only offline audit. Does any real watchface `.bin` in this repository use the
compressed payload mode implemented by `Rgb.picDataCompress()`? If so, what is its layout, and
does `KadranStudio/Watchface/WatchfaceBinaryParser.cs` match it?

**Provenance of this audit**

| Item | Value |
|---|---|
| Repo HEAD | `49cd8f9ac3276abb94a37c713addc115f2020738` |
| Firmware audited-against | `firmware/firmware_downloaded.bin` — 1 748 504 B, SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D` |
| Production code modified | **none** |
| Firmware / archives / protected paths modified | **none** |
| BLE performed | **none** |
| Files staged or committed | **none** |
| Analysis scripts | run from `%TEMP%\opencode`, outside the repo |
| Test suite state at audit time | `dotnet test kadran-studio-x/KadranStudio.Tests` → **Passed 76, Failed 0, Skipped 0** |

**Headline result: NO. There is not a single compressed-mode watchface `.bin` anywhere in this
repository.** Every one of the 110 unique vendor artifacts parses gaplessly to EOF under the
plain RGB565 model, including all 27 of them that contain entry type IDs inside the APK's
"compressed class". The C# `compressedMode` branch is therefore currently correct-by-omission
only in the sense that it is never reached — but if it is ever reached it will corrupt or reject
real dials. Details and the exact blast radius are in §4.

---

## 1. Method

All work was read-only. A Python harness outside the repo walked every `.bin` under
`downloaded_dials/`, `downloaded_dials_extracted/`, `watchfaces/` (incl. `watchfaces/qcy_store/`),
`designs/`, `designssweep/`, `kadran_projects/`, `facelab/`, `recon/snoop_sessions/`, `archives/`,
`tools/`, `scripts/`, `logs/`, `test_output/`, de-duplicated by SHA-256 (**223 unique files**),
and applied four independent tests:

1. **CRC** — standard CRC-32 (reflected, poly `0xEDB88320`, init `0xFFFFFFFF`, final XOR) over
   `bytes[24..EOF)`, i.e. a faithful re-implementation of `Rgb.uteDataCrc32()`.
2. **Record-count model** — `Rgb.byteToRgbAarrayInfo()`'s 24-byte record scan, reproduced verbatim.
3. **Raw gapless-tiling test** — the strongest test. For each *unique* `picStartAddress`, the
   interval `[addr, addr + w*h*2*max(animCnt,1))` must (a) be contiguous with the next interval
   and (b) end exactly at EOF. Any gap, overlap, or overrun refutes the model for that file.
4. **Compressed block-chain walk** — a faithful line-for-line port of C#
   `WatchfaceBinaryParser.GetPayloadSize()`'s compressed branch, plus a *coverage* check: how many
   RGB565 pixels the walk actually accounts for versus `w*h*max(animCnt,1)` required.

`downloaded_dials_extracted/**/extracted/` and `node_modules/` were skipped as they contain
derived PNGs and JS, not watchface containers.

### Corpus by provenance

| Provenance | Unique files | Raw-tiling exact | Contains a compressed-class type |
|---|---|---|---|
| `watchfaces/qcy_store/WA22GTSA_35572/bin/` (**official store**) | 101 | **101** | 25 |
| `downloaded_dials/` (**official, downloaded**) | 7 | **7** | 1 |
| `downloaded_dials_extracted/` (**official, extracted**) | 2 | **2** | 1 |
| `kadran_projects/`, `designs/`, `watchfaces/*` local builds | 81 | 32 | 3 |
| `facelab/test-corpus/`, `facelab/samples/` (**synthetic**) | 6 | 2 | 0 |
| `archives/`, `tools/`, `scripts/`, `logs/`, `test_output/` | 26 | 26 | 0 |

**110 unique vendor artifacts. 110/110 tile exactly to EOF under the raw model. Zero exceptions.**

The 51 non-tiling files are *all* deliberately-malformed local probe files —
`designs/oob_*.bin` and `designssweep/oob_*.bin` (the documented out-of-bounds address-space
sweep), plus 3 `facelab/test-corpus` invalid-case files. **No vendor file is in the non-tiling set.**

---

## 2. CONFIRMED ARTIFACT EVIDENCE

Everything in this section is a direct observation of bytes that exist in the repository today.

### 2.1 The container layout, confirmed on 110 vendor files

```
offset 0                24 bytes   WatchConfigInfo
                                  u32[0]  snNo          (real IDs, e.g. 0x00032B55, 0x0150F5BA;
                                                       never the FE FF FF FF sentinel Rgb.SnNo()
                                                       emits — that sentinel only appears in
                                                       freshly phone-generated files)
                                  u32[4]  fileSize      == filesize - 24   (110/110 vendor files)
                                  u32[8]  crc32         == CRC32(bytes[24..EOF))  (110/110)
                                  u16[12] pixelWidth    (240)
                                  u16[14] pixelHeight   (280)
                                  u8 [16] screenType    (0 or 1)
                                  u8 [17] hasBg        (1 in 110/110)
                                  u8 [18] isWatchValid (0xFF in 110/110)
                                  u8[19..23] reserved  (00 FF FF FF FF, or 01 FF FF FF FF)
offset 24               24*N bytes  N x PicTypeConfigInfo, type-sorted ascending
                                  u16[0]  type
                                  u16[2]  picWidth
                                  u32[4]  picStartAddress   <-- absolute file offset
                                  u16[8]  picHeight
                                  u16[10] x
                                  u16[12] y
                                  u16[14] animationTime
                                  u8 [16] animaitonCnt
                                  u8[17..23] reserved (7 bytes)
                                  terminated by a 24-byte all-zero record
offset 24 + 24*N         2 bytes     separator, always 00 00  (110/110)
offset 24 + 24*N + 2               concatenated raw RGB565 payloads, little-endian u16,
                                  row-major, w*h*2*max(animCnt,1) bytes per entry
```

Three invariants held on **110/110** vendor files and are the load-bearing evidence below:

* `entries[0].picStartAddress == 24 + 24*N + 2`
* consecutive unique payload intervals are exactly contiguous (no gap, no overlap)
* the last interval ends at exactly `filesize`

`facelab/packages/core/src/parser.ts` + `constants.ts` (`HEADER_SIZE=24`,
`RESOURCE_RECORD_SIZE=24`, `TERMINATOR_SIZE=2`, `payloadStart = terminatorOffset + 2`) already
encodes this correctly and has **no compressed-mode concept at all**.

### 2.2 Worked proof — `watchfaces/qcy_store/WA22GTSA_35572/bin/7534_Blue_Dial.bin`

1 017 742 bytes, 18 entries. This is the highest-value single artifact in the repository because
it is the **same dial captured three independent ways** (see §2.3), and it contains three
compressed-class type IDs.

```
 rec    off type    w    h anim      addr   rawSize       end  ==nextAddr  comp-class
   1     24    1  240  280    1       458    134400    134858        YES    YES
   2     48    2  240  280    1    134858    134400    269258        YES    YES
   3     72    3  240  280    1    269258    134400    403658        YES    YES
   4     96    4   20   27   14    403658     15120    418778        YES      -
   5    120    5   20   27   14    403658  SHARED with rec4
   6    144   10  240  280    1    418778    134400    553178        YES      -
   7    168   15   27   11   14    553178      8316    561494        YES      -
   8    192   16   22   12    4    561494      2112    563606        YES      -
   9    216   17  240  280    1    563606    134400    698006        YES      -
  10    240   18   94   94    6    698006    106032    804038        YES      -
  11    264   19   11   14   14    804038      4312    808350        YES      -
  12    288   20   28   27   16    808350     24192    832542        YES      -
  13    312   21   12   16   14    832542      5376    837918        YES      -
  14    336   22   21   16    2    837918      1344    839262        YES      -
  15    360   23   22   10    2    839262       880    840142        YES      -
  16    384   29   94   94   10    840142    176720   1016862        YES      -
  17    408   30   11   14   14    804038  SHARED with rec11
  18    432   31   22   10    2   1016862       880   1017742        YES      -

  first record addr == 24 + 24*18 + 2 = 458   -> True
  final cursor == filesize == 1017742        -> EXACT GAPLESS TILING TO EOF
```

Types 1, 2 and 3 are each a **full-screen 240×280 single-frame RGB565 image** (134 400 bytes
each). They are plain pixel planes. There is no block length, no row table, no RLE token.

### 2.3 Three-way corroboration of `7534_Blue_Dial.bin`

Four files in the repository, obtained through three unrelated mechanisms, are **byte-identical**:

| Artifact | Mechanism | Bytes | SHA-256 (first 16) |
|---|---|---|---|
| `watchfaces/qcy_store/WA22GTSA_35572/bin/7534_Blue_Dial.bin` | store download | 1 017 742 | `566adcd58545adad` |
| `recon/snoop_sessions/20260609_002616_official_dial_upload_small/qcy_files_after/Blue Dial.bin` | ADB pull of `/sdcard/Android/data/com.qcymall.googleearphonesetup/files/` | 1 017 742 | `566adcd58545adad` |
| `recon/.../reconstructed_upload_from_att.bin` | reassembled from BLE ATT writes in the snoop | 1 017 742 | `566adcd58545adad` |
| `recon/.../btsnoop_hci_normalized_extracted.bin` | extracted from the normalized btsnoop HCI log | 1 017 742 | `566adcd58545adad` |

One distinct digest across four artifacts. This is the same payload the **watch itself received
over BLE** during the `20260609_002616_official_dial_upload_small` session, and it is raw.

### 2.4 The "compressed class" type IDs are used with RAW payloads

From `Rgb.java:146`:

```java
boolean z4 = z && (r14 < 1 || r14 > 3) && ((r14 < 35 || r14 > 37) && ((r14 < 38 || r14 > 42)
        && ((r14 < 43 || r14 > 46) && ((r14 < 52 || r14 > 56) && (r14 < 57 || r14 > 70)))));
```

i.e. the set `{1..3, 35..37, 38..42, 43..46, 52..56, 57..70}` — reproduced verbatim in C# as
`IsCompressedType()`. Observed across the 110 vendor dials (981 entries):

| | count |
|---|---|
| distinct type IDs seen anywhere in vendor dials | 1–49, 57–60 |
| distinct type IDs in the compressed class that **were** observed | `1, 2, 3, 35, 36, 37, 43, 44, 45, 46, 57, 58, 59, 60` |
| compressed-class type IDs **never** observed | `38–42, 52–56, 61–70` |
| **compressed-class entries examined** | **108** |
| … where the compressed block-chain walk **overruns the file** (refuted) | **72** |
| … where the walk "succeeds" but covers **0 pixels** of the required pixels (false positive) | **36** |
| … genuinely consistent with compressed framing | **0** |

The 27 affected vendor files **all** tile exactly under the raw model (27/27).

`watchfaces/qcy_store/WA22GTSA_35572/bin/7543_Classic_Practical.bin` is the cleanest single
example — **10 of its 14 entries** carry compressed-class type IDs and every one is raw:

```
 rec    off type    w    h anim      addr   rawSize       end  ==nextAddr  comp-class
   8    192   35   18   22   14    288506     11088    299594        YES    YES
   9    216   36   18   22   14    299594     11088    310682        YES    YES
  10    240   37   18   22   14    310682     11088    321770        YES    YES
  11    264   43   21   21   14    321770     12348    334118        YES    YES
  12    288   44   21   21   14    334118     12348    346466        YES    YES
  13    312   45   21   21   14    346466     12348    358814        YES    YES
  14    336   46   21   21   14    358814     12348    371162        YES    YES
  --> final cursor 371162 == filesize 371162  -> EXACT GAPLESS TILING TO EOF
```

Note also that `facelab/packages/core/src/constants.ts` already labels these IDs as ordinary raw
sprites — `0x0039..0x003C` = `TIME_DIGIT_1..4`, `0x0004` = `HOUR_DIGITS`, `0x0005` =
`MINUTE_DIGITS` — with no compression anywhere in the TS pipeline.

### 2.5 The two distinct failure signatures

**Signature A — hard refutation (72 entries).** The first `u32` little-endian at `picStartAddress`
is a pixel word interpreted as an absurd length. Real examples:

```
7488_Crimson_Mars.bin      type=57 addr=351862 rawSize=55216   u32LE=537403400   -> 4+that=537403404 vs file 572726   OVERRUN
7511_Dancing_Orange.bin    type=58 addr=451754 rawSize=182784  u32LE=3766018168  -> file is only 1000106 B                OVERRUN
7517_Neon.bin              type=57 addr=309114 rawSize=44688   u32LE=3243360593  -> file is only 487866 B                 OVERRUN
```

Note the arithmetic in the raw column is exact: `451754 + 182784 = 634538`, which is precisely
the next entry's `picStartAddress`. The compressed model cannot produce that.

**Signature B — silent false positive (36 entries).** The payload region begins with a run of zero
bytes (a black part of the image), so the walk reads `blockLength = 0`, consumes 4 bytes per frame,
and stops cleanly without raising. It returns a **4-byte payload where 1 440 to 134 400 bytes were
due.** This is the more dangerous signature: no exception, wrong data.

```
7534_Blue_Dial.bin  type=1 addr=458     rawSize=134400  first u32 LE = 0x00000000  -> empty frame
Fresh Clock.bin     type=1 addr=242     rawSize=  1440  first u32 LE = 0x00000000  -> empty frame
7495_Colorful_Kite  type=1 addr=290     rawSize=134400  first u32 LE = 0x00000000  -> empty frame
```

### 2.6 The device reports compression support — and the corpus still has no compressed dial

This is the key semantic finding, and it is where the APK's actual gate lives.

`Rgb.byteToRgbAarrayInfo(byte[] bArr, boolean z)` never derives `z` from the file. Its only caller
chain is:

```
PicUtils.dealWithCustomDialData()            PicUtils.java:1300
    boolean z = SPUtil.getInstance(context).getDialScreenCompatibleLevel() >= 2;
PicUtils.java:1318
    Rgb.LogD("...isSupportsCompress = " + z);
```

So the flag is named **`isSupportsCompress`**, it is a **per-device capability**, it is a
**whole-file** switch, and it is persisted in `SharedPreferences` after being parsed out of a watch
response:

```
WatchFaceUtil.parsingDdialInformation(String, byte[])   WatchFaceUtil.java:429
    SPUtil.getInstance(ctx).setDialScreenCompatibleLevel(utedaydo(bArr));
OnlineDialUtil.parsingDdialInformation(...)              OnlineDialUtil.java:189,195
    int dialCompatibleLevel = getDialCompatibleLevel(bArr);
    ...
private int getDialCompatibleLevel(byte[] bArr) {         OnlineDialUtil.java:48-53
    if (bArr.length > 15) return bArr[15] & 0xFF;
    return 0;
}
```

**The actual value for this watch is present in the repository.** In
`recon/snoop_sessions/20260609_001144_official_dial_gallery_open_payload/decoded_att.txt`
(2 occurrences, both identical) the phone issues the dial-capability query and the watch answers:

```
>>> WREQ   h=0012: 2601                                              [YC/Cmd26:01]
<<< NOTIFY h=0014: 26010000000000f0011801001000000201000000          [YC/Cmd26:01]
```

Decoded with the `OnlineDialUtil.getDial*()` offsets (`bArr` includes the 2-byte command echo):

| Field | Offset | Value |
|---|---|---|
| `dialNumber` | `b[2..5]` | `0x00000000` |
| `resolutionWidth` | `b[6..7]` | **240** |
| `resolutionHeight` | `b[8..9]` | **280** |
| `dialScreenType` | `b[10]` | 1 |
| `dialMaxDataSize` | `b[11..14]` | 1 048 576 (1 MiB — matches the `oob_*` 1 MB sweep files) |
| **`dialScreenCompatibleLevel`** | **`b[15]`** | **2** |
| `maxOnlineWatchFaceCount` | `b[16]` | 1 |

Therefore **`isSupportsCompress = (2 >= 2) = true` for the WA22GTSA.**

The resolution 240×280 and the 1 MiB budget independently corroborate that this decode is
correct, and both match the real dial files.

So the situation is:

* The watch **advertises** compression support (level 2).
* The APK's `isSupportsCompress` **evaluates to true**.
* Yet **every** dial in the repository — 110 vendor files including the one BLE-uploaded and
  captured four times — is raw.

This is not a contradiction, and §3.1 explains it.

---

## 3. Why there is no compressed artifact, and what the compressed mode actually is

### 3.1 `compressedMode` is an *encoder-side output choice*, not a stored property

`Rgb.compositePreviewToByte()` (line 566) is the only place compressed bytes are produced:

```java
byte[] bitmapToRgb565Byte = bitmapToRgb565Byte(bitmap);
if (z) {
    bitmapToRgb565Byte = picDataCompress(addHeadBeForeCompress(bitmapToRgb565Byte, w, h));
}
byte[] template = GBUtils...hexStringToBytessForOnlineDial(
        "0a00f0002e160000f0000000000000000100000000000000");
RgbAarrayInfo info = (bArr != null) ? byteToRgbAarrayInfo(bArr, z) : null;
if (info != null) bArr = generationSortArrays(info, template, bitmapToRgb565Byte);
```

Two consequences, both confirmed by the artifacts:

1. **Only the phone's own "custom dial" upload path can emit compressed bytes.** It compresses
   exactly one bitmap — the composited preview layer — and `generationSortArrays()` splices it in
   as the payload of the template entry. The template's type is `0x000A` = **10**, which is *not*
   in the compressed class. Official store dials and BLE-downloaded dials come from the QCY
   backend, not this code path, and are raw. That is why the corpus is 100% raw despite
   `isSupportsCompress == true`.
2. **`z4` is read-side leniency, not a type tag.** When `z` is true the reader *tolerates* a
   compressed block chain for types in `{1..3, 35..37, 38..42, 43..46, 52..56, 57..70}`. The
   official store dials demonstrably put raw payloads in exactly those type IDs, so a reader that
   assumes compressed framing for them — whenever `z` happens to be true — is wrong. The APK's own
   reader has this latent hazard; the type ID alone never justified the compressed assumption, and
   981 vendor entries prove it.

### 3.2 The compressed wire format, as far as the artifact-free evidence supports

`Rgb.picDataCompress()` (line 866) plus `Rgb.addHeadBeForeCompress()` (line 374) imply, for one
frame:

```
input  (after addHeadBeForeCompress):
  30 10 width_BE_hi width_BE_lo height_BE_hi height_BE_lo 01 1B   <- 8-byte scratch header
  <width * height * 2 bytes of little-endian RGB565, row-major>

output (what picDataCompress returns, and therefore what lands on the wire):
  u32  blockLength            <- = 4*height + sum(rowPayloadLength); EXCLUDES its own 4 bytes
  u32  rowLength[height]      <- one per scanline, big-endian-safe via bytes4HLExchange
  u8   rowPayload[0..height]  <- concatenated RLE scanline streams
```

with the per-scanline token stream being `[n, count, hi, lo, hi, lo, …]`, where `n` counts the
pixel-words carried in the token and `count` is the run length capped at 255 — the `r7 == r32` /
`bArr7[0] = (bArr7[0] & 255) + 1` logic at lines 905-912.

Critically, `docs/RE_CSHARP_COMPRESSED_WATCHFACE_2026-09-26.md`'s reading — that the wire payload
*starts with* `30 10 …` and a big-endian length — is **correct about the preheader and wrong about
endianness** for the surviving code, and the current code's `u32` **little-endian** +
`4 + blockLength` advance matches the *reader* in `byteToRgbAarrayInfo()`:

```java
r7 = (r33 == 0) ? bytes4HLExchangeInt(bArr21) + 4 : r7 + bytes4HLExchangeInt(bArr21) + 4;
```

`bytes4HLExchangeInt` → `bytes4ToInt` → `b[0] | b[1]<<8 | b[2]<<16 | b[3]<<24`, i.e. little-endian,
advance by `len + 4`. So the *sizing* logic in the current C# is faithful to the APK reader. The
problem is not the arithmetic — see §4.

### 3.3 The compatibility level is a device capability, not a file field — the direct answer

> *"Determine whether compatibility level/type IDs indicate compressed mode."*

**Neither does, as a file-level discriminator.**

* **Compatibility level** is `dialScreenCompatibleLevel`, byte `b[15]` of the watch's Cmd `26 01`
  response. It is a **device** property, cached in `SharedPreferences`, equal to **2** on this
  watch. It is **not stored in any `.bin` file**. There is no file-level field from which a parser
  could recover it.
* **Type IDs** are the *only* file-visible signal, and they are **provably insufficient**: 108
  vendor entries use compressed-class IDs with raw payloads (0 genuine compressed instances). The
  same IDs carry raw and compressed data depending on which encoder produced the file.

I explicitly tested the plausible alternative hypothesis that `header.screenType` is the
compression switch. It is refuted:

| `screenType` | vendor files | contain a compressed-class type |
|---|---|---|
| 0 | 74 | 18 |
| 1 | 36 | 9 |

`screenType` does not partition the compressed-class entries. All 36 `screenType == 1` files tile
exactly under the raw model, including the 9 that contain compressed-class types.

**Practical consequence:** for a *parser* the only sound default is the raw model — which is what
`compressedMode = false` already does. Compressed mode cannot be auto-detected from file content;
it is out-of-band negotiation state that FaceLab does not yet model.

---

## 4. `WatchfaceBinaryParser.cs` vs. the evidence

`kadran-studio-x/KadranStudio/Watchface/WatchfaceBinaryParser.cs` was **not modified**. This
section reports its measured behaviour.

### 4.1 What is correct

* `IsCompressedType()` is a **faithful, exact** transcription of `Rgb.java:146` — all six ranges
  and both boundaries. ✅
* `GetPayloadSize()`'s compressed arithmetic (little-endian `u32`, `4 + blockLength` per frame,
  `Math.Max(animationCount, 1)` frames) is a **faithful port of the APK reader**. ✅
* The default raw path is **correct on 110/110 vendor files** — 0 throws, 0 mis-sizes. ✅
* The corrected commit `5987439` was right to drop the `30 10 …` preheader requirement and the
  big-endian length. ✅

### 4.2 What is wrong, and the exact blast radius

The **type-ID gate is a file-level discriminator that the evidence refutes.** Measured by running
a line-for-line port of the shipped algorithm over the corpus:

| Provenance | Files | `compressedMode:false` ok | throw | `compressedMode:true` ok | throw | **silent wrong** |
|---|---|---|---|---|---|---|
| VENDOR-STORE | 101 | **101** | 0 | 81 | **20** | **5** |
| VENDOR-DOWNLOADED | 7 | **7** | 0 | 7 | 0 | **1** |
| VENDOR-EXTRACTED | 2 | **2** | 0 | 2 | 0 | **1** |
| LOCAL-GENERATED | 81 | 40 | 41 | 40 | 41 | 3 |
| SYNTHETIC | 6 | 5 | 1 | 5 | 1 | 0 |
| UNKNOWN | 26 | 26 | 0 | 26 | 0 | 0 |

**`compressedMode: true` breaks 27 of 110 real vendor dials (24.5%)** — 20 hard
`WatchfaceFormatException` throws and 7 silent wrong-size payloads:

```
THROWS  7488_Crimson_Mars.bin            Truncated compressed watchface block at offset 351862 (declared=537403400, total=572726)
THROWS  7511_Dancing_Orange.bin          ... at offset 268986 (declared=2704801592, total=1000106)
THROWS  7512_Dancing_Yellow.bin          ... at offset 268982 (declared=268697...)
THROWS  7513_Dancing_green.bin           ... at offset 268982 (declared=1611723...)
THROWS  7514_Colorful_Bubbles.bin        ... at offset 268970 (declared=612508802, total=579434)
THROWS  7517_Neon.bin                    ... at offset 309114 (declared=3243360593, total=487866)
THROWS  7518_Race_Track.bin              ... at offset 271798 (declared=280664...)
THROWS  7521_Mysterious_Green_Leaves.bin ... at offset 268970 (declared=588333...)
THROWS  7522_Maple_Autumn.bin            ... at offset 403520 (declared=524296...)
THROWS  7523_Emoticons.bin               ... at offset 395760 (declared=536879...)
THROWS  7526_Sunset.bin                  ... at offset 367690 (declared=125752...)
THROWS  7527_Purple_Blossoms.bin         ... at offset 335354 (declared=146987...)
THROWS  7547_bloom_yellow.bin            ... at offset 338268 (declared=617293...)
THROWS  7552_orange_circle.bin           ... at offset 353642 (declared=107479...)
THROWS  7560_Tension.bin                 ... at offset 362770 (declared=323772...)
THROWS  7563_Circumference.bin            ... at offset 341634 (declared=637281...)
THROWS  7566_Dripping.bin                ... at offset 375346 (declared=328812...)
THROWS  7586_Dazzling_disc.bin           ... at offset 268970 (declared=401001...)
THROWS  7587_Gorgeous_safflower.bin      ... at offset 338268 (declared=195693...)
THROWS  7588_Dream_City.bin              ... at offset 321846 (declared=656934...)

SILENT  7534_Blue_Dial.bin               18 entries, 16 payloads, 3 compressed-class entries each sized 4 B instead of 134400 B
SILENT  7543_Classic_Practical.bin       14 entries, 14 payloads, 10 compressed-class entries each sized 4 B instead of 11088-12348 B
SILENT  7533_Immerse_Time.bin            18 entries, 14 payloads, 3 short
SILENT  7541_Sports_Camouflage.bin       18 entries, 18 payloads, 3 short
SILENT  7495_Colorful_Kite.bin           11 entries, 11 payloads, 3 short
SILENT  downloaded_dials\Fresh Clock.bin  9 entries,  9 payloads, 3 short
SILENT  downloaded_dials_extracted\FreshClock\watchface.bin   (same file, second copy)
```

The 41 `LOCAL-GENERATED` throws in the `false` column are the deliberate `oob_*` /
`designssweep/*` malformed probes and are correct behaviour, not a finding.

**Mitigating fact: `WatchfaceBinaryParser` currently has no production caller.** A repo-wide grep
for `WatchfaceBinaryParser` returns only the class itself, `WatchfaceBinaryParserTests.cs`, and
Markdown docs. `compressedMode: true` is therefore a **latent** defect — reachable only if someone
wires the parser up and passes the flag. It is not currently breaking the running app.

### 4.3 The test file does not cover the failure

`kadran-studio-x/KadranStudio.Tests/Watchface/WatchfaceBinaryParserTests.cs` builds every input
in memory (`BuildRawContainer()`, `BuildCompressedContainer()`). There is **no golden-file test
against any real `.bin`**. Consequently:

* `Parse_CompressedMode_ReadsLittleEndianFrameLength` and friends pass while
  `compressedMode: true` is wrong for 24.5% of real dials.
* `Parse_CompressedMode_RejectsRawPayloadForCompressedType` **asserts the buggy behaviour as
  correct** — it requires that a raw payload for a compressed-class type be rejected. Against
  `7534_Blue_Dial.bin` that assertion is false.

The 76/76 green suite is therefore **not** evidence that compressed mode works.

---

## 5. SYNTHETIC TESTS (not artifact evidence)

Everything below is locally generated. It carries **zero** evidentiary weight about real hardware
and is listed separately so it cannot be mistaken for the above.

| Path | Generator | Notes |
|---|---|---|
| `facelab/test-corpus/valid/minimal.bin` | `facelab/scripts/generate-corpus.ts` via `npm run generate:corpus` | 134 450 B, 1 resource |
| `facelab/test-corpus/valid/rich-demo.bin` | copy of `facelab/packages/samples/rich-demo.bin` | 402 770 B, 20 resources |
| `facelab/test-corpus/invalid/crc-mismatch.bin` | deliberately corrupted CRC | |
| `facelab/test-corpus/invalid/missing-terminator.bin` | deliberately truncated | |
| `facelab/test-corpus/edge/unknown-type.bin` | deliberately `0xFFFF` type | |
| `facelab/samples/rich-demo.bin`, `facelab/packages/samples/rich-demo.bin` | `generate-rich-demo.ts` | |
| `kadran-studio-x/KadranStudio.Tests/Watchface/WatchfaceBinaryParserTests.cs` | in-memory builders | 6 tests, zero real files |
| `watchfaces/fwtest_*.bin`, `watchfaces/fwexp_*.bin` | `scripts/build_firmware_experiment_faces.py`, `scripts/build_battery_percentage_test_face.py` | firmware-experiment probes |
| `watchfaces/gif_test*.bin`, `watchfaces/test_gif3_fullscreen.bin` | `scripts/build_gif_watchfaces.py` | |
| `designs/*.bin` (incl. `cyan`, `neon`, `gold`, …) | hand-built / generator | |
| `designs/oob_*.bin`, `designssweep/oob_*.bin` | OOB address-space sweep — intentionally malformed | 48 of the 51 non-tiling files |
| `kadran_projects/*/watchface.bin` | Kadran Studio project saves | `tset` and `Vyr0` contain types 1/2/3 |

**Only 3 locally generated files contain a compressed-class type at all** — `tset/watchface.bin`,
`Vyr0/watchface.bin` and `watchfaces/fwtest_analog_hands_123.bin` — and in all three the types
1/2/3 payloads are **raw** (raw tiling exact, first `u32` = 0). They are not compressed examples.
No synthetic file in the repository demonstrates compressed framing either; the only compressed
fixtures that exist are the four in-memory `BuildCompressedContainer` byte arrays in the xUnit file.

---

## 6. UNRESOLVED SEMANTICS

Open questions. None of these is settled by the current evidence, and none should be treated as
determined.

1. **What consumes compressed payloads?** The only producer is
   `Rgb.compositePreviewToByte()` on the phone's custom-dial path, and it attaches the compressed
   bytes to the template entry of **type 10** — which is *outside* the compressed class. Yet the
   reader's `z4` only takes the compressed branch for types inside the class. **So the APK's own
   reader cannot round-trip the APK's own compressed writer.** Unresolved whether the compressed
   output is intended for the *watch firmware* (which decompresses it) rather than for the app, or
   whether the type-10 template is a legacy/incorrect placeholder, or whether a second production
   dial-building path (not in `classes5`) uses a compressed-class type. Resolving this needs either
   a captured phone→watch compressed upload or the watch-side decompressor.

2. **Can a compressed dial ever be *downloaded* and re-read?** The store files prove the backend
   emits raw for the compressed-class types. Whether any backend artifact is compressed is
   unknown — the repo contains no such file, and I have no way to enumerate the live store.

3. **`dialScreenCompatibleLevel` values other than 2.** Only one value is observed (2). The
   `>= 2` threshold implies at least a level 1, and possibly 3+. No sample of any other value exists
   in the repo. The APK log lines that would reveal them
   (`"compatible = …"` from `WatchFaceUtil.parsingDdialInformation`, `"isSupportsCompress = …"`
   from `PicUtils`) are **absent from all seven captured `phone_logcat_all.txt` files** — verified,
   0 hits for both strings — presumably a release-build logging strip, so logcat cannot fill this
   gap retrospectively.

4. **Whether `screenType` (0 or 1) has any bearing on compression.** It does not partition
   compressed-class entries (§3.3), so it is not the switch. Its actual meaning is undetermined
   and it remains unclassified.

5. **The exact RLE token grammar of `picDataCompress()`.** The shape
   `[u32 total][u32 rowLen[height]][rowPayload…]` follows from the code, and the `4 + blockLength`
   advance is confirmed against the reader — but there is **no artifact** to validate a
   decode against. The `bArr7[0] = (bArr7[0] & 255) + 1` token-extension logic, the
   `r8 = height * 4` per-row worst case, and the `r32 != 255` run cap are read from decompiled
   code only. A decoder would be unverified until a real compressed payload exists.

6. **`header.snNo` semantics.** 101 distinct values across 101 vendor store files, e.g.
   `0x00032B55`, `0x0150F5BA`. The store filename prefix `7534_` correlates with `snNo` low
   16 bits (`0x2B55` vs `7534` — *not* an obvious relation), so the field is probably a vendor
   dial/serial ID. `Rgb.SnNo()`'s `FE FF FF FF` sentinel appears in **0** vendor files. Not
   resolved, and not needed for this audit.

7. **Whether the OOB sweep's 1 MiB budget is authoritative.** `dialMaxDataSize` from the watch is
   1 048 576 and `designs/oob_*_1mb.bin` was clearly built against that. Consistent, but the
   practical upload ceiling for a *compressed* custom dial is unknown.

---

## 7. Recommendations (no code changed)

Ordered by evidence strength. All are proposals, not applied changes.

1. **Default to raw and treat `compressedMode` as opt-in-only, never inferred.** The evidence is
   one-sided: 110/110 raw, 0/110 compressed. `IsCompressedType()` must not be used to *decide* the
   mode.
2. **Add golden-file regression tests over the real corpus.** Mount the 110 vendor store dials and
   assert: CRC matches, `entries[0].addr == 24 + 24N + 2`, unique payload intervals tile to EOF,
   and `Parse(data)` succeeds with the correct payload sizes. This is the single highest-value
   change and would have caught the `compressedMode` problem immediately. Note the corpus lives
   under `watchfaces/qcy_store/` and `recon/snoop_sessions/`, which are large and partly
   git-ignored, so a small curated subset (e.g. `7534_Blue_Dial.bin`, `7543_Classic_Practical.bin`,
   `7511_Dancing_Orange.bin`) is the practical starting point — one hit, one refutation, one
   silent-wrong case.
3. **If `compressedMode` is kept, make the raw interpretation authoritative and compressed
   best-effort.** Try the raw size first; only fall back to the block-chain walk when the raw size
   overruns the file. That inverts the current precedence and is strictly safer against this
   corpus. Alternatively, gate compressed mode on a caller-supplied `dialScreenCompatibleLevel`
   sourced from a real Cmd `26 01` exchange, never on type IDs.
4. **Revisit `Parse_CompressedMode_RejectsRawPayloadForCompressedType`.** It encodes the refuted
   assumption as an assertion. It should be replaced by a test that a real compressed-class-type
   dial with a raw payload parses correctly.
5. **Model the `26 01` capability exchange.** `dialScreenCompatibleLevel` is the real gate and is
   the missing input. `KadranStudio/Protocol/` already has `OnlineDialPacketBuilder` /
   `OnlineDialResponseParser`; a `DialCapability` decoder reading `b[6..7]`, `b[8..9]`, `b[10]`,
   `b[11..14]`, `b[15]`, `b[16]` would let FaceLab know the watch's real capability — and would
   immediately confirm level 2 for the GTS.
6. **Leave `facelab/packages/core` alone.** Its raw-only parser already matches the validated
   layout and needs no compressed support.
7. **Do not write a compressed RLE decoder yet.** There is no artifact to test it against (§6.5).
   If one is wanted, the cheapest path to a ground truth is a phone→watch capture of a *custom*
   dial upload with `isSupportsCompress == true`, or the watch-side decompressor in Ghidra.

---

## 8. Reproduction

Analysis scripts (all outside the repository, none committed):

```
%TEMP%\opencode\wfdef.py        corpus walk, header/record model, raw tiling test, compressed walk
%TEMP%\opencode\wfdefsum.py     structural validation, vendor type census, per-file verdicts
%TEMP%\opencode\wfcsharp.py     line-for-line port of WatchfaceBinaryParser.cs + mode comparison
%TEMP%\opencode\wftiling.py     full tiling proof for named files; non-zero "length" examples
%TEMP%\opencode\wfbytes.py      Cmd 26 01 byte-indexed decode; payload head hex
%TEMP%\opencode\wfdialinfo.py   extraction of every 26 01 response from recon/snoop_sessions
```

Test suite, run unmodified, to confirm the repository was left green:

```powershell
Set-Location "kadran-studio-x"
& "C:\Program Files\dotnet\dotnet.exe" test KadranStudio.Tests\KadranStudio.Tests.csproj --nologo -v q
# Başarılı! - Başarısız: 0, Başarılı: 76, Atlanan: 0, Toplam: 76
```

## 9. Cross-references

| Document | Relationship |
|---|---|
| `docs/RE_CSHARP_COMPRESSED_WATCHFACE_2026-09-26.md` | prior commit `5987439`; its endianness correction is confirmed correct, but it claims zero corpus validation — this audit supplies that and refutes its type-ID gate |
| `docs/superpowers/plans/2026-09-26-csharp-compressed-watchface.md` | the plan behind that commit; all fixtures were synthetic |
| `docs/RE_CSHARP_WATCHFACE_PARSER_2026-09-25.md` | the original raw-mode parser work |
| `docs/RE_CSHARP_ONLINE_DIAL_FLOW_2026-09-26.md` | the `26 01`-adjacent write-path protocol; does not decode the capability response |
| `jadx/output/classes5/sources/com/yc/pedometer/dial/Rgb.java` | `byteToRgbAarrayInfo` (L53), `addHeadBeForeCompress` (L374), `compositePreviewToByte` (L566), `picDataCompress` (L866), `stitchArrays` (L1057), `uteDataCrc32` (L1086) |
| `jadx/output/classes5/sources/com/yc/pedometer/dial/PicUtils.java` | L1300 the `isSupportsCompress` gate; L1318 its log line |
| `jadx/output/classes5/sources/com/yc/pedometer/dial/OnlineDialUtil.java` | L48-53 `getDialCompatibleLevel` = `b[15]`; L183-198 the parse+persist |
| `jadx/output/classes5/sources/com/yc/pedometer/dial/acts/open/WatchFaceUtil.java` | L416-434 the alternate parse+persist path |
| `facelab/packages/core/src/parser.ts`, `constants.ts` | raw-only parser matching the validated layout |
