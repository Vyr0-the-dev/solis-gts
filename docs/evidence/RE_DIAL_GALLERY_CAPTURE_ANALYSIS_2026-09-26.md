# Dial Gallery Capture Analysis — 2026-09-26

Read-only analysis. No BLE, no capture/source/binary modification, nothing staged.

## Two findings that change the premise

**1. There is no dial-list query in this capture — or in any of the 14 sessions.** Only one session is gallery-labeled (`20260609_001144_official_dial_gallery_open_payload`). Its `decoded_att.txt` contains **zero** `0x27`, **zero** `26 02`, **zero** `26 05`/`26 06`, and no command matching any dial-enumeration method in the APK. Opening the dial gallery produces **no dial-specific BLE traffic** — it triggers a generic app-open data sync. This corroborates `RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md:78-79`.

**2. The `XXFA` / `3101` burst that looks like "gallery metadata" is actually historical health-data sync.** `CommandUtil.getComandType()` (`CommandUtil.java:91-171`) builds an 8-byte frame `[cmd0][cmd1][yyyy_hi][yyyy_lo][MM][dd][HH][mm]`. Decoding the full request bytes (available only in the `_from_last` decode) proves it:

| Request bytes | Date decoded | `CommandUtil` case |
|---|---|---|
| `b2fa 07ea 06 08 0000` | 2026-06-08 00:00 | case 1 = **STEP** |
| `c8fa 07ea 06 08 161c` | 2026-06-08 22:28 | case 4 = **BP** |
| `3101 07ea 06 07 1200` | 2026-06-07 18:00 | case 2 = **SLEEP** (hard-codes HH=18 per `CommandUtil.java:78`) |
| `f7fa 07ea 06 08 1707` | 2026-06-08 23:07 | case 3 = **HEART RATE** |
| `34fa 07ea 06 08 161c` | 2026-06-08 22:28 | case 12 = **OXYGEN** |

`31 01` is sleep sync, confirmed independently: `BluetoothLeService.java:2598` routes `"31"` to `utedaydo()`, and `:1510-1525` shows `bArr[1]==1` collects and `==2` terminates — the `3102` at the end of the burst is the terminator, not a dial list. `0x44` is mood/pressure (`:4188`), not dial.

## Artifact integrity caveat

`decoded_att_from_last.txt` is **byte-identical in ATT content** to the *baseline* session's `decoded_att.txt` (both 179 events, same values, only the timesync differs). Its two btsnoop files have different SHA-256s, so this is a genuine second capture of the same app-open sequence, not a copy.

The **corrected** `decoded_att.txt` (127 events) is the gallery capture but **truncates exactly six write payloads** to 2 bytes (`b2fa`, `3101`, `c8fa`, `34fa`, `44fa`, `f7fa`) where the true values are 8 bytes. Combined artifact rule:

> Use `decoded_att.txt` (gallery) for **ordering and what happened**; use `decoded_att_from_last.txt` / the baseline for **request byte values**.

## Confirmed command → response pairs

Handles confirmed from the preflight GATT cache (`01_preflight.txt:972-978`): `0x0012`=`33F1` (prop 0x0A), `0x0014`=`33F2` (notify, CCCD `0x0015`), `0x0018`=`34F1` (prop 0x06), `0x001A`=`34F2` (notify, CCCD `0x001B`).

Offsets are `decoded_att.txt` line numbers (gallery, 127 ev); `(F:nn)` = `decoded_att_from_last.txt` line for full request bytes.

| # | Req (h=0x0012) | Off | Response | Resp off | APK symbol | Conf. |
|---|---|---|---|---|---|---|
| 1 | `330201687519` | L8 | `330401` (h14) | L9 | `sendAccountId` `:1295` | HIGH |
| 2 | `a307ea0609000c03` | L10 | identical echo | L11 | TimeSync | HIGH |
| 3 | **`2601`** | **L12** | **`26010000000000f0011801001000000201000000`** (20 B) | **L13** | `readDeviceOnlineDialConfiguration` `:1244` | **HIGH** |
| 4 | `afaa` | L14 | `afaa02…8000e4f3ff` | L15 | `queryBraceletLanguage` `:1126` | HIGH |
| 5 | `380102005d15755f` (h=**0x0018** WCMD) | L16 | `3801` + `"QCY Watch GTS-2810"`+`0000`+`7802b7e12810`+`000100` (h**0x001A**) | L17 | `dealWithBt3Agreement` `:4186` | HIGH |
| 6 | `440f` | L22 | `440f0101000456503630` → `"VP60"` | L23 | – | HIGH |
| 7 | `a900a000320500001f4001fe00120100000100` | L24 | `a9` | L25 | `sendDeviceParametersInfoToBLE` `:1364-1365` | HIGH |
| 8 | `be01` / `be02` | L18/20 | `be019a60…` / `be026240…` | L19/21 | `utedaydo(bArr)` `:2604` | MED |
| 9 | `a00101` | L29 | `a00101` (echo) | L31 | – | HIGH |
| 10 | **`a1`** | **L125** | **`a152483330334c4456303032393835`** = `"RH303LDV002985"` | **L127** | `sendToReadBLEVersion` `:2729` + handler `:1710` `getBleVersion` | **HIGH** |
| 11 | **`a2`** | **L38, L131** | **`a22b`** (1 B, `0x2B`=43) | **L43, L132** | `sendToReadBLEBattery` `:2725` | **MED** (see below) |
| 12 | **`2601`** (2nd, gallery-open) | **L47** | same 20-B config | **L48** | same as #3 | **HIGH** |
| 13 | `3f03/3f04/3f05 …` | L39/50/53 | exact echo | L44/52/55 | – | HIGH |
| 14 | `3403…`/`3404…`/`3b03…`/`3b04…` | L59-76 | exact echo | L61-78 | – | HIGH |
| 15 | `4403…`/`4404…` | L26/33/68/71 | exact echo | L27/35/70/74 | – | HIGH |
| 16 | `f7fa 07ea06081707` (F:64) | L32 | `f71a…`×14 + `f7fd03` (term) | L34-56, L73 | `COMMAND_TYPE_RATE` | HIGH |
| 17 | `b2fa 07ea06080000` (F:81) | L75 | `b207…`×6 + `b2fd28` (term) | L77-84 | `COMMAND_TYPE_STEP` | HIGH |
| 18 | `3101 07ea06071200` (F:90) | L85 | `3101…`+`3201`/`3228`(h1A), `3102` term | L86-95 | `COMMAND_TYPE_SLEEP` | HIGH |
| 19 | `c8fa 07ea0608161c` (F:103) | L96 | `c8fd00` | L97 | `COMMAND_TYPE_BP` | HIGH |
| 20 | `34fa 07ea0608161c` (F:105) | L98 | `34fa1a06…`×17 (term) | L99-115 | `COMMAND_TYPE_OXYGEN` | HIGH |
| 21 | `44fa 07ea0608161c` (F:124) | L116 | `44fa07ea0606…` + `44fafdc8` (h**0x001A**) | L117-118 | mood/pressure `:4188` | MED |
| 22 | `fdfa` | L119 | `fdfa0000000000000000` | L120 | `COMMAND_TYPE_BODY_COMP` (case 10, `EB AA`) — **byte mismatch, unresolved** | LOW |
| 23 | `d7081600070000` | L121/123 | exact echo | L122/124 | – | HIGH |
| 24 | `440d` | L126 | `440d11` | L128 | – | MED |

**Unpaired write:** `64aa` (L57) = `queryOffScreenDialParameter` (`:1200`). No matching reply observed; worth noting as a dial-adjacent *query* with no observed answer.

**Read-only enumeration (not captured in these sessions, verified live 2026-09-29):** `26 05 <slot>` = `queryWhichWatchFaceInfo` (`:1232-1233` writes `{38,5,slot}`; `BluetoothLeService:5220-5221` handles the response). Live result: `26 05 00` → slot 0, dialId 201101, non-empty.

**Passive (no host write):** `e511 00 XX` on h=0x0014 — 41 occurrences, `0051`→`0053`→`0054`→`004f`→`0044`→`0043`→`0042`→`0040` (81→64 %). Per `REAL_BATTERY_E511_CANDIDATE.md`.

**`2601` field decode** (matches `OnlineDialUtil.parsingDdialInformation`, `OnlineDialUtil.java:183-198`): `dialNumber`=0, **resolution 240×280**, `dialMaxDataSize`=**1 MiB**, `compatibleLevel`=2, `watchFaceCount`=**1**, reserved `00 00 00`.

## Open item worth flagging: `0xA2` contradicts the `e5 11` battery hypothesis

`a2` → `a2 2b` (0x2B = 43). In the same session window `e5 11 00 XX` read **81–84 %** and later decayed to 64 %. The APK method name is unambiguous (`sendToReadBLEBattery`), but 43 disagrees with 81 by ~38 points. Either `0x2B` is not a percentage (charging/voltage/state), or the two channels sample different things. This is the single most valuable thing to settle in a live test, because it would either validate or kill the `e5 11 00 XX` battery path that `FaceLab` is currently planning to use.

## Answer: single safest read-only command candidate

> ## `26 01` → write **2 bytes `26 01`** to **`33F1` (handle `0x0012`)**, with `33F2` (`0x0014`) subscribed.

**Why this one:**

1. **Provably a pure getter.** Decompiled as `readDeviceOnlineDialConfiguration()` (`WriteCommandToBLE.java:1244-1246`) — a single literal 2-byte write, no arguments, no state. There is no setter counterpart in the family.
2. **Observed side-effect-free under repetition.** Written **twice** in the gallery capture (L12, L47) and **3×** in the baseline with byte-identical 20-byte replies and no intervening state change. `RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md:475-476` independently records the same double-query.
3. **Not on any prohibition list.** It is not `26 02` (prepare/upload), not `d0ff ffd1 0x02`, not `d0ff ffd1 0x11`, not `0x27`, and touches neither `0x002E` (`ffd1`) nor any uRPC/FAL handle.
4. **Already proven on the PC side.** `RE_WINRT_READONLY_PROBE_2026-09-26.md` confirms a live WinRT run against `78:02:B7:E1:28:10` reads `2A00`/`2A19` today; `26 01` is the same class of operation on a proven-write characteristic, and it is the *first* command the production `WinRtOnlineDial` path already sends before `26 02`.
5. **Highest information yield per byte.** Returns resolution, max dial size, compatibility level and watchface count — the "dial metadata + device info" the task wanted — which is strictly more than `A1` gives.

**Gating that still applies:** per `AGENTS.md`, do not run this from a background or automatic UI flow. Treat it as a deliberate, single-shot, no-retry probe with the phone's Bluetooth **off**, >200 ms settle before/after, and no `26 02` on the same connection. Log the raw 20 bytes plus an `e5 11 00 XX` sample taken in the same window to resolve the battery contradiction above.

**Runner-up (strictly minimal, if you want zero dial interaction):** `A1` (1 byte, `WriteCommandToBLE.java:2729`) → 17-byte `"RH303LDV002985"`. Same safety class, lower yield.

**Explicitly do not test:** `26 02` (prepare), `26 03 00` (upload terminator), `26 06` (dial select/activate — a *setter*, `setSerialNumber` at `WriteCommandToBLE.java:3005`), `33 02` (`sendAccountId` is a write), and anything on `0x002E`/`ffd1`. Note: `26 05 <slot>` **is** a safe read-only query (`queryWhichWatchFaceInfo` at `WriteCommandToBLE.java:1232-1233`, response handled at `BluetoothLeService.java:5220-5221`) and was live-verified on 2026-09-29 — see `docs/RE_LIVE_DEVICE_VERIFICATION_2026-09-29.md`.

## Files referenced (all absolute)

- `C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS\recon\snoop_sessions\20260609_001144_official_dial_gallery_open_payload\decoded_att.txt` (UTF-16LE+BOM)
- `…\20260609_001144_official_dial_gallery_open_payload\decoded_att_from_last.txt` (UTF-16LE+BOM)
- `…\20260609_001144_official_dial_gallery_open_payload\att_summary.md`, `att_summary_from_last.md`, `att_summary_delta_vs_baseline.md`
- `…\20260609_001144_official_dial_gallery_open_payload\01_preflight.txt` (GATT cache, lines 972-988)
- `…\20260609_000303_baseline_connected_idle_payload\decoded_att.txt`
- `…\jadx\output\classes5\sources\com\yc\pedometer\sdk\CommandUtil.java`
- `…\jadx\output\classes5\sources\com\yc\pedometer\sdk\WriteCommandToBLE.java`
- `…\jadx\output\classes5\sources\com\yc\pedometer\sdk\BluetoothLeService.java`
- `…\docs\RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md`, `…\docs\REAL_BATTERY_E511_CANDIDATE.md`
