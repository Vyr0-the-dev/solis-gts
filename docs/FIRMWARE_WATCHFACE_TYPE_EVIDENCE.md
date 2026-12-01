# Firmware Watchface Type Evidence

> [!WARNING]
> **Correction (2026-11-22):** Per APK `ConfigType.java`, **`19 (0x0013) = CONFIG_HEARTNUM_TYPE` (Heart Rate)** and **`25 (0x0019) = CONFIG_STEPNUM_TYPE` (Steps)** (swapped in the table below). See [WATCHFACE_FORMAT.md](WATCHFACE_FORMAT.md) as the current single source of truth.

Date: 2026-06-08

Firmware: `RH303LDV002985` / `firmware/firmware_downloaded.bin`

Goal: cross-check watchface entry IDs against firmware evidence, without relying only on extracted watchface asset names.

## Correction

`NeoOrbit` is not official evidence. It is a local/generated sample. Official watchface evidence should prefer:

- `downloaded_dials/Digital Matrix.bin`
- `downloaded_dials/Fresh Clock.bin`
- `downloaded_dials/Movement simplicity.bin`
- `downloaded_dials/Rhythm.bin`
- `downloaded_dials/Minimal Large Characters.bin`

## Runtime data sources present in firmware

Firmware strings contain the live data sources expected by the complication mappings:

| Source string | Meaning |
|---|---|
| `sportStep` | Step counter |
| `systemparam/everyHourAllSportStep` | Hourly step aggregation |
| `systemparam/everyHourAllSportKcal` | Hourly calorie aggregation |
| `heartAutoData` | Continuous heart-rate data |
| `weekDayStaticHeart` | Heart-rate statistics |
| `temperature` | Temperature display/source |
| `systemparam/temperatureInfo` | Temperature settings/data |
| `systemparam/weatherInfo` | Weather cache |
| `systemparam/recordBattery` | Battery history/state |

These prove the firmware has the backing stores for steps, kcal, heart, temperature, weather, and battery. They do not by themselves prove the watchface entry ID mapping.

## Code-side findings

Capstone scan of executable regions found watchface-like type handling in two areas:

| Address | Evidence | Interpretation |
|---|---|---|
| `0x003556` | branch starts with `cmp r2, #8` | Direct handling path for type `0x0008` battery-style entry. |
| `0x003736` | `cmp r0, #1`, `cmp r0, #2`, `cmp r0, #3` | Direct handling path for analog hand-like entries `0x0001/0x0002/0x0003`. |
| `0x003528` | `cmp r1, #0x10` | Direct handling path involving AM/PM-like type `0x0010`. |
| `0x0B80CE` | `cmp r1, #0x14` | UTE-layer path recognizes a weather-like threshold/type value `0x0014`. |
| `0x0B81C8` | `cmp r7, #0x13` after state/range arithmetic | UTE-layer path references `0x0013`, likely in a validation/layout/update path. Treat as supporting evidence for the step complication, not a standalone proof. |

Raw searches for explicit ordered tables such as `13 00 15 00 19 00 1E 00` found no hits. This suggests the complication mapping is not stored as a simple visible type list in the firmware image.

## What firmware did not prove yet

Direct, clean switch-case evidence was not found for:

- `0x0015` temperature
- `0x0019` heart/BPM
- `0x001E` calories
- `0x0021` battery percent
- `0x0022` percent symbol

This does not mean they are unsupported. Official watchface samples and live-device tests show they render. It means the firmware probably handles them through an indirect table, range calculation, shared numeric-render path, or data-driven structure rather than obvious `cmp #0x19` / `cmp #0x1e` code.

## Current confidence

| Type | Meaning | Confidence | Evidence |
|---|---|---|---|
| `0x0013` | Steps | High | Live test increased with movement; official `MovementSimplicity` runner placement; firmware references `0x13` in UTE layout/update path; `sportStep` string exists. |
| `0x0015` | Temperature | Medium-high | Official `DigitalMatrix` pairs `0x0014` weather icon with `0x0015` digits; firmware has `temperature` and `systemparam/temperatureInfo`; live test showed `--` when no synced temp data was available. |
| `0x0019` | Heart/BPM | Medium-high | Official `MovementSimplicity` heart placement; firmware has `heartAutoData`; live test showed changing values but needs HR app/sync confirmation. |
| `0x001E` | Calories | Medium-high | Official flame placement; firmware has `everyHourAllSportKcal`; live test changed but also showed wear-state-like behavior, so repeat isolated test recommended. |
| `0x0014` | Weather icon | High | Official 16-frame weather icon entries; firmware code references `0x14`; `weatherInfo` string exists. |
| `0x0008` | Battery icon | High | Official entries; live test selected battery level; firmware direct `cmp #8` path. |

## Recommended next RE step

Use Ghidra on the UTE/app functions around:

- `0x0032FC` to `0x003650`
- `0x003710` to `0x0038AA`
- `0x0B7F80` to `0x0B8330`

Label the watchface entry/state structs and trace what loads from `[entry + 0]`, `[entry + 4]`, `[entry + 6]`, `[entry + 8]`, and the runtime data structs at offsets around `0x10` to `0x30`.
