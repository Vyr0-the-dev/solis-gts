# QCY Watch GTS (WA22GTSA) — Watchface Binary Format Specification

*Authoritative format contract · Verified against APK `ConfigType.java`, 110 official store dials, and live `RH303LDV002985` uploads*

---

## 1. Container Layout

- **Resolution:** `240 × 280` pixels
- **Pixel encoding:** Raw **Big-Endian RGB565** (`2` bytes/pixel, `0x0000` = transparent color key on foreground overlays)
- **Max size:** `1,048,576` bytes (`1 MiB`, reported by `26 01`); recommended `< 900 KiB`
- **Compression:** **Live-verified on `RH303LDV002985` (`0x04A78C` + `0x024B8A`)!** Although `0 / 110` official store dials ship compressed, hardware RLE decoding works cleanly on live silicon (proven 2026-11-22 with `exp_rle_compressed_feazos.bin`: `331,042 B -> 79,310 B`, 76.0% smaller, uploaded in `5.54 s`, `dialId=0x00F000F2`, visually verified clean; and `exp_type6_live_sec_tick_rle.bin`: `421,346 B -> 74,710 B`, 82.3% smaller, `4.22 s`, `dialId=0x00F000F7`). Firmware reads `header[0x13]` (`tail[0]`) into `r8`:
  - `header[19] == 0` or `1` → **Raw RGB565-BE** (`frame_offset = pic_start + idx * w * h * 2`)
  - `header[19] == 2` or `3` → **Scanline-Indexed RGB565-BE RLE (`watchfaces/builders/rle_codec.py`)** matching `Rgb.java:146,866-947` + firmware `0x024B8A`:
    - **Always-RAW types even when `header[19] ∈ {2,3}`:** `1..3` (hands), `35..46`, `52..70` (arc digits)
    - **Compressed types (`4..34`, `47..51`):** Each frame is `[frame_body_len: u32 LE][row_offsets[H]: u32 LE][scanline RLE groups: u8 num_runs, u8 repeat_count, num_runs × RGB565-BE]`
  - `header[19] >= 4` → falls back to `0` (raw)

```text
[0x00 .. 0x17]  Header (24 bytes)
[0x18 .. +24*N] Entry Table (N × 24 bytes, contiguous, strictly ascending type_id)
[+0 .. +1]      Terminator / Separator: 0x00 0x00 (2 bytes)
[pixel_start..] Raw RGB565-BE pixel payloads, gaplessly chained to EOF
```

### 1.1 Header (24 bytes, little-endian)

| Offset | Size | Field | Rule / Observed Values |
|---:|---:|---|---|
| `0x00` | 4 | `sn_no` (`u32 LE`) | **Dial ID echoed by the watch in `26 01` and `26 05 00`!** Assign a unique non-zero ID per custom watchface so companion apps can identify the installed dial. |
| `0x04` | 4 | `payload_size` (`u32 LE`) | Must equal `file_size - 24` |
| `0x08` | 4 | `crc32` (`u32 LE`) | Standard IEEE CRC32 (`zlib.crc32(data[24:]) & 0xFFFFFFFF`) |
| `0x0C` | 2 | `width` (`u16 LE`) | `240` |
| `0x0E` | 2 | `height` (`u16 LE`) | `280` |
| `0x10` | 1 | `screen_type` (`u8`) | Official store corpus: `0` in 75 dials, `1` in 35 dials. Live watch `26 01` reports `1`; emit `1` for custom GTS dials. |
| `0x11` | 1 | `has_bg` (`u8`) | **`1` in 110/110** official store dials — always set `1`. |
| `0x12` | 1 | `is_valid` (`u8`) | `0xFF` (`255`) in 110/110 official dials |
| `0x13` | 5 | `reserved` (`tail`) | **`byte[19]` (`tail[0]`) is the firmware pixel-compression mode selector** (`0/1` = raw RGB565, `2/3` = compressed via `0x024B8A`, `>=4` → `0`). Bytes `20..23` are typically `ff ff ff ff`. |

### 1.2 Entry Record (24 bytes, little-endian)

| Offset | Size | Field | Notes |
|---:|---:|---|---|
| `+0` | 2 | `type_id` (`u16 LE`) | Must be sorted in **strictly ascending order** (`PicTypeConfigInfo.compareTo`) |
| `+2` | 2 | `width` (`u16 LE`) | Single-frame pixel width |
| `+4` | 4 | `pic_start_addr` (`u32 LE`) | Absolute byte offset from start of file; `entry[i].pic_start + w*h*2*max(cnt,1) == entry[i+1].pic_start` (raw mode) |
| `+8` | 2 | `height` (`u16 LE`) | Single-frame pixel height |
| `+10` | 2 | `x` (`u16 LE`) | Top-left X (center X=`120` for analog hand strips) |
| `+12` | 2 | `y` (`u16 LE`) | Top-left Y (center Y=`140` for analog hand strips) |
| `+14` | 2 | `animation_time` (`u16 LE`) | **Live & Disassembly Proven (`0x0215A196`, `0x020E4F2C`, `0x020E3708`):** Active watchface `Screen 2` (`0x0215A194`) runs a fixed **`500 ms` (`2.00 Hz`)** dynamic timer that increments `[0x00309410]` (`gui_tick`) every `0.50 s` (live-confirmed: `20` frames = `10.0 s`). `< 100` divides tick rate by 10 (`tick % 10 == 0` = **`5.0 s`/frame, `0.2 Hz`**); **`>= 100` renders `gui_tick % animation_cnt` every `500 ms` (`2.00 Hz`, fastest possible without firmware patch)**. Supported on types **`17, 18, 24, 29, 51`** (all RLE-compatible via `0x020BDACA`). Type `18` (`0x020E37C6: bl #0x020B1834`) only animates while HR sensor is measuring; Types `17, 24, 29, 51` animate unconditionally. Design loops natively for `2.00 Hz` (`2–8` frames with shutter motion blur / persistence trails). |
| `+16` | 1 | `animation_cnt` (`u8`) | Frame count (`14` for numeric/weekday lookup tables, `1` for static layers) |
| `+17` | 7 | `reserved` | **Note:** `reserved[0]` (`+17`, struct offset `+0x29`) is actively read by firmware (`0x04BA58`) on arc/digit entries; keep `0` unless targeting that flag. |

---

## 2. Authoritative Entry Type Table (from APK `ConfigType.java`)

> **Important Correction:** Earlier June 2026 notes swapped `0x13` (19) and `0x19` (25). The decompiled official SDK (`research/jadx/output/classes5/sources/com/yc/pedometer/dial/ConfigType.java`) is definitive: **`19 = Heart Rate`**, **`25 = Steps`**.

| Dec | Hex | APK Constant | Frames | Device Status on `RH303LDV002985` |
|---:|---|---|---:|---|
| `1` | `0x01` | `CONFIG_SHIZHEN_TYPE` (Hour hand) | 1 | Present in official dials (narrow strip at `120,140`, rotated by watch) |
| `2` | `0x02` | `CONFIG_FENZHEN_TYPE` (Minute hand) | 1 | Present in official dials |
| `3` | `0x03` | `CONFIG_MIAOZHEN_TYPE` (Second hand) | 1 | Present in official dials |
| `4` | `0x04` | `CONFIG_SHINUM_TYPE` (Hour digits `HH`) | **14** | **Live verified** — watch lays out both digits side-by-side (`x`, `x+w`) |
| `5` | `0x05` | `CONFIG_FENNUM_TYPE` (Minute digits `MM`) | **14** | **Live verified** |
| `6` | `0x06` | `CONFIG_MIAONUM_TYPE` (Second digits `SS`) | 14 | **Live verified ticking (`0x04ABD4`) — requires an animated trigger entry!** Draws `second/10` and `second%10` via static blit (`0x31d9a`); freezes when no animated entry exists (e.g. `G3_Digital.bin`), but **ticks live every second** once paired with a multi-frame animated entry (`cnt >= 2`, `anim_time >= 100`, live-proven 2026-11-22 in `exp_type6_live_sec_tick_rle.bin`). |
| `8` | `0x08` | `CONFIG_BATPIC_TYPE` (Battery icon levels) | 5–6 | **Live verified** — static level selector |
| `9` | `0x09` | `CONFIG_CONNECT_TYPE` (BT connection icon) | 1–2 | Official dials |
| `10` | `0x0A` | `CONFIG_PREVIEWPIC_TYPE` (Gallery preview) | 1 | **Live verified** (`240×280`) |
| `11` | `0x0B` | `CONFIG_MONNUM_TYPE` (Month digits) | **14** | **Live verified** |
| `12` | `0x0C` | `CONFIG_MONPIC_TYPE` (Month labels) | 24 | Official dials |
| `13` | `0x0D` | `CONFIG_DAYNUM_TYPE` (Day digits) | **14** | **Live verified** |
| `14` | `0x0E` | `CONFIG_MONDAYCON_TYPE` (Date separator) | 1 | **Live verified** |
| `15` | `0x0F` | `CONFIG_WEEKPIC_TYPE` (Weekday) | **14** | **Live verified** — **MUST be 14 frames** (`0..6` = Chinese `SUN..SAT`, `7..13` = English `SUN..SAT`) |
| `16` | `0x10` | `CONFIG_AMPMPIC_TYPE` (AM/PM) | 4 | **Firmware-implemented (`0x04AEAA`) — 12h-mode ONLY!** Skipped when watch is in 24-hour mode (`is_12h == 0`); renders frames `0/1` (Chinese) or `2/3` (English) in 12-hour mode |
| `17` | `0x11` | `CONFIG_BGPIC_TYPE` (Active background) | 1+ | **Live verified** (`240×280`, supports multi-frame animation) |
| `18` | `0x12` | `CONFIG_HEARTPIC_TYPE` (Heart icon) | 1–6 | **Live verified** — animates only while PPG HR sensor is actively measuring (`0x04A886: bl #0x188f4`), resets to frame `0` when idle; still triggers Type `6` live seconds redraw |
| `19` | `0x13` | `CONFIG_HEARTNUM_TYPE` (**Heart Rate BPM**) | **14** | **Live verified** |
| `20` | `0x14` | `CONFIG_WEATHERPIC_TYPE` (Weather icon) | 16 | **Live verified** (0=clear .. 15=haze) |
| `21` | `0x15` | `CONFIG_WEATHERNUM_TYPE` (Temperature digits) | **14** | Official dials (renders `--` until phone weather sync) |
| `22` | `0x16` | `CONFIG_WEATHER_CPIC_TYPE` (`°C`/`°F` glyph) | 2 | Official dials |
| `23` | `0x17` | `CONFIG_HEARTBPMPIC_TYPE` (`BPM` label) | 2 | Official dials |
| `24` | `0x18` | `CONFIG_STEPPIC_TYPE` (Step icon/gauge) | 1–11 | Official dials |
| `25` | `0x19` | `CONFIG_STEPNUM_TYPE` (**Steps**) | **14** | **Live verified** |
| `26` | `0x1A` | `CONFIG_STEPUNITPIC_TYPE` (Steps unit label) | 2 | Official dials |
| `27` | `0x1B` | `CONFIG_YEARNUM_TYPE` (Year digits) | **14** | Official dials |
| `28` | `0x1C` | `CONFIG_YEARCON_TYPE` (Year separator) | 1 | Official dials |
| `29` | `0x1D` | `CONFIG_KCALPIC_TYPE` (Calorie icon/gauge) | 10 | Official dials |
| `30` | `0x1E` | `CONFIG_KCALNUM_TYPE` (**Calories**) | **14** | **Live verified** |
| `31` | `0x1F` | `CONFIG_KCALUNITPIC_TYPE` (Kcal unit label) | 2 | Static on GTS (does not free-run animate) |
| `32` | `0x20` | `CONFIG_STEPTPERCENTPIC_TYPE` (Step goal %) | 11 | Official dials |
| `33` | `0x21` | `CONFIG_BATNUM_TYPE` (**Battery % digits**) | **14** | **Live verified** (up to 3 digits: `100`) |
| `34` | `0x22` | `CONFIG_BATPERCENT_TYPE` (**`%` symbol**) | 1 | **Live verified** (must render `'%'`, NOT index 1 `'.'`) |
| `35–46` | `0x23–0x2E` | `CONFIG_*_ARC_NUM*` (Heart/Step/Kcal arc digits) | **14** | Official dials |
| `47` | `0x2F` | `CONFIG_DISTANCE_NUM_TYPE` (Distance digits) | **14** | Official dials |
| `48` | `0x30` | `CONFIG_DISTANCEUNIPIC_TYPE` (km/mi label) | 4 | Official dials |
| `49` | `0x31` | `CONFIG_HOURMINCON_TYPE` (Time colon / overlay) | 1 | **Live verified** (also usable as a static foreground depth overlay) |
| `57–60` | `0x39–0x3C` | `CONFIG_HOUR/MIN_ARC_NUM1..2` (Individual time digits) | **14** | **Live verified** (used in `Diagonal Sport`) |

---

## 3. Mandatory Frame Table Contracts

### 3.1 14-Slot Numeric Character Table
Every numeric entry type (`4, 5, 11, 13, 19, 21, 25, 27, 30, 33, 35–47, 57–60`) **must** provide exactly **14 frames** in this order:

```text
0: '-'   1: '.'   2: '/'   3: '0'   4: '1'   5: '2'   6: '3'
7: '4'   8: '5'   9: '6'  10: '7'  11: '8'  12: '9'  13: ':'
```

### 3.2 14-Slot Weekday Table (Type `15`)
Confirmed directly from extracted official dial `FreshClock` (`type000F_f00.png` = `周日` Sunday, `type000F_f07.png` = `SUN`):

- **Frames `0..6`:** Localized/Chinese `SUN, MON, TUE, WED, THU, FRI, SAT`
- **Frames `7..13`:** English `SUN, MON, TUE, WED, THU, FRI, SAT`
- Providing fewer than 14 frames causes the watch to read past the entry into the next entry's pixels (live-proven OOB contract).

### 3.3 Layout & Overlap Guardrails
- The watch places consecutive digits of a multi-digit group back-to-back at `x`, `x + w`, `x + 2w`, …
- **Firmware Center-Alignment Rule (`0x032514`):** Multi-digit telemetry widgets **`Type 19` (HR, 3 digits)**, **`Type 25` (Steps, 5 digits)**, and **`Type 33` (Battery %, 3 digits)** hardcode `align = 1` (**center-aligned inside their max-digit box**: `draw_x = x + ((max_digits - len) * w) / 2`). There is no entry flag to switch them to left-align (`align = 2`) or right-align (`align = 3`). To align 2- and 3-digit values vertically across rows, align their box centers (`x + (max_digits * w) / 2`).
- Always reserve worst-case width:
  - Battery (Type 33): **3 digits** (`100`) before placing `%` (Type 34) at `x >= x_batt + 3 * w`
  - Steps (Type 25): **5 digits** (`99999`)
  - Heart Rate (Type 19): **3 digits** (`199`)
  - Calories (Type 30): **4 digits** (`9999`)
