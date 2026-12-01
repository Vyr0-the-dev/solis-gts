# QCY Watch GTS (WA22GTSA) — Hardware & BLE Protocol Reference

*Single source of truth · Consolidated & live-verified: 2026-11-22*

---

## 1. Confirmed Hardware & Firmware Identity

| Property | Confirmed Value | Evidence |
|---|---|---|
| **Model** | QCY Watch GTS (`WA22GTSA`, catalog model `35572`) | APK routing, live GATT `2A00` |
| **BLE Name / MAC** | `QCY Watch GTS-2810` / `78:02:B7:E1:28:10` | Live BLE scan & GATT |
| **SoC / CPU** | Realtek **RTL8763E** (`BB2`, `icType=0x0B`), Real-M300 (**ARMv8-M Mainline @ 100 MHz, no FPU, no TrustZone**) | Realtek part table + `D0FF/FFF1` + firmware XIP analysis |
| **Display** | `240 × 280` pixels, raw big-endian RGB565 | Live `26 01` + 110 official dials |
| **Firmware Version** | `RH303LDV002985` (build `2023/02/06`) | Live `A1` + `D0FF/FFE0` |
| **Firmware Artifact** | `research/firmware/firmware_downloaded.bin` (1,748,504 B, RealSil pack v3, 10 subfiles) | SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D` |
| **SDK / Protocol** | **UTE / Yucheng** (`55FF`/`56FF`, `33F1/33F2`, `34F1/34F2`) | Live GATT + APK `com.yc.pedometer` |
| **uRPC / FAL over BLE** | **NOT present / NOT reachable** | GATT service `0800/0813/0814` absent in all live scans; belongs to model family `0xC000` |
| **Screen Timeout** | **Clamped to ~22–25 s** | Live verified: `A9` `offScreenTime` writes are acknowledged but do not bypass the hardware/firmware clamp |
| **Screen Readback** | **None** | APK has zero framebuffer/screenshot commands; `0x27` is strictly phone→watch |

---

## 2. Live GATT Surface (10 Services)

| Service UUID | Characteristic | Properties | Role |
|---|---|---|---|
| `00001800` | `2A00`, `2A04` | Read | Device Name (`QCY Watch GTS-2810`); PPCP `2A04` is all-zero (`00..00`) — Android/Flutter must request `CONNECTION_PRIORITY_HIGH` explicitly |
| `0000180F` | `2A19` | Read, Notify | **Unreliable / fake Battery** (constantly reports `0x64` = 100%) |
| `000055FF` | `33F1` | **Write (WithResponse)**, **Read** | UTE control TX + **20-byte feature bitmap** (`functionList1..7`) on Read |
| `000055FF` | `33F2` | Notify | UTE control RX & `26 03 04` 4 KiB sector ACKs |
| `000056FF` | `34F1` | **WriteWithoutResponse**, **Read** | UTE BLE5 bulk data TX (`0x27`) + **20-byte BLE5 info** (`[0..1]` BE u16 `maxCommunicationLength`) on Read |
| `000056FF` | `34F2` | Notify | UTE BLE5 RX & `26 03 00` finish status |
| `000060FF` / `61FF` | `6001/6002`, `6101/6102` | Read, Write/WNR, Notify | Secondary UTE BLE5 mirror channels (`6001`/`6101` return identical 20 B `00 f4 ... 04 00` = `244` B as `34F1`) |
| `0000D0FF` | `FFD1` | WriteWithoutResponse | **DANGEROUS RealSil DFU control — NEVER WRITE** |
| `0000D0FF` | `FFD2`, `FFF1`, `FFE0`, `FFE1`, `FFF3`, `FFF4` | Read | Dual BLE/BT3 MAC (`78:02:B7:E1:28:10` × 2), OTA info (`icType=0x0B`, `secVer=0x1D`, `mode=0x51`, `MTU=247`), 10 active image versions, empty inactive bank (`FFE1`=0 B → **single-bank OTA**), `FFF3=0x0014`, 9 partition limits |
| `00006287` | `6387`, `6487` | WNR / Write+Notify | **DANGEROUS RealSil Silent-Mode DFU OTA (`OTA_SERVICE_RK_SLIENT_MODE_UUID`) — NEVER WRITE** |
| `000002FD` | `FD03`, `FD04` | Write/WNR, Notify | Realtek RTL8763E Vendor Transmit GATT service (same Realtek base UUID `-3c17-d293-8e48-14fe2e4da212`) — avoid unverified writes |

### BLE Advertising & Android Discovery
- **Advertised Service UUIDs:** `00005536-0000-1000-8000-00805f9b34fb` and `00002222-0000-1000-8000-00805f9b34fb`.
- **Manufacturer Data (`0x521C`):** `8a f4 02 12 02 78 b7 10 28 e1` (last 6 bytes encode the watch MAC `78:02:B7:E1:28:10` word-swapped).
- **Android Throughput Note:** Because `1800/2A04` PPCP is `00 00 00 00 00 00 00 00`, Flutter/Android clients must explicitly call `requestConnectionPriority(CONNECTION_PRIORITY_HIGH)` and request `MTU >= 247`.

### Live Feature & Link Reads (Zero Writes, No Bind Required)

- **Negotiated ATT MTU:** `247` bytes.
- **GATT Read `56FF/34F1`:** `00 f4 00 ... 04 00` → bytes `[0..1]` = **Big-Endian u16 `0x00F4` = `244` bytes** (`maxCommunicationLength`, giving `244 - 3 = 241` bytes per `0x27` chunk).
- **GATT Read `55FF/33F1`:** `08 0a 64 2a 21 24 39 47 75 6b ff fe d9 21 00 5f 78 5b a1 cc` → APK `functionList1..7` (`0x5BA1CC`, `0x005F78`, `0xFED921`, `0x756BFF`, `0x243947`, `0x642A21`, `0x080A`, plus `list8=0x000400` from `34F1`).
- **Confirmed Active Capabilities from `33F1` Bitmap:**
  - 7-day weather & city push (`CB`: `list1 & 0x2000`, `list6 & 0x800`)
  - Song metadata push & music playback/volume control (`D1`: `list5 & 0x1000`, `list5 & 0x01`)
  - SpO2 (`0x34`: `list5 & 0x40`), Stress/Mood/Fatigue (`list6 & 0x20`), 24h & Min/Max HR alerts (`list4 & 0x800`), Multi-sport (`list3 & 0x01`)
  - Find-Phone (`D1`: `list2 & 0x20`), Camera shutter (`C4`), Quick SMS reply (`0x46`: `list6 & 0x200`), SOS contacts (`0x37`: `list7 & 0x02`), BT 3.0 Dual-Mode Calling (`0x38`: `list6 & 0x40000`), Unicode text/notification push (`list1 & 0x04`, `list6 & 0x400000`), Language query/switch (`AF`: `list3 & 0x20`)
  - **Notable OFF bit:** `list2 & 0x01` (`isSupportNewParameterSettingsFunction`) = `OFF`.

---

## 3. Verified Read-Only Control Commands (`33F1` / `34F1` → `33F2` Notify)

All **ten** commands below work **without prior bind (`33 01`/`33 02`)** and perform zero state mutation. Use `>= 200 ms` spacing (`450 ms` recommended).

| Command (Hex) | TX Channel | Response (`33F2`) | Decoded Meaning |
|---|---|---|---|
| `A1` | `33F1` (WWR) | `A1` + ASCII string (15 B) | Firmware version (`RH303LDV002985`) |
| `A2` | `33F1` (WWR) | `A2 <pct:u8>` (2 B) | **Real battery percentage** (`Math.min(b[1], 100)`). Live confirmed: `A2 23` = **35%** matching watch UI while `2A19` lied with 100%. |
| `26 01` | `33F1` (WWR) | 20 B (`26 01 <dialId:BE32> <w:BE16> <h:BE16> <screenType:u8> <maxSize:BE32> <compat:u8> <slots:u8> <tail:3B>`) | Online dial config: `240×280`, `screenType=1`, `maxDialDataSize=1,048,576` (1 MiB), `compatLevel=2`, `watchFaceCount=1`. **`dialId` equals header `sn_no` (LE32).** |
| `26 05 <slot>` | `33F1` (WWR) | `26 05 <slot:u8> <dialId:BE32>` (7 B) | Query dial ID stored in slot `0` (`0xFFFFFFFF` = empty). Only slot `0` holds an online dial (`watchFaceCount=1`). |
| `AF AA` | `33F1` (WWR) | 20 B (`af aa <langId> ... <supportedMask:5B>`) | Current watch language ID (live: `0x02`) + supported language bitmask (`80 00 e4 f3 ff`). |
| `BE 01` | `33F1` (WWR) | 20 B (`be 01 <mask...>`) | Supported quick-switch features mask (live: `9a 60 ...`). |
| `BE 02` | `33F1` (WWR) | 20 B (`be 02 <status...>`) | Live ON/OFF state of quick switches (live: `62 40 ...`). |
| `DB AA` | `33F1` (WWR) | 20 B (`db aa <mask...>`) | Live notification push display bitmask (live: `00 ... 01 ff ff ff`). |
| `34 AA` | `33F1` (WWR) | 3 B (`34 aa <status>`) | SpO2 measurement status (live: `0xFF` idle). |
| `37 AA` | `34F1` (WNR) | 3 B (`37 aa <count>`) | Stored emergency SOS contacts count (live: `0x01`). |

*Note:* Source-derived getters `AA`, `DE FA`, `EE AA`, `F1 FA`, `F9 AA`, `FD 66 AA`, `FD 77 AA`, `BD AA`, `24 01`, and `51 AA` return no reply without an app session / are unsupported on `RH303LDV002985`.

---

## 4. Production Watchface Upload Protocol (`cli/winrt-ble/WinRtOnlineDial`)

Watchface upload is **write-only** (no readback) and uses the verified split-channel path:

1. **Control (`33F1`, WriteWithResponse):** Official sequence (`bind` → `time sync` → `26 01` → `d1 0c` exchanges → single `26 02` trigger).
2. **Bulk Data (`34F1`, WriteWithoutResponse):** `0x27 <section:BE16> <payload ≤ 241 B>`, pipelined depth 4, flushing/waiting for `26 03 04` ACK on `33F2` at every rising `cumulativePayload / 4096` boundary.
3. **Finish (`33F1` / `34F2`):** Single `26 03 00` finish/apply command, no retries, followed by a read-only reconnect verification.
4. **Measured Throughput:** `21.2–21.7 KiB/s` (~21 s for a 460 KB dial, ~49 s for 1.0 MB Blue Dial — ~2× faster than the official Android app's 68–100 s).

---

## 5. Prohibited & High-Risk Commands

| Command | Channel | Risk / Rule |
|---|---|---|
| `0x02` | `D0FF/FFD1` | **FACTORY RESET** — NEVER send |
| `0x11` | `D0FF/FFD1` | **DISCONNECT / KICK** — NEVER send |
| `26 02` | `33F1` | Online-dial upload start — **only** via `cli/winrt-ble/WinRtOnlineDial` with explicit `--confirm` per run, no retries, and post-run read-only verification |
| `26 06 <slot>` | `33F1` | Slot setter — mutates active dial |
| `33 01` / `33 02` | `33F1` | Clear/set account bind — avoid in read-only tools |
| Any DFU / `D0FF/FFD1` or `6287/6387/6487` write | `D0FF`, `6287` | **CRITICAL bricking risk** — `6287` is RealSil Silent-Mode DFU OTA (`OTA_SERVICE_RK_SLIENT_MODE_UUID`), watch is single-bank OTA (`FFE1`=0 B), and digest/signature is verified watch-side (`CMD_CHECK_IMAGE 0x0610`) |

### PC BLE Discovery Note
The watch only advertises BLE when disconnected from its bonded phone. Turn phone Bluetooth **off** (or disconnect the QCY app) and wake the watch before scanning from Windows.
