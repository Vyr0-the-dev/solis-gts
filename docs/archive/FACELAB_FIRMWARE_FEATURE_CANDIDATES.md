# FaceLab Firmware Feature Candidates

Generated: 2026-06-08

This note turns current firmware/APK reverse-engineering findings into FaceLab feature candidates. It separates confirmed editor/compiler work from device-side experiments that still need live validation.

Related communication research: `docs/FIRMWARE_URPC_FAL_COMMUNICATION_RESEARCH.md`.

## High Confidence: Add To FaceLab Now

### 1. Firmware-Aware Animated Background Builder

Evidence:
- Type `0x0011` active background accepts multiple frames and loops on device.
- Current firmware effectively behaves as if frame duration has a minimum around `500 ms`; prior tests with `20/50/100/200 ms` did not produce faster visible playback.
- Reliable upload budget is roughly below `900 KB`; failures become likely around or above `1 MB`.

FaceLab feature:
- GIF/video-to-watchface import.
- Frame budget calculator before compile.
- Auto downscale/crop strategy to stay under a user-selected size budget.
- Preview that warns: "Device playback is firmware-limited; requested speed may be clamped."

Validation:
- Repeat speed tests with `100/500/1000 ms` using visible frame labels.
- Confirm whether values above `500 ms` are honored while sub-500 values clamp.

### 2. Full Dynamic Complication Set

Evidence:
- Known working entry types from stock/community bins:
  - `0x0001` hour hand
  - `0x0002` minute hand
  - `0x0003` second hand
  - `0x0004` hour digits
  - `0x0005` minute digits
  - `0x0008` battery icon/progress
  - `0x000A` gallery preview
  - `0x000B` month digits
  - `0x000D` day digits
  - `0x000E` date separator
  - `0x000F` weekday
  - `0x0010` AM/PM
  - `0x0011` active background
  - `0x0013` steps
  - `0x0014` weather icon
  - `0x0015` temperature
  - `0x0019` heart rate
  - `0x001E` calories
  - `0x0031` colon separator
- Firmware strings include `sportStep`, `heartAutoData`, `weatherInfo`, `recordBattery`, `temperatureInfo`, `timeFormat`, and other persistent systemparam paths.

FaceLab feature:
- Complication palette with required frame-count validation.
- Digit atlas generator for 14-frame numeric components.
- Weather icon 16-frame atlas generator.
- Weekday 14-frame atlas generator.
- Battery 5/6-frame atlas generator with optional charging frame.

Validation:
- Build one watchface per complication family and confirm live values select the expected frames.

### 3. Watchface Binary Validator And Size Budget Panel

Evidence:
- Firmware is sensitive to entry ordering and CRC/payload correctness.
- Entries must be sorted by type ID.
- Pixel data is uncompressed RGB565, so size can be calculated exactly before compile.
- The current `verify_watchface.py` over-counts entries for single-entry bins because it scans into pixel data.

FaceLab feature:
- Preflight validator:
  - sorted entries
  - payload size
  - CRC32
  - separator
  - pic_start bounds
  - frame count per type
  - upload budget estimate
- Fix the CLI verifier so it stops using inferred zero-entry scanning and validates from known entry count or first pic_start.

Validation:
- Run validator against all downloaded/community bins and generated test bins.

### 4. Analog Hand Designer

Evidence:
- Stock `Fresh Clock.bin` uses type `1/2/3` for analog hour/min/sec hands.
- Firmware rotates hands around their own image center, with `pos_x/pos_y` acting as dial center.

FaceLab feature:
- Hand asset editor with centerline/crosshair overlay.
- "Must point to 12 o'clock" asset lint.
- Simulated time scrubber for analog preview.

Validation:
- Generate minimal analog test with bold asymmetric hands and verify rotation center.

## Medium Confidence: Add After Live Tests

### 5. Animated Colon / Animated Small Elements

Evidence:
- Animation fields are per entry, not only per file.
- Type `0x0011` is confirmed animated.
- Firmware dispatch touches many type IDs and timer paths, but only background animation has been proven.

FaceLab feature:
- Optional animation toggle for type `0x0031` colon and possibly battery/weather icons.

Validation:
- Test type `0x0031` with 2 frames at `500 ms` for blink.
- Test type `0x0008` battery with 6 frames and a nonzero animation time.

### 6. Hidden Watchface Entry Type Lab

Evidence:
- Firmware dispatch around `0x00AB0C` branches for known types and also references `0x0030-0x0035` plus `0x00E0-0x00E3`.
- Current community/stock inventory did not use these IDs.

FaceLab feature:
- Research-only "experimental layer type" generator outside normal user UI.
- Generates tiny safe payloads under strict size limits.

Validation:
- Upload tiny single-frame test faces for `0x0030`, `0x0032`, `0x0033`, `0x0034`, `0x0035`, `0x00E0`-`0x00E3`.
- Use visible 1x1 or 8x8 marker assets and a known-good background.
- Reject any type that blanks, reboots, or is ignored.

### 7. Real Battery Probe

Evidence:
- Standard GATT Battery Level `0x2A19` always returns `100%`.
- Firmware strings include `systemparam/recordBattery`.
- Prior OTA-family probe noted `26 03 00 -> 26 03 01` and suspected a battery-like response.

FaceLab feature:
- Device panel that labels GATT battery as unreliable.
- Optional proprietary battery probe once confirmed.

Validation:
- Read GATT `0x2A19` and proprietary response side by side.
- Compare with watch UI battery level.
- Keep this read-only.

### 8. Device Capability / Partition Inspector

Evidence:
- Read-only d0ff data exposed partition count and descriptors.
- Known partitions include likely app firmware, resources/font, dial resource, params/settings, OTA staging, user data, filesystem root.
- Firmware map includes `fff3`, `fff4`, and `ffe0` descriptor formats.

FaceLab feature:
- Read-only "Device Info" panel:
  - firmware version
  - screen size
  - partition map
  - estimated dial/user-data capacity
  - upload budget warning

Validation:
- Re-run partition map reads and store decoded response samples.
- Do not add erase/write controls.

### 9. Music Control / AVRCP Research Panel

Evidence:
- Firmware RE mapped a 3-layer AVRCP flow:
  - UI dispatch around `0x18192`
  - state setter around `0x1911E`
  - core handler around `0x19096`
- Internal commands map to play/pause, next, previous, and reset-like states.

FaceLab feature:
- Probably not part of the watchface editor.
- Could become a separate "device lab" panel or protocol explorer preset.

Validation:
- Capture official app/music-control BLE traffic.
- Confirm whether FaceLab can trigger the same path without unsafe commands.

## Research Only / Do Not Productize Yet

### 10. Firmware Patch For Faster Animation

Evidence:
- Firmware analysis points to a hardcoded `0x1F4` / `500 ms` path around animation/timer handling.

Why not yet:
- Requires firmware patching or OTA resource modification.
- High brick risk.

Next step:
- Keep as offline RE note only.
- Do not expose in FaceLab until patching and recovery path are solved.

### 11. LittleFS Direct File Access

Evidence:
- Firmware contains LittleFS and many `systemparam/*` paths.
- Prior uRPC/FAL/file-read paths over BLE timed out or were unavailable.

Why not yet:
- BLE read path is not currently viable.
- Write/erase paths are dangerous.

Next step:
- Keep read-only research.
- Only revisit after a reliable authenticated read channel is proven.

## Suggested Test Order

1. Fix verifier entry counting and add size-budget checks.
2. Add FaceLab compiler support for all confirmed entry types.
3. Test animated colon.
4. Test battery 6-frame animation.
5. Test hidden type IDs with tiny markers.
6. Test proprietary battery probe.
7. Re-run read-only partition/device-info decoding.
8. Capture official music-control BLE traffic.
