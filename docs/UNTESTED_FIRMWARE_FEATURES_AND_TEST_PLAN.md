# Untested Firmware Features And Test Plan

Date: 2026-06-08

## Current charging-screen finding

When the watch is placed on the charger, firmware switches to a separate charging screen. Pressing the button does not appear to return to or alter the active custom watchface during that state.

Implication:

- The watchface battery entry `0x0008` is not the same thing as the firmware charging screen.
- The optional sixth battery frame may not be testable by simply putting the watch on the charger, because the firmware charging-screen renderer likely replaces the watchface renderer.
- Customizing the charging screen is probably a firmware/resource-patch problem, not a normal watchface `.bin` feature.

## Already tested

| Feature | Result |
|---|---|
| Type `0x0011` active background animation | Works |
| Type `0x0011` sub-500ms speed | Appears clamped or effectively not faster |
| Type `0x0031` colon multi-frame blink | Uploads but does not animate |
| Type `0x0008` six-frame battery with animation_time | Selects static battery-level frame, does not free-run animate |
| Types `0x0001/0x0002/0x0003` analog hand test | Uploads, but hour/minute/second hands do not render; watch intermittently shows a step-goal reached overlay with a ~65k value |
| GIF full-screen Type `0x0011` faces under ~806KB | Upload and render successfully |
| Read-only `26 01` capability query | Works, reports max size `1,048,576` bytes |
| Read-only `d0ff` partition/info descriptors | Works |

## Untested watchface-format features

### Low-risk normal entry tests

These are normal documented or stock/community-observed entry types. They should be tested first.

| Entry | Purpose | Test goal |
|---|---|---|
| `0x0001` | Hour hand | Verify rotation center, 12-o'clock orientation, `pos_x/pos_y` meaning |
| `0x0002` | Minute hand | Same as hour hand |
| `0x0003` | Second hand | Verify live movement and center |
| `0x000B` | Month digits | Verify 14-frame numeric mapping |
| `0x000D` | Day digits | Verify 14-frame numeric mapping |
| `0x000F` | Weekday | Verify 14-frame weekday mapping and language half |
| `0x0010` | AM/PM | Verify 4-frame selection |
| `0x0013` | Steps | Verify step numeric selection |
| `0x0014` | Weather icon | Verify 16-frame selection |
| `0x0015` | Temperature | Verify temperature numeric selection |
| `0x0019` | Heart rate | Verify HR numeric selection |
| `0x001E` | Calories | Verify calorie numeric selection |
| `0x0021` | Battery percentage digits | Verify percent numeric mapping |
| `0x0022` | Percent symbol | Verify static percent symbol render |

### Failed / side-effecting normal entry tests

| Entry | Test file | Observation | Working conclusion |
|---|---|---|---|
| `0x0001/0x0002/0x0003` | `watchfaces/fwtest_analog_hands_123.bin` | No hour/minute/second hands appeared. The watch intermittently displayed a step-goal reached screen with a value around 65k. | Do not add these as confirmed analog-hand widgets in FaceLab yet. On this firmware they are either unsupported in the custom-dial renderer, require a different payload shape, or collide with a system/goal event path. |

### Active test awaiting observation

| Entry | Test file | Upload result | Watch observation |
|---|---|---|---|
| `0x000B/0x000D/0x000E/0x000F/0x0010` | `watchfaces/fwtest_date_weekday_ampm.bin` | Uploaded and activated successfully | Yellow `08` rendered with `/` separator overlapping/above the `8`, blue `20` rendered, green `THU` rendered below. No AM/PM observation yet. |
| `0x0013/0x0015/0x0019/0x001E` | `watchfaces/fwtest_activity_metrics.bin` | Uploaded and activated successfully | Four rows observed: row 1 `- -`, row 2 `- -`, row 3 `65535`, row 4 `1613`. Row 4 had previously shown another value and was not aligned with the row above; row 3 may also have changed but was not watched continuously. |
| `0x0013/0x0015/0x0019/0x001E` | `watchfaces/fwtest_metrics_labeled.bin` | Uploaded and activated successfully after compiler header fix | `13 steps` changed live from `52` to `102`, `103`, `104`. `15 temp` stayed `- -`. `19 hr` changed and was later observed as `25`. `1E cal` changed and was later observed as `657`; earlier it changed with wear state (`656` worn, `1613` removed). |

Working conclusion:

- These date/weekday-like entry types are renderable on the watch, unlike the analog hand test.
- Numeric frame mapping appears basically usable because multi-digit values selected the expected digit frames.
- Semantic mapping is not fully confirmed. On 2026-06-08 around 20:xx local time, `08` matches the day-of-month while `20` may match the current hour, not a calendar day/month field.
- Important correction from device behavior: calendar/time fields may stay stale unless the watch is synced by the official phone app. PC-side bind/time-sync during upload sends `A3 yy mm dd hh mm ss 00`, but that may not update every internal field used by the watchface renderer.
- Weekday mismatch (`THU` vs Monday 2026-06-08) is therefore not enough to prove bad weekday frame mapping. It may simply be stale watch RTC/calendar state.
- The separator entry `0x000E` renders, but its placement must be adjusted; the first test placed it too close to the `08` glyph.
- Metric entries also render. The first unlabeled metrics test is not enough to assign meanings confidently because the rows were unlabelled, but `65535` strongly suggests at least one field can expose an invalid/sentinel value.
- A labeled metrics calibration face is needed next so the observed row can be mapped directly to type `0x0013`, `0x0015`, `0x0019`, or `0x001E`.
- During labeled metric-face verification, `scripts/compile_anim_watchface.py` was found to reuse the last entry width/height for the file header when the highest type ID was not the full-screen background. This was fixed so generated headers now keep the canvas size `240x280`.
- `0x0013` is now confirmed as a live step-count style field. It increased from `52` to `104` during movement.
- `0x0015` renders but has no current value on this device/session, showing `- -`; likely temperature/weather-backed data is absent or not synced.
- `0x0019` renders and changes, but the observed `25` is low for heart rate. Treat as a live health/sensor field, not fully confirmed HR until measured while the HR app is active or after phone sync.
- `0x001E` renders and changes. It may be calories, but prior wear-state behavior (`656` worn, `1613` removed) means it should stay "live metric, meaning unconfirmed" until isolated/repeated.
- Official extracted watchfaces strengthen the mapping: `MovementSimplicity` places `0x0013` next to a runner icon, `0x0019` next to a heart icon, and `0x001E` next to a flame icon; `DigitalMatrix` pairs weather icon `0x0014` with temperature digits `0x0015`.
- `NeoOrbit` is not official evidence; it was a local/generated sample.
- See `docs/OFFICIAL_WATCHFACE_ENTRY_MAPPING.md`, `docs/FIRMWARE_WATCHFACE_TYPE_EVIDENCE.md`, and `images/official_metric_type_overlays_official_only.png`.

### Medium-risk hidden entry tests

Firmware dispatch references entry IDs not found in known watchface inventory:

- `0x0030`
- `0x0032`
- `0x0033`
- `0x0034`
- `0x0035`
- `0x00E0`
- `0x00E1`
- `0x00E2`
- `0x00E3`

Rules:

- Generate one tiny marker entry per upload.
- Keep each `.bin` very small.
- Use a known-good Type `0x0011` background.
- Observe after each upload.
- Stop if the watch blanks, reboots, ignores the face in a suspicious way, or applies a broken layout.

## Untested device / BLE / system features

| Area | Evidence | Status |
|---|---|---|
| Real battery probe | GATT `2A19` always reports 100%; proprietary channels show battery-like values | Not solved |
| `26 05` watchface info query | Official APK has `queryWhichWatchFaceInfo(int)` | Not tested |
| `AF AA`, `BE 01/02`, `44 0F`, `A1` | Seen in app captures | Partly tested, not fully decoded |
| Music/AVRCP control | Firmware RE maps play/pause/next/prev state machine | Not safely triggered from PC yet |
| Weather push/cache | `systemparam/weatherInfo`, Type `0x0014` | Not tested |
| Quick reply / notification / call data | Firmware strings and APK support | Not FaceLab-tested |
| LittleFS `systemparam/*` direct access | Firmware contains LittleFS paths | No BLE read path |
| Charging screen customization | Separate charging screen observed | Not mapped |
| UART/SWD/SPI | Realtek platform supports physical debug paths | Sacrificial-watch only |
| Goodix/DFU/60ff/6287/fd03/fd04 | Services exist | Active writes avoided |

## Safe test order

1. Date/language face: `0x000B/0x000D/0x000F/0x0010`
2. Activity metrics face: `0x0013/0x0015/0x0019/0x001E`
3. Battery percentage face: `0x0008/0x0021/0x0022`
4. Weather face: `0x0014`
5. Read-only device queries: `26 05`, `AF AA`, `BE 01/02`, `44 0F`, `A1`
6. Hidden type marker tests, one by one
7. Passive btsnoop/log capture for charging screen and music control

Removed from the safe first-pass queue:

- Analog hand face `0x0001/0x0002/0x0003`, because it caused a visible side effect instead of rendering hands.

## Observation template

For each uploaded test face, record:

- File name
- Upload ACK success/failure
- Whether the face appears
- Which widgets render
- Which frame/index appears if known
- Whether the widget updates over time
- Any reboot/blank/glitch
- Notes from watch UI state, charging state, or phone connection state
