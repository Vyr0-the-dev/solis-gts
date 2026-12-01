# QCY Store And Command Surface Research

Date: 2026-06-08

Device target: QCY Watch GTS / WA22GTSA

Firmware target: RH303LDV002985

## Summary

Two separate research lines were re-checked:

1. The earlier "commands can be sent" finding is not one single channel. It splits into:
   - Eastapex/uRPC/FAL/shell evidence from the APK, which is powerful but does not match the live WA22GTSA BLE path.
   - Confirmed Yucheng/UTE phone-to-watch commands used for bind, time sync, dial capability, and watchface upload.
   - Firmware-confirmed watch-to-phone Classic Bluetooth HFP/AVRCP command paths for calls and music controls.
2. The official QCY watchface store is reachable with a guest token. For WA22GTSA `modelId=35572`, the current official store returns 110 watchface `.bin` records.

## Command Surface Follow-Up

### 1. Eastapex/uRPC/FAL/shell: `ls` / `ps` command path

This is the "ls/ps can be sent" finding from the older notes.

Direction:

- Client/app/PC tool -> device daemon over MCF/D2D/uRPC.
- Device output -> client callback service, for shell mode through `cout`.

APK Python evidence:

- `recon/qcy_apk/qcy_unzipped/assets/python/urpc/services/shell.py`
  - `shell_start()` sends service `urpc_shell_start`.
  - `shell_puts()` sends service `cin`.
  - `shell_exec(cmd)` sends FFI function `msh_exec`.
  - `shell_test()` explicitly sends `ps\n`.
- `recon/qcy_apk/qcy_unzipped/assets/python/wearable/settings.py`
  - `service_ls_dir({"path": ...})` sends service `lsdir_svc`.
  - `service_dirs_info({"path": ...})` sends service `directory_info`.
- `recon/qcy_apk/qcy_unzipped/assets/python/wearable/files/pull.py`
  - uses `statdir`, `lsdir_r`, and `lsdir_svc` for recursive pulls.
- `recon/qcy_apk/qcy_unzipped/assets/python/urpc/services/file.py`
  - exposes `open`, `read_by_offset`, `write_by_offset`, `statfs`, `remove`, `rename`, and related file operations through uRPC FFI.
- `recon/qcy_apk/qcy_unzipped/assets/python/urpc/services/fal.py`
  - exposes flash partition helpers such as `fal_partition_find`, `fal_partition_read`, `fal_partition_write`, and `fal_partition_erase`.

Local tool evidence:

- `tools/watchface_studio.py` implemented:
  - `ls`
  - `push`
  - `pull`
  - `rm`
  - `df`
  - `reboot`
  - `list-dials`, `current-dial`, `set-dial`, `delete-dial`
- `tools/ble_worker.py` also has a `reboot` path through `msh_exec`.

The tool-side flow is:

1. Yucheng bind/time sync.
2. Force local link status objects to connected.
3. Build an MCF trans layer.
4. Call `rpc.exec_link_up()`.
5. Only after link-up, call `lsdir_svc`, `directory_info`, `msh_exec`, or file/FAL helpers.

Current WA22GTSA status:

- The command path exists in the APK SDK assets and in our derived tooling.
- Live WA22GTSA probes have not produced a successful external uRPC link-up.
- `research/JOURNAL.md` later corrects the early RCE assumption:
  - `_link_up` / `svc_dial_info` timed out.
  - 33f1 `_link_up` produced `a2 3e 01` once; other MCF probes were silent.
  - 34f1, 6101, and fd03 probes were silent in prior tests.
- 2026-06-08 follow-up:
  - Ran `tools/watchface_studio.py ls / --mac 78:02:B7:E1:28:10`.
  - It failed before a usable uRPC session was established and printed the BLE troubleshooting guide.
  - No shell command was sent.
  - `lsdir_svc` was not reached.
- 2026-06-08 retry:
  - BLE connected successfully.
  - Yucheng bind ACK received: `33 04 01`.
  - Time sync ACK received: `a3 1a 06 08 15 0c 03 00`.
  - The tool sent MCF/uRPC `_link_up` through `ffi` twice:
    - `fc001d010001fe01001066666900018108005f6c696e6b5f75707454cf`
  - No D2D response arrived; `_link_up` timed out.
  - `lsdir_svc` was still not reached, so no `ls` command was actually executed on the watch.

Interpretation:

- The direction is app/tool -> watch for `ls`, `ps`, `msh_exec`, FAL, and file operations.
- It is not currently a confirmed working BLE command surface on our retail WA22GTSA.
- It may be SDK tooling for another supported watch family, an internal/service-mode path, or a path requiring a missing encrypted/session layer.

Do not expose uRPC/FAL/shell in FaceLab unless a fresh, safe, repeatable BLE route is proven.

### 2. Eastapex command IDs: high-impact, but not our active BLE path

Old notes in `research/JOURNAL.md` also found Eastapex protobuf IDs and uRPC Python services in the APK:

- `ud8801_dev_ops` includes factory reset / reboot / shutdown-style operations.
- `urpc/services/fal.py` exposes flash read/write/erase helpers.
- `urpc/services/file.py` exposes file read/write/remove helpers.
- `urpc/services/shell.py` calls `msh_exec`.

Current interpretation:

- This was a real APK surface, but live WA22GTSA testing showed the watch uses the UTE/Yucheng protocol plane instead.
- Eastapex commands sent directly to the watch did not produce the expected protocol behavior.
- Current project notes and tests say uRPC/FAL is watch-internal or not reachable over the retail BLE GATT path.

### 3. Confirmed phone-to-watch UTE/Yucheng command plane

Known useful/safe-ish examples from prior btsnoop and live tests:

- `33 01` bind/ignore-bind handshake.
- `A3 ...` time sync.
- `26 01` dial capability query.
- `26 02` watchface upload start.
- `26 03 00` watchface upload finish.

Known dangerous commands remain blocked:

- `d0ff ffd1 0x02` factory reset.
- `d0ff ffd1 0x11` disconnect/kick.
- `26 02` outside the normal watchface upload state can enter risky OTA-like behavior.

### 4. Confirmed watch-to-phone Classic Bluetooth command plane

The firmware contains HFP AT commands and AVRCP media-control paths. This is likely the "watch can command the phone" part of the notes.

Confirmed firmware evidence:

- HFP commands include watch-to-phone call and audio actions:
  - `AT+CHUP` hang up.
  - `AT+BLDN` last number redial.
  - `ATD%s;` dial number.
  - `AT+VGS=%u` speaker volume.
  - `AT+VGM=%u` microphone volume.
  - `AT+VTS=%c` DTMF tone.
  - Apple accessory battery events such as `AT+XEVENT=BATTERY,%d,10,0,0`.
- AVRCP research maps media commands:
  - internal cmd `2` play/pause.
  - internal cmd `3` next.
  - internal cmd `4` previous.

Important distinction:

- This is not a generic phone RCE.
- It is a standard paired-device control surface exposed through Bluetooth media/call profiles.
- FaceLab should not add raw "call/redial/dial number" controls. A read-only protocol map or safe music-control lab is acceptable after btsnoop confirmation.

### Next command-surface tests

Safe next tests should come from official-app btsnoop captures, not guessed raw writes:

1. Capture official app interactions for music control, find-phone, camera shutter, and incoming-call screens.
2. Map the exact UTE BLE writes and Classic BT profile events.
3. Replay only non-destructive commands, one at a time, with delays and logs.
4. Keep phone-call actions out of automation unless manually confirmed on a sacrificial test phone/SIM.

## QCY Watchface Store API

APK evidence:

- `WatchHttpAPI.userUrl = "https://api.watch.qcy.com/"`
- `HTTPApi.userUrl = "https://appcontent.qcy.com/"`
- `WatchHttpAPI.requestDialList(int)` calls:
  - `userWatch/getWatchDialList?modelId=<modelId>`
- `WatchHttpAPI.requestDialNewList(int)` calls:
  - `userWatch/getWatchDialListByTypeNew?modelId=<modelId>`
- `WatchHttpAPI.requestDialListWithStyle(...)` calls:
  - `userWatch/getWatchDialListByType?modelId=<modelId>&styleType=<styleType>&pageSize=21&pageNum=<pageNum>`
- `DialOnLineVO` fields include:
  - `id`, `preview`, `chip`, `name`, `modelId`, `modelName`, `url`, `resolution`, `language`, `fileSize`, `downloads`, `styleName`, `styleType`.

Live API flow:

1. Guest token:
   - `GET https://appcontent.qcy.com/user/touristMode`
2. Style list:
   - `GET https://api.watch.qcy.com/userWatch/getStyleNameList?lang=en`
3. WA22GTSA all official dials:
   - `GET https://api.watch.qcy.com/userWatch/getWatchDialListByType?modelId=35572&styleType=0&pageSize=100&pageNum=1&lang=en`

Required headers:

```text
User-Agent: Android-XT-Water-Phone
lang: en
country: US
sys_: android
app_version: 4.0.7_715
Authorization: Bearer <guest token>
```

`touristMode` also works with:

```text
User-Agent: okhttp/4.9.0
```

## Store Pull Result

Script added:

```powershell
python -X utf8 .\scripts\qcy_watchface_store.py --include-previews
```

Output directory:

```text
watchfaces/qcy_store/WA22GTSA_35572/
```

Files:

- `manifest.json`
- `bin/*.bin`
- `preview/*`

Verified current result:

| Item | Result |
| --- | --- |
| API total | 110 |
| Manifest entries | 110 |
| Downloaded `.bin` files | 110 |
| Downloaded previews | 110 |
| Total `.bin` size | 56.75 MB |
| Header/CRC check | 110/110 passed |

Detected style list:

- `-999`: latest
- `0`: All
- `1`: Modern and simple / Modern simple
- `3`: Classic clock / Classic Clock
- `4`: Artistic Creativity / Creative Art
- `5`: Sports and Health / Sport & Health

Example official records:

- `7487` Bright moon in the sky
- `7596` Kinetic sports
- `7533` Immerse Time
- `7543` Classic Practical
- `7592` Movement simplicity

## FaceLab Opportunities

Safe additions:

- Official QCY Store browser/importer backed by `manifest.json`.
- Local official watchface gallery with preview image, file size, downloads, style, and parser-derived entry-type map.
- One-click "import official face as reference" for layout/type learning.
- Store refresh button in Lab Mode using the guest-token API.

Research-only additions:

- Command Surface Map panel showing confirmed UTE, HFP, AVRCP, and blocked uRPC/FAL paths.
- BTSnoop import and command labeling for official-app interactions.
- Safe replay only for explicitly whitelisted read/query commands.

Blocked:

- Raw uRPC shell/FAL explorer.
- Phone-call/redial automation.
- Firmware patching or OTA controls without recovery proof.
