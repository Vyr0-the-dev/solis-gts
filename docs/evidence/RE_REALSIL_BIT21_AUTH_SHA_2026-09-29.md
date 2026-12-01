# RealSil Bit21 / Auth / CRC-SHA Investigation — 2026-09-29

Offline only. No BLE, no writes, no firmware modification. Validator: `%TEMP%\opencode\realsil_validate.py` (throwaway).

## 1. Pack header (source-confirmed)

`f/a.java:88-164`:

- 40-byte header; signature LE16 must equal `0x4D47` (19783)
- bytes 2-5: pack size (BE32)
- bytes 6-37: 32-byte extension
- bytes 38-39: options LE16 → `packVersion = opts & 0x0F`, `dualBank = (opts>>7)&1`, `icType = (opts>>8)&0xFF`
- `packVersion <= 1` → 4-byte indicator; `== 2` → 32-byte indicator; `> 2` → 32-byte indicator
- `bankBlockSize = k * 4` where `k = 4` (v1) or `32` (v2+) → **128** for this pack
- 12-byte record per enabled bit: `downloadAddr` LE32, `size` LE32, `reserved` LE32
- `c(bank)`: `bitNumber >= 16` is bank 2; IC11 additionally includes **bit 24** in bank 1

Measured on `firmware_downloaded.bin` (1,748,504 B):

| Field | Value |
|---|---|
| signature | `0x4D47` |
| packVersion | 3 |
| icType | 11 (0x0B) |
| dualBank | false (bit7 of options clear) |
| indicator | `e8072600` + 28 zero bytes |
| enabled bits | 3, 5, 6, 7, 8, 9, 10, 17, 18, 21 |
| subfiles | 10 |
| bankBlockSize | 128 |
| record table | 40 + 32 = ends at offset **192** |
| data end | 1,741,812 |
| trailing bytes | **6,692** (resource/manifest tail, not a subfile) |

Note: the `packSize` field decoded by the validator (4,103,281,152) does not match the file size; the field is used by the SDK only as an opaque `c` value and is **not** the byte length in this container. Treat it as unverified.

## 2. Per-subfile layout (source-confirmed)

`BaseBinInputStream` constants: `MP_HEADER_BUF_SIZE=512`, `AUTH_HEADER_BUF_SIZE=304`, `DFU_HEADER_BUF_SIZE=12`, `SHA256_LENGTH=32`.

Flow (`.f()` mark-based, used when `MPHEADER_PARSE_FORMAT == 1`):

1. read 512 bytes → `d()` parses MP TLVs
2. if `isNeedReadDfuHeader()` (true for `h/a.java`, IC 10/11/13): mark, **skip 304** auth bytes, read 12-byte DFU header, reset, re-read 12
3. `c()` parses the 12-byte DFU header
4. `parseImageHeaderEx()` reads `260` bytes for icType 11 (else 360) + 32-byte SHA-256 → total 292, stored in `t`; no verification is performed in the SDK (it only logs `sha256=`).

Relation confirmed for all 10 subfiles: `recordSize == 512 + mpDataLength`. For 9 of 10, `mpImageSize == mpDataLength`; **bit21 has no TLV20 and uses TLV4 only** (`mpDataLength = 29980`, `recordSize = 30492`), i.e. the legacy `IMAGE_SIZE_MECHANISM_MP_HEADER_DATA_LENGTH` path rather than `..._IMAGE_SIZE`.

### Extra TLVs found in the real image (not previously known)

| TLV | Subfiles | Value | Meaning |
|---|---|---|---|
| **80** | bit6, bit7 | `BBPro2 Bcut\0` | product/board string |
| **82** | bit6, bit7 | `2023/02/06\0` | build date string |
| **254** | all, but **1** on bit21, **2** on the other nine | `01` / `02` | **resolved as a variant selector**, not data: `g/a.java` accepts type 254, `BaseBinInputStream.d()` has no `case 254` so the value is discarded. bit21 (the legacy TLV4-only, otaVersion 0xFF record) is the only one with `01`; all modern records have `02` |

So bit21's "legacy" flag is byte-level confirmed: `otaVersion=0xFF`, no TLV20, TLV4-only, **TLV254=1** vs **TLV254=2** on every modern subfile.

## 3. Bit21 legacy variant (confirmed)

| bit | otaVersion | TLV20 | TLV4 | TLV17 | TLV254 | TLV80/82 | mpData | record |
|---|---|---|---|---|---|---|---|---|
| 3,5,6,7,8,9,10,17,18 | 0-2 | yes | yes | 0-2 | **2** | bit6/7 only | = mpImageSize | 512 + mpData |
| **21** | **255 (0xFF)** | **no** | **yes** | 255 | **1** | no | 29980 | 512 + 29980 = 30492 |

`g/a.java:25-47` recognises types 32/34/254/1/2/3/4/17-22/80-82. TLV254 carries no parsed field in `BaseBinInputStream.d()`, but the real image shows it is a **1/2 variant selector**: bit21 is the only `01`. Types 80 and 82 are only present on bit6 and bit7 and decode to readable strings `BBPro2 Bcut\0` and `2023/02/06\0`, i.e. a board/product and a build date — a brand-new firmware-internal detail not present in any existing doc.

## 4. 12-byte DFU header (source-confirmed, `h/a.java:17-44`)

Layout is **version-dependent** and the decompiled `getShort()` calls make absolute byte positions ambiguous. Empirically, bytes 6-7 hold a value equal to the MP `imageId` (0x2791, 0x2793, 0x2794, 0x2795, 0x2797, 0x2796, 0x2798, 0x279C, 0x279D), so the SDK's own `log` line labelling offset 6-7 as `crc16` is **wrong or the decompile is misaligned**.

| bit | otaVersion | byte2 (icType) | bytes 3-5 | bytes 6-7 (=imageId) | bytes 8-11 |
|---|---|---|---|---|---|
| 3 | 2 | 0x0B | `00 04 01` | `0x2791` | `00 08 00 00` |
| 5 | 2 | 0x0B | `00 01 01` | `0x2793` | `dc 73 13 00` |
| 18 | 2 | 0x0B | `00 04 01` | `0x279D` | `00 0b 00 00` |
| 21 | 255 | 0x0B | `00 04 01` | `0x27A1` | `1c 71 00 00` |

**RESOLVED by clean decompile + smali verification (`docs/RE_REALSIL_CRC_SHA_CLEAN_DECOMPILE_2026-09-29.md`):**

- The field the SDK logs as `crc16` (`this.r`, short, LE) sits at **header bytes 6-7 in 6 of 7 code paths**; the `h/a` otaVersion>0 branch reads 3-4 due to absolute/relative cursor desync.
- **The SDK never validates it.** All 12 bytecode references to `r` in `com.realsil` are writes or log-only reads.
- **The SDK contains no CRC-16 at all** — no `0x1021`/`0x8005` table anywhere. `BaseDfuTask.a(byte[],int)` is a plain XOR-of-LE16-words checksum with init `0x0000`, computed over the just-written packet buffer (7 call sites) and compared against the *watch's reply*, not the header.
- **The 32-byte field is not locally verified.** There is no SHA-256 in `classes4.dex`; the bytes are copied verbatim and sent to the device via `CMD_CHECK_IMAGE (0x0610)`, and the watch returns the verdict. `parseImageHeaderEx()` reads 292 B (icType 11) or 392 B (else) with the digest at `[260..291]` / `[360..391]`; for QCY dials the **360** branch applies (BinFactory → `h/c` hardcodes icType=3).


## 5. Auth region (304 bytes) — now characterised

The SDK treats it as opaque (`skip(304)`), never parses it. Measured on the real image:

| property | value |
|---|---|
| first 16 bytes | **`FF FF ... FF` on all 10 subfiles** |
| zero bytes | 0-2 per subfile |
| distinct byte values | 168-175 (out of 256) |
| Shannon entropy | **7.11-7.17 bits/byte** (near-random) |
| duplicates across subfiles | 0 (10/10 unique) |
| occurrences elsewhere in the firmware | 1 each (unique to its subfile) |
| last 8 bytes | high-entropy, differs per subfile |

Interpretation: the region is a per-image, high-entropy, unique blob — consistent with a **signature/MAC or encrypted header**, and definitively not a constant header, not a padding blob, and not shared firmware metadata. Whether it is AES-GCM/CCM over the payload cannot be confirmed offline because the key derivation is firmware-internal.

## 6. Open questions (updated after phase 2 + clean decompile)

1. ~~What does TLV254=1 on bit21 mean?~~ **Resolved**: TLV254 is a 1/2 variant selector — bit21 is the only `01`, all modern subfiles are `02`.
2. ~~Where is the CRC16?~~ **Resolved (negatively)**: the field is never validated, and the SDK has no CRC-16 at all; its "crc16" is a device-side check performed by the watch via `CMD_CHECK_IMAGE`.
3. ~~What is hashed by the 32-byte field?~~ **Resolved (negatively)**: there is no SHA-256 in the SDK; the 32 bytes are an opaque digest the **watch** verifies. Meaning of the digest algorithm is firmware-internal.
4. Can the 304-byte auth region be validated locally? No — it is a per-image high-entropy unique blob (7.1-7.2 bits/byte, 10/10 unique) and the key/algorithm is firmware-internal. It is sent to the device, not checked by the SDK.
5. New open item: TLV80 = `BBPro2 Bcut` and TLV82 = `2023/02/06` appear **only on bit6 and bit7** — a board/product id and build date for those two images. Unknown why only those two carry them.


## 7. Conclusion

- Pack header, subfile table, MP TLV grammar, and the `512 + mpDataLength` relation are **source-confirmed and byte-verified** on all 10 subfiles.
- **9/10 subfiles** use the modern `otaVersion 0-2` MP header with both TLV4 and TLV20, and **TLV254=2**.
- **bit21** is the confirmed legacy variant: `otaVersion = 0xFF`, no TLV20, TLV4-only, **TLV254=1**.
- **TLV254 is a resolved 1/2 variant selector**, not an unknown flag.
- **New discovery**: TLV80 (`BBPro2 Bcut`) and TLV82 (`2023/02/06`) exist on bit6/bit7 only — a board id and build date.
- The 304-byte auth region is characterised (7.1-7.2 bits/byte entropy, 10/10 unique) and is a per-image signature/encrypted blob.
- **Both the header "crc16" and the 32-byte digest are device-side checks, not PC-verifiable**: the SDK never validates the CRC (its "crc16" is a packet XOR checksum compared to the watch reply) and contains no SHA-256 at all (the 32 bytes are forwarded verbatim via `CMD_CHECK_IMAGE 0x0610`; the watch decides). See `docs/RE_REALSIL_CRC_SHA_CLEAN_DECOMPILE_2026-09-29.md`.
- Remaining open items are firmware-internal only: the auth key/algorithm, the digest algorithm, and why TLV80/82 exist only on bit6/bit7.
