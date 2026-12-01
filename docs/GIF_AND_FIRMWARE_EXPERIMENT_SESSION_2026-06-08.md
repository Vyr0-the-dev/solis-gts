# GIF And Firmware Experiment Session

Date: 2026-06-08

## Goal

1. Fit available GIF files cleanly to the QCY Watch GTS 240x280 screen.
2. Compile safe animated watchface binaries.
3. Upload selected GIF and low-risk firmware experiment faces to the watch.
4. Re-run read-only device/firmware probes while the watch is reachable.

## GIF conversion pipeline

Added:

- `scripts/build_gif_watchfaces.py`

Behavior:

- Fits GIF frames to `240x280`.
- Default fit mode is `cover`.
- Samples long GIFs down to a safe frame count.
- Uses `500ms` minimum animation time because firmware analysis suggests sub-500ms playback is clamped.
- Writes:
  - `watchface.json`
  - `watchface.bin`
  - `contact_sheet.png`
  - `summary.json`

Command used:

```powershell
.\venv\Scripts\python.exe -X utf8 .\scripts\build_gif_watchfaces.py ".\test.gif" ".\test2.gif" ".\test gif 3.gif" --force
```

Outputs:

| Source GIF | Output bin | Frames selected | Anim time | Size | Status |
|---|---|---:|---:|---:|---|
| `test.gif` | `watchfaces/gif_test_moon_star.bin` | 6 / 29 | 500ms | 806,450 bytes | uploaded |
| `test2.gif` | `watchfaces/gif_test2_dino.bin` | 6 / 8 | 500ms | 806,450 bytes | generated |
| `test gif 3.gif` | `watchfaces/gif_test3_cat.bin` | 2 / 2 | 500ms | 268,850 bytes | generated |

All generated GIF binaries passed:

- payload size check
- CRC32 check
- separator check
- Type `0x0011`
- `240x280`
- valid `pic_start`

## Firmware experiment faces

Added:

- `scripts/build_firmware_experiment_faces.py`

Generated:

| Experiment | Output bin | Purpose | Size | Upload result |
|---|---|---|---:|---|
| `colon_blink_type31` | `watchfaces/fwexp_colon_blink_type31.bin` | Test whether Type `0x0031` honors animation frames | 142,538 bytes | uploaded successfully |
| `battery_6frame_type08` | `watchfaces/fwexp_battery_6frame_type08.bin` | Test Type `0x0008` six-frame battery/charging behavior | 155,978 bytes | uploaded successfully |

Both experiment binaries passed:

- payload size check
- CRC32 check
- separator check
- sorted entry order
- valid `pic_start`

Visual result still needs human observation:

- Type `0x0031` colon experiment was observed on the watch and did not blink. Conclusion: Type `0x0031` accepts the file/upload but does not honor multi-frame animation timing in this test.
- Type `0x0008` six-frame battery experiment was observed on the watch as a static orange/yellow-ish battery level around the 50-60% range. Conclusion: Type `0x0008` selects a battery level frame, but does not honor `animation_time` as a free-running animation in this test. Charging-frame behavior still needs a real charging-state test.
- Additional charging-state observation: when the watch is put on the charger, firmware switches to a separate charging screen. Pressing the button does not appear to return to or alter the active watchface during that state. This means the watchface battery entry's optional sixth frame may not be testable by simply charging the watch, because the watchface renderer is likely replaced by a firmware charging-screen renderer.

## Watch uploads

Upload order:

1. `watchfaces/fwexp_colon_blink_type31.bin`
2. `watchfaces/fwexp_battery_6frame_type08.bin`
3. `watchfaces/gif_test_moon_star.bin`

All three uploads completed successfully:

- watch found as `QCY Watch GTS-2810`
- bind ACK received
- time sync ACK received
- OTA trigger ACK received
- sector ACKs received
- finish ACK received

Final watchface left on the watch:

- `watchfaces/gif_test_moon_star.bin`

## Read-only firmware/device probes

GATT scan confirmed these services:

- `55ff`: UTE general, `33f1/33f2`
- `60ff`: vendor service, `6001/6002`
- `180f`: Battery Service
- `d0ff`: device/partition descriptors
- `6287`: vendor write/notify service
- `2fd`: `fd03/fd04` encrypted-looking service

Read-only decoder result:

- `fff1`: `0b011d00510100f70000000000`
- `ffe0`: partition-map-like data, same as previous captures
- `fff4`: partition descriptor data, same as previous captures
- `fff3`: `1400` (`20` as LE uint16)
- `ffd1`: not readable, expected; no write was sent.

## Notes

- The final GIF upload had size `787.5 KB`, under the conservative safe limit.
- During the battery upload, the client reported MTU `23`, but the upload still succeeded with the existing 240-byte packet script and normal sector ACKs. This should be watched in future uploader cleanup.
- Hidden type IDs such as `0x0030-0x0035` and `0x00E0-0x00E3` were not uploaded in this session. They remain lab-only until we have a careful one-at-a-time observation plan.
