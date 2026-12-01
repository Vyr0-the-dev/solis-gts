# uRPC and Screen Timeout Research - 2026-06-08

Target: QCY Watch GTS / WA22GTSA  
Firmware: RH303LDV002985  
BLE MAC used locally: 78:02:B7:E1:28:10

## Short conclusion

The `ls`, `ps`, `msh_exec`, file, and FAL paths are real in the APK SDK assets,
but current local evidence still says they are not exposed as a working BLE
shell on this retail WA22GTSA. The safe working plane remains UTE/Yucheng over
`34f1/34f2`.

The screen-on timeout does look testable over BLE without firmware patching.
For WA22GTSA, the active APK path is the older UTEPed manager. It sends
`offScreenTime` as a raw byte in command `A9 00`, not as a hard-coded 25-second
protocol enum. The app evidence supports trying 30 seconds first, then 60
seconds if 30 works.

## uRPC / ls / ps findings

Direction:

- Client/app/PC tool -> watch daemon: MCF/uRPC request.
- Watch -> client: D2D response/notify, with shell output via registered
  `cout` if shell mode is actually linked.

Local APK assets:

- `recon/qcy_apk/qcy_unzipped/assets/python/wearable/settings.py`
  - `service_ls_dir({"path": ...})` calls uRPC service `lsdir_svc`.
  - `service_dirs_info({"path": ...})` calls `directory_info`.
- `recon/qcy_apk/qcy_unzipped/assets/python/urpc/services/shell.py`
  - `shell_test()` sends `ps\n`.
  - `shell_exec(cmd)` calls FFI `msh_exec`.
- `tools/watchface_studio.py`
  - Runs UTE bind/time sync, creates MCF/uRPC client, then attempts `_link_up`
    before `ls`, `pull`, `push`, `rm`, `df`, or `reboot`.

Live/local result:

- The current retry reached BLE, bind ACK, and time-sync ACK, then sent the
  canonical `_link_up` MCF frame:
  `fc001d010001fe01001066666900018108005f6c696e6b5f75707454cf`
- `_link_up` timed out, so no `lsdir_svc`, `ps`, `msh_exec`, file, or FAL
  operation was actually reached.
- Existing notes also record silent or non-useful uRPC/MCF probes on `33f1`,
  `34f1`, `6101`, and `fd03`.

Working interpretation:

- The APK contains SDK/internal uRPC tooling.
- WA22GTSA exposes the UTE/Yucheng retail BLE plane.
- uRPC/FAL/shell-over-BLE remains unproven and should stay passive/negative
  control only unless official-app btsnoop shows `ffi`, `_link_up`,
  `lsdir_svc`, or `msh_exec` traffic.

Safe next uRPC tests:

1. Passive btsnoop of the official app, one action at a time.
2. Search captures for `fc00`, `ffi\x00`, `_link_up`, `lsdir_svc`, `msh_exec`.
3. If live uRPC is retried, stop after `_ping`, `_dev_info`, or `_link_up`
   timeout. Do not proceed to file/FAL/shell operations.

## Screen timeout findings

The local APK has two relevant UTE paths:

1. Newer Nadal/UTE interface:
   - `UteBleConnection.queryScreenOnDuration()`
   - `UteBleConnection.queryScreenOnDurationList()`
   - `UteBleConnection.setScreenOnDuration(int)`
   - `UteBleConnection.setScreenAutoLight(boolean)`
2. WA22GTSA active path:
   - `QCYWatchManager.loadWatchListSQL()` routes model-id high bits `0x8000`
     to `UTEPedManager`.
   - WA22GTSA product entries in `recon/en_prod_0.0.0.1.88.json` use vendor
     IDs `35569`, `35570`, and `35572`.
   - `UTEPedManager.setOffScreenTime(int)` creates `DeviceParametersInfo` and
     calls `WriteCommandToBLE.sendDeviceParametersInfoToBLE(...)`.

The active UTEPed command:

- `WriteCommandToBLE.sendDeviceParametersInfoToBLE(...)` builds a 19-byte
  packet.
- Byte `0` = `0xA9`.
- Byte `1` = `0x00`.
- Bytes `2..18` default to `0xFF`.
- Byte `5` = `offScreenTime`.
- Byte `10` = raise-wrist screen switch when present.
- Byte `12` is always forced to `0x00`.

Existing btsnoop confirms this family:

- `logs/btsnoop_full.txt` has:
  `a900a000320500001f4001fe00120100000100`
- In that packet, byte `5` is `05`, matching a 5-second off-screen time in a
  full device-parameter sync.

Local UI evidence:

- The active settings manager default list is `{5, 10, 15, 20, 30}` seconds.
- A deprecated settings activity contains `{5, 10, 15, ..., 60}` seconds but
  hides the row on resume.
- I found no local app clamp to 25 seconds for WA22GTSA.

Follow-up from the `find_watch_from_app` capture:

- The active WA22GTSA app path is confirmed as `UTEPedManager`.
- `WriteCommandToBLE.writeChara(...)` targets `000033f1-...`, not `34f1`.
- The first `set_screen_timeout.py` live test wrote the `A9` packet through
  `34f1`. That ACK is therefore not enough to prove the official settings path
  failed.
- Retest screen timeout on `33f1` first:

```powershell
venv\Scripts\python.exe tools\set_screen_timeout.py 5
venv\Scripts\python.exe tools\set_screen_timeout.py 30
venv\Scripts\python.exe tools\set_screen_timeout.py 60
```

- Compare with the old experimental channel only if needed:

```powershell
venv\Scripts\python.exe tools\set_screen_timeout.py 60 --channel ble5
```

PC retest result on 2026-06-08 with the corrected default `33f1` channel, first
attempt:

```text
Duration: 60s
Command : a900ffffff3cffffffffffff00ffffffffffff
Channel : ute (000033f1-0000-1000-8000-00805f9b34fb)
Connected. MTU=247
<< 33f2: e511005e
>> BIND: 3301
>> TIME_SYNC: a31a0608170f0d00
>> SET_SCREEN_TIMEOUT_60s: a900ffffff3cffffffffffff00ffffffffffff
<< 33f2: e511005e
<< 33f2: e5110060
Done. RX packets observed: 3
```

Manual watch validation reported no change: the watch stayed at 25 seconds and
did not behave as a 60-second screen-on duration.

Important correction after that negative result:

- The first `33f1` retest used write-without-response.
- Android's UTEPed SDK path calls `BluetoothGatt.writeCharacteristic()` without
  setting `WRITE_TYPE_NO_RESPONSE`, so it should be modeled as
  write-with-response for `33f1`.
- `tools/set_screen_timeout.py` now uses write-with-response by default for
  `--channel ute`.

Response-mode retest:

```text
Connected. MTU=23
>> BIND: 3301 (write-response)
<< 33f2: 330401
>> TIME_SYNC: a31a060817141f00 (write-response)
<< 33f2: a31a060817141f00
>> SET_SCREEN_TIMEOUT_60s: a900ffffff3cffffffffffff00ffffffffffff (write-response)
<< 33f2: a9
<< 33f2: e5110060
<< 33f2: e511005e
Done. RX packets observed: 6
```

This proves the corrected PC path can bind, sync, write the `A9` command, and
receive the `a9` ACK. Manual validation is still needed to determine whether
firmware persists/clamps/ignores the 60-second field after ACK.

Manual validation after the response-mode retest:

- The watch settings UI still shows 25 seconds.
- The real screen-on duration still behaves as 25 seconds.

Current interpretation:

- `A9` ACK does not prove the off-screen duration was persisted.
- The retail firmware may clamp this value to the UI-supported maximum.
- Another possibility is that the watch only persists timeout changes when the
  app sends a complete device-parameter packet instead of the sparse
  "leave unchanged" packet.

Next safe test:

- Send a controlled full `A9` packet from an already observed settings sync,
  changing only byte `5` from `05` to the requested timeout.
- Because full `A9` can overwrite profile/settings fields such as height,
  weight, step goal, raise-wrist, heart-rate alarm, age, gender, language, and
  temperature unit, keep this as a deliberate lab test and record all visible
  settings before/after.

Additional sparse lower-bound test:

```text
>> SET_SCREEN_TIMEOUT_5s: a900ffffff05ffffffffffff00ffffffffffff (write-response)
<< 33f2: a9
Done. RX packets observed: 3
```

Manual validation pending. If the watch still shows/runs 25 seconds after this
5-second ACK, then the issue is not merely a max clamp above 25 seconds; the
`A9[5]` sparse setting is not controlling the retail UI timeout on this
firmware.

Firmware evidence:

- Firmware strings include:
  - `display off`
  - `displayOffTime list animation timer`
  - `systemparam/displayinfo`
  - `systemparam/liftWristInfo`
  - `remote_raise_cmd_timer`
- This confirms firmware-side display-timeout storage/UI concepts, but does
  not prove the accepted maximum.

External web evidence:

- QCY/Mirise public specs list QCY Watch GTS model `WA22GTSA` and 240x280
  resolution:
  `https://mirise-inc.jp/shopdetail/000000000105/`
- Yucheng public SDK docs expose `YCBTClient.settingScreenTime(...)` with
  level values for 5s, 10s, 15s, and 30s:
  `https://www.ycinnovate.com/sdk-docs.html`
- No public WA22GTSA-specific source proved that RH303LDV002985 accepts values
  above 25 seconds.

## Practical assessment

Increasing above 25 seconds is plausible without firmware patching.

Live test on 2026-06-08:

- `tools/set_screen_timeout.py 30`
  - Bind ACK: `330401`
  - Time-sync echo: `a31a0608151b0200`
  - Set timeout command: `a900ffffff1effffffffffff00ffffffffffff`
  - Watch ACK: `a9`
- `tools/set_screen_timeout.py 60`
  - Bind ACK: `330401`
  - Time-sync echo: `a31a0608151b1400`
  - Set timeout command: `a900ffffff3cffffffffffff00ffffffffffff`
  - Watch ACK: `a9`
- User retry later:
  - Set timeout command: `a900ffffff3cffffffffffff00ffffffffffff`
  - Watch ACK: `a9`
  - Additional notifications: `e5110052`, `e5110051`
  - Physical button-wake observation: screen still turned off after about
    25 seconds.
- Split test:
  - `tools/set_screen_timeout.py 5`
  - Set timeout command: `a900ffffff05ffffffffffff00ffffffffffff`
  - Watch ACK: `a9`
  - Additional notifications: `e5110034`
  - Physical/user observation: did not become 5s; watch settings still showed
    25s.

Interpretation: the BLE/settings plane ACKs the partial `A9 00` packets, but the
watch does not apply them to the stored display-off setting. Because 5s also did
not apply and the watch's own settings screen remained at 25s, this is not simply
"firmware clamps values above 25s"; it is more likely that WA22GTSA requires the
full app settings sync path, or that a different command updates the persisted
display-time value.

Best first test:

```powershell
venv\Scripts\python.exe tools\set_screen_timeout.py 30
```

Generated command for 30s:

```text
a900ffffff1effffffffffff00ffffffffffff
```

If 30 seconds works, test 60 seconds:

```powershell
venv\Scripts\python.exe tools\set_screen_timeout.py 60
```

Generated command for 60s:

```text
a900ffffff3cffffffffffff00ffffffffffff
```

The 5s split test did not apply. The next test should therefore be one of:

1. Capture a fresh official-app btsnoop while changing the watch screen-time
   setting, then replay only the confirmed setting packet.
2. Test a full device-parameter packet captured from official-app sync, changing
   only byte `5` (`offScreenTime`). This may overwrite profile/goal/unit fields,
   so it should be done only after decoding or confirming the base packet.

If the limit is firmware-side, the next step is firmware/resource analysis around
`displayOffTime` and `systemparam/displayinfo`.

## Added test tool

`tools/set_screen_timeout.py`

The tool:

- Sends only UTEPed `A9 00` device-parameter writes on `34f1`.
- Performs bind and time sync first by default.
- Subscribes to `33f2` and `34f2` for observable ACK/notify packets.
- Does not send dangerous `d0ff/ffd1`, factory-reset, disconnect, OTA-start,
  uRPC shell/file, or FAL commands.
