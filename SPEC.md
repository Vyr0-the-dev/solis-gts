# SPEC.md — Operation GTS Product Specification

*Updated: 2026-11-22 · Post-cleanup CLI + Watchface + Flutter Android direction*

---

## 1. Vision

**Operation GTS** is a lean, reliable, open-source reverse-engineering and custom watchface toolkit for the **QCY Watch GTS (`WA22GTSA`)**. Following the consolidation of legacy desktop GUI prototypes, the project focuses on three high-signal pillars:

1. **Verified BLE CLI Tooling (`cli/winrt-ble/`, `tools/ble/`):** Fast, safe, zero-bloat Windows CLI tools for read-only watch inspection and pipelined watchface deployment (`~21.6 KiB/s`).
2. **Scriptable Custom Watchface Pipeline (`watchfaces/builders/`, `watchfaces/custom/`):** Reproducible Python watchface compilers validated by automated binary & geometry integrity tests.
3. **Android Flutter Companion App (`mobile/` — Next Major Phase):** A native mobile companion for browsing, previewing, managing, and deploying custom watchfaces over Android BLE directly to the QCY Watch GTS without needing the official QCY app or a PC.

---

## 2. Active Components & Scope

### Track 1 — Windows Production BLE CLI (Maintained)
- `WinRtOnlineDial` (`cli/winrt-ble/WinRtOnlineDial`):
  - `--query`: Read-only firmware (`A1`), real battery (`A2`), dial config (`26 01`), and slot `0` (`26 05 00`)
  - `--benchmark --file <file> --depth 4 --confirm`: Verified pipelined depth-4 BLE upload (`33F1` control WriteWithResponse + `34F1` data WriteWithoutResponse + `33F2` 4 KiB ACK flow)
- `WinRtGattProbe` (`cli/winrt-ble/WinRtGattProbe`): Read-only GATT identity & service enumeration
- `tools/ble/watch_probe.py`: Single-command read-only diagnostic (adds `33F1`/`34F1` feature & MTU bitmap reads + `D0FF` firmware version verification)
- `tools/ble/enable_bt.py`: Reliable WinRT Bluetooth radio toggle

### Track 2 — Custom Watchface Suite & Integrity Guardrails (Completed)
- All 13 custom watchfaces (`watchfaces/custom/` + `watchfaces/custom/catalog.json`) ship with live-verified **hardware RLE compression (`header[19]=2`)** and **unique `sn_no` IDs (`0x00F00001`–`0x00F0000D`)**:
  - `Banksy Cleaner` (`0x00F00001`, 333.8 KB RLE): `100%` battery overlap resolved (`x=98/132`)
  - `Digital Sport` (`0x00F00002`, 106.2 KB RLE): live ticking `Type 6` seconds + invisible `Type 29` trigger
  - `FeazOS` (`0x00F00003`, 107.9 KB RLE): live `HH:MM:SS`, seconds-synced blinking `_` cursor (`Type 29`), corrected `Type 19` (HR) / `Type 25` (Steps), dynamic 24-frame `Type 12` Month (`JAN..DEC`)
  - `G3 Digital` (`0x00F00004`, 122.2 KB RLE): live ticking `Type 6` seconds + aligned ghost `'88'` + invisible `Type 29` trigger, fixed `Type 34` `'%'` glyph, dynamic `Type 16` AM/PM, `100%` battery & 5-digit step overlaps fixed
  - `Minimal Watchface` (`0x00F00005`, 34.3 KB RLE): analog hands `1/2/3` preserved raw per firmware
  - `Mono Split` (`0x00F00006`, 78.9 KB RLE)
  - `Lunar Depth` (`0x00F00007`, 380.5 KB RLE): crescent moon `Type 49` depth overlay over giant condensed `HH:MM`, live `Type 6` seconds, dynamic `Type 12/13/15` date, Steps & Battery
  - `Nocturne Editorial` (`0x00F00008`, 332.3 KB RLE): Palatino Bold serif `HH:MM` + gold live `Type 6` seconds, untouched central crescent moon, full dark-mountain telemetry (`HR`, `Steps`, `Battery`, `Date`)
  - `Nothing Dot` (`0x00F00009`, 287.8 KB RLE): pure AMOLED stacked `5×7` LED dot-matrix `HH`/`MM`, right vertical capsule live red `Type 6` seconds, pulsing red `Type 29` LED + dynamic `Type 12/13/15` date, bottom `STP` & red-outlined battery pills
  - `Sumi-e Depth` (`0x00F0000A`, 224.4 KB RLE): Japanese washi rice-paper sky + layered sumi-e mountains, crimson rising sun + slate ridge cutting IN FRONT of giant Palatino Bold `HH MM` via real `Type 49` depth overlay, crimson live `Type 6` seconds, dynamic date, Steps & Battery
  - `Cartier Santos` (`0x00F0000B`, 176.8 KB RLE): square-native brushed satin-steel 8-screw bezel, silvered ivory sunray rectangular dial + *Chemin de fer* minute track, corner-hugging Roman numerals, native rotating faceted blued-steel sword hands (`Types 1/2/3` raw), chamfered 6-o'clock `Type 13` day window, dynamic `SUN · NOV` & sapphire battery %
  - `Glashutte Seventies` (`0x00F0000C`, 184.7 KB RLE): 1970s German TV-screen smoked ocean-emerald *fumé* cushion dial, squircle minute track, giant stepped-steel 6-o'clock Panorama Date (`Type 13`), top `SUN · NOV | 86%` capsule, native rotating rhodium/gold analog hands (`Types 1/2/3` raw)
  - `Apple Flux` (`0x00F0000D`, 654.9 KB RLE + raw core): silicon-verified single full-width (`240px`) hourly minute-tide watchface (`Type 4` HH ivory → `Type 5` `240×212` RLE rising orange wave `:00` blue → `:50–:59` full orange → `:00` reset, with Digit 1 at `x=240` safely skipped by `rtl_gui` `0x02DA5A` → `Types 57..60` obsidian/keylined digits), plus live `Type 6` seconds, `1%` battery, Steps & HR
- Automated test coverage (`tools/tests/test_watchface_integrity.py` + `test_rle_codec.py`): CRC32, payload length, `240×280`, `screenType=1`, `hasBg=1`, `header[19]=2`, catalog `sn_no` uniqueness, ascending `type_id`, exact RLE/raw chain to EOF, lossless round-trip, and layout invariants.

### Track 3 — Flutter Android Companion App (`mobile/` — Next Phase)
- **Device Discovery & Connection:** Scan for `QCY Watch GTS` (`78:02:B7:E1:28:10` or prefix `QCY Watch GTS`), read negotiated MTU and `34F1` BE u16 `maxCommunicationLength`
- **Live Dashboard (Read-Only):**
  - Firmware version (`A1`), real battery (`A2` — ignoring fake `2A19`), active dial ID (`26 01` / `26 05 00` mapped to custom `sn_no` names), and decoded `33F1` feature flags
- **Custom Watchface Gallery & Deployer:**
  - Bundle/import `.bin` watchfaces, validate header/CRC32/size (`<= 1 MiB`) before transfer, preview extracted Type 10 gallery image
  - Safe BLE upload implementing the verified UTE protocol (`33F1` WriteWithResponse control + `34F1` WriteWithoutResponse `0x27` chunks + `33F2` 4 KiB `26 03 04` ACK synchronization + `26 03 00` finish + explicit user confirmation dialog)
- **Safety Guarantees:** Zero `D0FF/FFD1` writes, zero unconfirmed `26 02` calls, zero uRPC/FAL dead code

---

## 3. Out of Scope
- Desktop GUI Studio applications (WPF, Tauri, Web React, Qt — permanently retired)
- Firmware patching / RealSil DFU flashing (watch-side digest/signature verification makes live DFU unsafe without sacrificial hardware)
- Screen/framebuffer readback (hardware/firmware does not expose any readback command)
- Extending screen timeout past ~22–25 s (firmware-clamped)
