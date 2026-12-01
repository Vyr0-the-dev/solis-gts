# Read-Only 33F1/33F2 Control Commands (Dial + Device Info + Battery)

Date: 2026-09-26
Scope: static source research only. No BLE traffic was sent, no file outside this
document was modified.

## Transport facts (proven)

Source: `jadx/output/classes5/sources/com/yc/pedometer/utils/UUIDUtils.java`

| Line | Value | Role |
|------|-------|------|
| 12 | `000033f1-0000-1000-8000-00805f9b34fb` | `ONLY_WRITE_UUID` — command out (WriteWithResponse) |
| 10 | `000033f2-0000-1000-8000-00805f9b34fb` | `ONLY_READ_UUID` — response in (notify) |
| 13 | `000034f1-0000-1000-8000-00805f9b34fb` | `ONLY_WRITE_UUID_5` — "BLE5" command out |
| 11 | `000034f2-0000-1000-8000-00805f9b34fb` | `ONLY_READ_UUID_5` — "BLE5" response in |
| 14 | `000055ff-0000-1000-8000-00805f9b34fb` | `SIMPLE_SERVICE_UUID` — service containing 33F1/33F2 |
| 15 | `000056ff-0000-1000-8000-00805f9b34fb` | `SIMPLE_SERVICE_UUID_5` — service containing 34F1/34F2 |
| 24 | `00002902-...` | `CLIENT_CHARACTERISTIC_CONFIG` (CCCD) must be enabled on 33F2 to get replies |
| 28 | `0000d0ff-3c17-d293-8e48-14fe2e4da212` | Realtek OTA service (**not** the 33F1 path) |

Write path proof:
- `WriteCommandToBLE.java:3825-3830` `writeChara(byte[])` -> handler -> `writeChara4`
- `WriteCommandToBLE.java:3854-3869` `writeChara4` locates `UUIDUtils.ONLY_WRITE_UUID` (33F1)
- `BluetoothLeService.java:6076-6094` `writeCharacteristic(...)` — plain
  `mBluetoothGatt.writeCharacteristic(chara)`; the app never calls `setWriteType`,
  so this is the default **WriteWithResponse** path.
- Response path: `BluetoothLeService.java:292-320` `onCharacteristicChanged` on
  `UUIDUtils.ONLY_READ_UUID` (33F2) -> `BluetoothLeService.utedaydo(sb, value)`
  (line 309), where `sb` is the uppercase hex of the whole frame (lines 302-305).

Frame convention (all commands): `byte[0]` = command, `byte[1..]` = sub-command /
payload. Multi-byte integers are **little-endian** unless stated.

---

## A. Live-verified read-only commands

All three below are already proven on the wire against this exact watch
(`78:02:B7:E1:28:10`, `QCY Watch GTS-2810`, firmware `RH303LDV002985`).

### A1 — Firmware / version string (READ)

| | |
|---|---|
| Send on 33F1 | `A1` (1 byte) |
| Response on 33F2 | `A1` + ASCII version, variable length. Observed: `a1 52483330334c4456303032393835` = `A1` + `"RH303LDV002985"` (14 payload bytes, 15 total) |
| APK proof (send) | `jadx/output/classes5/sources/com/yc/pedometer/sdk/WriteCommandToBLE.java:2729-2731` — `sendToReadBLEVersion()` -> `writeChara(new byte[]{-95})` (`-95 == 0xA1`) |
| APK proof (recv) | `BluetoothLeService.java:1710-1716` — `substring.equals("A1")` -> `DataProcessing.getBleVersion(sb.toString())` -> `LogUtils.i("bleVersion=" + bleVersion)` |
| Decode | `DataProcessing.java:576-586` `getBleVersion(String)` and `DataProcessing.java:173-180` `utedaydo(String)` — hex pairs -> chars. `getBleVersion` drops the leading opcode by `str.substring(2, ...)`. |
| Wire proof | `recon/snoop_sessions/20260608_234519_payload_validation_find_watch/decoded_att.txt:138-139`, `.../20260609_001144_official_dial_gallery_open_payload/decoded_att_from_last.txt:138-139`; also summarized at `docs/QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md:285-286` |

Note: this single string is the *only* version source in this protocol. There is
no separate "app version" command. The SDK derives a model token by taking the
text before the first `V` (`WriteCommandToBLE.java:974-980` `getBTName()`), which
for `RH303LDV002985` yields `RH303LD`.

### A2 — Battery percent (READ, not 0x2A19)

| | |
|---|---|
| Send on 33F1 | `A2` (1 byte) |
| Response on 33F2 | `A2 <pct:u8>`. Observed 2-byte: `a2 2b` (=43), `a2 62` (=98). One 3-byte unsolicited form observed: `a2 29 01` (=41, `0x01`) |
| APK proof (send) | `WriteCommandToBLE.java:2725-2727` — `sendToReadBLEBattery()` -> `writeChara(new byte[]{-94})` (`-94 == 0xA2`) |
| APK proof (recv) | `BluetoothLeService.java:1767-1774` — `substring.equals("A2")` -> `getBleBattery(bArr)` -> `SPUtil.setBleBatteryValue(...)` + broadcast `READ_BATTERY_ACTION` |
| Decode | `DataProcessing.java:556-558` — `Math.min(bArr[1] & 0xFF, 100)`; **only byte[1] is consumed** |
| Wire proof | `recon/snoop_sessions/20260608_234519_payload_validation_find_watch/decoded_att.txt:140-141` (`a2` -> `a22b`); `.../20260609_001144_official_dial_gallery_open_payload/decoded_att_from_last.txt:40-41` and `:164-165` (`a2` -> `a262`) |

**This is the answer for "reliable battery that is not 0x2A19".** It is an
explicit request/response on the vendor command channel, and the observed values
(43, 98) vary — unlike `2A19` which repeatedly returns a constant 100.

Charging: **no dedicated charging query exists in this protocol.** The only
hint is the third byte of the single unsolicited `a2 29 01` push seen at
`recon/snoop_sessions/20260609_014106_official_dial_upload/decoded_att.txt:4614`
(immediately after `26 03 00`), which may be a charge flag. That is a
**hypothesis only** — the SDK ignores it and there is exactly one sample.
Do not treat as authoritative.

### 26 01 — Dial configuration + current dial id + slot count (READ)

| | |
|---|---|
| Send on 33F1 | `26 01` (2 bytes) |
| Response on 33F2 | `26 01` + payload. Observed exactly 21 bytes: `26 01 00000000 00f0 0118 01 00100000 00 02 01000000` |
| APK proof (send) | `WriteCommandToBLE.java:1244-1246` — `readDeviceOnlineDialConfiguration()` -> `writeChara(new byte[]{38, 1})` (`38 == 0x26`) |
| APK proof (recv) | `BluetoothLeService.java:2595-2596` dispatch `substring.equals("26")` -> `utedayvoid(sb, bArr)`; `BluetoothLeService.java:5208-5214` — `r1 == 1` -> `OnlineDialUtil.parsingDdialInformation(sb, bArr, SPUtil)` |
| Field decode | `com/yc/pedometer/dial/OnlineDialUtil.java:183-198` `parsingDdialInformation`, plus the private field readers at lines 48-92 |
| Callers | `classes4/.../activity/dial/watchtype/UTECustomPresenter.java:51` (on screen open) and `classes4/.../watchmodel/UTEPedManager.java:1672-1676` (on connect status 6) |
| Wire proof | `recon/snoop_sessions/20260609_000303_baseline_connected_idle_payload/` (delta summary in `docs/QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md:322-326`); `recon/snoop_sessions/20260609_001144_official_dial_gallery_open_payload/decoded_att_from_last.txt:13-14, 21-22, 183-184` |

Decoded layout (`OnlineDialUtil.java`, LE where noted):

```
off  len  field                            observed value
 0    1   0x26 (cmd)                       26
 1    1   0x01 (sub)                       01
 2    4   current dial number, LE u32       00000000 -> 0
        (FFFFFFFF = "no online/custom dial currently displayed", line 59-65)
 6    2   dial resolution width,  LE u16    00f0 -> 240   (lines 71-73)
 8    2   dial resolution height, LE u16    0118 -> 280   (lines 67-69)
10    1   dial screen type                  01            (lines 75-77)
11    4   dial max data size, LE u32        00100000 -> 4096 (lines 55-57)
15    1   dial screen compatible level      00            (lines 48-53)
16    1   supported watchface slot count     02 -> 2       (lines 86-92)
17    4   undocumented by the SDK           01000000
```

Cross-check of the shift constant: `GlobalVariable.java:354` defines
`THURSDAY = 16`, which is the `bArr[12] << 16` in `getDialMaxDataSize` — so that
field is a plain LE u32, giving 4096 for this watch.

`SPUtil` sinks: `SPUtil.java:1083 setSupportWatchFaceCount`, and
`setDialNumber / setResolutionWidthHeight / setDialScreenType / setDialMaxDataSize /
setDialScreenCompatibleLevel` via `SPUtil.java:256-272`.

---

## B. Read-only commands known only from source (not seen in any stored capture)

### B1. 38 01 02 00 <4 random bytes> — model name + MAC (READ; on 34F1/34F2)

| | |
|---|---|
| Send on **34F1** | `38 01 02 00` + 4 arbitrary bytes = 8 bytes total. Observed: `380102005d15755f` |
| Response on **34F2** | `38 01` + 16-byte ASCII model + `00 00` + 6-byte MAC + 3 trailing bytes (30 bytes total). Observed: `3801 514359205761746368204754532d32383130 0000 7802b7e12810 000100` -> model `QCY Watch GTS-2810`, MAC `78:02:B7:E1:28:10` |
| APK proof (send) | `WriteCommandToBLE.java:1150-1162` — `queryDeviceBt3State()`: array `{56, 1, 2, 0}` (`56 == 0x38`) then `System.arraycopy(random4, 0, bArr, 4, 4)`, sent with `writeCharaBle5(...)` (34F1) |
| Nonce handling | Random 4 bytes generated once and cached in SharedPreferences (`SPUtil.getNeedToRegenerateRandom63E`, `getRandomArrayBt3`, `setRandomArrayBt3`), so the app replays the same nonce across a session |
| Wire proof | `recon/snoop_sessions/20260608_234519_payload_validation_find_watch/decoded_att.txt:17-18`; `docs/QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md:288-289` |

Caveat: this is a *query* by SDK naming and it changed nothing observable, but
it carries a nonce the firmware may validate. The trailing `00 01 00` is not
decoded anywhere in the APK. Treat MAC as a bonus, not the primary path — the MAC
is also readable for free from the GATT identity characteristic / advertising
address, and `BluetoothLeService.java:690` shows the app itself takes the MAC from
`bluetoothGatt.getDevice().getAddress()`, never from a command.

### B2. 26 05 <slot> — per-slot watchface info (READ)

| | |
|---|---|
| Send on 33F1 | `26 05 <slot:u8>` (3 bytes) |
| Response on 33F2 | `26 05 <slot:u8> <dialNumber:LE u32>` = at least 7 bytes. `FFFFFFFF` at bytes 3..6 means "no online dial in this slot" |
| APK proof (send) | `WriteCommandToBLE.java:1232-1234` — `queryWhichWatchFaceInfo(int)` -> `writeChara(new byte[]{38, 5, (byte) r4})` |
| APK proof (recv) | `BluetoothLeService.java:5220-5221` — `r1 == 5` -> `onlineDialInfo(new WatchFaceInfo(bArr[2] & 0xFF, OnlineDialUtil.getInstance().getWatchFaceName(sb, bArr) + ""))` |
| Decode | `OnlineDialUtil.java:175-181` `getWatchFaceName` (LE u32 of bytes 3..6, `FFFFFFFF` -> -1); result class `dial/WatchFaceInfo.java:4-5` (`serialNumber`, `watchFaceNumber`) |
| Live status | **Never observed on the wire.** The official app in this APK never enumerates; it only reads `26 01`. So the slot range and 0-based vs 1-based indexing are unverified. |

### B3. DE FA — dial mode (READ, but response length is overloaded)

| | |
|---|---|
| Send on 33F1 | `DE FA` (2 bytes) |
| Response on 33F2 | `DE FA <a> <b> <c>` — **exactly 4 bytes** -> `onQueryDialModeCallback(true, bArr[1], bArr[2], bArr[3])` |
| APK proof (send) | `WriteCommandToBLE.java:1168-1170` — `queryDialMode()` -> `writeChara(new byte[]{-34, -6})` (`-34 == 0xDE`, `-6 == 0xFA`) |
| APK proof (recv) | `BluetoothLeService.java:2275-2286` — `substring.equals("DE")`, hex length `== 8` (4 bytes) is the *query* result; callback at `ICallback.java:24` |
| **Overload warning** | Hex length `== 6` (3 bytes) on the same `DE` command is the *ack for a WRITE* — `BluetoothLeService.java:2287-2295` -> `onControlDialCallback`, produced by `WriteCommandToBLE.java:844-864 controlDialSwitchAandLeftRightHand` (sends `DE <a> <b>`). Distinguish strictly by response length. |

### B4. EE AA — device feature key (READ)

| | |
|---|---|
| Send on 33F1 | `EE AA` (2 bytes) |
| Response on 33F2 | `EE` + payload. SDK only handles 4-byte and 8-byte frames |
| APK proof (send) | `WriteCommandToBLE.java:1164-1166` — `queryDeviceFearture()` -> `writeChara(new byte[]{-18, -86})` |
| APK proof (recv) | `BluetoothLeService.java:1721-1761` — 4-byte frames are status acks (`EE01`, `EE02`, `EEFF`, `EE1F`, `EE2F`); 8-byte frames carry a key stored via `SPUtil.setDeviceFeatureKeyString`. This is a device-capability fingerprint, **not** firmware/MAC/serial. |

### B5. F1 FA — customer / bind id (READ)

| | |
|---|---|
| Send on 33F1 | `F1 FA` (2 bytes) |
| Response on 33F2 | `F1 FA <payload...>`; `bArr[1]` must be `0xFA` or the app reports failure |
| APK proof (send) | `WriteCommandToBLE.java:1146-1148` — `queryCustomerID()` -> `writeChara(new byte[]{-15, -6})` |
| APK proof (recv) | `BluetoothLeService.java:2503-2517` — `OnDataResult(true, 83, bArr)`; failure path `OnDataResult(false, 83, null)` |

Closest thing to a *serial number* in this protocol, but it is an account/bind id,
not hardware serial. No consumer decodes code 83 in this APK build
(`UTEPedManager.OnDataResult` only handles 118/119), so the payload layout is
unknown.

### B6. 64 AA — off-screen dial parameters (READ, unsupported on this firmware)

| | |
|---|---|
| Send on 33F1 | `64 AA` (2 bytes) |
| Response on 33F2 | `64 AA <switch> <index> <startHour> <startMinute> <endHour> <endMinute>` (8 bytes) |
| APK proof (send) | `WriteCommandToBLE.java:1200-1202` — `queryOffScreenDialParameter()` -> `writeChara(new byte[]{100, -86})` |
| APK proof (recv) | `BluetoothLeService.java:2653-2654` dispatch -> `BluetoothLeService.java:3634-3656` (checks `bArr[1] == 0xAA`, then fills `OffScreenDialInfo`) |
| Live status | Command was sent in two captures and **no matching reply was ever observed** (`recon/snoop_sessions/20260609_001144_official_dial_gallery_open_payload/decoded_att_from_last.txt:50`, `recon/snoop_sessions/20260609_002616_official_dial_upload_small/decoded_att.txt`). Treated as unsupported on `RH303LDV002985`. Low value. |

### B7. AA — step / sleep state (READ)

| | |
|---|---|
| Send on 33F1 | `AA` (1 byte) |
| Response on 33F2 | `AA <stepStatus:u8> <sleepStatus:u8>` (3 bytes) |
| APK proof (send) | `WriteCommandToBLE.java:2721-2723` — `sendToGetStepOrSleepStatus()` -> `writeChara(new byte[]{-86})` |
| APK proof (recv) | `BluetoothLeService.java:1762-1766` -> `DataProcessing.getBleStepAndSleepStatus(bArr)`; decode at `DataProcessing.java:560-574` |

### B8. GATT Read of 33F1 — feature bitmap (READ; **no write at all**)

| | |
|---|---|
| Operation | GATT **Read** on `000033f1-...` (inside service `55ff`). No `writeCharacteristic` involved. |
| Response | 20 bytes when the hex string length is 40, split into 7 function-list words (1 header word + 6 three-byte words) |
| APK proof (trigger) | `BluetoothLeService.java:3423-3431` — `readBleCharacteristic(service.getCharacteristic(ONLY_WRITE_UUID))` on service `SIMPLE_SERVICE_UUID`; queued as notify-read step 11 in `BluetoothLeService.java:2762-2789` |
| APK proof (parse) | `BluetoothLeService.java:381-418` — `onCharacteristicRead` on `ONLY_WRITE_UUID` logs `"读取支持的功能"` and stores 7 words in `SPUtil.setCharacterisicFunctionList1..7` |
| BLE5 variant | `BluetoothLeService.java:3432-3436` + `435-473` — reading **34F1** returns a leading **BE u16** max-communication-length (live verified 2026-11-22: `00 F4` = `244` bytes) then the extended feature bitmap |
| Live status | Not present in the stored captures (only two ATT ReadRsp frames were decoded, both unrelated). |

This is the lowest-risk probe of all: it cannot mutate device state because no
packet is written.

---

## C. Commands that are WRITES / APPLY / DELETE — do not send

| Hex (33F1) | What it does | APK proof |
|------------|--------------|-----------|
| `26 02` | Prepare online-dial upload session | `WriteCommandToBLE.java:1106-1108` `prepareSendOnlineDialData()`; `OnlineDialUtil.java:12` `PREPARE_SEND_ONLINE_DIAL_DATA` |
| `26 03 00` | **Finish + apply** the uploaded dial | `WriteCommandToBLE.java:511-513` private `utedayelse()`; response codes 0-4 in `BluetoothLeService.java:5227-5266`; confirmed on the wire as `260300` -> `260304` |
| `26 06 <slot>` | Select / apply a dial slot | `WriteCommandToBLE.java:3004-3006` `setWhichWatchFace(int)`; ack path `BluetoothLeService.java:5222-5226` (`r1 == 6`) |
| `26 04` | **Not present in this APK.** Do not guess a sub-command. | — |
| `DE <a> <b>` | Dial wrist / left-right-hand switch | `WriteCommandToBLE.java:844-864` `controlDialSwitchAandLeftRightHand`; 3-byte ack `BluetoothLeService.java:2287-2295` |
| `33 01` | Ignore / clear account bind | `WriteCommandToBLE.java:998-1000` `ignoreAccountIdBind()` |
| `33 02 <u32 BE>` | Set account id (bind) | `WriteCommandToBLE.java:1295-1297` `sendAccountId(int)` |
| `AB 00 00 00 01 <n> 07 01` | Find-watch (vibrate) | `WriteCommandToBLE.java:970-972` `findBand(int)`; wire proof `ab00000001020701` -> `ab00` |
| `F6 06 <seq> <17 bytes> ...` | APDU / file transfer | `WriteCommandToBLE.java:1248-1289` `sendAPDUToBLE(byte[])`; reassembly + XOR check at `BluetoothLeService.java:1649-1673` |
| `A9 00 <...>`, `D3 00 <...>`, `44 03/04 ...`, `3F 03/04/05 ...` | Weather / sports / system writes | present in captures as WREQ with echo; all state-changing |
| `38 01 03 ...` / `38 01 04 ...` | Not produced by this APK. Do not guess variants around the B1 nonce query. | — |
| `d0 ff ff d1 0x02` | **FACTORY RESET** (Realtek OTA service `d0ff`, characteristic `ffd1`) | `UUIDUtils.java:28-29`; NOT in the 33F1 path. Never send. |
| `d0 ff ff d1 0x11` | **DISCONNECT / KICK** | Same OTA service. Never send. |
| uRPC/FAL `svc_dial_install / uninstall / apply / hide / unhide / set_dial_order_info` | Remote FFI dial mutation | `recon/qcy_apk/qcy_unzipped/assets/python/wearable/dial.py:53-208`, registered at `wearable/boot/common.py:37-39`. Different transport, BLE reachability unresolved, PC uploader never uses it. |

Note on the uRPC read services (interesting but not usable from PC): the same
Python file exposes two genuinely read-only services —
`service_dial_get_current` (`dial.py:148-155`, `rpc.exec_svc(1, "svc_dial_get_current", ...)`)
and `service_dial_info` (`dial.py:159-169`, `svc_dial_info` returning JSON of all
installed dials). These are the true "list all dials" and "current dial id"
primitives, but they run over the uRPC/FAL transport, not 33F1.

---

## D. Answer to "listing installed watchfaces/dials" on 33F1

There is **no bulk list command** in the 33F1/33F2 protocol. Enumeration is
per-slot:

1. Send `26 01` -> get `slotCount` from response byte 16 (observed `02`).
2. For each slot `0 .. slotCount-1`, send `26 05 <slot>` and read
   `<dialNumber LE32>`; `FFFFFFFF` = empty slot.
3. The slot holding the currently applied dial is the one whose `dialNumber`
   equals the `26 01` dial number field (bytes 2..5).

Only step 1 is live-verified. Steps 2-3 are source-derived and untested; see B2.

---

## E. Recommendation: safest 1-3 commands to try live

All three require only: connect, enable CCCD (`2902`) on 33F2, then one
WriteWithResponse each, with >200 ms spacing per project rules.

1. **`A1`** — 1 byte. Proves the command channel works and returns the firmware
   string. Zero state change. Already observed returning `RH303LDV002985`.
2. **`A2`** — 1 byte. Real battery percent from the vendor command channel,
   instead of the constant-100 `2A19`. Already observed returning 43 and 98.
3. **`26 01`** — 2 bytes. Returns the currently applied dial number, panel
   geometry (240x280), max dial payload size (4096), and the dial slot count
   (2). Already observed; this is the gateway to any dial-enumeration work.

If a fourth probe is wanted, prefer the **GATT Read of 33F1** (B8) over any
write: it returns the 20-byte feature bitmap and cannot mutate the device.

Do not, under any circumstances, start with `26 02`, `26 03 00`, or `26 06`.
