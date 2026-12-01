# Official Watchface Entry Mapping

> [!WARNING]
> **Correction (2026-11-22):** This early June note swapped `0x0013` and `0x0019`. Per the authoritative decompiled APK `ConfigType.java`, **`19 (0x0013) = CONFIG_HEARTNUM_TYPE` (Heart Rate)** and **`25 (0x0019) = CONFIG_STEPNUM_TYPE` (Steps)**. See [WATCHFACE_FORMAT.md](WATCHFACE_FORMAT.md) as the current single source of truth.

Date: 2026-06-08

Scope: local official/downloaded QCY/Yucheng watchface samples in:

- `downloaded_dials/*.bin`
- `downloaded_dials_extracted/*/watchface.json`
- `downloaded_dials_extracted/*/type0011.png`

Correction:

- `NeoOrbit` is excluded from official evidence. It was an AI-generated/local sample, not an official downloaded watchface.

Generated visual aid:

- `images/official_metric_type_overlays.png`
- `images/official_metric_type_overlays_official_only.png` (preferred; excludes local/generated faces)

## Strong mappings

| Type | Meaning | Evidence |
|---|---|---|
| `0x0013` | Steps | `MovementSimplicity` places it next to a runner icon; live test changed from `52` to `102/103/104` during movement. |
| `0x0015` | Temperature | `DigitalMatrix` pairs `0x0014` weather icon with `0x0015` numeric value; live test showed `--`, consistent with no weather/temp sync. |
| `0x0019` | BPM / heart rate | `MovementSimplicity` places it next to a heart icon; live test observed a changing value including `25`, so it needs HR-app/sync confirmation. |
| `0x001E` | Calories | `FreshClock` and `MovementSimplicity` place it next to a flame icon. |
| `0x0014` | Weather icon | `DigitalMatrix` and `Rhythm` use 16 frames for this type, matching weather-condition icon selection. |

## Date / time mappings

| Type | Meaning | Official evidence |
|---|---|---|
| `0x000B` | Month digits | Used with date layouts in `graffiti`, `Minimal`, and `Rhythm`. |
| `0x000D` | Day digits | Used with date layouts in `graffiti`, `Minimal`, and `Rhythm`. |
| `0x000E` | Date separator | Single-frame separator between `0x000B` and `0x000D`. |
| `0x000F` | Weekday | 14-frame weekday strip in multiple official faces. |
| `0x0010` | AM/PM | Four-frame AM/PM strip in `Minimal`. |
| `0x0031` | Time colon | Single-frame colon/separator in digital time layouts. |

## Analog caveat

Official face `FreshClock` contains:

- `0x0001` hour hand
- `0x0002` minute hand
- `0x0003` second hand

However, the synthetic analog test `watchfaces/fwtest_analog_hands_123.bin` did not render hands on-device and triggered an intermittent step-goal overlay. This means analog entries are real in official assets, but our custom payload shape or upload/apply path is not yet equivalent to the official analog faces.

## Notes

- Some icons are ambiguous in individual faces, so mappings should be weighted by repeated layout patterns and live-device behavior, not a single icon.
- Extracted file names such as `type0013_f00.png` are meaningful. They are not random asset names; they preserve the firmware entry type and frame index.
- For FaceLab, `0x0013`, `0x0015`, `0x0019`, and `0x001E` should be added as candidate complication types with confidence labels instead of as generic unknown numeric fields.
