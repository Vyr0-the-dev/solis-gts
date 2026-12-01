# QCY App Snoop / Watch Observation Playbook

Date: 2026-06-08

Target: QCY Watch GTS / WA22GTSA

Firmware: `RH303LDV002985`

BLE MAC: `78:02:B7:E1:28:10`

## Short conclusion

We should learn the remaining protocol surface by recording the official QCY
app with high-fidelity evidence, one action at a time. The reliable capture set
is:

1. Android Bluetooth HCI snoop / bugreport
2. `adb logcat -b all -v threadtime`
3. QCY app external files before/after each action
4. Watch video / manual observation timeline
5. PC read-only BLE snapshots only before or after the phone session, not while
   the official app is connected

The current working protocol plane is UTE/Yucheng over GATT. uRPC/FAL/shell
should stay passive/negative-control research until an official app capture
shows a real `fc00`/MCF/uRPC handshake or matching service strings.

Important Samsung correction from the first capture batch:

- `settings get global bluetooth_btsnoop_default_mode` returning `full` is not
  enough.
- The real gate is `dumpsys bluetooth_manager`:
  `mSnoopLogSettingAtEnable = full`.
- The first `baseline`, `screen_timeout`, and `find_watch` captures had
  `mSnoopLogSettingAtEnable = disabled`, so their bugreport btsnooz files did
  not contain useful ATT payloads even though logcat showed GATT writes.
- `tools/start_snoop_session.ps1` now refuses to start a normal capture unless
  the active stack value is `full`. Use `-RestartBluetoothForSnoop` when the
  stack needs to be cycled before the scenario, then reconnect the QCY app.
- If a session is started without `-RestartBluetoothForSnoop`, Samsung's
  bugreport btsnoop can include earlier packets from the same Bluetooth stack
  lifetime. Either start clean byte-level scenarios with
  `-RestartBluetoothForSnoop`, or compare against the previous capture with:
- If the bugreport contains both `FS/data/log/bt/btsnoop_hci.log` and
  `FS/data/log/bt/btsnoop_hci.log.last`, decode the active
  `btsnoop_hci.log` first. `.last` can be larger but stale.

```powershell
venv\Scripts\python.exe tools\summarize_decoded_att.py "<new_session>" --since "<previous_session>" --out "<new_session>\att_summary_delta.md"
```

## Why this plan

Our direct screen-time writes such as:

```text
a900ffffff3cffffffffffff00ffffffffffff
```

were ACKed by the watch, but did not update the stored setting. Even `5s` did
not apply. That means we need to capture the official app's full settings path
instead of guessing partial packets.

Android/AOSP guidance confirms that BTSnoop captures HCI packets and that most
Android devices store these logs under `data/misc/bluetooth/logs` when enabled.
Google also recommends `adb bugreport` for extracting a full debug package that
can include Bluetooth data. The repo's Samsung-specific rule still applies:
set `bluetooth_btsnoop_default_mode` only while Bluetooth is already up, and do
not restart Bluetooth afterward because it may reset the setting to `empty`.

## External references

- Android logcat command syntax and buffers:
  `https://developer.android.com/tools/logcat`
- Android bug report capture with `adb bugreport`:
  `https://developer.android.com/studio/debug/bug-report`
- AOSP Bluetooth verify/debug page, BTSnoop storage and bugreport extraction:
  `https://source.android.com/docs/core/connect/bluetooth/verifying_debugging`
- Google Fast Pair debug note, bugreport and btsnoop extraction examples:
  `https://developers.google.com/nearby/fast-pair/materials-and-technical-notes`
- Yucheng SDK overview and docs navigation:
  `https://ycaviation.com/sdk.html`
  `https://ycaviation.com/sdk-docs.html?platform=android`
- RealMCU RTL8773E product page:
  `https://www.realmcu.com/en/Products/RTL8773E-Series`

## Session layout

Create one directory per micro-scenario:

```text
recon/snoop_sessions/YYYYMMDD_HHMM_<scenario>/
```

Each directory should contain:

```text
00_manifest.md
01_preflight.txt
phone_logcat_all.txt
bugreport/
bugreport.zip
btsnoop_hci.log
bt_logs/
decoded_att.txt
events.csv
watch_observation.md
qcy_files_before/
qcy_files_after/
gatt_before.txt
gatt_after.txt
notes.md
```

`events.csv` should be tiny and precise:

```csv
local_time,event,app_screen,watch_state,notes
21:14:03,start_capture,device_home,watch_awake,
21:14:30,tap_screen_timeout,settings,watch_idle,
21:14:42,set_timeout_20,settings,watch_idle,changed 25 to 20 in official app
21:15:05,button_press,watchface,screen_on,manual timeout measurement starts
21:15:25,screen_off,watchface,screen_off,measured from video
21:15:40,end_capture,settings,screen_off,
```

## Preflight checklist

Do this before every capture batch:

1. Connect the Android phone over USB and verify ADB.
2. Make sure QCY app is bound to the watch and the watch is connected to the
   phone.
3. Record phone model, Android version, QCY app version, watch firmware, current
   watch settings, battery level, charging state, and whether the watch is worn.
4. Put the PC BLE tools away during official-app capture. Do not connect the PC
   to the watch while the phone/app is the subject.
5. Start a phone camera or screen/video setup pointed at the watch.
6. Use one app action per session unless the action is a reversible toggle pair
   such as off/on.
7. Verify the active snoop gate in `01_preflight.txt`:
   `mSnoopLogSettingAtEnable = full`. If it is `disabled`, discard the capture
   for byte-level protocol work.

## Manual command skeleton

From repo root:

```powershell
$session = "recon\snoop_sessions\20260608_2114_screen_timeout_25_to_20"
New-Item -ItemType Directory -Force $session | Out-Null

.\platform-tools\adb.exe devices -l
.\platform-tools\adb.exe shell getprop ro.build.version.release
.\platform-tools\adb.exe shell getprop ro.product.model
.\platform-tools\adb.exe shell settings get global bluetooth_btsnoop_default_mode
.\platform-tools\adb.exe shell settings put global bluetooth_btsnoop_default_mode full
.\platform-tools\adb.exe shell settings get global bluetooth_btsnoop_default_mode
.\platform-tools\adb.exe shell dumpsys bluetooth_manager > "$session\01_preflight_bluetooth_manager.txt"
.\platform-tools\adb.exe pull /sdcard/Android/data/com.qcymall.googleearphonesetup/files "$session\qcy_files_before" 2>$null
```

Start logcat in a separate PowerShell window:

```powershell
.\platform-tools\adb.exe logcat -b all -v threadtime > "$session\phone_logcat_all.txt"
```

Optional filtered live view in another terminal:

```powershell
.\platform-tools\adb.exe logcat -b all -v threadtime |
  Select-String -Pattern "Bluetooth|BtGatt|bt_|l2c_|hci|btsnoop|Gatt|ATT|34f1|Yucheng|UTE|QCY" >
  "$session\phone_logcat_bt_filter.txt"
```

Then perform exactly one app action, with 15-30 seconds of idle time before and
after it.

Stop logcat, then collect artifacts:

```powershell
.\platform-tools\adb.exe bugreport "$session\bugreport"

.\platform-tools\adb.exe pull /sdcard/btsnoop_hci.log "$session\" 2>$null
.\platform-tools\adb.exe pull /data/misc/bluetooth/logs "$session\bt_logs" 2>$null
.\platform-tools\adb.exe pull /data/log/bt "$session\bt_logs_samsung" 2>$null

.\platform-tools\adb.exe pull /sdcard/Android/data/com.qcymall.googleearphonesetup/files "$session\qcy_files_after" 2>$null
Get-ChildItem $session -Recurse | Get-FileHash -Algorithm SHA256 | Sort-Object Path > "$session\SHA256SUMS.txt"
```

If direct pulls fail, inspect the bugreport zip. On modern Android/Samsung, the
Bluetooth log may only be present inside the bugreport under paths such as:

```text
FS/data/misc/bluetooth/logs/
FS/data/log/bt/
```

Decode any raw btsnoop file:

```powershell
venv\Scripts\python.exe tools\parse_btsnoop.py "$session\btsnoop_hci.log" > "$session\decoded_att.txt"
```

If the bugreport stores compressed btsnooz data instead of a plain btsnoop file,
use AOSP `btsnooz.py` on the text bugreport, then feed the produced log into our
parser.

Do not use shell redirection to create a fake bugreport zip. Use
`adb bugreport <directory-or-path>` and preserve the generated raw zip before
extracting it. Treat raw bugreport/logcat files as private because they may
include MACs, notification content, health data, app tokens, and account traces.

## Scenario matrix

Run these in order. The first pass should be capture-only, not replay.

| Priority | Scenario | What we want | App action | Success artifact |
|---:|---|---|---|---|
| 1 | Baseline connect | Normal bind/time/settings chatter | Open app device page, idle 60s | Known startup writes/notifies |
| 2 | Screen timeout | Exact persisted setting command | Change 25 -> 20, then separate 20 -> 25 | Full packet and watch setting change |
| 3 | Full settings sync | Which packet overwrites our partial `A9` | Change a harmless setting and save/sync | Full settings packet map |
| 4 | Raise wrist | Map lift-wrist fields | Toggle off, separate capture toggle on | Field delta in `A9` or related command |
| 5 | Brightness | Display control command | Change one step only | Command family and ACK |
| 6 | DND | Schedule/toggle format | Toggle DND on/off separately | Time fields and ACK |
| 7 | Time format/unit | Date/unit settings fields | 12/24h or metric/imperial toggle | Settings byte delta |
| 8 | Battery/status | Real battery path | Open battery/device-info screen | Proprietary battery query/response |
| 9 | Weather | Data payload format | Trigger weather sync | Payload structure |
| 10 | Find watch / find phone | Safe command direction | Tap find-watch; separately press watch find-phone | BLE vs Classic BT direction |
| 11 | Remote camera | Watch-to-phone event | Open camera feature and press watch button | Watch event packet |
| 12 | Music controls | Classic BT or BLE path | Play/pause/next/prev from watch | AVRCP/HCI evidence |
| 13 | Health measurement | Sensor command IDs | Start HR/SpO2/manual measure from app | Request/notify mapping |
| 14 | Watchface list | Capability/catalog flow | Open dial gallery and local face page | `26 01` plus store/file behavior |
| 15 | Official dial upload | Compare official upload to ours | Upload one small official face | `26/27` timing, chunk size, finish |
| 16 | Firmware update check | Update metadata only | Open update page, do not install | Network/logcat metadata only |

Rules:

- One field change per session.
- Wait before and after the action so the diff is easy.
- Return the setting to the original value in a separate capture.
- Never mix watchface upload with settings capture.
- Never start firmware update or OTA from an exploratory session.

## Confirmed capture: find watch

Active-snoop payload validation session:

```text
recon/snoop_sessions/20260608_234519_payload_validation_find_watch
```

Result:

- `01_preflight.txt` reports `mSnoopLogSettingAtEnable = full`.
- The direct `/sdcard/btsnoop_hci.log` pull still fails on this Samsung phone,
  but `finish_snoop_session.ps1` successfully extracts and normalizes the
  bugreport Bluetooth log into `btsnoop_hci_normalized.log`.
- `decoded_att.txt` contains 175 parsed ATT events.
- Expected official-app find-watch packet is present:
  `>>> WREQ h=0012: ab00000001020701`
- Watch ACK is present:
  `<<< NOTIFY h=0014: ab00`
- No traffic used the candidate uRPC/FAL side handles:
  `6001/6002/6101/6102/ffd1/6387/6487/fd03/fd04`.
- No `fc00`, ASCII `ffi`, `urpc`, `_link_up`, `lsdir_svc`, `msh_exec`, or
  `fal` signatures were present in this scenario.

Observed handle distribution:

```text
124  <<< NOTIFY h=0014  55ff/33f2 UTE/Yucheng control
 42  >>> WREQ   h=0012  55ff/33f1 UTE/Yucheng control
  6  <<< NOTIFY h=001A  56ff/34f2 dial/upload/OTA-ish
  1  >>> WCMD   h=0018  56ff/34f1 dial/upload/OTA-ish
  1  >>> WREQ   h=0015  CCCD enable
  1  >>> WREQ   h=001B  CCCD enable
```

Useful decoded anchors from this session:

```text
33f1/0012 a1 -> 33f2/0014 a152483330334c4456303032393835
  ASCII: RH303LDV002985

34f1/0018 380102005d15755f -> 34f2/001A 3801514359205761746368204754532d3238313000007802b7e12810000100
  ASCII: QCY Watch GTS-2810

33f1/0012 ab00000001020701 -> 33f2/0014 ab00
  official app find-watch command and ACK
```

`att_summary.md` is now generated automatically after decode when
`tools/summarize_decoded_att.py` is present.

## Confirmed capture: baseline connected idle

Session:

```text
recon/snoop_sessions/20260609_000303_baseline_connected_idle_payload
```

Preflight:

- `mSnoopLogSettingAtEnable = full`
- Bugreport normalization worked again from `FS/data/log/bt/btsnoop_hci.log`.

Important interpretation:

- This session was started without `-RestartBluetoothForSnoop`, so the decoded
  btsnoop contained the previous `payload_validation_find_watch` traffic as a
  common prefix.
- Delta summary against the previous session skipped 175 common-prefix ATT
  events and left only 4 appended events.

Delta-only baseline traffic:

```text
>>> WREQ   h=0012: a307ea0609000001
<<< NOTIFY h=0014: a307ea0609000001
>>> WREQ   h=0012: 2601
<<< NOTIFY h=0014: 26010000000000f0011801001000000201000000
```

Interpretation:

- Idle baseline appended a midnight time sync and a `26 01`
  capability/status query.
- No uRPC/FAL side handles were used in the appended traffic.
- No `fc00`, ASCII `ffi`, `urpc`, `_link_up`, `lsdir_svc`, `msh_exec`, or
  `fal` signatures were present in the appended traffic.

## Confirmed capture: official dial gallery open

Session:

```text
recon/snoop_sessions/20260609_001144_official_dial_gallery_open_payload
```

Important decode note:

- The first decode accidentally picked `btsnoop_hci.log.last` because it was
  larger than the active log.
- `tools/normalize_btsnoop.py` now prefers active `btsnoop_hci.log` over
  `.last`, then falls back by priority and size.
- The corrected normalized log is `103151` bytes and produced 127 ATT events.

Logcat evidence:

- `06-09 00:12:00.576` QCY app started BLE scan.
- `06-09 00:12:00.774` app connected GATT to `7802B7_0`.
- `06-09 00:12:03` through `00:12:09` contains many
  `writeCharacteristic()` / `onWriteCharacteristic()` entries.
- `06-09 00:12:09.254` foreground activity was
  `com.qcymall.googleearphonesetup.dial.DialMarketActivity`.

Corrected ATT summary:

```text
80 x <<< NOTIFY h=0014  55ff/33f2 UTE/Yucheng control
39 x >>> WREQ   h=0012  55ff/33f1 UTE/Yucheng control
 5 x <<< NOTIFY h=001A  56ff/34f2 dial/upload/OTA-ish
 1 x >>> WCMD   h=0018  56ff/34f1 dial/upload/OTA-ish
 1 x >>> WREQ   h=0015  CCCD enable
 1 x >>> WREQ   h=001B  CCCD enable
```

Key host writes seen during this session:

```text
330201687519
a307ea0609000c03
2601
afaa
380102005d15755f
be01
be02
440f
a900a000320500001f4001fe00120100000100
440300000a
d3003c020301000900150001
a00101
f7fa
44040109001500
f701
a2
3f040100001f40
3f0301012c
3f050100001388
64aa
340301000a
3b040100000000
34040100001500
b2fa
3b03000000
3101
c8fa
34fa
44fa
fdfa
d7081600070000
a1
440d
```

uRPC/FAL result:

- No traffic used `6001`, `6002`, `6101`, `6102`, `ffd1`, `6387`, `6487`,
  `fd03`, or `fd04`.
- No `fc00`, ASCII `ffi`, `urpc`, `_link_up`, `lsdir_svc`, `msh_exec`, or
  `fal` signatures were present.

App-file result:

- Before/after QCY external files had the same hashes for the seven pulled
  files: `Cartoon.bin`, `class.bin`, `Classic Practical.bin`, `snow mountain.bin`,
  `Starry Night Elk.bin`, `Technology colorful.bin`, and the small `fvv\.dk`
  file.
- Opening Dial Market did not download new watchface `.bin` files into the
  visible app external-files directory.

Interpretation:

- Opening the official dial gallery is not the same as official dial upload.
- The gallery-open action uses normal UTE/Yucheng control traffic and a small
  `34f1/34f2` dial-info path, but not uRPC/FAL/shell side channels.
- The next high-value session is selecting/downloading/installing one small
  official dial, because that should expose the real `26/27` upload sequence,
  chunk timing, finish packet, and official file behavior.

## Confirmed capture: official dial upload

Session:

```text
recon/snoop_sessions/20260609_002616_official_dial_upload_small
```

This is the first high-confidence official-app watchface upload capture.

App-file evidence:

- Before pull: 7 visible QCY external files.
- After pull: 8 visible QCY external files.
- New file: `Blue Dial.bin`
- Size: `1,017,742` bytes
- SHA256:
  `566ADCD58545ADADD4E1021FEC103EAC2DBC1F4A30D9692F4D52C953C0E2A0AE`

Corrected ATT summary:

```text
4625 total ATT events
4224 x >>> WCMD   h=0018  56ff/34f1 dial/upload channel
 350 x <<< NOTIFY h=0014  55ff/33f2 control notifications
  42 x >>> WREQ   h=0012  55ff/33f1 control writes
   5 x <<< NOTIFY h=001A  56ff/34f2 dial/upload notifications
```

Upload byte stream:

```text
>>> WREQ h=0012: 2602
<<< NOTIFY h=0014: 2602

>>> WCMD h=0018: 27 00 00 <241 bytes payload>
>>> WCMD h=0018: 27 00 01 <241 bytes payload>
...
>>> WCMD h=0018: 27 10 7d <241 bytes payload>
>>> WCMD h=0018: 27 10 7e <240 bytes payload>

>>> WREQ h=0012: 260300
<<< NOTIFY h=0014: 260300
```

Proven chunk format:

- `27` = watchface data chunk command.
- Next two bytes are a big-endian 16-bit sequence number:
  `seq = (packet[1] << 8) | packet[2]`.
- Official app uses `241` payload bytes per full chunk.
- Full packet length is therefore `244` bytes:
  `1 command + 2 sequence + 241 payload`.
- Final packet can be short. In this capture, final packet length was `243`
  bytes, carrying `240` payload bytes.
- Sequence range was contiguous: `0..4222`.
- Reconstructed payload bytes: `1,017,742`.

Reconstruction proof:

```text
decoded_att chunks:      4223
packet lengths:          244B x 4222, 243B x 1
reconstructed payload:   1,017,742 bytes
payload SHA256:          566ADCD58545ADADD4E1021FEC103EAC2DBC1F4A30D9692F4D52C953C0E2A0AE
Blue Dial.bin SHA256:    566ADCD58545ADADD4E1021FEC103EAC2DBC1F4A30D9692F4D52C953C0E2A0AE
payload_equals_compare:  True
```

Flow-control / progress notifications:

- `260304` was sent by the watch `248` times during transfer.
- It arrived mostly after each `17` chunks:
  first after seq `16`, then `33`, `50`, ...
- Last progress ACK was after seq `4214`.
- After the last chunk seq `4222`, the app sent `260300` and got `260300`
  back.
- Post-finish notifications included `a22901`, repeated `e5110000`, then
  `e511005f`, `e5110060`, `e511005f`.

uRPC/FAL result:

- No traffic used `6001`, `6002`, `6101`, `6102`, `ffd1`, `6387`, `6487`,
  `fd03`, or `fd04`.
- Signature-like `fc00` bytes inside `27` data chunks are watchface payload
  bytes, not uRPC frames.
- After excluding upload payload bytes, no `fc00`, ASCII `ffi`, `urpc`,
  `_link_up`, `lsdir_svc`, `msh_exec`, or `fal` signatures were present.

Tooling produced from this capture:

- `tools/reconstruct_ute_upload_from_att.py`
  reconstructs a watchface `.bin` from `decoded_att.txt`.
- `tools/extract_ble_binary.py`
  now treats `27` chunks as `27 <seq_hi> <seq_lo> <payload>`, not as a
  3-byte address format.
- `tools/summarize_decoded_att.py`
  now summarizes upload chunk counts and ignores uRPC-like signatures inside
  watchface data payloads.

Kadran/FaceLab implications:

- The active WPF `BleService` is still a mock. The real implementation should
  use this official sequence.
- Existing Python upload helpers use the same command structure but currently
  use `240` payload bytes per packet; official QCY uses `241`.
- The official `Blue Dial.bin` proves a `1,017,742` byte dial upload can
  succeed on this watch, still below the device-reported `1,048,576` byte max.

Session:

```text
recon/snoop_sessions/20260608_225545_find_watch_from_app
```

Manual observation: tapping the QCY app's find-watch action made the watch ring
and vibrate immediately.

Capture-quality note: this session proved the logcat/app-action timing, but the
HCI/btsnooz payload artifact was not sufficient for ATT decoding because active
snoop was disabled at Bluetooth stack enable. Redo this scenario after the
active snoop gate reports `full`; `find_watch` is the best validation scenario
because the expected payload is already known.

Logcat evidence:

- `06-08 22:55:59.126` Bluetooth `writeCharacteristic()` started.
- `06-08 22:55:59.661` `onWriteCharacteristic()` returned `status=0`.
- The same app session shows live `UTEPedManager` logs, confirming the active
  SDK path is the older UTEPed/Yucheng path.

Static APK trace:

```text
QCYWatchManager.findWatch()
  -> watchManagerInterface.findWatch()
  -> UTEPedManager.findWatch()
  -> WriteCommandToBLE.findBand(2)
  -> writeChara(AB 00 00 00 01 02 07 01)
```

The WA22GTSA/GTS catalog model used for this firmware is `35572`, and
`35572 & 0xF000 = 0x8000`, which is the `UTEPedManager` branch in
`QCYWatchManager`.

Current replay candidate:

```text
service 55ff, write 33f1, notify 33f2
payload ab00000001020701
```

Tool:

```powershell
venv\Scripts\python.exe tools\find_watch.py
```

If the phone is still connected to the watch, turn phone Bluetooth off before
running the PC replay.

PC replay result on 2026-06-08, first attempt:

```text
Command : ab00000001020701
Channel : ute (000033f1-0000-1000-8000-00805f9b34fb)
Connected. MTU=23
>> BIND: 3301
>> TIME_SYNC: a31a0608170e2e00
>> FIND_WATCH: ab00000001020701
Done. RX packets observed: 0
```

The command was successfully written from PC BLE after phone Bluetooth was
disabled, but the watch did not ring/vibrate. This first attempt used
write-without-response on `33f1`; that is likely not equivalent to Android's
official `BluetoothGatt.writeCharacteristic()` path.

Tool correction:

- `tools/find_watch.py` now sends `33f1` writes with response.

Response-mode retest:

```text
Connected. MTU=23
>> BIND: 3301 (write-response)
<< 33f2: 330401
>> TIME_SYNC: a31a060817140400 (write-response)
<< 33f2: a31a060817140400
>> FIND_WATCH: ab00000001020701 (write-response)
<< 33f2: ab00
...
Done. RX packets observed: 11
```

`ab00` is the watch's ACK for the find-watch command. Manual watch-side
observation confirmed that the watch rang and vibrated.

## Screen-time decision tree

After the screen-time capture:

1. If official app sends a full `A9 00 ...` packet:
   - Decode every byte against current profile/settings values.
   - Build a safe full-settings replayer that fills all known fields.
   - Only vary `offScreenTime` after decoding the other fields.
2. If official app sends the same partial packet we sent:
   - Compare write characteristic, write type, bind state, MTU, timing, and any
     prerequisite query/ACK.
   - Our tool may be missing a precondition or using the wrong channel.
3. If official app cannot set above 25s and the watch UI stays capped:
   - Treat 25s as firmware/UI max for retail settings.
   - Move longer timeout research to firmware/resource patching around
     `displayOffTime` and `systemparam/displayinfo`.
4. If official app sends a newer screen-duration command:
   - Add that command to the lab tool instead of extending the partial `A9`
     script.

## Decode workflow

For each `decoded_att.txt`:

1. Extract all host-to-watch ATT writes and watch-to-host notifications.
2. Group by characteristic handle and first byte:
   - `33`: bind/UTE
   - `A3`: time sync
   - `A9`: device parameters/settings candidate
   - `26`: dial capability/start/finish
   - `27`: dial data chunks
   - `E5`: heartbeat/status family
   - `FC`: MCF/uRPC candidate
   - `FD`/`60`/`61`: encrypted or alternate channels, only if official app uses
     them
3. Pair each write with the next notification/ACK within 2 seconds.
4. Diff scenario A vs scenario B by payload bytes.
5. Name each byte only after a controlled app change proves it.

For app files:

1. Pull QCY app files before and after gallery/upload sessions.
2. Hash every `.bin`, preview, JSON, and cache file.
3. Diff manifests and new files.
4. Keep official watchfaces as reference inputs for entry-type mapping.

## uRPC / FAL / shell research lane

Current status:

- APK SDK assets contain `lsdir_svc`, `msh_exec`, file services, and FAL
  helpers.
- Live WA22GTSA `_link_up` tests timed out.
- Firmware strings do not prove that APK-style uRPC/FAL services are exposed
  through retail BLE.

Capture-only checks:

```powershell
Select-String -Path "$session\decoded_att.txt" -Pattern "fc00","666669","5f6c696e6b5f7570","6c736469725f737663","6d73685f65786563","66616c"
```

Look for:

- `fc00` MCF frames
- ASCII `ffi`
- ASCII `_link_up`
- ASCII `lsdir_svc`
- ASCII `msh_exec`
- ASCII `fal`
- official app writes on `6001`, `6101`, `6387`, `fd03`, or their notify
  partners `6002`, `6102`, `6487`, `fd04`

Known WA22GTSA GATT map from bugreport cache:

| Service | Write/value handle | Notify/read partner | Notes |
|---|---|---|---|
| `55ff` | `33f1` handle `0x0012` | `33f2` handle `0x0014` | active UTE/Yucheng control |
| `56ff` | `34f1` handle `0x0018` | `34f2` handle `0x001a` | dial/upload/OTA-ish plane |
| `60ff` | `6001` handle `0x001e` | `6002` handle `0x0020` | unknown protected channel candidate |
| `61ff` | `6101` handle `0x0024` | `6102` handle `0x0026` | unknown protected channel candidate |
| `d0ff` | `ffd1` handle `0x002e` | read-only `ffd2/fff1/ffe0/fff3/fff4` etc. | `ffd1` writes are forbidden |
| `6287` | `6387` handle `0x0043` | `6487` handle `0x0045` | DFU/SUOTA-like, passive only |
| `02fd` | `fd03` handle `0x0049` | `fd04` handle `0x004b` | encrypted/alternate channel candidate |

Only if official app proves a link layer:

1. Reproduce `_ping` or `_link_up` only.
2. Try read-only `_dev_info` style calls.
3. Try bounded read-only FAL metadata, never write/erase.
4. Keep shell/file/FAL tools separate from normal FaceLab/Kadran Studio.

Never send during exploration:

- `d0ff ffd1 0x02` factory reset
- `d0ff ffd1 0x11` disconnect/kick
- `26 02` outside a known watchface upload flow
- FAL erase/write
- File write/remove/rename
- `msh_exec`, `ps`, `ls`, or shell commands unless link-up is already proven
  and the session is explicitly a lab test

Treat old sweep/probe scripts as lab-only. In particular,
`tools/test_yucheng_working.py` sweeps `26 xx`, which includes `26 02`; do not
run it blindly on the watch.

## Public SDK / chip findings

Yucheng's public SDK material confirms the shape but not the byte-level protocol:

- It advertises a unified Bluetooth protocol interface for wearable devices.
- It explicitly lists bidirectional data transfer, packetized transfer,
  notifications, device configuration, remote firmware update, custom watchface
  upload, and app installation support.
- The docs navigation exposes sections for Bluetooth scan/connect, device info,
  device parameters, app/device control, watchface, firmware, and OTA.

Practical implication: map official QCY app captures back to these feature
names, but do not assume the public docs reveal raw WA22GTSA opcodes.

RealMCU's RTL8773E public product page confirms this is a smart-display /
smartwatch-oriented Bluetooth 5.4 SoC family with display controller, 2.5D
graphics engine, image decompressor, external flash variants, SPIC/SDIO/ADC/GPIO,
and smart-watch application positioning. It does not publish a retail BLE
watchface/uRPC/FAL opcode map, so firmware reverse engineering and official app
snooping remain the useful path.

## Optional app instrumentation lane

If btsnoop is missing, redacted, or too hard to align, use a sacrificial/test
phone and instrument the app instead of guessing packets.

Hook targets:

- `android.bluetooth.BluetoothGatt.writeCharacteristic`
- `android.bluetooth.BluetoothGattCallback.onCharacteristicChanged`
- `android.bluetooth.BluetoothGattCallback.onCharacteristicWrite`
- `android.bluetooth.BluetoothGatt.requestMtu`
- `android.bluetooth.BluetoothDevice.createBond`
- UTE SDK methods found by JADX such as `WriteCommandToBLE.*`

Goal:

- Log UUID, characteristic, payload hex, timestamp, and Java stack trace.
- Do not change return values or app behavior.
- Use this only as a second lane after HCI capture, not as the primary source.

## Firmware analysis lane

Use official captures to drive firmware reverse engineering:

1. Build a list of command bytes from captures.
2. Search firmware strings and dispatch tables around:
   - `displayOffTime`
   - `systemparam/displayinfo`
   - `systemparam/liftWristInfo`
   - `littlefs`
   - `FTL`
   - `root@BBPRO:/#`
   - `34f1`, `33f1`, `A9`, `26`, `27` handlers by xref/disassembly
3. For screen timeout, find whether the 25s cap is:
   - app/UI value list,
   - settings parser clamp,
   - firmware UI clamp,
   - display timer implementation limit.
4. For uRPC/FAL, only escalate from static evidence to live probing if the
   official app capture reveals the missing routing layer.

Physical UART/SWD/SPI work belongs on a sacrificial watch only.

## Tooling to add next

Added:

1. `tools/start_snoop_session.ps1`
   - Creates session folder
   - Records ADB/device preflight
   - Enables/verifies HCI snoop
   - Starts logcat
   - Pulls QCY app files before the scenario
   - Writes the exact finish command into the session manifest
2. `tools/finish_snoop_session.ps1`
   - Stops the session logcat process
   - Pulls bugreport, direct btsnoop candidates, and QCY app files after the scenario
   - Normalizes the active bugreport `btsnoop_hci.log` when present, falling
     back to `.last` or direct pulled candidates by priority and size
   - Runs `tools/parse_btsnoop.py` on the normalized plain btsnoop if available
   - Runs `tools/summarize_decoded_att.py` to emit `att_summary.md`
   - Writes `SHA256SUMS.txt`
3. `tools/summarize_decoded_att.py`
   - Reads a `decoded_att.txt` file or session directory
   - Summarizes handle/op counts, write handles, unique host writes, printable
     ASCII hints, and uRPC/FAL candidate signatures
   - Supports `--since <previous_session>` for cumulative Samsung btsnoop logs

Still to add:

1. `tools/decode_snoop_session.py`
   - Finds btsnoop inside the session
   - Runs `parse_btsnoop.py`
   - Emits `events_att.csv` and a short Markdown summary
2. `tools/diff_ble_scenarios.py`
   - Compares two sessions and highlights byte deltas
3. `tools/decode_ute_settings.py`
   - Decodes known `A9`/settings families as fields become proven
4. Kadran Studio lab panel
   - Import btsnoop/session
   - Show writes/notifies timeline
   - Label known commands
   - Export a replay candidate only after the user marks it confirmed

## First execution plan

Batch 1 should start with a capture-quality validation session, then continue
to feature sessions only after ATT writes decode correctly.

0. `payload_validation_find_watch`
   - Start with active snoop verified as `full`.
   - Trigger the app's find-watch action once.
   - Success means `decoded_att.txt` shows an ATT write matching known payload
     `ab00000001020701` on `33f1` / handle `0x0012`.

After that, run these sessions:

1. `baseline_connect_idle`
   - Open official QCY app device page.
   - Idle for 60 seconds.
2. `find_watch_from_app`
   - Trigger the app's find-watch action once.
   - This is the safest high-confidence app-to-watch command to validate that
     the snoop pipeline is seeing ATT writes.
3. `screen_timeout_watch_ui_25_to_20`
   - The official QCY app does not expose screen timeout on this phone/app
     build.
   - Change the setting from the watch's own settings UI while the app remains
     connected, then check whether the watch reports any setting/state update
     back to the phone.
4. `screen_timeout_watch_ui_20_to_25`
   - Return from 20 to 25 seconds on the watch UI if the watch exposes 20s.
   - If the watch only exposes 25s, skip this and keep screen timeout as a
     firmware/watch-local setting path.

Start a session with:

```powershell
powershell -ExecutionPolicy Bypass -File tools\start_snoop_session.ps1 -Scenario "baseline_connect_idle"
```

When the script prints the session path, wait 15-30 seconds, do the single
official-app action, wait 15-30 seconds again, then run the printed
`finish_snoop_session.ps1` command.

After these initial sessions:

1. Decode the captures.
2. Confirm the pipeline sees app-to-watch ATT writes from `find_watch_from_app`.
3. Diff the two screen-time watch-UI sessions if they exist.
4. Identify whether screen timeout is ever synced over BLE, or prove it is not
   controlled by the official app.
5. Only then write a replay tool for a confirmed packet.

## Completion criteria

For a scenario to count as useful, it needs:

- Raw Bluetooth artifact: btsnoop from direct pull or bugreport.
- `phone_logcat_all.txt`.
- `decoded_att.txt`.
- `events.csv` with exact action timestamps.
- `watch_observation.md` with physical outcome.
- Before/after app files when the scenario touches gallery, dials, firmware, or
  downloaded assets.

For a command to become a Kadran Studio feature, it needs:

- At least one official-app capture showing it.
- At least one controlled replay showing the same watch behavior.
- A rollback path or a known safe value.
- Clear exclusion from dangerous command families.
