# RE — SoC / CPU Identity (Offline) — 2026-09-29

**Artifact:** `firmware/firmware_downloaded.bin`
**Size:** 1,748,504 bytes
**SHA-256:** `c6a360cd47c1492c30bd38783676a2b4bd41e56482624819e73dc2487912f13d`

**Scope:** offline only. Firmware bytes + APK/JADX sources + RealSil SDK source.
No BLE, no OTA/DFU, no writes, no firmware modification. The firmware was opened
read-only; every script lives in `%LOCALAPPDATA%\Temp\opencode\`. The only file
written inside the repository is this document.

---

## 0. Executive summary

| Question | Answer | Confidence |
|---|---|---|
| Is the file a raw flash image? | **No.** It is a RealSil OTA **pack** (10 subfiles). | **Confirmed** (byte-verified 10/10) |
| Does any subfile payload begin with an ARM vector table? | **No — none of the 10.** Each code payload begins with a 1,024-byte Realtek image header; the vector/ISR table is not in flash at all. | **Confirmed** |
| Is the code ARM? | **Yes.** Position-dependent XIP ARM Thumb-2 code, 6,433 self-pointers into its own flash window. | **Confirmed** |
| CPU architecture | **ARM M-profile, ARMv7-M or ARMv8-M Mainline.** Cortex-M0/M0+ (ARMv6-M) is **excluded**. | **High** |
| Cortex-M4 vs Cortex-M33 | **Not resolvable from offline evidence.** Both are ARMv7-M/ARMv8-M and indistinguishable in the encodings present. | **Unresolved** (see §9) |
| SoC family | **Realtek RTL8763E** (product line `BB2`, `icType = 11`). | **Confirmed** (multi-source) |
| Exact SoC part | `RTL8763E` (app), `RTL8763EO` (DSP), `RTL8763EWE` (config/VP), `RTL8773E`/`RTL8773` (boot/patch). | **Confirmed** (MP headers + manifest) |

**Bottom line:** the running GTS firmware is a **Realtek RTL8763E**-class SoC running
an **ARM Cortex-M-class M-profile core with at least ARMv7-M** instruction set
(Thumb-2 + BASEPRI/PSP/FAULTMASK + MMFAR/BFAR/DFSR fault model). Existing repo docs
disagree on the exact core (`AUDIT.md` says Cortex-M33, `FIRMWARE_MAP.md` says
Cortex-M4F); **the offline evidence does not settle M4 vs M33 and does settle that
both existing claims about "Cortex-M4F" being *observed* are unfounded.** There is
no FPU instruction in the image, so "M4F" as a *behavioural* claim is not supported
either.

---

## 1. Container recap (re-verified, not re-derived)

```
offset  size  field
0x0000     2  signature LE16 = 0x4D47          (bytes 47 4D)
0x0002     4  packSize field, BE32            = 0xF4931A00 (4,103,281,152) — NOT the file length
0x0006    32  header extension
0x0026     2  options LE16 = 0x0B43 -> packVersion 3, dualBank 0, icType 11
0x0040    32  enabled-subfile bitmap = e8 07 26 00 + 28 zero bytes
0x0048   120  10 x 12-byte subfile records (downloadAddr LE32, size LE32, reserved LE32)
0x00C0       data starts; ends at 0x001A93F4 (1,741,812)
0x1A93F4 6692 trailing manifest region
```

> Note on a legacy claim: the first four bytes really are `47 4D F4 93`, which is
> what `docs/FIRMWARE_MAP.md` reports as an "OTA header magic". The byte observation
> is right; the *interpretation* (that the file is a bare flash image with a 512-byte
> OTA header at 0x0) is superseded by the RealSil pack grammar. `RE_REALSIL_PACK_2026-09-25.md`
> already flagged the old addresses as unvalidated — confirmed.

Per-subfile framing (verified for all 10):

```
subfile = [512 MP header][304 auth][12 DFU header][mpDataLength - 828 payload]
recordSize = 512 + mpDataLength
```

---

## 2. Per-subfile table (Task 1)

MP TLV grammar: `type u16 LE | length u8 | value`. `imageId` and `otaVersion` come
from MP TLV18 / TLV17 and are cross-checked against the 12-byte DFU header.

| bit | role (manifest) | fileOff | recSize | downloadAddr | MP partNumber | otaVer | imageId (DFU[6:7] = TLV18) | secureVersion (TLV21) | imageVersion (MP TLV22, raw) | DFU[8:11] | DFU[8:11] LE32 | payloadOff | payloadLen | payload[0:4] | payload[4:8] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 | fsbl_bank0 | 0x0000C0 | 3,584 | 0x02055000 | `RTL8773E` | 2 | 0x2791 | 0x00 | 0x00143002 (`02301400`) | `00 08 00 00` | 0x00000800 | 0x0003FC | 2,756 | 0xFB4E4603 | 0x11EC0F92 |
| 5 | app | 0x000EC0 | 1,276,380 | 0x0209A000 | `RTL8763E` | 2 | 0x2793 | 0x00 | 0x75201040 (`40102075`) | `DC 73 13 00` | 0x001373DC | 0x0011FC | 1,275,552 | 0xFB4E4603 | 0x11EC0F92 |
| 6 | dsp_sys_image | 0x13889C | 54,224 | 0x021E9000 | `RTL8763EO` | 1 | 0x2794 | 0x00 | 0x01000119 (`19010001`) | `D0 CD 00 00` | 0x0000CDD0 | 0x138BD8 | 53,396 | 0x00000000 | 0x00000000 |
| 7 | dsp_app_image | 0x145C6C | 102,908 | 0x02209000 | `RTL8763EO` | 1 | 0x2795 | 0x00 | 0x01000119 (`19010001`) | `FC 8B 01 00` | 0x00018BFC | 0x145FA8 | 102,080 | 0x00000000 | 0x00000000 |
| 8 | KW215_dsp_config_image | 0x15EE68 | 6,968 | 0x02269000 | `RTL8763EWE` | 2 | 0x2797 | 0x00 | 0x00683D10 (`103d6800`) | `38 15 00 00` | 0x00001538 | 0x15F1A4 | 6,140 | 0x00000000 | 0x00000000 |
| 9 | APP_Config | 0x1609A0 | 8,704 | 0x02273000 | `RTL8763EWE` | 1 | 0x2796 | 0x00 | 0x00000000 | `00 1C 00 00` | 0x00001C00 | 0x160CDC | 7,876 | 0x00000000 | 0x00000000 |
| 10 | VPData | 0x162BA0 | 159,992 | 0x02275000 | `RTL8763EWE` | 1 | 0x2798 | 0x00 | 0x00000000 | `F8 6A 02 00` | 0x00026AF8 | 0x162EDC | 159,164 | 0x00000000 | 0x00000000 |
| 17 | sys_patch_bank0 | 0x189C98 | 51,776 | 0x02080000 | `RTL8773E` | 2 | 0x279C | 0x00 | 0x0018B002 (`02b01800`) | `40 C4 00 00` | 0x0000C440 | 0x189FD4 | 50,948 | 0xFB4E4603 | 0x11EC0F92 |
| 18 | stack_patch_4m_bank0 | 0x1966D8 | 46,592 | 0x02057000 | `RTL8773` | 2 | 0x279D | 0x00 | 0x000F6002 (`02600f00`) | `00 B0 00 00` | 0x0000B000 | 0x196A14 | 45,764 | 0xFB4E4603 | 0x11EC0F92 |
| 21 | platform_ext_image | 0x1A1CE8 | 30,492 | 0x02006000 | `RTL8773E` | 255 | 0x27A1 | absent | absent | `1C 71 00 00` | 0x0000711C | 0x1A2014 | 29,664 | 0xFB4E4603 | 0x11EC0F92 |

### 2.1 Corrections to the task's field assumptions

Three field assumptions in the brief were tested and **refuted by the bytes**:

1. **`imageId` = DFU bytes 6-7** — **CONFIRMED.** On all 10 subfiles, LE16 at DFU
   offset 6-7 equals MP TLV18 exactly (`0x2791 … 0x27A1`).
2. **`imageVersion` = DFU bytes 8-11 (otaVersion > 0)** — **REFUTED.** DFU[8:11]
   is **not** a version. It equals `mpDataLength - 1024` on **10 of 10** subfiles:

   | bit | DFU[8:11] LE32 | mpDataLength | difference |
   |---|---|---|---|
   | 3 | 2,048 | 3,072 | 1,024 |
   | 5 | 1,274,844 | 1,275,868 | 1,024 |
   | 6 | 52,688 | 53,712 | 1,024 |
   | 7 | 101,372 | 102,396 | 1,024 |
   | 8 | 5,432 | 6,456 | 1,024 |
   | 9 | 7,168 | 8,192 | 1,024 |
   | 10 | 158,456 | 159,480 | 1,024 |
   | 17 | 50,240 | 51,264 | 1,024 |
   | 18 | 45,056 | 46,080 | 1,024 |
   | 21 | 28,956 | 29,980 | 1,024 |

   The constant 1,024 is a **1,024-byte image header** at the start of every
   post-DFU payload. DFU[8:11] is therefore the *body size* after that header
   (i.e. the `image_length` of the `fs_code_image_header_t` framing), and the field
   is the one `h/a.java` discards for `otaVersion > 0`.
3. **`secureVersion` = TLV21 as LE16** — TLV21 has **length 1**, value `0x00`, on all
   9 modern subfiles; it is **absent** on bit 21. Reading it as LE16 yields nothing.

**The real image version is MP TLV22 — and it is duplicated inside the image header
at payload+0x54.** Verified equal on all 9 subfiles that carry TLV22. For bit 21
(TLV22 absent) the image header still supplies `0x00016002`.

### 2.2 Raw MP TLV dump (all subfiles)

```
bit 3 : t1=0007 t2=02000000 t3='RTL8773E' t4=000c0000 t17=02 t18=9127 t20=000c0000 t21=00 t22=02301400
bit 5 : t1=0003 t2=01000000 t3='RTL8763E' t4=dc771300 t17=02 t18=9327 t20=dc771300 t21=00 t22=40102075
bit 6 : ... t3='RTL8763EO' t4=d0d10000 t17=01 t18=9427 t21=00 t22=19010001
        t32=100400004994000501000119  t80='BBPro2 Bcut' t82='2023/02/06' t254=02
bit 7 : ... t3='RTL8763EO' t4=fc8f0100 t17=01 t18=9527 t21=00 t22=19010001
        t32=100400004994020601000119  t80='BBPro2 Bcut' t82='2023/02/06' t254=02
bit 8 : t1=1004 t2=0000683d t3='RTL8763EWE' t4=38190000 t17=02 t18=9727 t21=00 t22=103d6800
bit 9 : t1=0004 t2=02060068 t3='RTL8763EWE' t4=00200000 t17=01 t18=9627 t21=00 t22=00000000
bit10 : t1=0009 t2=02060068 t3='RTL8763EWE' t4=f86e0200 t17=01 t18=9827 t21=00 t22=00000000
bit17 : t1=0102 t2=02000000 t3='RTL8773E'  t4=40c80000 t17=02 t18=9c27 t21=00 t22=02b01800
bit18 : t1=0202 t2=01000000 t3='RTL8773'   t4=00b40000 t17=02 t18=9d27 t21=00 t22=02600f00
bit21 : t1=0502 t2=02001600 t3='RTL8773E'  t4=1c750000 t17=ff t254=01
```

### 2.3 12-byte DFU header byte map

| bit | b0 | b1 | b2 | b3 | b4 | b5 | b6-7 | b8 b9 b10 b11 |
|---|---|---|---|---|---|---|---|---|
| 3 | 0xA3 | 0xFC | 0x0B | 0x00 | 0x04 | 0x01 | 0x2791 | 00 08 00 00 |
| 5 | 0x4E | 0xE6 | 0x0B | 0x00 | 0x01 | 0x01 | 0x2793 | DC 73 13 00 |
| 6 | 0xF7 | 0xD7 | 0x0B | 0x00 | 0x00 | 0x01 | 0x2794 | D0 CD 00 00 |
| 7 | 0x3E | 0x34 | 0x0B | 0x00 | 0x00 | 0x01 | 0x2795 | FC 8B 01 00 |
| 8 | 0x73 | 0x8A | 0x0B | 0x00 | 0x00 | 0x01 | 0x2797 | 38 15 00 00 |
| 9 | 0xC0 | 0x09 | 0x0B | 0x00 | 0x00 | 0x05 | 0x2796 | 00 1C 00 00 |
| 10 | 0x05 | 0x45 | 0x0B | 0x00 | 0x00 | 0x05 | 0x2798 | F8 6A 02 00 |
| 17 | 0x6E | 0x65 | 0x0B | 0x00 | 0x04 | 0x01 | 0x279C | 40 C4 00 00 |
| 18 | 0xFB | 0x28 | 0x0B | 0x00 | 0x04 | 0x01 | 0x279D | 00 B0 00 00 |
| 21 | 0xE6 | 0x0C | 0x0B | 0x00 | 0x04 | 0x01 | 0x27A1 | 1C 71 00 00 |

`b2 == 0x0B == 11` on 10/10 (icType). `b0/b1` vary per image and are not yet
assigned a name; `b3..b5` correlate with image class (`00 00 05` on the two
RTL8763EWE data images, `00 04 01` on the boot/patch images, `00 01 01` on `app`).

---

## 3. Vector-table plausibility verdict (Task 2)

### 3.1 The literal question

| subfile | payload[0:4] (would-be initial SP) | SP plausible? | payload[4:8] (would-be reset vector) | thumb bit? | reset plausible? | verdict |
|---|---|---|---|---|---|---|
| bit 3 | `0xFB4E4603` | **NO** — not in `0x2000xxxx-0x2004xxxx`, not a flash alias | `0x11EC0F92` | **no** (even) | n/a | **not a vector table** |
| bit 5 | `0xFB4E4603` | **NO** | `0x11EC0F92` | **no** | n/a | **not a vector table** |
| bit 6 | `0x00000000` | weak (0x0000xxxx alias, but 0 is never a valid initial SP) | `0x00000000` | no | n/a | **not a vector table** (erased-flash data image) |
| bit 7 | `0x00000000` | weak | `0x00000000` | no | n/a | **not a vector table** |
| bit 8 | `0x00000000` | weak | `0x00000000` | no | n/a | **not a vector table** |
| bit 9 | `0x00000000` | weak | `0x00000000` | no | n/a | **not a vector table** |
| bit 10 | `0x00000000` | weak | `0x00000000` | no | n/a | **not a vector table** |
| bit 17 | `0xFB4E4603` | **NO** | `0x11EC0F92` | no | n/a | **not a vector table** |
| bit 18 | `0xFB4E4603` | **NO** | `0x11EC0F92` | no | n/a | **not a vector table** |
| bit 21 | `0xFB4E4603` | **NO** | `0x11EC0F92` | no | n/a | **not a vector table** |

**0 of 10 payloads contain a plausible Cortex-M vector table at offset 0.**

### 3.2 What the payload actually is

The 5 code payloads (bits 3, 5, 17, 18, 21) all begin with a **byte-identical
16-byte signature**, and the 5 data payloads (bits 6-10) begin with 32 zero bytes:

```
code images:  03 46 4E FB 92 0F EC 11 9B F7 67 70 0E 6F E3 03   (5/5 identical)
data images:  00 00 00 00 00 00 00 00 ... 00 00                 (5/5 all-zero, first 32 B)
```

The following 1,024 bytes are a Realtek **code-image header**:

| offset | bit 3 | bit 5 | bit 17 | bit 18 | bit 21 | meaning |
|---|---|---|---|---|---|---|
| +0x00..0x0F | `03464efb…` | same | same | same | same | 16-byte image signature |
| +0x10 | 0x0028A800 | **0x0209A400** | 0x002000C0 | 0x00203900 | 0x00200000 | unresolved field |
| +0x14 | **0x02055400** | **0x0209A400** | 0x02089580 | 0x0205F418 | 0x0200D408 | code entry address (inside own flash window) |
| +0x18 | 0x00000800 | 0x00000000 | — | — | — | — |
| +0x1C | 0x02055000 | 0x0209A000 | 0x02080000 | 0x02057000 | 0x02006000 | **== downloadAddr (10/10)** |
| +0x24 | 0x5A5A12A5 | 0x5A5A12A5 | 0x5A5A12A5 | 0x5A5A12A5 | 0x5A5A12A5 | header magic (also present in all 5 data images) |
| +0x54 | 0x00143002 | 0x75201040 | 0x0018B002 | 0x000F6002 | 0x00016002 | **image version == MP TLV22** |
| +0x58..0x5B | `69728afb` → `fb8a7269` | `b2360085` | `342b83e2` → `e2832b34` | `b7bdf792` → `92f7bdb7` | `1bdb5ba2` → `a25bdb1b` | binary id; **matches the hash embedded in the manifest filename** for all 4 `MP-v*` images |
| +0x5C..0x63 | `dev#####` | 0 | `dev#####` | `dev#####` | `dev#####` | board/dev placeholder |
| +0x64… | high-entropy (signature blob) | | | | | |

**Code begins at payload+0x400** (flash `downloadAddr + 0x400`), exactly as the
`mpDataLength - 1024` arithmetic predicts. First instructions at each entry:

```
bit  3 @file 0x0007FC (flash 0x02055400): FFBE B908 2000 E7EE 2110 4638 F585 F8AA
bit  5 @file 0x0015FC (flash 0x0209A400): 60E0 F0B4 FCED BD1F B510 F0B4 FD52 BD10
bit 17 @file 0x18A3D4 (flash 0x02080400): EA4F 0030 4770 0000 EA4F 0030 4770 0000
bit 18 @file 0x196E14 (flash 0x02057400): 48D6 F007 F96C 602C F8C9 6000 B005 E8BD
bit 21 @file 0x1A2414 (flash 0x02006400): F240 50F4 F006 FA28 F8BD 2000 F44F 417F
```

`bit 5` is the cleanest: `F0B4 60E0` = `PUSH {r4, r5, r11, lr}` and
`FCED BD1F` = `BL` + `POP {pc}` — a textbook Thumb-2 function prologue/epilogue,
word-aligned, immediately at the 0x400 boundary.

### 3.3 An exhaustive scan for a vector table anywhere in the file

A strict scan of all 1,748,504 bytes (every 4-byte offset) for
`SP ∈ [0x20000000,0x20100000]` with `SP % 4 == 0` **and** a run of ≥ 8 consecutive
thumb-set handlers in a plausible code range produced **0 hits**.

A looser scan (SP in SRAM + any thumb-set reset) produced 229 hits, **all
false positives** — their entry-2/entry-3 words are implausible, and none of the
reset vectors land inside the owning subfile's flash window
(`resetRelOffsetInPayload == null` for 229/229).

**Conclusion: there is no Cortex-M vector table anywhere in this 1.67 MB artifact.**

---

## 4. Auth region as a vector table (Task 3) — negative

| bit | auth[0:4] | auth[4:8] | thumb bit on auth[4:8] | 0xFF bytes in the 304 | non-zero bytes |
|---|---|---|---|---|---|
| 3 | `0xFFFFFFFF` | `0xFFFFFFFF` | set (but 0xFFFFFFFE is not a code address) | 16 | 302/304 |
| 5 | `0xFFFFFFFF` | `0xFFFFFFFF` | set | 18 | 303/304 |
| 6 | `0xFFFFFFFF` | `0xFFFFFFFF` | set | 17 | 303/304 |
| 7 | `0xFFFFFFFF` | `0xFFFFFFFF` | set | 16 | 303/304 |
| 8 | `0xFFFFFFFF` | `0xFFFFFFFF` | set | 18 | 303/304 |
| 9 | `0xFFFFFFFF` | `0xFFFFFFFF` | set | 16 | 303/304 |
| 10 | `0xFFFFFFFF` | `0xFFFFFFFF` | set | 19 | 304/304 |
| 17 | `0xFFFFFFFF` | `0xFFFFFFFF` | set | 16 | 303/304 |
| 18 | `0xFFFFFFFF` | `0xFFFFFFFF` | set | 19 | 304/304 |
| 21 | `0xFFFFFFFF` | `0xFFFFFFFF` | set | 17 | 303/304 |

**The auth region is not a vector table on any subfile.** All 10 begin with 16-19
`0xFF` bytes, then a high-entropy blob — consistent with the earlier entropy finding
in `RE_REALSIL_BIT21_AUTH_SHA_2026-09-29.md` §5. The startup code is not in the
auth region either.

### 4.1 Where the vector table actually is: SRAM, and the firmware says so

The app image contains two unambiguous strings, both at file offsets inside **bit 5
(`app`)** payload:

```
0x6D390 (app payload+0x6C194)  'Can not move ISR to flash!'
0x6D3AC (app payload+0x6C1B0)  'Can not update vector table in ROM!'
```

This is the classic Realtek **ROM-patch** architecture: the mask ROM at `0x1000_xxxx`
boots, loads the FSBL, and the ISR / exception vector table is **relocated into SRAM**
rather than kept in flash. This fully explains why no vector table is present in any
deliverable image, and it is the reason the "vector table plausibility" question can
only ever be answered negatively for this artifact.

Corroborating pointer census in the `app` payload (2-byte aligned sweep):

| region | pointer count | distinct | span |
|---|---|---|---|
| `0x0209A000`+… (own flash window) | 6,433 | 6,042 | `0x0209A400` … `0x021CF8B6` |
| `0x2000_0000`-class (main SRAM) | 2,010 | 1,331 | up to `0x200FF8B4` |
| `0x1100_0000`-class (code SRAM) | 492 | 145 | `0x1100E9CC` … `0x11EEF8A4` |
| `0x1000_0000`-class (ROM/XIP) | 162 | 21 | — |

The 6,433 self-pointers into `0x0209A000 … 0x021D19DC` are decisive: the `app` image
is a **position-dependent XIP ARM image linked to flash base 0x0209A000**. There is no
other architecture family that produces this pattern.

---

## 5. String census (Task 4)

Requested keywords: `Cortex-M`, `ARMv`, `CM0/CM3/CM4/CM33`, `RT-Thread`, `FreeRTOS`,
`Realtek`, `8763`, `8773`, `BBPro`, `Bcut`, plus `\0`-delimited product/chip strings.

### 5.1 Negative results (searched, zero hits anywhere in 1,748,504 bytes)

| pattern | hits |
|---|---|
| `Cortex` / `Cortex-M` / `cortex` | **0** |
| `ARMv` / `armv` | **0** |
| `CM0`, `CM1`, `CM3`, `CM4`, `CM7`, `CM33`, `CM23`, `CM55` as a standalone token | **0** |
| `RT-Thread` / `RTThread` | **0** |
| `FreeRTOS` / `freertos` | **0** |
| `RTOS` (as a token) | **0** |
| `FPU`, `hard-float`, `__aeabi`, `__GNUC__`, `__CC_ARM`, `__iar` | **0** |
| `PendSV`, `SysTick`, `TrustZone`, `SAU`, `IDAU`, `riscv` | **0** |

The firmware never names its own CPU, its RTOS, or its compiler. (One `vPortFree_patch`
symbol at `0x193406` in `sys_patch` hints at a FreeRTOS-*derived* scheduler, but
Realtek patches it out; it is not evidence of FreeRTOS.)

### 5.2 All positive hits (36), with ±16-byte context

Region key: **MP** = MP header (metadata, already known) · **PAY** = subfile payload
(actual firmware) · **TAIL** = trailing manifest.

| # | offset | region | subfile | string | keywords |
|---|---|---|---|---|---|
| 1 | 0x00000CE (206) | MP | 3 | ` RTL8773E` | 8773 |
| 2 | 0x0000ECE (3790) | MP | 5 | ` RTL8763E` | 8763 |
| 3 | 0x0001F7C (8060) | **PAY** | 5 | `rxi 300 PSP = 0x%x` | rxi |
| 4 | 0x00021BC (8636) | **PAY** | 5 | `RXI300 ERROR` | RXI |
| 5 | 0x001B754 (112468) | **PAY** | 5 | `RTL8763E LE` | 8763 |
| 6 | 0x001B760 (112480) | **PAY** | 5 | `RTL8763E` | 8763 |
| 7 | 0x0061CF3 (400627) | **PAY** | 5 | `oAT+XAPL=005D-8763-E,6` | 8763 |
| 8 | 0x0099688 (628360) | **PAY** | 5 | `root@BBPRO:/# ` | BBPRO |
| 9 | 0x00996B0 (628400) | **PAY** | 5 | `root@BBPRO:%s` | BBPRO |
| 10 | 0x009FF5C (655196) | **PAY** | 5 | `[OTP]Warning: Flash not supported! Please contact Realtek.` | Realtek |
| 11 | 0x0129028 (1216552) | **PAY** | 5 | `RXI300 REG DUMP:PLD0 = 0x%x, PLD1 = 0x%x, ID = 0x%x, ADR0 = 0x%x, ADR1 = 0x%x, CODE = 0x%x` | RXI |
| 12 | 0x0129088 (1216648) | **PAY** | 5 | `^^^ Welcome to Realtek BBPRO Terminal      ^^^` | Realtek, BBPRO |
| 13 | 0x01388AA (1280170) | MP | 6 | ` RTL8763EO` | 8763 |
| 14 | 0x01388FF (1280255) | MP | 6 | `BBPro2 Bcut` | BBPro, Bcut |
| 15 | 0x0145C7A (1334394) | MP | 7 | ` RTL8763EO` | 8763 |
| 16 | 0x0145CCF (1334479) | MP | 7 | `BBPro2 Bcut` | BBPro, Bcut |
| 17 | 0x015EE76 (1437302) | MP | 8 | ` RTL8763EWE` | 8763 |
| 18 | 0x01609AE (1444270) | MP | 9 | ` RTL8763EWE` | 8763 |
| 19 | 0x0160FA6 (1445798) | **PAY** | 9 | `RTL8763E` | 8763 |
| 20 | 0x0160FCE (1445838) | **PAY** | 9 | `RTL8763E` | 8763 |
| 21 | 0x0162BAE (1452974) | MP | 10 | ` RTL8763EWE` | 8763 |
| 22 | 0x0189CA6 (1612966) | MP | 17 | ` RTL8773E` | 8773 |
| 23 | 0x01966E6 (1664742) | MP | 18 | ` RTL8773` | 8773 |
| 24 | 0x01A1CE6 (1711334) | MP | 21 | ` RTL8773E` | 8773 |
| 25 | 0x01A949C (1741980) | TAIL | — | ` RTL8773E` | 8773 |
| 26 | 0x01A96F6 (1742582) | TAIL | — | ` RTL8763E` | 8763 |
| 27 | 0x01A999A (1743258) | TAIL | — | ` RTL8763EO` | 8763 |
| 28 | 0x01A99EF (1743343) | TAIL | — | `BBPro2 Bcut` | BBPro, Bcut |
| 29 | 0x01A9C3E (1743934) | TAIL | — | ` RTL8763EO` | 8763 |
| 30 | 0x01A9C93 (1744019) | TAIL | — | `BBPro2 Bcut` | BBPro, Bcut |
| 31 | 0x01A9EF8 (1744632) | TAIL | — | ` RTL8763EWE` | 8763 |
| 32 | 0x01AA1C2 (1745346) | TAIL | — | ` RTL8763EWE` | 8763 |
| 33 | 0x01AA42C (1745964) | TAIL | — | ` RTL8763EWE` | 8763 |
| 34 | 0x01AA6D0 (1746640) | TAIL | — | ` RTL8773E` | 8773 |
| 35 | 0x01AA97E (1747326) | TAIL | — | ` RTL8773` | 8773 |
| 36 | 0x01AAC26 (1748006) | TAIL | — | ` RTL8773E` | 8773 |

**MP-header vs payload distinction:** hits 1-2 and 13-24 are the MP TLV3 partNumber
strings (metadata, already known). Hits **19 and 20 are the interesting exception**:
`RTL8763E` appears *inside* the **bit 9 `APP_Config` payload** at `0x0160FA6`, preceded
by the inline marker `55 AA 55 AA FF FF`:

```
0x0160F96: 00 00 00 00 00 00 00 00 55 aa 55 aa ff ff  52 54 4c 38 37 36 33 45 00 …
           ........U.U...…           RTL8763E
```

Hits **3, 4, 11** (`rxi 300 PSP = 0x%x`, `RXI300 ERROR`, `RXI300 REG DUMP:…`) and
**5, 6** (`RTL8763E LE`, `RTL8763E` as the BLE advertised local name) are genuine
firmware payload strings.

### 5.3 Architecture-bearing strings that were found outside the keyword list

These are the load-bearing ones for the CPU verdict. All are in the `app` (bit 5) and
`sys_patch` (bit 17) payloads.

**Full Cortex-M fault / exception register dump (app image, bit 5):**

```
0x0001ED0  app_hardfault Hard Fault Error!
0x0001EF0  Watchdog Interrupt!
0x0001F38  ISER[0]:%X,ISPR[0]:%X,IABR[0]:%X,ISER[1]:%X
0x0001F64  ISPR[1]:%X,IABR[1]:%X
0x0001F7C  rxi 300 PSP = 0x%x
0x0001F9C  RH303LDV002985
0x0001FD8  R0 = 0x%X, R1 = 0x%X, R2 = 0x%X, R3 = 0x%X
0x0002004  R4 = 0x%X, R5 = 0x%X, R6 = 0x%X, R7 = 0x%X
0x0002030  R8 = 0x%X, R9 = 0x%X, R10 = 0x%X, R11 = 0x%X
0x0002064  R12 = 0x%X, LR = 0x%X, PC = 0x%X, PSR = 0x%X, SP = 0x%X
0x00020A0  MSP = 0x%X, PRIMASK = 0x%X, BASEPRI = 0x%x, EXC_RETURN = 0x%X
0x00020E0  CFSR = 0x%X, HFSR = 0x%X, DFSR = 0x%X, AFSR = 0x%X
```

**Same set in `sys_patch` (bit 17), plus the MemManage/BusFault address registers:**

```
0x018C91C  Hard Fault Error!
0x018C930  Debug monitor Interrupt!
0x018C94C  Watchdog Interrupt!
0x0192EA4  R12 = 0x%X, LR = 0x%X, PC = 0x%X, PSR = 0x%X, SP = 0x%X
0x0192EDD  MSP = 0x%X, PSP = 0x%X, PRIMASK = 0x%X, BASEPRI = 0x%X, EXC_RETURN = 0x%X
0x0192F28  CFSR = 0x%X, HFSR = 0x%X, DFSR = 0x%X, AFSR = 0x%X cur IPSR = 0x%x
0x0192F6C   MMFAR = 0x%X
0x0192F7B   BFAR = 0x%X
```

**Boot / loader / ISR-placement strings:**

```
0x0006D390 (app)    Can not move ISR to flash!
0x0006D3AC (app)    Can not update vector table in ROM!
0x000F0BC (app)    comb Mormal OTA, Reset to OTA Mode
0x00054BC (app)    cpu freq config CLK_80MHZ fail ret %x real freq %dMHz
0x00054F4 (app)    cpu freq %dMHz 
0x0005538 (app)    set flash clock 160M success
0x001252E4… (app)  bin_loader_send_isr_msg / bin_loader_send_msg /
                  bin_loader_session_create / bin_loader_session_destory /
                  bin_loader_token_issue / bin_loader_msg_handler / bin_loader_init
bit 3 (fsbl): 0x0000B04 handle_reset_bank_images fail for not_ready image id: 0x%x
              0x0000B54 secure_boot_image_id 0x%x, secure_boot_failed_line %d
              0x0000B8C FSBL run
              0x0000B9C FSBL Init Complete, start to handle ota bank 0x%x
              0x0000E60 handle_reset_bank_images fail! image id: 0x%x, image_check_bitmap: 0x%x
bit 17:       0x019346C >>> SYS Patch   0x0193484 <<< SYS Patch
              0x01932B8 imp_patch_upperstack_l2c_entry
              0x019328F imp_patch_upperstack_btif_handle_command
              0x0193406 vPortFree_patch
bit 18:       0x019ED10 Stack Patch
bit 21:       0x01A9314 / 0x01A9330  <<< / >>> Platform Ext …
```

**SoC / product identity from the app payload:**

```
0x001B754  RTL8763E LE           <- BLE advertised local name
0x000F0C8  … Reset … OTA
0x0129088  ^^^ Welcome to Realtek BBPRO Terminal      ^^^
0x0099688  root@BBPRO:/#         <- serial console prompt
0x0061CF3  oAT+XAPL=005D-8763-E,6 <- Apple accessory ID sent over HFP
```

---

## 6. The 6,692-byte trailing region at offset 1,741,812 (Task 5)

**SHA-256:** `2faf5e8a04f8b08b67ae1a22d0fcc53376e959399b3e41259fdb9d9ded3ba8c1`
**Structure:** ten `|`-delimited, **UTF-16LE** filename entries, each immediately
followed by a **512-byte copy of that subfile's MP header** (byte-for-byte identical
to the subfile), and the whole region terminated by `0x00`.

| # | offset | filename (UTF-16LE) | MP partNumber in the copied header | role |
|---|---|---|---|---|
| 1 | 0x1A93F4 | `fsbl_bank0_MP-v2.0.323.fb8a7269_resign-68734abba9bf3a740b3942f74124024c.bin` | RTL8773E | bit 3 |
| 2 | 0x1A968E | `app_MP-97bdb815fad2e839d8585e78031ae913.bin` | RTL8763E | bit 5 |
| 3 | 0x1A98E8 | `dsp_sys_image_RTL8763EO_V1.0.1.25_MP_resign-263fa171424ed2ab2ed90a3043b36bfe.bin` | RTL8763EO | bit 6 |
| 4 | 0x1A9B8C | `dsp_app_image_RTL8763EO_V1.0.1.25_MP_resign-0f51db7…` | RTL8763EO | bit 7 |
| 5 | 0x1A9E30 | `KW215_dsp_config_image_10-1.1.3.37-26685-RTL8763EWE_MP-ca88b6e1…` | RTL8763EWE | bit 8 |
| 6 | 0x1AA142 | `APP_Config_RH303LD-fd4e428b1d36abd72167dcc923446e2e.bin` | RTL8763EWE | bit 9 |
| 7 | 0x1AA3B4 | `VPData_RH303LD-f22635fa1dba6dd2c3c7c50708ebf06a.bin` | RTL8763EWE | bit 10 |
| 8 | 0x1AA61E | `sys_patch_bank0_MP-v2.0.395.e2832b34_resign-a7a55b43…` | RTL8773E | bit 17 |
| 9 | 0x1AA8C2 | `stack_patch_4m_bank0_MP-v2.0.246.92f7bdb7_resign-f5c1d863…` | **RTL8773** | bit 18 |
| 10 | 0x1AAB70 | `platform_ext_image_MP-v2.0.22.a25bdb1b_resign-95a7198d…` | RTL8773E | bit 21 |

**This region names the chip family explicitly and is the single most valuable
finding for the SoC question.** It yields:

* **`stack_patch_4m_bank0`** → the flash part is **4 MB**. This is the only
  flash-size statement in the whole artifact.
* Realtek **MP (Middleware Platform) patch versions**: `v2.0.323` (FSBL),
  `v2.0.395` (SYS patch), `v2.0.246` (Stack patch), `v2.0.22` (Platform ext).
  These are Realtek middlewares, not UTE application versions.
* `RTL8763EO_V1.0.1.25` — the **RXI300 DSP firmware version**, and its part number.
* `KW215_dsp_config_image_10-1.1.3.37-26685-RTL8763EWE` — the DSP configuration
  tool version and **SVN revision 26685** (matches the ASCII hit at `0x1A9F53`:
  `<For DSP configureation Tool, Internal Version Info:SVN26685`).
* `RH303LD` — the hardware revision, matching the app payload string
  `RH303LDV002985` at `0x0001F9C`.
* The trailing 32-hex token in each filename (`68734abb…`, `a7a55b43…`) is a 128-bit
  per-image hash. For the four `MP-v*` images the first 8 hex chars **match the
  image-header +0x58 field** exactly (`fb8a7269`, `e2832b34`, `92f7bdb7`, `a25bdb1b`)
  — a clean cross-artifact validation of that field.

**One extra opaque block:** an 88-byte prefix at `0x1AA0EA` (file offset 1,745,130),
immediately before the `APP_Config` entry:

```
55 aa ff ff  58 00 00 00  11 00 00 00  00 00 00 00  96 44 00 00
80 3f 15 00  00 00 00 00  d0 00 00 40  42 00 00 00  3f 01 00 00
d0 00 00 87  43 33 33 33  f0 00 00 00  00 00 00 00  96 44 00 00
00 40 00 00  cd 04 00 00  fa 44 33 33 33 f0 00 00 00  c0 00 00 00
48 45 33 33 33 f0
```

`55 AA FF FF` reappears here and in the `APP_Config` payload (§5.2), so it is a
Realtek section marker, not a filename. Its internal semantics remain unresolved
(carried forward from `RE_REALSIL_PACK_2026-09-25.md`).

---

## 7. SDK-side evidence (Task 4, APK/JADX)

### 7.1 `icType` is a **product code**, and this pack is `IC_BB2`

`jadx/output/classes4/sources/com/realsil/sdk/dfu/DfuConstants.java`:

```java
IC_BEE1        = 3     IC_BBPRO       = 4     IC_BEE2        = 5
IC_BBLITE_ANC  = 6     IC_BBPRO2      = 7     IC_BBLITE      = 8
IC_SBEE2       = 9     IC_BBPRO3      = 10    IC_BB2         = 11
IC_BEE3        = 12
MANUFACTURER_ID_REALTEK = 93            // 0x5D
```

This pack declares `icType = 11` in the pack options **and** `byte[2] = 0x0B` in
**all ten** 12-byte DFU headers. Therefore:

> **The QCY Watch GTS is a Realtek `BB2` product, `icType 11` / `IC_BB2`.**

This is independently corroborated inside the firmware: `BB2 Watch`, `BB2 Watch LE`
and `BB2Watch` are the BLE advertised names recorded in `docs/FIRMWARE_MAP.md`, and
the serial console prompt is `root@BBPRO:/#`.

`MANUFACTURER_ID_REALTEK = 93 = 0x005D` matches the Apple HFP string found in the
app payload at `0x0061CF3`:

```
oAT+XAPL=005D-8763-E,6
          ^^^^ ^^^^^ ^^^
          BT   Realtek  model E
          SIG  PID
```

### 7.2 `BBPro2` in the firmware TLVs is a *sibling product line*, not this device

`TLV80 = "BBPro2 Bcut"` appears only on bits 6 and 7, which the manifest names
`dsp_sys_image_RTL8763EO_V1.0.1.25` and `dsp_app_image_RTL8763EO_V1.0.1.25`. Since
`IC_BBPRO2 = 7` and this pack is `IC_BB2 = 11`, the DSP images were **built under the
`BBPro2` product code** (build date TLV82 = `2023/02/06`) and reused. So:

* `BBPro2 Bcut` is a **build-platform / board-revision tag on the DSP images**, not
  the identity of the watch's SoC. It should not be read as "the watch is a BBPro2".
* `Bcut` remains an unresolved Realtek board/revision code.

### 7.3 The APK bundles a **second, unrelated** Realtek OTA SDK — do not conflate

`com.awota.ota` (classes2.dex) contains a much richer image-header implementation
(`fs_code_image_header_t`, `img_header_data_t`, `FileSystemTable`, `ImageSignature`,
`MMI_Commands_267/279`, `Crc16`). Its magic values resolve to:

```
IMAGE_CODE = {80,88,65,84} = "PXAT"      isCodeImage()
IMAGE_AWDC = {65,87,68,67} = "AWDC"
IMAGE_DATA = {80,88,68,67} = "PXDC"      isDataImage()
MCU_Code   = {77,67}       = "MC"
MP         = {77,80}       = "MP"
```

The GTS firmware's code images start with `03 46 4E FB …`, **not** `PXAT`. Therefore
`com.awota.ota` is a **different Realtek product line** (RTL8762C/AWDC earbuds with
ANC/EQ/TWS) and **is not the SDK that produced this firmware**. It is however
directly useful as a *format* reference: its `fs_code_image_header_t` field order
(`_signature, _size, _version, _rsvd16, _ota_flag, _rsvd8, _crc16, _uuid[8],
_image_signature, _image_version[6], _image_dest_addr, _image_offset, _image_length,
…`, 48-byte fixed part + `_image_offset` optional bytes, with
`header_length = _size + _image_offset`) is the same *shape* as the 1,024-byte
header measured here, and confirms the "fixed header + declared body length" framing
that produced the exact `mpDataLength − 1024` identity in §2.1.

### 7.4 APK platform flags are generic-vendor, not chip-specific

`com.yc.pedometer.utils.GlobalVariable`:

```
IS_PLATFORM_DA = 256   IS_PLATFORM_NRF = 1024   IS_PLATFORM_JX = 32768
IS_PLATFORM_RTL8762Ax = 512   IS_PLATFORM_RTL8762Cx = 2048
```

These are multi-vendor bit flags for a family of QCY bands (DA / JX / nRF / RK /
RTL8762). There is **no `IS_PLATFORM_RTL8763E*`** constant, so the app treats this
watch with the generic Realtek path. No CPU information here.

### 7.5 No CPU name anywhere in the APK

A raw byte scan of all 6 `classes*.dex`, all `lib/*/*.so`, and `assets/**` for
`Cortex`, `ARMv`, `CM0/CM3/CM4/CM33`, `RTL8763`, `RTL8773`, `BBPro`, `Bcut`,
`TrustZone`, `riscv`, `RH303`, `WA22GTSA` returned **only** the incidental matches
already catalogued in §5.2 (the `icType` log format strings and the
`IC_BB*`/`BBPro*` enum names). The APK cannot name the watch's CPU.

---

## 8. CPU architecture determination — what is actually provable

### 8.1 The code is ARM Thumb-2 (decoder-independent)

Using only the ARM ARM Thumb length rule (a halfword with `bits[15:11] ∈
{0b11101, 0b11110, 0b11111}` begins a 32-bit Thumb-2 instruction; everything else
is 16-bit) — **no disassembler opinion involved**:

| metric (whole 1,748,504-byte file) | value |
|---|---|
| 16-bit halfwords | 734,945 |
| 32-bit Thumb-2, `11101` class | 27,230 |
| 32-bit Thumb-2, `11110` class (BL / B.W) | 52,648 |
| 32-bit Thumb-2, `11111` class | 59,429 |
| **32-bit Thumb-2 total** | **139,307 (15.93 % of all halfwords)** |

**ARMv6-M (Cortex-M0 / M0+) has zero 32-bit Thumb-2 encodings.** 139k of them
excludes it outright.

A second, entirely independent confirmation: the `app` image contains **6,433
32-bit values that are thumb-set pointers into its own flash window**
`0x0209A000 … 0x021D19DC`, and the code at `0x0209A400` opens with
`F0B4 60E0` (`PUSH {r4,r5,r11,lr}`) and closes with `FCED BD1F` (`BL`; `POP {pc}`).

### 8.2 The fault model is ARMv7-M or ARMv8-M, not ARMv6-M

From the strings in §5.3 the firmware dumps: `MSP`, `PSP`, `PRIMASK`, **`BASEPRI`**,
`FAULTMASK`-era `EXC_RETURN`, `IPSR`, `CFSR`, `HFSR`, **`DFSR`**, `AFSR`,
**`MMFAR`**, **`BFAR`**, `ISER/ISPR/IABR`.

* `BASEPRI` / `BASEPRI_MAX` exist **only on ARMv7-M and later** — they do not exist
  on Cortex-M0/M0+.
* `MMFAR` and `BFAR` (MemManage / BusFault address registers in `SCB->CFSR`) are
  ARMv7-M/v8-M.
* `DFSR` (Debug Fault Status Register) is the ARMv7-M/v8-M debug architecture.
* `PSP` and `IPSR` exist on M0 too, so those alone are not discriminating —
  `BASEPRI`/`MMFAR`/`DFSR` are.

The MRS encodings found in the app image (`F3EF 8008`, `F3EF 8009`, `F3EF 8208`,
`F3EF 8211`, `F3EF 8005`) fit the M-profile `MRS` layout `h2 = 0x8000 | (Rd<<8) |
(SYSm<<3)`, with `SYSm ∈ {0x05 IPSR, 0x08 MSP, 0x09 PSP, 0x10 PRIMASK, 0x11 BASEPRI,
0x14 FAULTMASK, 0x18 CONTROL}` — the ARMv7-M/ARMv8-M special-register numbering, and
consistent with the fault-dump strings that use exactly those registers.

**Verified 32-bit Thumb-2 encodings present in a coherent linear walk from each code
image's entry point** (length rule only, 6,000 halfwords per image):

| image | 16-bit insns | 32-bit Thumb-2 | `PUSH{…,lr}` | coprocessor-class (0xEC-0xEF) | notable verified encodings |
|---|---|---|---|---|---|
| bit 3 (FSBL) | 4,367 | 817 | 38 | 3 | `UDIV` (`FBB2 F2F1`), `MRS` |
| bit 5 (app) | 4,186 | 908 | 57 | 1 | `UDIV` (`FBB2 F2F3`), `MRS` |
| bit 17 (SYS patch) | 3,799 | 1,101 | 47 | 9 | `UDIV`, `MRS` |
| bit 18 (Stack patch) | 3,539 | 1,231 | 52 | 1 | `UDIV`, `CLZ`, `LDREX`, `SVC`, `MRS` |
| bit 21 (Platform ext) | 2,889 | 218 | 0 | 0 | — |

`UDIV` at `FBB2 F2F1` = `UDIV r2, r2, r1` is a textbook-valid ARMv7-M T2 encoding
(both halfwords fully bit-valid).

### 8.3 No FPU is used

Across those verified streams the coprocessor-class (0xEC-0xEF) count is 0-9 out of
2,000-5,000 instructions, and every candidate has an impossible second halfword
(`E000`, `FFFF`, `3DA6`, `F7` …) — i.e. walk-desync artefacts, not VFP. Additionally:

* literal `0xE000ED88` (`SCB->CPACR`) — **0 occurrences** in the whole file
* literal `0xE000EDD8` (`SAU_RNR`), `0xE000E100` (`NVIC_ISER`) — **0 occurrences**
* the 4-byte pattern for `VMRS APSR_nzcv, FPSCR` (`EEBD F3D2/F3D3`) — **0 occurrences**
* zero `v*` mnemonics survive in any consistent decode of a function body

**Conclusion: the application is built soft-float with no FPU instructions.** This
says nothing about whether the silicon has an FPU that the build simply does not
enable — but it does mean "Cortex-M4F" is **not** an observation supported by this
firmware.

### 8.4 What is NOT determinable offline

`Cortex-M4`, `Cortex-M4F`, `Cortex-M7`, `Cortex-M23`, `Cortex-M33` all present:
Thumb-2, `BASEPRI`, `MMFAR`/`BFAR`/`DFSR`, `UDIV`/`SDIV`, `TBB/TBH`, `LDREX`/`STREX`,
and an M-profile `MRS`/`MSR` special-register set. Nothing in the artifact
discriminates them:

* **TrustZone (M23/M33 marker)**: zero `SAU`/`IDAU` references; `secureVersion`
  (TLV21) is `0x00` on 9/9 modern subfiles and absent on the legacy one — no secure
  image is shipped. That is *consistent with* a non-TZ build but does not prove the
  core lacks TrustZone.
* **FPU**: unused (§8.3), so the `F` suffix is undetermined either way.
* **Cache (M7 marker)**: not observable offline.
* **ARMv8-M-only encodings** (`TT`/`TTB`, `LDAP`/`STL`): the length-walk found no
  candidate that survived bit-level validation.
* **`MRS` operand form**: the observed `h2` values fit the ARMv7-M layout
  (`bits[11:10] = 00`), but I could not construct a decisive v7-M-vs-v8-M bit-pattern
  test without a validated ARMv8-M decoder, so I am **not** claiming v7-M from this.

**This is the honest limit of the offline evidence, and it is why `AUDIT.md`
("Cortex-M33") and `FIRMWARE_MAP.md` ("Cortex-M4F") should both be marked
UNVERIFIED rather than one of them being treated as settled.**

---

## 9. Confidence-rated conclusion

| # | Claim | Confidence | Basis |
|---|---|---|---|
| 1 | The artifact is a RealSil OTA pack, not a raw flash image | **Confirmed** | signature `0x4D47`, 32-byte indicator, 10×12-byte record table, `512 + mpDataLength == recordSize` on 10/10 |
| 2 | The SoC family is **Realtek RTL8763E-class** (`RTL8763E` app / `RTL8763EO` DSP / `RTL8763EWE` config) | **Confirmed** | MP TLV3 on all 10 + manifest filenames (6) + app payload `RTL8763E LE` at `0x1B754` + HFP `AT+XAPL=005D-8763-E` at `0x61CF3` |
| 3 | The product line is **BB2**, `icType = 11` (`IC_BB2`) | **Confirmed** | `DfuConstants.IC_BB2 = 11`; pack options `icType 11`; DFU header `b2 = 0x0B` on 10/10; `BB2 Watch` advertising name |
| 4 | Boot/patch images are `RTL8773E` / `RTL8773` (MP middleware v2.0.x) | **Confirmed** | MP TLV3 + manifest names + `SVN26685` |
| 5 | Flash is **4 MB** | **High** | manifest `stack_patch_4m_bank0` (single statement, no contradicting evidence) |
| 6 | Build date **2023-02-06**, MP v2.0.323 (FSBL) | **Confirmed** | TLV82 + manifest |
| 7 | Code is **ARM Thumb-2, position-dependent XIP**, linked to flash `0x0209A000` | **Confirmed** | 6,433 self-pointers; `PUSH/BL/POP` at `0x0209A400`; 139,307 32-bit Thumb-2 halfwords |
| 8 | CPU is an **ARM M-profile core, ARMv7-M or ARMv8-M Mainline** | **High** | 139k 32-bit Thumb-2 encodings (excludes ARMv6-M); `BASEPRI`/`MMFAR`/`BFAR`/`DFSR` fault dump; verified `UDIV`, `MRS` |
| 9 | **Cortex-M0 / M0+ excluded** | **Confirmed** | zero-tolerance: 139k 32-bit Thumb-2 encodings, `BASEPRI`, `MMFAR`/`BFAR` |
| 10 | **No FPU instructions are used** (soft-float build) | **High** | 0 verified VFP; 0 `0xE000ED88`; 0 `VMRS` patterns |
| 11 | **Cortex-M4 vs Cortex-M33: not resolvable offline** | **Unresolved** | see §8.4 |
| 12 | Vector/ISR table lives in **SRAM**, not in any image | **Confirmed** | `Can not move ISR to flash!` (`0x6D390`), `Can not update vector table in ROM!` (`0x6D3AC`); 0 vector tables in 1.67 MB |
| 13 | The 304-byte auth region is a per-image signature/encrypted blob, not startup code | **Confirmed** | `0xFFFFFFFF` head on 10/10, 7.1-7.2 bits/byte entropy (prior report) |
| 14 | RTOS is **Realtek proprietary**, not FreeRTOS / RT-Thread | **Medium-High** | 0 strings for either; `vPortFree_patch` is a patched FreeRTOS-era symbol only |
| 15 | `BBPro2 Bcut` (TLV80) is a **DSP build tag for the `IC_BBPRO2` product code**, not this watch | **Medium-High** | `IC_BBPRO2 = 7` vs pack `icType 11`; tag appears only on the two `RTL8763EO` DSP images |

### 9.1 What would settle M4 vs M33

Not obtainable from this artifact. In rough order of tractability:

1. **SoC datasheet / vendor part page for `RTL8763E`** (single authoritative lookup).
2. **Device-side Ghidra analysis of the ROM at `0x1000_xxxx`** — the boot ROM
   contains the initial SP and reset vector of the boot image and the TrustZone
   `SAU`/`IDAU` setup, if present. Not present in this pack.
3. **A correct ARMv8-M-capable disassembler** (e.g. Ghidra with `ARM:LE:32:Cortex`)
   over the FSBL at `0x02055400` (2,756 bytes — small enough to hand-verify),
   looking for `TT`/`TTB`, `LDAP`/`STL`, or the v8-M `MRS` operand form.
4. **Reading the SRAM-reset vector table at runtime** (e.g. via the `root@BBPRO`
   serial console's `[Mem Dump]SRAM from addr 0x%x` command) — the initial SP in
   that table also bounds the SRAM size. Requires a live device; out of scope here.

---

## 10. Corrections and cautions for existing docs

| Doc | Claim | Status |
|---|---|---|
| `AUDIT.md` §1 | "Chip: Realtek RTL8773E (ARM Cortex-M33)" | **Partly wrong.** The *application* image part number is `RTL8763E` (bit 5). `RTL8773E` is used by the FSBL / SYS patch / Platform-ext. The **CPU core remains unverified** (§8.4). |
| `FIRMWARE_MAP.md` header | "Chipset: Realtek RTL8763E / RTL8773E (ARM Cortex-M4F)" | Part number right. **"M4F" is not supported**: no FPU instruction exists, and M4 vs M33 is unresolved. |
| `FIRMWARE_MAP.md` §1 | Flash map with "Boot Vector Table (512 B)" at `0x000E00` | **Superseded.** The file is a RealSil pack, not a flash image; the vector table is not in the artifact at all (§4.1). |
| `FIRMWARE_MAP.md` §2 | "OTA Header (512 B) — magic 0x474DF493" | The four bytes `47 4D F4 93` are genuinely the file's first four bytes, but they are the RealSil pack signature + packSize field, not a standalone OTA header. |
| `RE_REALSIL_BIT21_AUTH_SHA_2026-09-29.md` §4 | "byte 2 (icType) 0x0B" per DFU header | **Confirmed and now fully tabulated** (§2.3): `icType 11` on 10/10, and it is `IC_BB2`. |
| — | `com.awota.ota` SDK in the APK | **Not** the SDK for this firmware (`PXAT`/`AWDC` magic, earbud product line). Do not use it as the format authority for GTS. |
| — | Capstone `CS_MODE_THUMB\|CS_MODE_MCLASS` | **Unusable in this environment** (5.0.7 misdecodes synthetic `VADD.F32` as `LSRS`, `SMLAD` as `LSL`, `UDIV` as `BL`, and `MRS` as nothing). All instruction claims in this document use the ARM ARM length/bit rules instead. |

---

## 11. Reproduction

Every script is a throwaway in `%LOCALAPPDATA%\Temp\opencode\`; none writes to the repo.

```powershell
$py = "C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS\venv\Scripts\python.exe"
$fw = "C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS\firmware\firmware_downloaded.bin"
$T  = "C:\Users\feaz\AppData\Local\Temp\opencode"

# T=soC_* : container + MP TLV + DFU header + payload vectors   -> soc_id_report.json
& $py "$T\soc_id_offline.py" $fw
& $py "$T\soc_show.py"  rows        # §2 per-subfile table
& $py "$T\soc_show.py"  strings     # §5 string census
& $py "$T\soc_show.py"  tail        # §6 manifest region

# §2.1 arithmetic checks, §3.2/§3.3 vector scans, §4 auth region
& $py "$T\soc_vt.py"
& $py "$T\soc_vt2.py"
& $py "$T\soc_str.py"
& $py "$T\soc_str2.py"

# §8 ISA census (decoder-independent) + SRAM census
& $py "$T\soc_walk.py"
& $py "$T\soc_final.py"
& $py "$T\soc_verify.py"   # asserts mpDataLength-1024 on 10/10, code start, tail length
& $py "$T\soc_table.py"    # regenerates the §2 tables
```

Integrity anchor for every run:

```
firmware/firmware_downloaded.bin
size   1748504
sha256 c6a360cd47c1492c30bd38783676a2b4bd41e56482624819e73dc2487912f13d
```

**No BLE session, no OTA/DFU, no flash write, and no modification of firmware,
source, or any protected artifact occurred in producing this report.**
