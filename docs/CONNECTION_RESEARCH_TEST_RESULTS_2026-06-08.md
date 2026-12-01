# Connection Research Test Results

Date: 2026-06-08

Goal: Test and rank communication paths other than normal watchface upload, with special focus on whether BLE-external access exists.

## Live tests run

### 1. ADB phone path

Command:

```powershell
.\platform-tools\adb.exe devices
```

Result:

- No Android device was connected or authorized.
- Phone-side extraction could not be tested live in this run.

Interpretation:

- ADB remains a good non-watch-direct research path, but it needs the phone connected and authorized.
- This path can collect official app files, cached/downloaded dials, btsnoop, and logcat artifacts. It does not directly access watch flash.

### 2. BLE discovery / read-only GATT

Commands:

```powershell
.\venv\Scripts\python.exe .\tools\ble_scanner.py
.\venv\Scripts\python.exe .\tools\test_d0ff_dump.py
.\venv\Scripts\python.exe .\tools\scan_gatt.py
```

Result:

- The watch was not found by the PC BLE scanner.
- Read-only `d0ff` dump could not be repeated live.

Interpretation:

- Most likely the watch is connected to the phone or not advertising.
- For PC BLE testing, phone Bluetooth must be off or the watch must be disconnected from its bonded phone.

Existing evidence from previous logs:

- `logs/d0ff_dump.txt` proves read-only `d0ff` descriptors were readable before:
  - `ffd2`: MAC-like data
  - `fff1`: firmware/device info bytes
  - `ffe0`: partition-map-like bytes
  - `fff3`: config/count value
  - `fff4`: partition descriptors
- `ffd1` is write-only and must not be used for exploration.

### 3. QCY / UTE API no-auth checks

Commands tested via PowerShell web requests:

- `https://api.watch.qcy.com/public/getFirmwareVersion?...`
- `https://www.ute-tech.com.cn/ci-yc/index.php/api/client/getBtVersionUpdate?...`
- `https://www.ute-tech.com.cn/ci-yc/index.php/api/client/getBtUIVersionUpdate?...`
- `https://www.ute-tech.com.cn/ci-yc/index.php/api/client/getWatchs`
- `https://www.ute-tech.com.cn/ci-yc/index.php/api/client/getWatchZips`

Result:

- QCY firmware endpoint responded HTTP 200 but application-level `401 Illegal access`.
- UTE endpoints responded HTTP 200 but returned `{"flag":-6,"msg":"Invalid content."}`.
- The local Python `qcy_api.py` script could not be run directly because the venv does not currently have `requests` installed.

Interpretation:

- The servers are alive, but no-auth parameter probes are not enough.
- Next API work should use APK-derived headers, official app token flow, or phone logcat/app storage artifacts rather than blind endpoint guessing.

### 4. Existing btsnoop parse

Command:

```powershell
.\venv\Scripts\python.exe -X utf8 .\tools\parse_btsnoop.py .\logs\btsnoop_hci.log
```

Observed useful traffic:

- Bind:
  - TX `33 02 01 ...`
  - RX `33 04 01`
- Time sync:
  - TX/RX `a3 ...`
- Dial capability:
  - TX `26 01`
  - RX `26 01 01 51 11 77 00 f0 01 18 01 00 10 00 00 02 01 00 00 00`
  - The response includes the known `240x280` screen dimensions as `f0 00` and `18 01`.
- Feature/capability-ish responses:
  - `AF AA`
  - `BE 01`
  - `BE 02`
  - `44 0F` -> `VP60`
- Firmware ID:
  - `a1` response includes `RH303LDV002985`
- Heartbeat:
  - Repeated `e5 11 ...`
- Several app action command families appear in the capture:
  - `3f`, `34fa`, `44fa`, `f7`, `c5`, `ab`, `c1`, `d1`

Interpretation:

- Passive official-app capture is confirmed as high-yield.
- This is the best way to discover more safe read/query commands without guessing blindly.

## External hardware research

Realtek's RTL87x3/RTL8773E documentation confirms that the platform supports debug/logging and physical debug paths:

- Realtek describes log mechanism, console, and SWD as primary debug methods for RTL87x3-family development, and notes that log UART, console UART, and SWD should be disabled before product delivery.
- The RTL8773E evaluation board guide lists an SWD interface, a UART download/log test interface, and normal/download mode wiring. It also notes that the EVB uses an FT232 USB-to-UART path for download/log debugging.

Sources:

- Realtek / RealMCU Debug Methods: https://docs.realmcu.com/sdk/rtl87x3e/common/en/latest/text/User_Manual/Platform/Debug_System/debug_methods.html
- Realtek / RealMCU RTL8773E EVB Guide: https://docs.realmcu.com/sdk/rtl87x3ep/common/en/latest/text/User_Manual/EVB_Guide/RTL8773EWE_EN.html

Interpretation:

- UART/SWD are real platform-level possibilities.
- They are not confirmed to be accessible on the retail QCY Watch GTS PCB.
- Retail firmware may disable them, pads may be absent, and opening the watch risks waterproofing and hardware damage.

## Current ranked conclusion

| Path | Tested now | Result | Status |
|---|---|---|---|
| ADB phone extraction | Yes | No phone connected | Needs phone |
| QCY/UTE API no-auth | Yes | Server reachable, auth/content blocked | Needs app token/header research |
| Read-only PC BLE/GATT | Yes | Watch not advertising/found | Needs phone BT off |
| Existing `d0ff` read-only evidence | Re-reviewed | Partition/info descriptors proven readable in previous log | Viable when watch is discoverable |
| Existing btsnoop parser | Yes | Useful UTE commands recovered | High-yield |
| uRPC/FAL over BLE | Re-reviewed | Still no working link-up evidence | Do not productize |
| UART/SWD/SPI physical | Web + firmware evidence | Platform supports it, retail access unknown | Sacrificial-watch research only |

## Next live test checklist

1. Connect and authorize Android phone over ADB.
2. Pull official app files/cache and btsnoop/logcat artifacts.
3. Turn phone Bluetooth off so the watch advertises to the PC.
4. Run read-only GATT snapshot:
   - `ble_scanner.py`
   - `scan_gatt.py`
   - `test_d0ff_dump.py`
5. Run only strict read-only UTE query snapshot:
   - bind
   - time sync
   - `26 01`
   - `44 0F`
   - optionally `AF AA`, `BE 01`, `BE 02`
6. Avoid all write/erase/reset paths:
   - no `d0ff/ffd1` writes
   - no FAL write/erase
   - no shell execution
   - no Goodix/DFU active writes

## Decision

Saati açmadan canlı bağlantı için BLE hala tek doğrulanmış doğrudan kanal. BLE dışında en iyi araştırma yollarımız telefon/ADB, cloud/API, btsnoop/logcat ve fiziksel UART/SWD/SPI hazırlığıdır. Bunlar doğrudan "watch command channel" değil; kanıt ve veri toplama kanallarıdır.
