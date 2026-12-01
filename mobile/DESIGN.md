# SOLIS Design System — Machined Obsidian & Tactical Telemetry

**Design Read:** Native hardware-companion and biometric telemetry mobile interface for `QCY Watch GTS (WA22GTSA)`, fusing Dieter Rams / Teenage Engineering / Nothing machined hardware craft with Linear-grade obsidian surface discipline.

## 1. Style Dials
- **Variance:** `7` — Offset asymmetric hero and telemetry splits (`7:5` / `5:7`); zero generic `2x2` or `3-column` equal card rows on primary surfaces.
- **Motion Intensity:** `6` — Tactile spring detents, GPU-safe `transform` + `opacity` stagger entrances, floating island dock transitions, isolated leaf micro-loops.
- **Visual Density:** `5` — Balanced hardware instrument panel: generous section breathing room paired with crisp `JetBrains Mono` tabular telemetry readouts.

## 2. Calibrated Color & Surface Architecture
- **Canvas Obsidian (`#09090B`)** — Primary app background (rich warm-neutral off-black; pure `#000000` is banned).
- **Bezel Tray (`#111216`)** — Outer Double-Bezel (`Doppelrand`) hardware enclosure with `1px` `#23252F` hairline ring.
- **Core Surface (`#17181E`)** — Inner card surface with concentric corner radius (`outerRadius - 3pt`) and `1px` top inner specular highlight (`#12FFFFFF`).
- **Raised Control (`#20222A`)** — Recessed switches, icon squircles, segmented tracks, and secondary pills.
- **Active Thumb (`#2C2F3A`)** — Gliding segmented control capsule and sheet grabbers.
- **Hairline (`#242731`)** — Structural `0.75px` dividers.

### Ink Hierarchy (Unified Cool-Zinc Undertone)
- **Primary Ink (`#F4F5F7`)** — Headlines, primary labels, active numerals.
- **Secondary Ink (`#9498A4`)** — Supporting copy, subtitles, inactive tabs.
- **Muted Ink (`#646876`)** — Hardware metadata, units, disabled labels.

### Single Signature Accent & Semantic Signals
- **Signal Vermilion (`#F0442C`)** — Sole brand accent (<80% perceptual scream, calibrated hardware LED coral-red) used for primary CTAs, Monolith corner LED, active dial indicator, and primary progress.
- **Telemetry Emerald (`#28C780`)** — Reserved strictly for live BLE link beacon, DFU hardware shield lock, and completed transfers.
- **Caution Amber (`#E09F3E`)** — Reserved strictly for low-battery / permission warnings.
- **Alert Crimson (`#E5484D`)** — Reserved strictly for destructive actions and critical `<15%` battery alert.

## 3. Multi-Voice Typography
- **Display & UI Sans (`PlusJakartaSans` — 400, 500, 600, 700, 800):** Tight negative tracking (`-0.8` to `-1.1`) on headlines, crisp geometric legibility on Turkish copy (`ğ, ü, ş, ı, İ, ö, ç`). `Inter` and `Roboto` are banned.
- **Telemetry Mono (`JetBrainsMono` — 400, 600, 700):** Mandatory for all live sensor values (`BPM`, `A2 %`, `SpO2`, steps, sleep `s/dk`), BLE metrics (`MTU`, `KiB/s`, `sn_no` hex, MAC, firmware ID), and alarm timestamps.

## 4. Signature Hardware Components
1. **Double-Bezel (`Doppelrand`) Enclosures:** Major cards and grouped lists sit inside a `3pt` recessed outer machined bezel (`#111216`) with concentric inner core (`#17181E`).
2. **Machined Anodized Icon Squircles:** Replaces rainbow iOS Settings icons with dark anodized `#20222A` squircles (`0.75px` `#2E313D` border) and crisp monochrome/vermilion glyphs.
3. **Island Primary Button ("Button-in-Button"):** Full-pill Vermilion hardware key with a nested circular trailing/leading icon capsule.
4. **Floating Island Tab Dock:** Detached frosted obsidian capsule floating above bottom safe area with gliding active pill indicator.
