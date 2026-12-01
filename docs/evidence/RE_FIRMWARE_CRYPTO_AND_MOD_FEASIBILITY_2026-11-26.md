# QCY Watch GTS (`WA22GTSA`) — Firmware Cryptographic & Modification Feasibility Audit

*Date: 2026-11-26 · Target: `research/firmware/firmware_downloaded.bin` (`RH303LDV002985`) · Method: Strictly read-only offline cryptographic & ARMv8-M disassembly verification (zero BLE, zero file mutation)*

---

## 1. Artifact Integrity Check

- **File:** `research/firmware/firmware_downloaded.bin`
- **Length:** `1,748,504` bytes
- **SHA-256:** `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D` (verified before and after inspection)

---

## 2. Complete 10-Subfile Manifest & Memory Map (Byte-Verified)

Parsing the RealSil pack v3 table (`offset 72..192`, enabled bits `3, 5, 6, 7, 8, 9, 10, 17, 18, 21`) together with the UTF-16LE manifest tail (`offset 1,741,812..1,748,504`) establishes the exact identity and flash load address of every component:

| Bit | Image ID | Flash Address | Record Size | Payload Entropy | Exact Manifest Filename |
|---:|---|---:|---:|---:|---|
| `3` | `0x2791` | `0x02055000` | `3,584 B` | `6.66` | `fsbl_bank0_MP-v2.0.323.fb8a7269_resign-68734abba9bf3a740b3942f74124024c.bin` |
| `5` | `0x2793` | `0x0209A000` | `1,276,380 B` | `6.45` | `app_MP-97bdb815fad2e839d8585e78031ae913.bin` |
| `6` | `0x2794` | `0x021E9000` | `54,224 B` | `7.09` | `dsp_sys_image_RTL8763EO_V1.0.1.25_MP_resign-263fa171424ed2ab2ed90a3043b36bfe.bin` |
| `7` | `0x2795` | `0x02209000` | `102,908 B` | `7.31` | `dsp_app_image_RTL8763EO_V1.0.1.25_MP_resign-0f51dbb7d32c01456cc98918482696b3.bin` |
| `8` | `0x2797` | `0x02269000` | `6,968 B` | `5.02` | `KW215_dsp_config_image_10-1.1.3.37-26685-RTL8763EWE_MP-ca88b6e139bf2ee7f12810a2b88f67a4.bin` |
| `9` | `0x2796` | `0x02273000` | `8,704 B` | `1.55` | `APP_Config_RH303LD-fd4e428b1d36abd72167dcc923446e2e.bin` |
| `10` | `0x2798` | `0x02275000` | `159,992 B` | `7.91` | `VPData_RH303LD-f22635fa1dba6dd2c3c7c50708ebf06a.bin` |
| `17` | `0x279C` | `0x02080000` | `51,776 B` | `6.96` | `sys_patch_bank0_MP-v2.0.395.e2832b34_resign-a7a55b43becfe930f6827123d713bce1.bin` |
| `18` | `0x279D` | `0x02057000` | `46,592 B` | `6.99` | `stack_patch_4m_bank0_MP-v2.0.246.92f7bdb7_resign-f5c1d86316c0d2e76a9faa7458a4ef36.bin` |
| `21` | `0x27A1` | `0x02006000` | `30,492 B` | `6.71` | `platform_ext_image_MP-v2.0.22.a25bdb1b_resign-95a7198d2fbbc4332c531f6e41412239.bin` |

*Corrections to earlier heuristic notes (`research/JOURNAL.md` Entry 014):*
- `0x2794` and `0x2795` are **DSP system and DSP application images** (`RTL8763EO`), not font/dial partitions.
- `0x2798` is **`VPData_RH303LD`** (Voice Prompt / Ringtone audio table starting with `0xAA55` magic at `sub+1536` and chained `(offset, length)` audio records), not an OTA staging area.
- `Bit 8` (`0x2797`) identifies the underlying OEM hardware board codename **`KW215`**, and `Bit 18` (`stack_patch_4m_bank0`) confirms a **4 MB flash** memory map (`0x02000000..0x02400000`).

---

## 3. Cryptographic Header & RSASSA-PSS Signature Proof (10/10 Subfiles)

This audit resolves the previously open `Auth/header` (`304 B`) and digest questions from `RE_REALSIL_BIT21_AUTH_SHA_2026-09-29.md`:

| Subfile Offset | Size | Field | Mathematical Verification (`10/10` Subfiles) |
|---:|---:|---|---|
| `0..511` | `512 B` | `MP Header` | Stripped before XIP flash placement (`sub[512]` maps to `Flash Address`) |
| `512..527` | `16 B` | `image_mac` | All `0xFF` on `10/10` subfiles |
| `528..783` | `256 B` | `image_signature` | **Big-endian RSA-2048 RSASSA-PSS signature** (`RFC 8017`, `SHA-256`, `MGF1-SHA256`, `0xBC` trailer) over **`SHA-256(sub[784:])`** — **verified `True` on `10/10` subfiles** |
| `784..815` | `32 B` | `image_hash` | **`SHA-256(sub[816:])`** — **verified `True` on `10/10` subfiles** |
| `816..827` | `12 B` | `T_IMG_CTRL_HEADER` | `[0..1]` LE16 `crc16`, `[2]` `ic_type=0x0B`, `[3]` `sec_version=0`, `[4..5]` LE16 `ctrl_flag`, `[6..7]` LE16 `image_id`, `[8..11]` LE32 `payload_len` |
| `928..1183` | `256 B` | `rsa_modulus_n` | Big-endian 2048-bit RSA modulus `N` (odd LSB `0xCD` on Key #1) |
| `1184..1187` | `4 B` | `rsa_exponent_e` | Big-endian `00 01 00 01` (`e = 65537`) |

### Key Hierarchy, `T_IMG_CTRL_HEADER`, & Encryption State
1. **Key #1 (`SHA256(N || e)[:8] = 38ca031dfe0e74a1`):** Signs all 7 boot/system/MCU/DSP/patch subfiles (`Bits 3, 5, 6, 7, 17, 18, 21`). The 6 `_resign` images use PSS salt length `222 B`; `Bit 5` (`app_MP`) uses `32 B`. Neither Key #1 nor Key #2 appears in any public Realtek SDK or open-source repository.
2. **Key #2 (`SHA256(N || e)[:8] = cf40e29e409cb802`):** Signs all 3 config/audio subfiles (`Bits 8, 9, 10`), all with PSS salt length `32 B`.
3. **Plaintext OTA Payload (`aesEncryptEnabled = false`) & `ctrl_flag`:** Live `D0FF/FFF3 = 0x0014` + `FFF1` (`0b 01 1d 00 51 01 00 f7 ...`) parsed via `com.realsil.sdk.dfu.model.DeviceInfo.parseX0014` (`icType=0x0B`, `specVersion=1`) sets `mode=0x1D` (`bufferCheckEnabled=true`, `aesEncryptEnabled=false`, `copyImageEnabled=true`, `leNormalModeSupported=true`), `maxBufferchecksize=0x0151` (`337`), `mtu=0x00F7` (`247`), and `dualBank=false` (`FFE1` empty). Every subfile carries `sec_version = 0` (`sub[819]`), and `Bit 5` (`app_MP`) has `ctrl_flag = 0x0101` (`xip=1`, `enc=0`, `integrity_check_en_in_boot=0`) — **unencrypted ARMv8-M Thumb-2 code**, directly disassemblable at XIP base `0x0209A000` (entry header base `0x0209A400`, initial SRAM `MSP = 0x00209800`, header magic `0x5A5A12A5` at `sub+864`).
4. **Critical OTP eFUSE Nuance (Proven vs. Unknowable Offline):** Realtek's SDK tools (`prepend_header.exe` / `MPPackTool`) populate RSA-2048 PSS signatures by default using SDK/ODM keys **even when the hardware OTP `Secure Boot Enable` eFUSE is unblown (`0`)**. While `10/10` subfiles in `firmware_downloaded.bin` carry valid RSASSA-PSS signatures, the combination of `sec_version = 0`, `integrity_check_en_in_boot = 0` on `app_MP`, and two distinct RSA public keys means **offline `.bin` analysis alone cannot prove whether retail `WA22GTSA` silicon enforces OTP eFUSE RSA public-key pinning**.

---

## 4. Confirmed Internal Architecture & Modification Feasibility (`app_MP` @ `0x0209A000`)

### 4.1 Verified Subsystems Inside `app_MP`
- **GUI Screen Registry (`0x021C23F0..0x021C2F10`):** **89 registered screens** (`32 B` structs: `u32 screen_id`, `u32 cfg_ptr`, and 6 Thumb lifecycle callbacks), navigated via **`gui_goto_screen(screenId)` at `0x020C63E0`** (`177` call sites across `app_MP`).
- **Compiled Game Subsystem:**
  - `uteModuleGameInit` (`0x020C0084`, called during boot init at `0x020AC6D8`) creates `"game"` (`0x020C0124`) in LittleFS and initializes RAM state at `0x00305C88`.
  - `uteModuleGameSaveHighScore` (`0x020C00AC`, called from game screen logic at `0x020EBF20`) writes a 4-byte BE high score into `"game/flyBird"` (`0x020C0110`).
  - Game menu and game screens are compiled at Screen IDs `0x45` (`69`), `0x46` (`70`), `0x48` (`72`, launched from app launcher `0x020CEEE8` / `0x020E619C`), and `0x49` (`73`).
- **GATT Battery Service (`0x180F` / `0x2A19`):** Attribute table at `0x021546CC`; read/CCCD callbacks at `0x0209CA10` and `0x0209CA76`.
- **Audio / DSP Recording & Ringtones:** `media_buffer_packet_record_init` (`0x021BDD3A`, xref `0x021220F0`), `dsp_ipc_record_eq_set` (`0x021BE188`, xref `0x0212FC14`), `notification_ringtone_start` (`0x021BDE8C`, xref `0x02124AE8`), `"systemparam/localringtone"` (`0x020C059C`), and `VPData_RH303LD` (`Bit 10`).
- **UART Console Strings:** `"root@BBPRO:/# "` (`0x021325C8`) and `"^^^ Welcome to Realtek BBPRO Terminal ^^^"` (`0x021C1FC8`).

### 4.2 Hard Engineering Verdict on Firmware Modification
1. **BLE / Wireless DFU (`D0FF` / `6287`): UNACCEPTABLE BRICK RISK ON A SINGLE DAILY-USE WATCH (REGARDLESS OF OTP eFUSE STATE).**
   - Across public CVEs (`CVE-2024-48290`, `CVE-2025-44531`, `CVE-2025-44559` — link-layer DoS only) and open-source Realtek tooling (`cyber-murmel/rtltool`, `atc1441/ATC_RTL_BLE_OEPL`, `d3nd3/toobur-veryfit-research`, Gadgetbridge, 4PDA), **zero projects have ever flashed custom firmware onto a Realtek `RTL8762x`/`RTL8763x` wearable via stock BLE DFU**; every custom firmware port required case teardown + `DL`→`GND` + 3.3V wired UART (`MPPGTool` / `rtltool`).
   - **Modifying `app_MP` (`1,246 KiB`):** 4 MB flash arithmetic (`340 KiB` `0x02000000..0x02055000` + `2,440 KiB` `0x02055000..0x022B7000` + `1,024 KiB` Online Watchface = `3,804 KiB`) leaves **`<= 292 KiB` total for `LittleFS + OTA_TMP` combined**. Because `1,246 KiB >> OTA_TMP` (`bank 3` queried via ROM `0x0000CAB9`/`0x0000CB0B` at `0x020A748C` & `0x020A752E`), `app_MP` **cannot** be safely staged in `OTA_TMP` via Silent OTA (`0x6287`) and instead forces Single-Bank Normal OTA (`dfu_switch_to_ota_mode @ 0x020A737A`), risking erasure/loss of active `app_MP` before validation.
   - **Modifying Small Subfiles (`<= OTA_TMP`, e.g. `APP_Config = 8 KiB`, `VPData = 155.7 KiB`) via Silent OTA (`0x6287`):** Chunks stage into `OTA_TMP` with `ctrl_flag.not_ready = 1` (`orr r1, r1, #0x80` @ `0x020A75D8`) before `dfu_check_checksum` (`0x020A6C82` → `0x020406E8`). If `0x020406E8` enforces RSA key pinning (`eFUSE = 1`), `OTA_TMP` is rejected with zero gain; if `eFUSE = 0` and a modified subfile is accepted, `FSBL` overwrites active flash on reboot with **no Bank 1 fallback**. Unlike pure-BLE `RTL8762C/D` (Bee2, which has a Mask ROM BLE OTA service), Dual-Mode **`RTL8763E` (BBPro2) has NO standalone BLE GATT DFU stack in Mask ROM or `FSBL`** — any post-copy boot crash before `app_MP` starts BLE causes a **wireless hard-brick** requiring physical case opening and UART `MPPGTool` (RD Mode) or SPI NOR recovery.
2. **Hardware Flash / Donor PCB Path: REQUIRES SACRIFICIAL UNIT + WIRED UART (`MPPGTool` / `rtltool`).**
   Any binary-patching or OTP eFUSE verification experiment must use a dedicated, opened sacrificial `WA22GTSA` wired to 3.3V UART (`TX`/`RX`/`GND` + `DL` strap / `root@BBPRO:/#`) and/or SPI NOR backup, never a single daily-use watch.
3. **Zero-Risk Immediate Path (No Firmware Flash):**
   All host-driven capabilities (custom RLE `Type 49` depth watchfaces, dynamic phone-pushed notifications/navigation cards via `0xC5`, media/AVRCP `0x3A`/`D1`, health/sleep sync, and settings control) can continue expanding safely through **SOLIS** (`com.solis.solis_gts`) and the `.bin` watchface compiler without touching DFU.

---

## 5. Non-DFU Partial-System Surface & Undocumented UTE BLE Table (`0x02155B9C`)

To determine whether *part* of the watch can be modified over BLE without touching RSA-signed DFU subfiles, the complete `33F1` UTE BLE opcode dispatch table at `0x02155B9C..0x02155D5C` (`56` entries × `8 B`) and custom watchface `Screen 25` (`0x020E358C..0x020E3676`) were disassembled:

- **51 Active `33F1` Opcodes vs 5 Stubs (`bx lr`):**
  - *Stubs (`0x4770`):* `0xAA`, `0xD8`, `0xD4`, `0x50`, `0xF6`.
  - *Active:* `0xA0..0xA3, 0xA8, 0xA9, 0xAB, 0xAD..0xAF, 0xB1, 0xB2, 0xBB, 0xBE, 0xC1, 0xC4..0xC8, 0xCB, 0xD1..0xD3, 0xD7, 0xDB, 0xE5, 0xE7, 0xE8, 0xF2, 0xF7, 0xFD, 0xFE, 0x24, 0x26, 0x27, 0x29, 0x30, 0x31, 0x33, 0x34, 0x37, 0x38, 0x3A, 0x3B, 0x3F, 0x44..0x46, 0x52, 0x9F`.
- **Undocumented Remote Screen Launcher (`0x9F` @ `0x020B6D5E`):**
  - Exact instructions: `ldrb r0, [r0, #1]; b.w #0x20c63e0` (`gui_goto_screen(packet[1])`).
  - Directly switches the watch UI to any registered `screen_id` (`89` screens in `0x021C23F0..0x021C2F10`) without authentication. *Safety rule: never send unmapped `screen_id` values without disassembling the target screen's `init` callback first to avoid factory/test routines.*
- **Guarded Raw Flash Opcode (`0xF2` @ `0x020B6D64`):**
  - Wraps NOR flash read/write/erase (`0x2108958 / 0x210896C / 0x2108980`) targeting `0x02401000`, but enforces `cmp.w r1, #0x02400000; blo return` (`0x020B3F6C`). The internal 4 MB flash (`0x02000000..0x023FFFFF`) is completely write-protected against `0xF2`.
- **Writable Non-Signed Runtime Storage (`LittleFS` & Online Dial Slot):**
  - Custom `.bin` online watchface (`<= 1 MiB` via `26 02` / `0x27`, verified by IEEE CRC32 only — no RSA). Disassembly of `Screen 25` (`0x020E35EC..0x020E3670`) confirms custom watchfaces do **not** implement per-widget touch hitboxes (long-press jumps to dial selector `Screen 6`, or `0x45` when screen-locked).
  - LittleFS `systemparam/*` records exposed via UTE commands: `99` contacts (`37 FB`), `8 × 120 B` quick SMS replies (`0x46` @ `0x020C0B30`), `5` labeled alarms (`0x51`), sport list/goals (`0xFD` / `0x3F`), weather (`0xCB`), and notifications (`0xC5`).
