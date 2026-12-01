# RealSil per-image header — CRC-16 position and SHA-256 range (clean decompile)

*Date: 2026-09-29 · Scope: `com.realsil.sdk` in `classes4.dex` · Method: clean jadx decompile + baksmali verification*

---

## 0. Method and provenance

### 0.1 Tooling used

| Step | Tool | Notes |
|------|------|-------|
| Clean decompile | `jadx` **1.4.7** (bundled, `jadx/bin/jadx.bat`) | `--show-bad-code --comments-level debug -r -j 8` |
| Bytecode verification | `baksmali` **2.5.2** (`jadx/lib/*.jar` on classpath) | full smali dump of `classes4.dex` |

No jadx on `PATH`; `C:\Users\feaz\Tools` does not exist. The in-repo jadx 1.4.7 was used.

### 0.2 Exact command

```powershell
cd "C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS"
& ".\jadx\bin\jadx.bat" `
  -d "C:\Users\feaz\AppData\Local\Temp\opencode\realsil_clean" `
  --show-bad-code --comments-level debug -r -j 8 `
  "recon\qcy_apk\qcy_unzipped\classes4.dex"
```

Result: `progress: 1618 of 1619 (99%)`, `ERROR - finished with errors, count: 6` (6 non-fatal class-level failures out of 1619; **none** in `com/realsil/sdk/dfu/{h,g,k,u,v,n,o,p,q,r,t}/` or `com/realsil/sdk/dfu/image/`, which are all cited below).

smali:

```powershell
java -cp "jadx\lib\*" org.jf.baksmali.Main d `
  "recon\qcy_apk\qcy_unzipped\classes4.dex" `
  -o "C:\Users\feaz\AppData\Local\Temp\opencode\smali4"
```

### 0.3 Write-scope guarantee

**Nothing inside the repository was modified.** All decompiler output went to
`%LOCALAPPDATA%\Temp\opencode\realsil_clean` and `%LOCALAPPDATA%\Temp\opencode\smali4`.
The only repository write is this document. No firmware, source, or protected artifact was
touched; no BLE was executed.

### 0.4 Citation convention

Two prefixes are used throughout:

- **`CLEAN:`** — path relative to `C:\Users\feaz\AppData\Local\Temp\opencode\realsil_clean\sources\`
- **`SMALI:`** — path relative to `C:\Users\feaz\AppData\Local\Temp\opencode\smali4\`

### 0.5 Why smali verification was necessary

`h/a.java` mixes **absolute-index** and **relative** `ByteBuffer` getters in the same method
(`wrap.get(2)` / `wrap.getShort(6)` / `wrap.getShort()`). This is exactly the shape jadx gets
wrong when it mis-associates `position()`. Every offset claim in §1 was therefore confirmed
against raw bytecode. See `SMALI:com/realsil/sdk/dfu/h/a.smali:110-156` — the absolute getters
are genuinely `get(I)B` and `getShort(I)S`, and the constants are `0x2` and `0x6`.

Note that jadx 1.4.7 was run **without** `--deobf`, so the obfuscated names used in the task
brief (`h/a.java`, `k/a.java`, …) are preserved and directly comparable to the pre-existing
`jadx/output/classes4/` tree. For `h/a.java` the clean and repo outputs are byte-identical,
which is an independent confirmation that the decompilation is faithful.

---

## 1. The 12-byte DFU header — exact byte offsets

### 1.0 What `this.s` is

| Field | Decl | Meaning |
|-------|------|---------|
| `this.g` | `CLEAN:com/realsil/sdk/dfu/image/stream/BaseBinInputStream.java:38` | `headerBuf` — first 12 bytes / MP header |
| `this.s` | `CLEAN:.../BaseBinInputStream.java:54` | `dfuHeader` — the 12-byte DFU header proper |
| `this.t` | `CLEAN:.../BaseBinInputStream.java:55` | the 32-byte SHA-256 |
| `this.r` | `CLEAN:.../BaseBinInputStream.java:53` | `short` — the field the SDK logs as `crc16` |

`DFU_HEADER_BUF_SIZE = 12` and `HEADER_SIZE = 12` (`CLEAN:.../BaseBinInputStream.java:21-22`).

`this.s` is populated only by subclasses that return `true` from `isNeedReadDfuHeader()` —
`h/a.java` (`CLEAN:com/realsil/sdk/dfu/h/a.java:52-54`); the base class returns `false`
(`CLEAN:.../BaseBinInputStream.java:308-310`). Populated at:

- `CLEAN:.../BaseBinInputStream.java:211` `skip(304L)` → `:215` `read(this.s, 0, 12)` — **mark/reset path `f()`**
- `CLEAN:.../BaseBinInputStream.java:239` `read(bArr2, 12, 292)` → `:240` `read(this.s, 0, 12)` — **sequential path `g()`**

Both are gated by `available() >= 316` (`CLEAN:.../BaseBinInputStream.java:208` and `:236`);
`AUTH_HEADER_BUF_SIZE = 304` (`:17`), so the guard is `304 + 12`.

### 1.1 `otaVersion == 0` — offsets are IDENTICAL in all four header variants

`otaVersion` is parsed from MP-header type `0x11` (`CLEAN:.../BaseBinInputStream.java:107-109`),
i.e. it comes from the 512-byte MP header block, **not** from `this.s`.

| Byte offset | Width | Field | Java field |
|---|---|---|---|
| **0** | 1 | icType | `this.icType` |
| **1** | 1 | otaFlag | `this.q` |
| **2-3** | 2 LE | imageId | `this.h` |
| **4-5** | 2 LE | imageVersion | `this.imageVersion` |
| **6-7** | 2 LE | **crc16** | **`this.r`** |
| **8-11** | 4 LE | imageSize (excl. header) | `this.j` — *only if `this.k <= 0`* |

Citations (all `LITTLE_ENDIAN`, all relative getters):

- `CLEAN:com/realsil/sdk/dfu/h/a.java:20-30` (reads `this.s`)
- `CLEAN:com/realsil/sdk/dfu/h/b.java:20-30` (reads `this.g`)
- `CLEAN:com/realsil/sdk/dfu/h/c.java:20-27` (reads `this.g`)
- `CLEAN:com/realsil/sdk/dfu/h/d.java:20-31` (reads `this.g`)

Bytecode confirmation for `h/a`:
`SMALI:com/realsil/sdk/dfu/h/a.smali:58` (`get()B`), `:65` (`get()B`), `:72` (`getShort()S`),
`:81` (`getShort()S`), `:90` (`getShort()S` → `:94` `iput-short … ->r:S`), `:102` (`getInt()I`).

`this.k` is `mImageSizeMechanism`, set from MP-header type `0x01` (`CLEAN:.../BaseBinInputStream.java:157-160`).
When it is `1` or `2`, the size comes from the MP header and the 4 size bytes at offset 8-11 are
**not** read from the DFU header.

### 1.2 `otaVersion > 0` — offsets DIVERGE between `h/a` and `h/b`/`h/d`

This is the one place the four variants are not identical. `h/a` uses **absolute** indices for
`icType` and `imageId`, which desynchronises the cursor from the relative reads that follow.

#### `h/a` (`CLEAN:com/realsil/sdk/dfu/h/a.java:31-40`, reads `this.s`)

| Access | Resolves to | Byte offset | Field |
|---|---|---|---|
| `wrap.get(2)` — **absolute** | `[2]` | **2** | icType |
| `wrap.get()` — relative, pos 0→1 | `[0]` | **0** | otaFlag (`this.q`) |
| `wrap.getShort(6) & 0xFFFF` — **absolute**, only if `!this.i` | `[6..7]` | **6-7** | imageId (`this.h`) |
| `wrap.getShort()` — relative, pos 1→3 | `[1..2]` | 1-2 | *discarded* |
| `wrap.getShort()` — relative, pos 3→5 | `[3..4]` | **3-4** | **crc16 (`this.r`)** |
| `wrap.getInt()` — relative, pos 5→9 | `[5..8]` | 5-8 | *discarded* |

Bytecode confirmation — `SMALI:com/realsil/sdk/dfu/h/a.smali`:
`:111` `const/4 v1, 0x2` + `:114` `get(I)B` (absolute);
`:132` `const/4 v1, 0x6` + `:135` `getShort(I)S` (absolute);
`:145` `getShort()S` (discard);
`:148` `getShort()S` → `:152` `iput-short … ->r:S` (**crc16**);
`:155` `getInt()I` (discard).
The `.line` directives in the smali (lines 15/16/18/20/21/22) map 1:1 onto the original
Java source lines, confirming the decompile is structurally faithful.

> **Quirk worth flagging.** In this branch the discarded `getShort()` reads `[1..2]`, which
> **overlaps `icType` at `[2]`**, while `icType` was fetched out-of-band via absolute `get(2)`.
> The two reads of byte 2 disagree by construction. This is a strong signal the `otaVersion > 0`
> branch was patched into an existing relative-cursor implementation rather than written
> cleanly. Treat the `otaVersion > 0` layout with more suspicion than the `otaVersion == 0` layout.

#### `h/b` (`CLEAN:com/realsil/sdk/dfu/h/b.java:31-40`, reads `this.g`)

All getters are **relative**, so offsets match the `otaVersion == 0` layout:

| Byte offset | Field |
|---|---|
| **0** | icType |
| **1** | otaFlag |
| **2-3** | imageId (only if `!this.i`) |
| 4-5 | *discarded* |
| **6-7** | **crc16 (`this.r`)** |
| 8-11 | *discarded* |

#### `h/d` (`CLEAN:com/realsil/sdk/dfu/h/d.java:32-41`, reads `this.g`)

All getters relative:

| Byte offset | Field |
|---|---|
| **0** | icType |
| **1** | *discarded* (otaFlag is read in the v0 branch at `:25`) |
| **2-3** | *discarded* |
| **4-5** | imageId (only if `!this.i`) |
| **6-7** | **crc16 (`this.r`)** |
| 8-11 | *discarded* |

#### `h/c` (`CLEAN:com/realsil/sdk/dfu/h/c.java:18-32`, reads `this.g`)

No `otaVersion` branch at all; `icType` is hardcoded to `3` (`CLEAN:com/realsil/sdk/dfu/h/c.java:22`):

| Byte offset | Width | Field |
|---|---|---|
| **0-1** | 2 LE | flashAddr (`this.o`) |
| **2-3** | 2 LE | imageId (`this.h`) |
| **4-5** | 2 LE | imageVersion |
| **6-7** | 2 LE | **crc16 (`this.r`)** |
| **8-9** | 2 LE | imageSize (`this.j`) — *note: 16-bit, not 32-bit* |
| **10** | 1 | otaFlag (`this.q`) |
| **11** | 1 | *discarded* |

### 1.3 ANSWWER — which field the SDK calls `crc16`

The label comes from the log format string:

```
CLEAN:com/realsil/sdk/dfu/h/a.java:42
CLEAN:com/realsil/sdk/dfu/h/b.java:42
  "binHeader: icType=0x%02X, otaFlag=0x%02X, imageId=0x%04X, imageVersion=0x%08X, crc16=0x%04X, imageSize(exclude image header)=0x%08X(%d)"
        args: icType, this.q, this.h, imageVersion, Short.valueOf(this.r), this.j, this.j

CLEAN:com/realsil/sdk/dfu/h/c.java:31
  "flashAddr=0x%04X, imageId=0x%04X, imageVersion=0x%08X(%d), crc16=0x%04X, imageSize=0x%04X(%d), otaFlag=0x%02X"

CLEAN:com/realsil/sdk/dfu/h/d.java:42
  "icType=0x%02X, secure_version=0x%02x, otaFlag=0x%02x, imageId=0x%04x, imageVersion=0x%08X, crc16=0x%04x, imageSize=0x%08X(%d)"
```

In all four the `crc16` argument is `Short.valueOf(this.r)`. **`crc16` is `BaseBinInputStream.r`,
a signed 16-bit little-endian value.**

**Exact offsets:**

| Variant | `otaVersion == 0` | `otaVersion > 0` |
|---|---|---|
| `h/a` | **6-7 LE** | **3-4 LE** |
| `h/b` | **6-7 LE** | **6-7 LE** |
| `h/c` | **6-7 LE** (no branch) | — |
| `h/d` | **6-7 LE** | **6-7 LE** |

**6 of the 7 distinct code paths read crc16 at offset 6-7.** The sole exception is `h/a` with
`otaVersion > 0`, which reads it at 3-4. Since `h/a` serves icType 10/11/13
(`CLEAN:com/realsil/sdk/dfu/k/a.java:415-417`), a header from one of those parts **and**
carrying an MP header with type `0x11` would place crc16 at 3-4.

### 1.4 File-absolute offsets of the crc16 field

Because `this.s` is read after `skip(304)`:

- **`f()` mark/reset path** (`CLEAN:.../BaseBinInputStream.java:211,215`): `this.s` = file bytes
  `[304 .. 315]`. crc16 at file offset **310-311** (`otaVersion == 0`) or **307-308** (`h/a`,
  `otaVersion > 0`).
- **`g()` sequential path** (`CLEAN:.../BaseBinInputStream.java:239-240`): when the first 12
  bytes are an MP header (`:229` `bArr[0]==1 && bArr[1]==0 && bArr[2]==2`), 512 bytes are
  consumed before `this.s` is read, so `this.s` = file bytes `[816 .. 827]`. crc16 at file
  offset **822-823**.
- When `isNeedReadDfuHeader()` is false, `this.s` is a copy of `this.g` from offset 0
  (`CLEAN:.../BaseBinInputStream.java:221` and `:243`), so crc16 is at file offset **6-7**.

### 1.5 Which header class is used

`CLEAN:com/realsil/sdk/dfu/k/a.java:404-423`:

```java
if (r3 <= 3)                            return new com.realsil.sdk.dfu.h.c(inputStream);  // :410
if (r3 == 4 || 6 || 7 || 8)             return new com.realsil.sdk.dfu.h.b(inputStream);  // :413
if (r3 == 11 || 10 || 13)               return new com.realsil.sdk.dfu.h.a(inputStream);  // :416
if (r3 != 5 && 9 && 12)  -> unsupported                                          // :418
                                        return new d(inputStream);                    // :422
```

`r3` is `skipOffset`'s companion — the requested **icType**.

### 1.6 ANSWER — the header `crc16` is never validated

Field `r:S` is written only in `h/a`, `h/b`, `h/c`, `h/d`, and read only by the log
`String.format` in those same four classes. Full bytecode cross-reference of
`BaseBinInputStream;->r:S` across `com/realsil` (12 hits, all accounted for):

| File | `iput-short` (write) | `iget-short` (read) |
|---|---|---|
| `SMALI:com/realsil/sdk/dfu/h/a.smali` | :94, :152 | :192 — log only |
| `SMALI:com/realsil/sdk/dfu/h/b.smali` | :94, :148 | :188 — log only |
| `SMALI:com/realsil/sdk/dfu/h/c.smali` | :89 | :142 — log only |
| `SMALI:com/realsil/sdk/dfu/h/d.smali` | :88, :140 | :181 — log only |

**There is no comparison of `this.r` anywhere in `com.realsil.sdk`.** The SDK parses the
per-image header crc16 and prints it, then never checks it. Whatever the watch enforces at
runtime is enforced on-device, not by this SDK.

---

## 2. SHA-256 — `parseImageHeaderEx()` range and provenance

### 2.1 The method

`CLEAN:com/realsil/sdk/dfu/image/stream/BaseBinInputStream.java:312-325`:

```java
public void parseImageHeaderEx() {
    try {
        int r1 = this.icType == 11 ? 260 : 360;      // :314
        int r2 = r1 + 32;                             // :315
        byte[] bArr = new byte[r2];
        read(bArr, 0, r2);                            // :317
        byte[] bArr2 = new byte[32];
        this.t = bArr2;                               // :319
        System.arraycopy(bArr, r1, bArr2, 0, 32);     // :320
        ZLogger.v(this.b, "sha256=" + DataConverter.bytes2Hex(this.t));   // :321
    } catch (Exception e) {
        ZLogger.e(e.toString());                      // :323
    }
}
```

Bytecode confirmation — `SMALI:com/realsil/sdk/dfu/image/stream/BaseBinInputStream.smali`:
`:1521` `const/16 v1, 0x104` (**260**) · `:1526` `const/16 v1, 0x168` (**360**) ·
`:1529` `add-int/lit8 v2, v1, 0x20` (**+32**) · `:1539` `const/16 v2, 0x20` (**32**) ·
`:1547` `invoke-static … System;->arraycopy(…)` ·
`:1544` `iput-object v5, p0, … ->t:[B`.

`SHA256_LENGTH = 32` is declared at `CLEAN:.../BaseBinInputStream.java:31`.

### 2.2 ANSWER — exact ranges

The branch key is **`this.icType`**, i.e. the icType parsed *out of the image header itself*
(§1.1), **not** the device's icType.

| Condition | Bytes read | SHA-256 taken from |
|---|---|---|
| `this.icType == 11` | `260 + 32` = **292** bytes | relative `[260 .. 291]` |
| any other icType | `360 + 32` = **392** bytes | relative `[360 .. 391]` |

In both cases the SHA-256 is the **final 32 bytes of the block**, i.e. it sits immediately
after the extended header:

- icType 11 layout: extended header = `[0 .. 259]` (260 B), sha256 = `[260 .. 291]`
- other layout:    extended header = `[0 .. 359]` (360 B), sha256 = `[360 .. 391]`

Offsets are **relative to the stream position at call time**, not to file offset 0.
`parseImageHeaderEx()` is only ever called after the DFU header has been consumed, so in the
`f()` path the sha256 begins at file offset `304 + 260 = 564` (icType 11) or
`304 + 360 = 664` (other), and in the `g()` MP-header path at `816 + 260 = 1076` /
`816 + 360 = 1176`.

**For the QCY dial/bin path specifically, the 360 branch applies.** `BinFactory` requests
`preferredIcType(3)` (`CLEAN:com/realsil/sdk/dfu/image/BinFactory.java:12` and `:16`), which
routes to `h/c` (`CLEAN:com/realsil/sdk/dfu/k/a.java:410`), and `h/c` hardcodes
`this.icType = 3` (`CLEAN:com/realsil/sdk/dfu/h/c.java:22`). Since `3 != 11`, `parseImageHeaderEx()`
reads **392 bytes and takes the SHA-256 from relative offset 360**.

### 2.3 Callers

| Call site | Context |
|---|---|
| `CLEAN:com/realsil/sdk/dfu/image/pack/SubFileInfo.java:55` | `a()` — file-based sub-file load |
| `CLEAN:com/realsil/sdk/dfu/image/pack/SubFileInfo.java:127` | `a(Context)` — assets-based sub-file load |
| `CLEAN:com/realsil/sdk/dfu/u/f.java:225` | DFU task |
| `CLEAN:com/realsil/sdk/dfu/u/g.java:125` | DFU task |
| `CLEAN:com/realsil/sdk/dfu/u/h.java:1156` | DFU task |

Immediately after the call the value is harvested, e.g. `CLEAN:.../SubFileInfo.java:56-59`:

```java
this.version   = binInputStream.getImageVersion();
this.binId     = binInputStream.getBinId();
this.imageId   = binInputStream.getImageId();
this.sha256    = binInputStream.getSha256();     // :59
```

### 2.4 The sha256 is only ever transported, never verified locally

Getter/setter: `CLEAN:.../BaseBinInputStream.java:300-302` and `:359-361`.
The field `t:[B` is touched **only inside `BaseBinInputStream` itself** — 5 bytecode hits
(`SMALI:.../BaseBinInputStream.smali:1484, 1544, 1556, 1766, 1839`), all of which are
`parseImageHeaderEx`, `getSha256`, `setSha256` and `toString`.

It is propagated between streams, never verified:

- `CLEAN:.../SubFileInfo.java:71, 89, 114` — `setSha256(...)` re-injection into a freshly opened stream
- `CLEAN:com/realsil/sdk/dfu/u/f.java:226, 237` · `u/g.java:126, 137` · `u/h.java:1157, 1168` — same round-trip

### 2.5 ANSWER — does anything compare `getSha256()` against a computed digest?

**No. Not anywhere in `com.realsil.sdk`, and not anywhere in the dex.**

Evidence:

1. **No digest computation exists.** A whole-dex grep for `MessageDigest`, `DigestUtils`,
   `SHA-256`, `SHA_256` over `CLEAN:sources` returns **zero** hits inside `com/realsil`.
   All `MessageDigest` uses in the dex are MD5 or SHA1 in unrelated packages
   (`com/realthread/persimwear/common/Utils.java:61` MD5,
   `com/realthread/persimwear/common/PermissionImpl.java:22` SHA1,
   `com/sina/weibo/sdk/b/d.java:19` MD5, `com/qualcomm/qti/gaiaclient/core/utils/BytesUtils.java:188` MD5,
   `com/qcymall/earphonesetup/ota/fota/data/MyDataReader.java:30` MD5).
   **There is no SHA-256 anywhere in `classes4.dex`.**

2. **The comparison is delegated to the device.** `CLEAN:com/realsil/sdk/dfu/u/l.java:435-468`:

```java
public byte a(int r7, byte[] bArr) throws DfuException {
    if (bArr != null && bArr.length == 32) {                                   // :436
        ZLogger.v(...,"checkImage:imageId=0x%04X, sha256=%s", ...);             // :438
        byte[] bArr2 = new byte[36];
        bArr2[0] = 1;                                                          // :441
        bArr2[1] = 0;                                                          // :442
        bArr2[2] = (byte) (r7 & 255);                                          // :443
        bArr2[3] = (byte) ((r7 >> 8) & 255);                                   // :444
        System.arraycopy(bArr, 0, bArr2, 4, 32);                               // :445
        if (a((short) 1552, bArr2)) {                                          // :449  CMD_CHECK_IMAGE (0x0610)
            ...
            return b2;                                                         // :462  device's verdict
        }
        throw new OtaException("checkImage failed", 512);
    }
    ZLogger.v("invalid sha256:" + DataConverter.bytes2Hex(bArr));              // :466
    return (byte) 0;
}
```

   The SDK only asserts `length == 32`. If the length is wrong it logs `invalid sha256:` and
   silently returns `0` — it does **not** recompute anything. Otherwise the raw 32 bytes are
   shipped to the watch in opcode `0x0610` (`CMD_CHECK_IMAGE`) and the **watch** returns the
   verdict byte, whose bits are decoded at `CLEAN:com/realsil/sdk/dfu/u/k.java:97-110`
   (bit 0 = same as inactive bank → skip; bit 1 = same as active bank → copy).

   Gate: only reached when `isBankEnabled() && specVersion >= 5`
   (`CLEAN:com/realsil/sdk/dfu/u/k.java:93`), with the parallel call sites at
   `u/m.java:74`, `u/o.java:100`, `u/p.java:96`, `u/k.java:96`.

### 2.6 SHA-256 — summary for the ledger

- The 32 bytes are **copied verbatim out of the image file**, at relative offset 260
  (icType 11) or 360 (everything else).
- They are a **copy of whatever the image author put there** — the SDK never derives them
  from the payload.
- They are only meaningful for bank-enabled, specVersion ≥ 5 devices, and only as an
  *equality hint* the watch uses to decide skip-vs-copy.
- They are never checked locally, so a watchface `.bin` with a wrong, stale, or zeroed
  sha256 will still upload; the failure mode is silent skip/copy misbehaviour at the device,
  not an SDK-side rejection.

---

## 3. CRC-16 implementations in `com.realsil.sdk`

### 3.1 ANSWER — there is no CRC-16 implementation

Greps across `CLEAN:sources/com/realsil` for `Crc16`, `CRC16`, `crc16Table`,
`0x1021` (4129), `0x8005` (32773), `0xa001`, `0xb2b3`, `0x3d65`: **no matches.**
No CRC lookup table, no polynomial constant, no bit-reflected table generator anywhere in
the RealSil SDK.

The only thing *named* crc16 is a **trivial XOR checksum**, and it is duplicated verbatim in
two places.

### 3.2 The XOR checksum — `BaseDfuTask.a(byte[], int)`

`CLEAN:com/realsil/sdk/dfu/internal/base/BaseDfuTask.java:456-462`:

```java
public short a(byte[] bArr, int r6) {
    short s = 0;                                                                   // :457  init 0x0000
    for (int r0 = 0; r0 < r6; r0 += 2) {                                            // :458  stride 2
        s = (short) (s ^ ((short) ((bArr[r0 + 1] << 8) | (bArr[r0] & 255))));        // :459  plain XOR of LE16 words
    }
    return (short) (((s & 255) << 8) | ((65280 & s) >> 8));                          // :461  final byte swap
}
```

Byte-identical duplicate at `CLEAN:com/realsil/sdk/dfu/u/c.java:9-15` (`static short b(byte[], int)`).

Properties — and why it is **not** CRC-16:

| Property | CRC-16 (CCITT / MODBUS) | This function |
|---|---|---|
| Init | `0xFFFF` or `0x0000` | `0x0000` |
| Polynomial | `0x1021` or `0x8005` (reversed `0xA001`) | **none** |
| Per-byte op | shift / XOR / table lookup | **plain XOR only** |
| Table | 256-entry | **none** |
| Error detection | multi-bit burst + odd/even | **fails on reordered words; every even-position bit flip in a byte pair cancels** |

This is a word-wise XOR checksum with a final byte swap. It is trivially forgeable and
detects almost nothing beyond gross corruption. Do **not** treat it as CRC-16 in the ledger.

### 3.3 ANSWER — every call site that computes a CRC/checksum over a byte range

All seven call sites invoke `BaseDfuTask.a(byte[], int)` (or the `u/c` duplicate) over
**exactly the just-written image packet buffer**, `bArr[0 .. len)`. In every case `len` is the
same value that is transmitted in the length field of the accompanying opcode, so the range
covered is *the payload of the buffer just written to the watch* — never the whole image,
never the header.

| # | File:line | Opcode | Range covered |
|---|---|---|---|
| 1 | `CLEAN:com/realsil/sdk/dfu/n/c.java:675` | `OPCODE_DFU_REPORT_BUFFER_CRC (0x0A)` | `bArr[0 .. r9)` |
| 2 | `CLEAN:com/realsil/sdk/dfu/o/b.java:652` | `OPCODE_DFU_REPORT_BUFFER_CRC (0x0A)` | `bArr[0 .. r9)` |
| 3 | `CLEAN:com/realsil/sdk/dfu/p/c.java:585` | `OPCODE_DFU_REPORT_BUFFER_CRC (0x0A)` | `bArr[0 .. r9)` |
| 4 | `CLEAN:com/realsil/sdk/dfu/q/b.java:744` | `OPCODE_DFU_REPORT_BUFFER_CRC (0x0A)` | `bArr[0 .. r9)` |
| 5 | `CLEAN:com/realsil/sdk/dfu/r/c.java:645` | `OPCODE_DFU_REPORT_BUFFER_CRC (0x0A)` | `bArr[0 .. r9)` |
| 6 | `CLEAN:com/realsil/sdk/dfu/v/d.java:1330` | `OPCODE_DFU_REPORT_BUFFER_CRC (0x0A)` | `bArr[0 .. r10)` |
| 7 | `CLEAN:com/realsil/sdk/dfu/t/c.java:879` | `CMD_OTA_BUFFER_CHECK (0x0608)` | `bArr[0 .. r8)` |

Representative body (`CLEAN:com/realsil/sdk/dfu/n/c.java:673-679`):

```java
ZLogger.v(...,"bufferCheck (%d) >> (%d) %s", Integer.valueOf(r9), Integer.valueOf(bArr.length), ...);  // :673
short a2 = a(bArr, r9);                                                                                // :675
ZLogger.d("<< OPCODE_DFU_REPORT_BUFFER_CRC(0x0A)");                                                   // :677
a(this.W, new byte[]{10, (byte)(r9 & 255), (byte)(r9 >> 8),
                    (byte)(a2 & 255), (byte)((a2 >> 8) & 255)}, false);                                // :679
```

Wire format is `opcode=0x0A`, `len_lo`, `len_hi`, `crc_lo`, `crc_hi` — and note the checksum
is transmitted **little-endian** (low byte first), i.e. the byte swap at `:461` exists to undo
the LE word assembly of `:459` before transmission.

The `0x0608` variant (`CLEAN:com/realsil/sdk/dfu/t/c.java:883`) uses the identical four-byte
tail `[size_lo, size_hi, crc_lo, crc_hi]`, serialised by `CLEAN:com/realsil/sdk/dfu/u/c.java:49`
and named `BufferCheckReq(0x%04X)` at `CLEAN:.../u/c.java:22`.

### 3.4 Where the value is then checked — against the device, not the header

The locally-computed value is compared against the **watch's** answer, never against
`this.r`:

- `CLEAN:com/realsil/sdk/dfu/n/c.java:792-810` (`e(int r6)`, `OPCODE_DFU_CHECK_CURRENT_BUFFER 0x0B`)
- `CLEAN:com/realsil/sdk/dfu/q/b.java:870-882`
- `CLEAN:com/realsil/sdk/dfu/v/d.java:1304-1320` (`d(int r6)`)

All three follow the same shape (`CLEAN:com/realsil/sdk/dfu/v/d.java:1310-1315`):

```java
if (b == 1) {
    int r0 = ((u[4] << 8) & 65280) | (u[3] & 255);   // watch's crc, LE16 from response bytes 3-4
    if (r0 == r6) return true;
    ZLogger.w("CRC check error, local: " + r6 + ", remote : " + r0);
}
```

Remote-vs-local logging:
`CLEAN:com/realsil/sdk/dfu/v/d.java:1305, 1315` · `n/c.java:793, 805` · `q/b.java:870, 882`.

This is the same XOR algorithm on the device side — the watch must implement the identical
XOR-of-LE16-words-then-swap to agree. Since the device's implementation is not in this dex,
**the polynomial question is settled for the PC side: there is none.**

### 3.5 A misleading near-miss: `ffGetCrc16`

`CLEAN:com/qcymall/earphonesetup/ota/wq/sdk/utils/CommonFuns.java:44-46`:

```java
public static long ffGetCrc16(byte[] bArr) {
    return ffGetCrc32(bArr, bArr.length) >> 16;
}
```

Two reasons it is a red herring:

1. It is **not CRC-16** — it is the top 16 bits of a CRC-32.
2. It is **dead code** — a whole-dex grep for `ffGetCrc16` returns exactly one hit, its own
   definition. No caller anywhere.

It also lives in `com.qcymall.earphonesetup` (QCY app layer), not in `com.realsil.sdk`.

---

## 4. Consolidated findings for the evidence ledger

| # | Claim | Confidence | Basis |
|---|---|---|---|
| 1 | The field the SDK logs as `crc16` is `BaseBinInputStream.r` (`short`) | **Confirmed** | `CLEAN:.../h/a.java:42`, `h/b.java:42`, `h/c.java:31`, `h/d.java:42` |
| 2 | crc16 sits at header bytes **6-7 LE** in 6 of the 7 distinct header code paths | **Confirmed** | §1.3, bytecode-verified for `h/a` |
| 3 | `h/a` with `otaVersion > 0` reads crc16 at **3-4 LE** instead | **Confirmed** | `CLEAN:.../h/a.java:38` + `SMALI:.../h/a.smali:148-152` |
| 4 | The SDK **never validates** the per-image header crc16 | **Confirmed** | All 12 `->r:S` bytecode hits in §1.6 are `iput` + log-only `iget` |
| 5 | `parseImageHeaderEx()` reads **292 B** (icType 11) or **392 B** (other) | **Confirmed** | `CLEAN:.../BaseBinInputStream.java:314-317` + `SMALI:...:1521-1529` |
| 6 | SHA-256 = the **last 32 bytes** of that block, relative **[260..291]** or **[360..391]** | **Confirmed** | `CLEAN:.../BaseBinInputStream.java:320` + `SMALI:...:1539, 1547` |
| 7 | For QCY dial/bin images (icType 3 via `h/c`), the branch is **360 → file-relative 360**, i.e. file offset **664** in the `f()` path | **Confirmed** | `CLEAN:.../BinFactory.java:12`, `k/a.java:410`, `h/c.java:22` |
| 8 | The SDK contains **no SHA-256 implementation at all** | **Confirmed** | Whole-dex `MessageDigest`/`SHA-256` grep — zero in `com.realsil`; only MD5/SHA1 elsewhere |
| 9 | sha256 is **copied from the file**, never derived; verification is delegated to the watch via `CMD_CHECK_IMAGE (0x0610)` | **Confirmed** | `CLEAN:.../u/l.java:435-468` |
| 10 | The "crc16" the SDK transmits is **not CRC-16** — it is an XOR-of-LE16-words checksum, init `0x0000`, no polynomial, no table | **Confirmed** | `CLEAN:.../BaseDfuTask.java:456-462`, duplicate `CLEAN:.../u/c.java:9-15` |
| 11 | That checksum is computed over **only the just-written packet buffer**, never the whole image or header | **Confirmed** | 7 call sites, §3.3 |
| 12 | No CRC polynomial (`0x1021`/`0x8005`) or lookup table exists anywhere in `com.realsil.sdk` | **Confirmed** | Constant + symbol greps, §3.1 |

### 4.1 Practical consequences for watchface work

1. **Do not write a CRC-16 at offset 6-7 of your dial header expecting the SDK to reject a
   bad one.** Nothing checks it on the PC side. The field's real semantics are unresolved —
   whether the *watch* validates it during flash is a separate, unanswered question that
   would need device-side (Ghidra) analysis to settle.
2. **The value at bytes 6-7 is almost certainly not a standard CRC-16**, since the SDK's own
   "crc16" transport value is an XOR checksum. If the header field is a real CRC, its
   polynomial is a firmware-side detail not recoverable from this APK.
3. **The sha256 at relative offset 360 (file offset 664, 392-byte block) must be byte-exact**
   if you want bank-aware skip/copy to behave — but only on bank-enabled, specVersion ≥ 5
   devices. A wrong sha256 does not block the upload; it silently flips the watch's
   skip-vs-copy decision.
4. **`icType` is the branch switch for the sha256 offset** (260 vs 360). Emitting a header with
   `icType = 11` when the device expects another value shifts your sha256 by 100 bytes and
   the SDK will read garbage — silently, since `parseImageHeaderEx()` swallows all exceptions
   at `CLEAN:.../BaseBinInputStream.java:322-324`.

---

## 5. Reproduce

```powershell
cd "C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS"

# Clean decompile (writes only to %TEMP%\opencode)
& ".\jadx\bin\jadx.bat" `
  -d "C:\Users\feaz\AppData\Local\Temp\opencode\realsil_clean" `
  --show-bad-code --comments-level debug -r -j 8 `
  "recon\qcy_apk\qcy_unzipped\classes4.dex"

# Bytecode cross-check (writes only to %TEMP%\opencode)
java -cp "jadx\lib\*" org.jf.baksmali.Main d `
  "recon\qcy_apk\qcy_unzipped\classes4.dex" `
  -o "C:\Users\feaz\AppData\Local\Temp\opencode\smali4"

# The two decisive greps
Select-String -Path "$env:TEMP\opencode\smali4\com\realsil\**\*.smali" -Pattern "BaseBinInputStream;->r:S"
Select-String -Path "$env:TEMP\opencode\realsil_clean\sources\**\*.java" -Pattern "MessageDigest|SHA-256|0x1021|0x8005"
```

Neither command writes to the repository.
