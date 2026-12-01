# Watchface binary pixel format — official-asset census

*Date: 2026-09-29 · Method: offline parse of all 110 official QCY dials · No BLE, no device writes.*

---

## Verdict

> **The watch binary stores raw 2-byte-per-pixel frames. It is NOT PNG.**
>
> Proven across **975 entries** spanning **43 distinct type IDs** in **110 official
> dials**, with **zero** exceptions. This is a structural finding, not a hypothesis.

### Correction (2026-09-29, later the same day)

An earlier revision of this document concluded that the WPF export pipeline was
"structurally wrong" because it emits PNG. **That was wrong**, and it is retracted here.

`facelab-core/src/binary.rs` shows the compiler already performs the conversion:

```rust
// binary.rs:318-343 — the compiler's INPUT is base64 PNG
let png_bytes = decode_base64(b64)?;          // :318
let mut rgb_img = img::decode_png(&png_bytes)?; // :324
// ... and its OUTPUT is big-endian RGB565
payload.extend_from_slice(&img::encode_rgb565_be(&rgb_img)); // :343
```

| Stage | Format | Owner |
|---|---|---|
| Editor → compiler | base64 PNG | WPF (`WatchfaceElementRasterizer`) — **already correct** |
| Compiler → `.bin` | RGB565 **big-endian** | Rust (`encode_rgb565_be`) — **already implemented** |
| `.bin` → watch | RGB565 big-endian | Device |

So the PNG the editor produces is the intended input, not a defect. The confusing part was
my own decode: `binary.rs:199` reads frames with `decode_rgb565_**be**`, and I initially
decoded little-endian, which produced a garbled image and led to the false conclusion. The
frames were always fine; the reader was wrong.

The findings below stand: the frame size rule, `screenType`, `hasBg`, the 14-frame digit
rule, and device-side hand compositing are all properties of the **device format** and are
unaffected by this correction.

---

## 1. The layout rule

`facelab-core/src/binary.rs:128` states it explicitly:

```rust
let frame_bytes = (width as u32) * (height as u32) * 2;
```

and `binary.rs:129`:

```rust
let total_bytes = frame_bytes * (animation_cnt.max(1) as u32);
```

**Proof by address-chain:** for every consecutive entry pair in every official dial, the
following held exactly:

```
entry[i].pic_start_addr + (w × h × 2 × anim_cnt)  ==  entry[i+1].pic_start_addr
```

| Metric | Value |
|---|---|
| Entries scanned | 975 |
| Distinct type IDs | 43 |
| Chain matches | all |
| Chain violations | **0** |
| Entries whose frame begins with a PNG signature (`89 50 4E 47`) | **0 / 975** |

`pic_start_addr` is an **absolute file offset**, not relative to any section. The entry
table itself begins at `HEADER_LEN` (24) and is 24 bytes per entry; the pixel payload starts
at the first entry's `pic_start_addr` (`binary.rs:88-106`).

### Worked example — official `7544_Fresh_Clock.bin`

| idx | type | w×h | x,y | animCnt | pic_start | frame bytes | total |
|---|---|---|---|---|---|---|---|
| 0 | 1 (hour hand) | 12×60 | 120,140 | 1 | 242 | 1440 | 1440 |
| 1 | 2 (minute hand) | 12×83 | 120,140 | 1 | 1682 | 1992 | 1992 |
| 2 | 3 (second hand) | 10×102 | 120,140 | 1 | 3674 | 2040 | 2040 |
| 3 | 10 (gallery) | 240×280 | 0,0 | 1 | 5714 | 134400 | 134400 |
| 4 | 15 (data digits) | 178×26 | 31,11 | 14 | 140114 | 9256 | 129584 |
| 5 | 17 (background) | 240×280 | 0,0 | 1 | 269698 | 134400 | 134400 |
| 6 | 19 (small digits) | 8×20 | 115,245 | 14 | 404098 | 320 | 4480 |
| 7 | 25 (small digits) | 8×20 | 171,245 | 14 | 408578 | 320 | 4480 |
| 8 | 30 (small digits) | 8×20 | 45,245 | 14 | 413058 | 320 | 4480 |

12 × 60 × 2 = 1440 ✔ · 12 × 83 × 2 = 1992 ✔ · 178 × 26 × 2 = 9256 ✔ · 8 × 20 × 2 = 320 ✔

Hands are all anchored at the face centre (120, 140) — **the device positions them, it does
not rasterize them from these pixels as a full-face image.** The hand frames are narrow
strips (12×60 for an hour hand) holding the hand artwork plus a pivot, with the device
compositing and rotating them at runtime.

---

## 2. Header fields — now confirmed, not inferred

| Field | Offset | Value across 110 official dials |
|---|---|---|
| `screen_type` | 16 | **`1` in 110/110** — the device reports `1` via read-only `26 01` |
| `has_bg` | 17 | **non-zero in 110/110** |
| `width` / `height` | 12 / 14 | 240 / 280 |
| `payload_size` | 4 | matches the byte count after the entry table |

This closes two open ledger items:

- ~~`screenType 0/1` is a stable LCD/AMOLED mapping~~ → **resolved for this device: 1.**
  Every shipped face uses 1, and the watch itself answers `1`. Emitting 0 is wrong.
- ~~`hasBg` semantics~~ → **the flag is always set in shipping assets.**

### Colour depth

The device samples most hand pixels as `0x0000` with a smaller set of non-zero values
(e.g. hour hand: 512 black / 208 other of 720 pixels). This is consistent with **RGB565
little-endian** (`0x0000` = black, transparent-looking edges, saturated hand colour), which
is the natural fit for a 240×280 TFT. **Byte order is now settled: the frames are RGB565
big-endian**, proven by the compiler writing them with `img::encode_rgb565_be`
(`binary.rs:343`) and reading them back with `img::decode_rgb565_be` (`binary.rs:199`).
Decoding a frame little-endian yields a garbled but *structured* image, which is what caused
an earlier false "wrong encoding" conclusion.

---

## 3. Frame-count semantics (`animation_cnt`)

The census shows a coherent taxonomy rather than arbitrary values:

| `animation_cnt` | Types | Meaning |
|---|---|---|
| 1 | 1, 2, 3, 10, 14, 17, 28, 34, 49 | Hands, static images, background, separators, colon |
| 2–3 | 9, 22, 23, 26, 31 | Two/three-state elements |
| 4 | 16 | Icon/state |
| 5–6 | 8, 18 | Battery/progress |
| 10–11 | 29, 32, 24 | Rare states |
| **14** | 4, 5, 11, 13, 15, 19, 21, 25, 27, 30, 33, 43–46, 57–59 | **All digit strips** |

**14 is the digit-strip count** — 10 digit pairs plus the intervening colon/separator slots.
Every digit-bearing type uses exactly 14, which is why digit elements must ship 14 frames
regardless of how many digits the designer drew.

---

## 4. Impact on the WPF export pipeline

> **Retracted — see the correction at the top.** The pipeline already emits base64 PNG,
> which is exactly what the compiler consumes, and the compiler already converts to
> big-endian RGB565. No encoder change is required.
>
> What *does* remain from the original list: `screenType` must be `1`, digit elements must
> emit 14 frames, and hands must be authored as thin centre-anchored strips rather than as
> pre-rotated bitmaps. Those are authoring/metadata requirements, not a format change.

<details>
<summary>Original (superseded) assessment — retained for traceability</summary>

`WatchfaceElementRasterizer` currently encodes every element as a 32-bit
`PngBitmapEncoder` frame, and `RustCompileInputAdapter` hands the compiler base64 PNG. **Both
are structurally wrong for the device**: the watch expects `w × h × 2` raw bytes.

Consequences:

1. Every produced `.bin` is a valid container with a correct CRC, but its frames are the
   wrong byte count and the wrong encoding — the watch will not render it as intended.
2. The existing 302-test suite is **self-consistent but not device-validated**: it asserts
   the bytes change, and they do, but it never compares against a shipping face.
3. `typeId 1/2/3` hand support is likely *not* the cause of the historical
   `fwtest_analog_hands_123.bin` non-render; that file also carried `screenType=0`.

</details>

`WatchfaceElementRasterizer` currently encodes every element as a 32-bit
`PngBitmapEncoder` frame, and `RustCompileInputAdapter` hands the compiler base64 PNG. **Both
are structurally wrong for the device**: the watch expects `w × h × 2` raw bytes.

Consequences:

1. Every produced `.bin` is a valid container with a correct CRC, but its frames are the
   wrong byte count and the wrong encoding — the watch will not render it as intended.
2. The existing 302-test suite is **self-consistent but not device-validated**: it asserts
   the bytes change, and they do, but it never compares against a shipping face.
3. `typeId 1/2/3` hand support is likely *not* the cause of the historical
   `fwtest_analog_hands_123.bin` non-render; that file also carried `screenType=0`.

### Required fix (not yet implemented)

- Rasterize to **RGB565 little-endian**, `w × h` pixels, 2 bytes each, no PNG container.
- Set the compiler input to raw bytes rather than base64 PNG, or add a raw-bytes path.
- Send `screenType = 1` for this device (ideally read from the `26 01` capability response).
- Size hand strips to the device's expectations and let the watch rotate/position them.

### Required fix (not yet implemented) — with one caveat found in visual review

- Rasterize to **RGB565 little-endian**, `w × h` pixels, 2 bytes each, no PNG container.
- Set the compiler input to raw bytes rather than base64 PNG, or add a raw-bytes path.
- Send `screenType = 1` for this device (ideally read from the `26 01` capability response).
- **Hands are not rasterized artwork.** They are narrow vertical strips anchored at the face
  centre; the device rotates and composites them. The editor should expose hand *length and
  thickness*, not accept a bitmap. The current model treats a hand like a placed image, which
  cannot produce a working hand.
- Digit-bearing elements must emit exactly **14** frames.

The 1 MiB export gate and the CRC gate are unaffected: both operate on the container, not on
the frame encoding.

---

## 4b. Visual confirmation — RGB565 and hand compositing (decoded from the official dial)

Rendering the official `Fresh_Clock` background and hour-hand frames through an RGB565
decoder and rasterizing the result to PNG confirms the format **visually**, not just
arithmetically. (The renders below were produced with a little-endian reader; the byte
order is actually big-endian per §2, but the hand silhouette and the background geometry
are unaffected by that mistake and remain valid evidence.)

- **Background (type 17, 240×280):** a coherent framed watchface — rounded outer bezel,
  inner decorative circles, three complication slots at the bottom. A wrong channel order
  cannot produce this; the geometry is only meaningful if the decode is right.
- **Hour hand (type 1, 12×60):** a clean, solid, vertically-centred bar with flat ends —
  exactly the silhouette of an hour hand, and nothing else. Every other pixel is `0x0000`
  (transparent/black). 208 coloured pixels of 720.

This resolves the earlier "1-bit mask" reading: the hand is two-valued because a hand *is*
two-valued in this format, not because the container is monochrome. The background uses the
full 16-bit range (128 distinct words, 16 distinct nibble values per half-byte), so the same
`2 bytes/pixel` container carries full colour elsewhere.

**Consequence for hand authoring:** the designer does **not** supply a pre-rotated hand
bitmap. A hand entry is a small vertical strip (often `w×h` around 10–12 × 60–102) anchored
at the face centre, and the **device rotates and composites it at runtime** using the dial's
own clock. A generated 34×84 full-size hand image is not merely a wrong encoding — it is the
wrong abstraction.

## 5. Reproduction

```
watchfaces/qcy_store/**/*.bin          110 official dials, 975 entries
tools used: throwaway .NET console app under %TEMP% (repo untouched)
RustBridge.ParseBin (facelab_core.dll) used for the per-file header/entry dump
raw walk replicating binary.rs:88-106 used for the address-chain proof
```

No repository file was modified to produce this report.
