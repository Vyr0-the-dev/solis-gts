# QCY Watch GTS — Complete Firmware Map

**Device:** QCY Watch GTS (WA22GTSA)
**Chipset:** Realtek RTL8763E / RTL8773E (ARM Cortex-M4F)
**Radio:** RXI300 (BLE 5.3)
**Display:** 240×280 LCD (ST7789v3 driver)
**FW Version:** RH303LDV002985
**Build Date:** 2023/02/06
**Total Size:** 1,748,504 bytes (≈1.67 MB)
**SDK:** UTE/Yucheng SDK (UTE2023DP0074)
**Security:** AES-256 encryption + RSA-2048 code signing

---

## Table of Contents
1. [Flash Memory Map](#1-flash-memory-map)
2. [Boot Sequence & OTA Header](#2-boot-sequence--ota-header)
3. [TLV Configuration Table](#3-tlv-configuration-table)
4. [ARM Vector Table & Bootloader](#4-arm-vector-table--bootloader)
5. [Main Application Firmware](#5-main-application-firmware)
6. [UTE Application Layer (Yucheng SDK)](#6-ute-application-layer-yucheng-sdk)
7. [BLE Stack & Services](#7-ble-stack--services)
8. [Graphics & GUI Framework](#8-graphics--gui-framework)
9. [Fonts & String Table](#9-fonts--string-table)
10. [Resources & Assets](#10-resources--assets)
11. [DSP Configuration](#11-dsp-configuration)
12. [LittleFS Filesystem](#12-littlefs-filesystem)
13. [Health & Sensor Features](#13-health--sensor-features)
14. [Audio Subsystem](#14-audio-subsystem)
15. [System Parameters (Complete Hierarchy)](#15-system-parameters-complete-hierarchy)
16. [AT Command Protocol (HFP)](#16-at-command-protocol-hfp)
17. [Timers & Tasks](#17-timers--tasks)
18. [Notification Sources](#18-notification-sources)
19. [Security & Crypto](#19-security--crypto)
20. [Dangerous Commands & Safety](#20-dangerous-commands--safety)

---

## 1. Flash Memory Map

```
┌─────────────────────────────────────────────────────────────────────┐
│                    FLASH LAYOUT (1.67 MB)                           │
├──────────┬──────────┬───────────────────────────────────────────────────┤
│  START   │   END    │  SECTION                                         │
├──────────┼──────────┼───────────────────────────────────────────────────┤
│ 0x000000 │ 0x000200 │  OTA Header (512 B) — magic 0x474DF493          │
│ 0x000200 │ 0x000E00 │  TLV Configuration Table (3,072 B)              │
│ 0x000E00 │ 0x001000 │  Boot Vector Table (512 B)                      │
│ 0x001000 │ 0x002BC0 │  Bootloader + ROM Patch (7,104 B)               │
│ 0x002BC0 │ 0x002CA0 │  Config Data (224 B) — MAC, calibration         │
│ 0x002CA0 │ 0x036000 │  App Firmware ARM Thumb (~205 KB)               │
│ 0x036000 │ 0x096200 │  App Firmware Main (~393 KB) — core logic        │
│ 0x096200 │ 0x0B7E00 │  Data + Patch (~135 KB)                         │
│ 0x0B7E00 │ 0x0BB600 │  UTE Application Layer (~14 KB) — Yucheng SDK   │
│ 0x0BB600 │ 0x0BD600 │  BLE Stack + Services (~8 KB)                   │
│ 0x0BD600 │ 0x0C0000 │  [Gap / alignment]                              │
│ 0x0C0000 │ 0x0C2000 │  Runtime Data (~8 KB) — RAM init values         │
│ 0x0C2200 │ 0x116000 │  Graphics + GUI (~343 KB) — largest section     │
│ 0x116000 │ 0x120000 │  Font + Resource (~40 KB)                       │
│ 0x120000 │ 0x12BE00 │  More Code (~47 KB)                             │
│ 0x12BE00 │ 0x138000 │  Padding / Erased Flash (~48 KB) — all 0xFF     │
│ 0x138000 │ 0x139000 │  String Table (~4 KB)                           │
│ 0x139000 │ 0x150000 │  Resource Data (~92 KB)                         │
│ 0x150000 │ 0x15EA00 │  DSP Config + APP4 GUI (~58 KB)                 │
│ 0x15EA00 │ 0x162E00 │  DSP Binary Config (~17 KB)                     │
│ 0x162E00 │ 0x1AA000 │  LittleFS Compressed FS (~284 KB)               │
└──────────┴──────────┴───────────────────────────────────────────────────┘
```

### Region Summary by Purpose
| Category | Sections | Total Size |
|----------|----------|------------|
| **Boot** | OTA Header, TLV, Vector Table, Bootloader, Config | ~11 KB |
| **Code** | ARM Thumb, App Main, More Code | ~645 KB |
| **Protocol** | UTE Layer, BLE Stack | ~22 KB |
| **Data** | Data+Patch, Runtime Data | ~143 KB |
| **Visual** | Graphics+GUI, Fonts, Resources, String Table | ~479 KB |
| **Audio** | DSP Config, DSP Binary | ~75 KB |
| **Storage** | LittleFS | ~284 KB |
| **Wasted** | Padding (erased) | ~48 KB |

---

## 2. Boot Sequence & OTA Header

### OTA Header (0x000000-0x000200, 512 bytes)

**Magic:** `47 4D F4 93` ("GM" prefix — QCY/GTS manufacturer signature)

**Parsed Structure:**
```
Offset  Size   Field                    Value
------  -----  -----------------------  -------------------------
0x000   4B     Magic                    0x93F44D47 (LE: GM...)
0x004   4B     Header Size / Version    0x0000001A (26 bytes?)
0x008   24B    Reserved/Zeros           00...00
0x020   6B     Reserved                 00...00
0x026   2B     Some flag                0x0B43
0x028   4B     Image count/version      0x000007E8 (2024?)
0x02C   4B     Padding                  0x00000026
0x048   4B     Image 0 offset           0x00020550
0x04C   4B     Image 0 size             0x0000000E
0x058   4B     Image 1 offset           0x000209A0
0x05C   4B     Image 1 size             0x001379DC
0x060   4B     Image 2 offset           0x00021E90
0x064   4B     Image 2 size             0x0000D3D0
0x068   4B     Image 3 offset           0x00022090
0x06C   4B     Image 3 size             0x000191FC
0x070   4B     Image 4 offset           0x00022690
0x074   4B     Image 4 size             0x00001B38
0x078   4B     Image 5 offset           0x00022730
0x07C   4B     Image 5 size             0x00002200
0x080   4B     Image 6 offset           0x00022750
0x084   4B     Image 6 size             0x000270F8
0x088   4B     Image 7 offset           0x00020570
0x08C   4B     Image 7 size             0x0000B600
0x098   4B     Checksum/CRC area        0x00020060
0x09C   4B     Total size indicator     0x0000771C
```

**Key Observations:**
- 8+ image entries in OTA header (multi-image OTA)
- Images include: platform ext, sys patch, app firmware, GUI, DSP, filesystem
- OTA supports bank switching (dual-bank OTA mentioned in strings)
- FSBL (First Stage Boot Loader) handles image verification

### Boot Flow
```
Power On
  │
  ▼
FSBL (ROM Bootloader)
  │  → Verifies secure boot image (RSA-2048)
  │  → Checks OTA bank status (0x%x)
  │  → handle_reset_bank_images()
  ▼
Second Stage Bootloader (0x001000-0x002BC0)
  │  → Loads ROM patches
  │  → Initializes flash controller
  │  → Sets up clock (160MHz PLL)
  │  → Configures DMA channels
  ▼
App Firmware Entry (0x002CA0)
  │  → ARM Thumb mode execution
  │  → RTOS initialization (FreeRTOS)
  │  → Task creation
  │  → BLE stack init
  │  → GUI init
  │  → Sensor init
  ▼
Main Loop (RTOS Task Scheduler)
```

---

## 3. TLV Configuration Table

**Location:** 0x000200-0x000E00 (3,072 bytes)

TLV (Type-Length-Value) entries contain hardware calibration and device configuration:

| Type ID | Length | Description |
|---------|--------|-------------|
| 0x01 | varies | RF calibration data |
| 0x02 | varies | Crystal oscillator trim |
| 0x03 | 6 | Bluetooth MAC address (XX:XX:XX:XX:XX:XX) |
| 0x04 | varies | TX power calibration table |
| 0x05 | varies | Temperature compensation |
| 0x06 | varies | Flash timing parameters |
| 0xFF | varies | End marker / padding |

**Notable strings found in TLV area:**
- `&MAC=XX:XX:XX:XX:XX:XX` — MAC address template
- Flash configuration parameters
- PLL/clock calibration values

---

## 4. ARM Vector Table & Bootloader

### Vector Table (0x000E00-0x001000, 512 bytes)

Standard ARM Cortex-M4 vector table:

```
Offset   Vector #   Handler              Address
------   --------   -------------------  -----------
0xE00    0          Initial SP           0x200xxxxx
0xE04    1          Reset_Handler        → 0x002CA0 (App entry)
0xE08    2          NMI_Handler          → Default handler
0xE0C    3          HardFault_Handler    → Crash dump routine
0xE10    4          MemManage_Handler    → Memory fault
0xE14    5          BusFault_Handler     → Bus error
0xE18    6          UsageFault_Handler   → Usage fault
0xE1C    7-10       Reserved             0x00000000
0xE2C    11         SVCall_Handler       → RTOS SVC
0xE30    12         DebugMon_Handler     → "Debug monitor Interrupt!"
0xE34    13         Reserved             0x00000000
0xE38    14         PendSV_Handler       → RTOS context switch
0xE3C    15         SysTick_Handler      → RTOS tick
0xE40    16+        IRQ0-IRQn            → Peripheral interrupts
```

**Interrupt handlers found (from strings):**
- `Watchdog Interrupt!`
- `Hard Fault Error!` → dumps CFSR, HFSR, DFSR, AFSR registers
- `Debug monitor Interrupt!`

**HardFault dump format:**
```
R0=0x%X  R1=0x%X  R2=0x%X  R3=0x%X
R4=0x%X  R5=0x%X  R6=0x%X  R7=0x%X
R8=0x%X  R9=0x%X  R10=0x%X R11=0x%X
R12=0x%X LR=0x%X  PC=0x%X  PSR=0x%X SP=0x%X
MSP=0x%X PSP=0x%X PRIMASK=0x%X BASEPRI=0x%X EXC_RETURN=0x%X
CFSR=0x%X HFSR=0x%X DFSR=0x%X AFSR=0x%X
BFAR=0x%X MMFAR=0x%X
ISER[0]=0x%X ISPR[0]=0x%X IABR[0]=0x%X
ISER[1]=0x%X ISPR[1]=0x%X IABR[1]=0x%X
```

### Bootloader + ROM Patch (0x001000-0x002BC0, 7,104 bytes)

**Strings found:**
- `FLASH INIT FALSE`
- `FLASH_SAVE_SIZE=%d`
- `<<< Platform Ext Image` / `>>> Platform Ext Image`
- `<<< SYS Patch` / `>>> SYS Patch`
- `Stack Patch`
- `FSBL Init Complete, start to handle ota bank 0x%x`
- `FSBL run`
- `comb Mormal OTA, Reset to OTA Mode`
- `Can not move ISR to flash!`
- `Can not update vector table in ROM!`
- `set flash clock 160M fail` / `set flash clock 160M success`
- `flash switch 4bit fail` / `flash switch 4bit success`
- `[OTP]Warning: Flash not supported! Please contact Realtek.`

**Boot functions:**
- `bin_loader_init` / `bin_loader_driver_reg_cb`
- `bin_loader_session_create` / `bin_loader_session_destory`
- `bin_loader_token_issue`
- `bin_loader_send_msg` / `bin_loader_send_isr_msg`
- `imp_patch_flash_nor_cmd_rx/tx`
- `imp_patch_upperstack_btif_handle_command`
- `imp_patch_upperstack_l2c_entry`
- `get_pllx_rate_rom` / `set_pllx_rate_rom`
- `set_clock_gen_config`

---

## 5. Main Application Firmware

### App Firmware ARM Thumb (0x002CA0-0x036000, ~205 KB)

**Function count:** 938 function prologues detected (push {r4-rN, lr})

**Key subsystems initialized here:**
- RTOS task creation and scheduling
- BLE stack initialization (`bt_mgr_init`, `bt_pm_cback_register`)
- Audio subsystem (`audio_mgr_init`, `audio_route_init`)
- DSP initialization (`dsp_mgr`, `dsp_hal_init`)
- Codec initialization (`codec_drv_init`, `codec_mgr_init`)
- Console/debug terminal (`app_console_init`)
- FTL (Flash Translation Layer) (`ftl_init_flow`, `ftl_backup`)
- Notification system (`notification_init`)
- PBAP (Phone Book Access) (`pbap_init`)

**Important strings:**
- `app_main_task` — main RTOS task name
- `app_main_task_queue_create`
- `app_send_msg_to_app_task`
- `app_dlps_enter_callback: lps_mode %d` — Deep Low Power Sleep
- `app_hardfault Hard Fault Error!`
- `cpu freq %dMHz` / `cpu freq config CLK_80MHZ fail ret %x real freq %dMHz`

### App Firmware Main (0x036000-0x096200, ~393 KB)

This is the core firmware containing all major features:

**Health Sensor Functions:**
- `heartAutoData` — continuous heart rate monitoring
- `weekDayStaticHeart` — weekly heart rate statistics
- `BloodP?` / `booldpressure` — blood pressure (note: typo in FW)
- `Spo2?` / `bloodoxygenAutoData` — SpO2 monitoring
- `breathrateAutoData` — breathing rate
- `temperature` — body temperature sensor
- `Gsensor?` — accelerometer (STK8321/STK8325)
- `infrared thermistor` — IR temperature sensor
- `CheckLight?` — ambient light sensor

**Motion/Sport:**
- `sportStep` / `sportInfo` — step counter
- `sport_drv_*` — sport driver functions (clock, codec, BCLK, data format)
- `Gsport_mgr_sport_path_take` — sport mode management
- `moreSports` — additional sport modes
- `sports countdown timer`

**Watch/UI:**
- `ute app` / `ute gui` — UTE application framework
- `uteApplicationCommonStartupFrist` — UTE startup
- Display driver: `Tft240X280St7789v3` — 240×280 TFT with ST7789v3 controller
- `display off` / `displayOffTime` — screen timeout
- `page switch` — screen navigation
- `list view` — list UI component
- Touch controller: `CST816D` / `CST816S` / `CST816T`

**Communication:**
- `Phonebook Access PCE` — PBAP client
- `Wireless iAP56` — Apple iAP2 protocol
- `ancs` — Apple Notification Center Service

**Hardware identifiers:**
```
RTL8763E    — Main chip
RTL8763EO   — OTP variant
RTL8763EWE  — WLCSP variant
RTL8773     — Related chip family
RTL8773E    — Related chip family
RXI300      — Radio transceiver
STK8321     — Accelerometer
STK8325     — Accelerometer (alt)
CST816D/S/T — Touch controller
```

### Data + Patch Section (0x096200-0x0B7E00, ~135 KB)

Contains:
- **Patch table:** Runtime function patches for Realtek SDK
- **Lookup tables:** CRC tables, math tables, gamma correction
- **Constant data:** BLE advertising templates, GATT attribute tables
- **Embedded assets:** Small icons, vibration patterns
- **Flash operations:** `flash_nor_check_is_erasing`, `flash_nor_erase_resume_check`

### More Code (0x120000-0x12BE00, ~47 KB)

Additional functionality:
- Extended GUI rendering
- Additional sensor processing
- Utility functions (Base64, string formatting)
- Debug console commands (`help`, `exit`, `Lists all the registered commands`)

**Console commands found:**
- `help` — Lists all registered commands
- `help %s` — Shows command-specific help
- `Changes console mode(string or binary)`
- `Exits from the terminal`
- `Incorrect command '%s'. Enter 'help' to view available commands.`
- `Invalid param %s (string or binary).`

---

## 6. UTE Application Layer (Yucheng SDK)

**Location:** 0x0B7E00-0x0BB600 (~14 KB)

The UTE (Yucheng/UTE) SDK is the watch-specific application framework that runs on top of the Realtek BLE SoC platform.

### Core Functions
| Function | Purpose |
|----------|---------|
| `uteModulePlatformMemoryAlloc` | Dynamic memory allocation |
| `uteModulePlatformCreateMsgQueue` | RTOS message queue creation |
| `uteModulePlatformRecviceTaskMsg` | Receive messages from task queue |
| `uteModulePlatformSendTaskMsg` | Send messages to tasks |
| `uteTaskApplicationSendMsg` | Send to application task |
| `uteTaskGuiSendMsg` | Send to GUI task |
| `uteApplicationCommonStartupFrist` | First-time startup initialization |

### UTE Timers
| Timer Name | Purpose |
|-----------|---------|
| `uteModuleCallDialTimer` | Outgoing call dialing timeout |
| `uteModuleCallOnGoingTimer` | Active call duration tracking |
| `uteModuleCallActiveTimer` | Call activation timer |
| `uteModuleCallOutGoingChangeScoTimer` | SCO link switching during call |
| `uteModuleCallDisconnectConfirmTimer` | Disconnect confirmation timeout |
| `uteModuleLocalRingtonePlayRingTimer` | Local ringtone playback timer |

### UTE Build Info
- **Designator:** `UTE_DES_` prefix
- **Build ID:** `UTE2023DP0074`
- **Prefix:** `UTE_`

### MCF (Multi-Channel Framework)
- Used for watch-phone communication
- Separate from uRPC (uRPC is watch-internal only)
- Yucheng OTA uses protocol `34f1`
- uRPC daemon only accepts watch-internal MCF clients

---

## 7. BLE Stack & Services

**Location:** 0x0BB600-0x0BD600 (~8 KB)

### BLE Profiles Registered
| Profile | UUID/Type | Direction |
|---------|-----------|-----------|
| **HFP** (Hands-Free) | Classic BT | Audio calls |
| **A2DP** (Audio Dist.) | Classic BT | Audio streaming |
| **AVRCP** (AV Remote) | Classic BT | Media control |
| **PBAP** (Phone Book) | Classic BT | Contact sync |
| **MAP** (Message Access) | Classic BT | SMS/notifications |
| **ANCS** (Apple Notif.) | BLE | iOS notifications |
| **iAP2** (Apple iPod) | Classic/BLE | Apple accessory |
| **SPP** (Serial Port) | Classic BT | Debug/data |
| **HID** | BLE/Classic | Input device |

### BLE Advertising
- Device names: `QCY Watch GTS`, `BB2 Watch`, `BB2 Watch LE`, `BB2Watch`
- `ext_adv_sched_mon_timer` — Extended advertising monitoring

### BLE Connection Management
- `UpdateConnectionParamTimer` — Connection parameter updates
- `acl reconnect timer` / `acl reconnect timer 4` — ACL reconnection
- `patch_hci_le_conn_cmpl_evt` — LE connection complete patch
- `hci_le_remove_ext_adv_conn_info` — Extended advertising cleanup
- `app_reg_le_link_disc_cb` — LE link disconnection callback

### GATT Services (from strings analysis)
- Battery Service (0x180F) — **always reports 100%** (firmware lies)
- Heart Rate Service (0x180D)
- Device Information Service (0x180A)
- Custom UTE service (proprietary, d0ff prefix)
- OTA DFU service (proprietary)

### Security
- `sys_ipc_subscribe` — IPC subscription for security events
- `secure_boot_image_id 0x%x, secure_boot_failed_line %d` — Secure boot verification
- `check pkg id inverse fail! package_id=0x%x, inv = 0x%x` — OTA package validation

---

## 8. Graphics & GUI Framework

**Location:** 0x0C2200-0x116000 (~343 KB) — **Largest firmware section**

### Display Hardware
- **Controller:** ST7789v3
- **Resolution:** 240×280 pixels
- **Format:** `Tft240X280St7789v3`
- **Touch:** CST816D/S/T (capacitive)

### GUI Screen Table Structure (32 bytes per record)
```
Offset  Size   Field
------  -----  ----------------------------------
0x00    4B     Flags/Type (0x00000000)
0x04    4B     Screen type ID (0x700-0x702)
0x08    4B     Reserved
0x0C    4B     Color mode (0x00000000 or 0x06000000)
0x10    2B     X coordinate
0x12    2B     Y coordinate
0x14    2B     Width
0x16    2B     Height
0x18    4B     Page count/flags
0x1C    4B     Screen ID
```

**Screen Types Found:**
- `0x0702` — Standard screen
- `0x0701` — Dialog/popup
- `0x0700` — Full screen

### Widget Definition Table
- **223 non-zero widget entries** (8 bytes each)
- Format: `x(2B), y(2B), width(2B), height(2B)`
- Examples found:
  - `x=0, y=0, w=54, h=125` (small icon)
  - `x=42, y=127, w=28, h=40` (button)
  - `x=27, y=136` (text element)

### Image Formats
- **RGB565** — Standard 16-bit color for icons/backgrounds
- **ARGB** — 32-bit with alpha for overlays
- **Compressed** — RLE or LZ for large backgrounds
- Color palettes embedded in resource section

### GUI Animation Timers
| Timer | Purpose |
|-------|---------|
| `alarmSeting list animation timer` | Alarm settings scroll |
| `displayOffTime list animation timer` | Display timeout UI |
| `countdown list animation timer` | Countdown timer UI |
| `not disturb animation timer` | DND mode toggle |
| `vibation list animation timer` | Vibration pattern selection |
| `breath training animation timer` | Breathing exercise UI |
| `page switch` | Screen transition animations |

### Watchface Rendering
The GUI framework supports:
- Custom watchface loading from phone (`.bin` format)
- Watchface data is **write-only** (cannot read back from watch)
- Watchface extraction possible via ADB from phone at:
  `/sdcard/Android/data/com.qcymall.googleearphonesetup/files/`

---

## 9. Fonts & String Table

### Font Section (0x116000-0x120000, ~40 KB)

**Font characteristics (from binary analysis):**
- Bitmap fonts (not vector)
- Multiple sizes embedded
- Character glyph lookup table
- ASCII + extended Latin character support
- Character range: `!"#$%&'()*+,-./0123456789:;<=>?` followed by full uppercase/lowercase alphabet
- Special glyph table at offset patterns

**Character encoding strings found:**
```
!"#$%&'()*+,-./0123456789:;<=>?@@@@AAAABBBBCCCC...
!"#$%&'()*,-./0123456789;=>?@ABCDEGHIKLMNPQSTUVWXYZ[\]^_`bcdefghlmnopqrs
.,:;'"`!?%\-=()[]{}<>@#&|
ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/  (Base64 alphabet)
0123456789abcdef  (Hex display)
```

### String Table (0x138000-0x139000, ~4 KB)

Compact string table with null-terminated ASCII strings. Key categories:
- UI labels
- Error messages
- System paths
- Protocol strings
- Debug messages

---

## 10. Resources & Assets

**Location:** 0x139000-0x150000 (~92 KB)

### Resource Types
| Type | Description |
|------|-------------|
| Icons | System icons for status bar, notifications |
| Sounds | Ringtones, notification tones |
| Vibration patterns | Haptic feedback profiles |
| UI elements | Buttons, sliders, progress bars |
| Backgrounds | Pre-loaded watchface backgrounds |

### DSP Config + APP4 GUI (0x150000-0x15EA00, ~58 KB)
- Combined DSP configuration and APP4 GUI framework
- APP4 is a secondary GUI engine (possibly for watchface rendering)
- Contains GUI screen flow definitions and widget configurations

---

## 11. DSP Configuration

**Location:** 0x15EA00-0x162E00 (~17 KB)

### Platform
- **Chip:** RTL8763EWE (confirmed)
- **Config Tool:** Internal SVN version 26685
- **Debug:** `enter sig process %d`

### Structure
This is a **DSP configuration parameter table**, NOT a DSP firmware image:

| Region | Purpose |
|--------|---------|
| 0x000-0x3D0 | Boolean flag matrix — algorithm enable/disable per audio path |
| 0x460-0x510 | Config metadata (magic: `5A5A5A5A A5A53412`, chip: RTL8763EWE) |
| 0x670-0x900 | Audio routing tables (EQ, noise cancellation, voice) |
| 0xA60-0xC40 | IPC config (55 AA section markers, channel routing) |

### DSP Functions (from main firmware)
| Function | Purpose |
|----------|---------|
| `dsp_mgr` | DSP manager |
| `dsp_hal_init` | Hardware abstraction |
| `dsp_ipc_init` | Inter-processor communication |
| `dsp_ipc_send_h2d_param` | Host-to-DSP parameter send |
| `dsp_ipc_apt_eq_set` | aptX EQ configuration |
| `dsp_ipc_audio_eq_set` | Audio EQ configuration |
| `dsp_ipc_voice_eq_set` | Voice EQ configuration |
| `dsp_ipc_record_eq_set` | Recording EQ configuration |
| `dsp_ipc_composite_data_send` | Composite data transmission |
| `dsp_ipc_cback_register` | IPC callback registration |
| `dsp_ipc_action_send` | Action command send |
| `dsp_ipc_wdrc_effect_set` | WDRC (Wide Dynamic Range Compression) |
| `dsp_algo_param_load` | Algorithm parameter loading |
| `dsp_download_algo_param` | Download algo params to DSP |
| `dsp_download_hw_eq` | Download HW EQ to DSP |
| `dsp_hw_eq_param_load` | HW EQ parameter loading |
| `dsp_param_init` | Parameter initialization |
| `dsp_pm_timer` | Power management timer |
| `dsp_stop` | DSP shutdown |
| `dsp_load_init` | DSP load initialization |
| `dsp_send_vp_data` | Voice processing data send |
| `dsp_spp_captrue_check_link` | SPP capture link check |

### DSP Error Handling
- `dsp_mailbox_process: exception, msg_sub_type: 0x%02X, p_data: %p`
- `DSP Log:` — Debug log prefix
- `DSP PC: 0x%x` — DSP program counter dump

---

## 12. LittleFS Filesystem

**Location:** 0x162E00-0x1AA000 (~284 KB)

### Filesystem Details
- **Type:** LittleFS (lightweight flash filesystem)
- **Source path in firmware:** `..\ute\thrid_lib\little_fs\lfs.c`
- **Features:** Wear leveling, power-loss resilience

### LittleFS Debug Strings
```
%s:%d:debug: Bad block at 0x%x%s
%s:%d:debug: Expanding superblock at rev %u%s
%s:%d:debug: Fixing half-orphan {0x%x, 0x%x} -> {0x%x, 0x%x}%s
%s:%d:debug: Fixing move while relocating {0x%x, 0x%x} 0x%x
%s:%d:debug: Fixing move {0x%x, 0x%x} 0x%x%s
%s:%d:debug: Fixing orphan {0x%x, 0x%x}%s
%s:%d:debug: Found pending gstate 0x%08x%08x%08x%s
%s:%d:debug: Relocating {0x%x, 0x%x} -> {0x%x, 0x%x}%s
%s:%d:error: Corrupted dir pair at {0x%x, 0x%x}%s
%s:%d:error: Invalid version v%d.%d%s
%s:%d:error: No more free space %u%s
%s:%d:error: Unsupported attr_max (%u > %u)%s
%s:%d:error: Unsupported file_max (%u > %u)%s
%s:%d:error: Unsupported name_max (%u > %u)%s
%s:%d:warn: Superblock 0x%x has become unwritable%s
```

### Files Stored in LittleFS
Based on path references found in strings:

**System Parameters (persistent settings):**
```
systemparam/personalInfo
systemparam/softVersion
systemparam/displayinfo
systemparam/timeFormat
systemparam/weatherInfo
systemparam/heartSetInfo
systemparam/heartWarningInfo
systemparam/heartMaxMinAvgInfo
systemparam/bloodoxygenSetInfo
systemparam/bloodoxygenEnterAppFlag
systemparam/breathrateSetInfo
systemparam/temperatureInfo
systemparam/menstrualcycleInfo
systemparam/sportInfo
systemparam/sportSort
systemparam/drinkWaterInfo
systemparam/notDisturbInfo
systemparam/quickReplyInfo
systemparam/quickSwitchInfo
systemparam/slideBarInfo
systemparam/lockScreenInfo
systemparam/motorVibration
systemparam/callInfo
systemparam/callCtrlAppData
systemparam/localringtone
systemparam/components
systemparam/recordBattery
systemparam/shipMode
systemparam/btAutoClose
systemparam/hasConnectOurApp
systemparam/entertranment
systemparam/everyHourAllSportStep
systemparam/everyHourAllSportKcal
systemparam/targetNotifyData
systemparam/EPInfo
systemparam/EPKeyCode
systemparam/EPReqCode
systemparam/bkStatus
systemparam/appBinding
systemparam/liftWristInfo
```

**Log/Data Paths:**
```
log/sleepDebug
log/sleepSampleData
log/sleepTmpData
```

**Special Paths:**
```
DEFAULT_PATH
game/flyBird          ← Hidden game!
```

---

## 13. Health & Sensor Features

### Heart Rate Monitor
- **Continuous monitoring:** `heartAutoData`
- **Weekly stats:** `weekDayStaticHeart`
- **Settings:** `systemparam/heartSetInfo`
- **Warnings:** `systemparam/heartWarningInfo`
- **Stats:** `systemparam/heartMaxMinAvgInfo`
- **Auto-data collection:** Periodic background measurement

### Blood Oxygen (SpO2)
- **Algorithm:** `spo2_v_1_5_1_B30_int_passive`
- **Auto-data:** `bloodoxygenAutoData`
- **Settings:** `systemparam/bloodoxygenSetInfo`
- **App flag:** `systemparam/bloodoxygenEnterAppFlag`

### Blood Pressure
- **String references:** `BloodP?`, `booldpressure` (typo in firmware)
- **Note:** Likely algorithmic estimation, not actual BP measurement

### Breathing Rate
- **Auto-data:** `breathrateAutoData`
- **Training:** `breath Trianing Timer` (typo: "Trianing")
- **Settings:** `systemparam/breathrateSetInfo`
- **Animation:** `breath training animation timer`

### Temperature
- **Sensor:** `infrared thermistor`
- **Settings:** `systemparam/temperatureInfo`
- **Display:** `temperature`

### Sleep Tracking
- **Debug data:** `log/sleepDebug`
- **Sample data:** `log/sleepSampleData`
- **Temp data:** `log/sleepTmpData`

### Menstrual Cycle
- **Settings:** `systemparam/menstrualcycleInfo`

### Stress
- **Emoji counter:** `emo_counter:%d`, `emopi_counter:%d`
- **Values:** `emo:%d`

### Step Counter / Sport
- **Step count:** `sportStep`
- **Hourly aggregation:** `everyHourAllSportStep`, `everyHourAllSportKcal`
- **Sport modes:** `moreSports`, `sportSort`
- **Sport driver:** Complete audio/sensor driver stack (`sport_drv_*`)

### Sensors Hardware
| Sensor | Model | Purpose |
|--------|-------|---------|
| Accelerometer | STK8321 / STK8325 | Steps, gesture, tilt |
| Touch | CST816D/S/T | Touch input |
| Heart Rate | Optical (PPG) | HR monitoring |
| SpO2 | Optical (PPG) | Blood oxygen |
| Temperature | IR thermistor | Body temp |
| Light | Ambient | Auto brightness |

### Sensor-related Timers
| Timer | Purpose |
|-------|---------|
| `SYNC DATA timer` | Data synchronization |
| `WatchOnlineOneSecTimer` | Watch-phone keep-alive |
| `WatchOnlineRecvTimeoutTimer` | Receive timeout |
| `drvKeysScanTimer` | Button scan |
| `drvKeysReleaseTimer` | Button release |
| `io_in_det_timer` | Input detection |
| `io_out_det_timer` | Output detection |

---

## 14. Audio Subsystem

### Architecture
```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  Bluetooth   │────▶│ Audio Router │────▶│   Speaker    │
│  (A2DP/HFP)  │     │              │     │              │
└──────────────┘     │              │     └──────────────┘
                     │              │
┌──────────────┐     │              │     ┌──────────────┐
│   DSP Core   │◀───▶│   EQ/WDRC    │◀───▶│  Microphone  │
│  (RTL8763E)  │     │              │     │              │
└──────────────┘     └──────────────┘     └──────────────┘
```

### Audio Init Sequence
| Function | Purpose |
|----------|---------|
| `audio_mgr_init` | Audio manager |
| `audio_mgr_cback_register` | Callback registration |
| `audio_route_init` | Audio routing |
| `audio_route_physical_path_take` | Physical path setup |
| `audio_route_category_path_register` | Path category registration |
| `audio_path_init` / `audio_path_create` | Path lifecycle |
| `audio_path_msg_handler` / `audio_path_msg_send` | Path messaging |
| `audio_pipe_init` / `audio_pipe_create` | Audio pipeline |
| `audio_pipe_e_data_fill` | Pipeline data fill |
| `audio_plugin_init` / `audio_plugin_create` | Plugin system |
| `audio_plugin_msg_handler` / `audio_plugin_msg_send` | Plugin messaging |
| `audio_plugin_occasion_occur` | Plugin event trigger |
| `audio_track_create` | Audio track |
| `audio_track_path_cback` | Track callback |
| `audio_volume_init` | Volume control |
| `audio_latency_mgr_init` | Latency management |
| `audio_latency_mgr_register` | Latency registration |
| `audio_probe_dsp_cback_register` | DSP probe callback |
| `audio_probe_dsp_evt_cback_register` | DSP event callback |
| `audio_remote_init` | Remote audio (BLE) |
| `audio_remote_media_buffer_register` | Remote media buffer |
| `audio_remote_sync_msg_relay` | Sync message relay |
| `audio_remote_async_msg_relay` | Async message relay |
| `a2dp_init` | A2DP profile |
| `line_in_init` | Line-in input |

### Audio Codec
- `codec_drv_init` — Codec driver init
- `codec_mgr_init` — Codec manager
- `codec_mgr_fsm` — State machine
- `codec_mgr_session_create` — Session management
- `codec_msg_handler` — Message handling
- `codec_send_isr_msg` — ISR messaging
- `codec_adc_halt_timer` — ADC halt
- `codec_dac_halt_timer` — DAC halt
- `codec_sidetone_timer` — Sidetone
- `codec_stop` — Shutdown
- `amp_off` / `amp_on` / `amp_ready` — Amplifier control

### Audio Features
- **HiFi2 MP3 Decoder:** `HiFi2 MP3 Decoder` (hardware MP3 decode)
- **EQ:** Multi-band equalizer (`eq_create`, `eq_set`)
- **WDRC:** Wide Dynamic Range Compression
- **Noise Cancellation:** ANC (Active Noise Cancellation)
  - `anc_drv_init`, `anc_mgr_init`
  - `anc_drv_cos_table_allocate`
  - `anc_drv_param_init`
  - `anc_fading_hw_timer`, `anc_fading_timer`
- **Dynamic Latency:** `dynamic_latency_check`, `dynamic_latency_dec_check`, `dynamic_latency_res_check`
- **Jitter Buffer:** `jitter_buffer_register`, `stable_dejitter`
- **Soft EQ:** `audio soft eq is not enabled` (disabled by default)
- **ASRC:** `gaming_mode_asrc_restore` (Asynchronous Sample Rate Converter)

### Audio Path Types
- `primary_one_way_play` — One-way playback
- HFP SCO audio (call audio)
- A2DP streaming audio
- Local ringtone playback
- Voice recording

---

## 15. System Parameters (Complete Hierarchy)

All persistent settings stored in LittleFS under `systemparam/`:

```
systemparam/
├── personalInfo          # User profile (name, age, gender, etc.)
├── softVersion           # Firmware version info
├── displayinfo           # Display settings (brightness, timeout)
├── timeFormat            # 12h/24h format
├── weatherInfo           # Weather data cache
├── heartSetInfo          # Heart rate monitor settings
├── heartWarningInfo      # Heart rate alert thresholds
├── heartMaxMinAvgInfo    # Heart rate statistics
├── bloodoxygenSetInfo    # SpO2 monitor settings
├── bloodoxygenEnterAppFlag # SpO2 app entry flag
├── breathrateSetInfo     # Breathing rate settings
├── temperatureInfo       # Temperature sensor settings
├── menstrualcycleInfo    # Menstrual cycle tracking
├── sportInfo             # Sport/exercise settings
├── sportSort             # Sport mode sorting
├── drinkWaterInfo        # Hydration reminder settings
├── notDisturbInfo        # Do Not Disturb settings
├── quickReplyInfo        # Quick reply message presets
├── quickSwitchInfo       # Quick switch settings
├── slideBarInfo          # Sidebar configuration
├── lockScreenInfo        # Lock screen settings
├── motorVibration        # Vibration pattern settings
├── callInfo              # Call history/data
├── callCtrlAppData       # Call control app data
├── localringtone         # Ringtone selection
├── components            # UI component states
├── recordBattery         # Battery recording/logging
├── shipMode              # Shipping/storage mode flag
├── btAutoClose           # Auto-disconnect Bluetooth timer
├── hasConnectOurApp      # App connection status flag
├── entertranment         # Entertainment mode settings
├── everyHourAllSportStep # Hourly step aggregation
├── everyHourAllSportKcal # Hourly calorie aggregation
├── targetNotifyData      # Notification target data
├── EPInfo                # Endpoint info (possibly USB/BLE)
├── EPKeyCode             # Endpoint key code
├── EPReqCode             # Endpoint request code
├── bkStatus              # Backup status
├── appBinding            # Phone app binding state
└── liftWristInfo         # Lift-wrist-to-wake settings
```

---

## 16. AT Command Protocol (HFP)

Complete HFP (Hands-Free Profile) AT command set found in firmware:

### Standard HFP Commands
| Command | Direction | Purpose |
|---------|-----------|---------|
| `AT+BRSF=%u` | Watch→Phone | Report supported features |
| `AT+BIND=2` | Watch→Phone | Disable in-band ring tone |
| `AT+BIND=?` | Watch→Phone | Query BIND support |
| `AT+BIND?` | Watch→Phone | Query BIND status |
| `AT+CIND=?` | Watch→Phone | Query indicator support |
| `AT+CIND?` | Watch→Phone | Query indicator status |
| `AT+CMER=3,0,0,1` | Watch→Phone | Enable indicator reporting |
| `AT+CMEE=1` | Watch→Phone | Enable extended errors |
| `AT+CLIP=1` | Watch→Phone | Enable caller ID |
| `AT+CCWA=1` | Watch→Phone | Enable call waiting |
| `AT+COPS=3,0` | Watch→Phone | Set operator format |
| `AT+COPS?` | Watch→Phone | Query current operator |
| `AT+CLCC` | Watch→Phone | List current calls |
| `AT+CHLD=?` | Watch→Phone | Query call hold support |
| `AT+CHLD=%d` | Watch→Phone | Call hold/multiparty |
| `AT+CHUP` | Watch→Phone | Hang up call |
| `AT+BLDN` | Watch→Phone | Last number redial |
| `ATD%s;` | Watch→Phone | Dial number |
| `ATD>` | Watch→Phone | Dial from memory |
| `AT+VGS=%u` | Watch→Phone | Set speaker volume |
| `AT+VGM=%u` | Watch→Phone | Set microphone volume |
| `AT+VTS=%c` | Watch→Phone | Send DTMF tone |
| `AT+BCC` | Watch→Phone | Codec connection |
| `AT+BCS=%d` | Watch→Phone | Codec selection |
| `AT+NREC=0` | Watch→Phone | Disable noise reduction |
| `AT+CKPD=200` | Watch→Phone | Keypress (200ms) |
| `AT+BAC=1,2` | Watch→Phone | Available codecs |
| `AT+BSIR=0/1` | Watch→Phone | In-band ring tone |
| `AT+BVRA=%d` | Watch→Phone | Voice recognition |
| `AT+BIEV=%hu,%u` | Watch→Phone | Battery/event indicator |

### Apple-Specific Commands
| Command | Purpose |
|---------|---------|
| `AT+XAPL=005D-8763-E,6` | Apple accessory identification |
| `AT+IPHONEACCEV=2,1,%d,2,0` | iPhone accessory event |
| `AT+XEVENT=BATTERY,%d,10,0,0` | Battery level report |

### HFP Indicators
```
CIND: ("service",(0-1)),("call",(0,1)),("callsetup",(0-3)),
      ("callheld",(0-2)),("signal",(0-6)),("roam",(0,1)),
      ("battchg",(0-5))
```

| Indicator | Range | Meaning |
|-----------|-------|---------|
| `service` | 0-1 | Network service available |
| `call` | 0-1 | Call in progress |
| `callsetup` | 0-3 | Call setup status |
| `callheld` | 0-2 | Call hold status |
| `signal` | 0-6 | Signal strength bars |
| `roam` | 0-1 | Roaming active |
| `battchg` | 0-5 | Battery charge level |

### CME Error Codes
- `+CME ERROR: %hhu` — Extended error reporting

---

## 17. Timers & Tasks

### Complete Timer Registry

**System Timers:**
| Timer | Purpose |
|-------|---------|
| `SYS Timer` | Core system tick |
| `SYS_TOPIC` | System message topic |
| `BT_TOPIC` | Bluetooth message topic |

**BLE/Connection Timers:**
| Timer | Purpose |
|-------|---------|
| `UpdateConnectionParamTimer` | BLE connection parameter update |
| `acl reconnect timer` | ACL reconnection attempt |
| `acl reconnect timer 4` | ACL reconnection (variant 4) |
| `ext_adv_sched_mon_timer` | Extended advertising schedule monitor |
| `seamless_join_seq_contiuity_check_timer` | Seamless join continuity |
| `seamless_join_start_protect` | Seamless join protection |
| `other_protocol_idle_zone_mgr_new` | Protocol idle zone management |

**DFU/OTA Timers:**
| Timer | Purpose |
|-------|---------|
| `dfuTotalTimer` | Total DFU timeout |
| `dfuWait4ConTimer` | Wait for connection before DFU |
| `DFU TASK` | DFU task name |

**Call/Audio Timers:**
| Timer | Purpose |
|-------|---------|
| `uteModuleCallDialTimer` | Outgoing call dial timeout |
| `uteModuleCallOnGoingTimer` | Active call duration |
| `uteModuleCallActiveTimer` | Call activation |
| `uteModuleCallOutGoingChangeScoTimer` | SCO link switch |
| `uteModuleCallDisconnectConfirmTimer` | Disconnect confirmation |
| `uteModuleLocalRingtonePlayRingTimer` | Ringtone playback |
| `outeModuleCallDialTimer` | Additional call timer |

**Health/Sport Timers:**
| Timer | Purpose |
|-------|---------|
| `heartAutoData` | Heart rate auto-measurement |
| `bloodoxygenAutoData` | SpO2 auto-measurement |
| `breathrateAutoData` | Breathing rate auto-measurement |
| `breath Trianing Timer` | Breathing exercise |
| `breath training animation timer` | Breathing UI animation |
| `countdown Timer` | Sport countdown |
| `sports countdown timer` | Sport countdown |
| `stop Watch Timer` | Stopwatch |
| `SYNC DATA timer` | Health data sync |

**UI/Notification Timers:**
| Timer | Purpose |
|-------|---------|
| `alarmSeting list animation timer` | Alarm settings UI |
| `displayOffTime list animation timer` | Display timeout UI |
| `countdown list animation timer` | Countdown list UI |
| `not disturb animation timer` | DND mode UI |
| `vibation list animation timer` | Vibration selection UI |
| `page switch` | Screen transition |
| `WatchOnlineOneSecTimer` | Watch-phone heartbeat |
| `WatchOnlineRecvTimeoutTimer` | Receive timeout |

**Hardware Timers:**
| Timer | Purpose |
|-------|---------|
| `drvKeysScanTimer` | Button scanning |
| `drvKeysReleaseTimer` | Button release detection |
| `io_in_det_timer` | GPIO input detection |
| `io_out_det_timer` | GPIO output detection |
| `codec_adc_halt_timer` | ADC shutdown |
| `codec_dac_halt_timer` | DAC shutdown |
| `codec_sidetone_timer` | Sidetone generation |
| `anc_fading_hw_timer` | ANC fade (hardware) |
| `anc_fading_timer` | ANC fade (software) |
| `heap_and_timer_monitor_timer` | Memory/timer monitor |
| `dsp_pm_timer` | DSP power management |
| `record write timer` | Recording write flush |

**ANCS Timers:**
| Timer | Purpose |
|-------|---------|
| `ancsClearQueueTimer` | ANCS queue cleanup |
| `ancsDiscoveryTimer` | ANCS service discovery |
| `ancsPariTimer` | ANCS pairing |

**Notification Timers:**
| Timer | Purpose |
|-------|---------|
| `delaySetTakePictureEnableTimer` | Camera remote delay |
| `pbap time out` | Phone book access timeout |

### RTOS Tasks
| Task | Purpose |
|------|---------|
| `app_main_task` | Main application task |
| `dfu_main_task` | DFU task |
| `console task` | Debug console |
| `binloadQ` | Binary loader queue |
| `pathQ` | Audio path queue |
| `pluginQ` | Audio plugin queue |
| `evtQ` | Event queue |
| `dspQ` | DSP message queue |
| `sys_timerQ` | System timer queue |
| `ancsQ` | ANCS message queue |
| `ancQ` | ANC message queue |
| `noti_bufQ` | Notification buffer queue |

---

## 18. Notification Sources

### Supported App Notifications
| App | Package/Identifier |
|-----|-------------------|
| Facebook | `Facebook` |
| Facebook Messenger | `facebook.Messenger` |
| WhatsApp | `WhatsApp` |
| Instagram | `instagram` |
| Twitter/X | `Tweetie` |
| LINE | `line` |
| KakaoTalk | `KakaoTalk` |
| Skype | `skype` |
| Telegram | `telegra` |
| Viber | `viber` |
| YouTube | `youtube` |
| Google+ | `GooglePlus` |
| Pinterest | `pinterest` |
| Flickr | `flickr` |
| Tumblr | `tumblr` |
| LinkedIn | `linkedin` |
| QQ | `com.tencent.qq` / `com.tencent.mqq` |
| WeChat | `com.tencent.xin` |
| Mobile SMS | `MobileSMS` / `com.apple.MobileSMS` |
| Phone | `mobilephone` / `com.apple.mobilephone` |
| Hangouts | `hangouts` |
| TomSkype | `tomskype` |
| Picaboo | `picaboo` (Snapchat?) |
| VK Client | `vkclient` |

### Notification System
- `notification_init` — Init
- `notification_msg_handler` — Message handler
- `notification_poll` — Polling
- `notification_handshake` — Handshake protocol
- `notification_ack` — Acknowledgment
- `notification_ringtone_start` — Ringtone trigger
- `notification_buffer_init` — Buffer management
- `notification_buffer_prequeue` — Pre-queue
- `notification_buffer_stream_write` — Stream write

### Quick Reply
- `quickReply` — Quick reply feature
- `systemparam/quickReplyInfo` — Stored quick replies

---

## 19. Security & Crypto

### Secure Boot
- **Algorithm:** RSA-2048 for code signing
- **Verification:** `secure_boot_image_id 0x%x, secure_boot_failed_line %d`
- **Image check:** `handle_reset_bank_images fail for not_ready image id: 0x%x`
- **Bitmap check:** `image_check_bitmap: 0x%x`

### OTA Security
- **Encryption:** AES-256
- **Package validation:** `check pkg id inverse fail! package_id=0x%x, inv = 0x%x`
- **Feature bitmap:** `package_id=0x%x, no feature_bitmap matched!`
- **DFU unlock:** `dfu init unlock BP fail!`

### Flash Protection
- `flash_nor_check_is_erasing` — Erase-in-progress check
- `flash_nor_erase_resume_check` — Erase resume check
- `flash_nor_erase_suspend_check` — Erase suspend check
- Flash write protection via WIP (Write In Progress) status register

### iAP2 Authentication (Apple)
- `iap_authen` — Authentication
- `iap_set_roleswap_info` — Role swap info
- `iap_handle_rcv_data` — Receive data handler
- `iap_detect_retrans` — Retransmission detection
- `iap_signature` — Signature verification
- `iap_sync` — Synchronization
- `iap_init` — Initialization
- `iap2_data_trans` — iAP2 data transfer
- `iap2_handle_req_authen_cert` — Certificate handling
- `iap2_handle_req_authen_challenge_rsp_2` — Challenge-response
- `iap2_sync_cmpl` — Sync completion

### Base64
- `ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/` — Base64 alphabet
- `Base64 decoding test:` / `Base64 encoding test:` — Debug test strings

---

## 20. Dangerous Commands & Safety

### NEVER Send These Commands
| Command | Effect |
|---------|--------|
| `d0ff ffd1` `0x02` | **FACTORY RESET** — Erases all user data |
| `d0ff ffd1` `0x11` | **DISCONNECT/KICK** — Forces BLE disconnect |
| `26 02` | **OTA START** — Can factory-reset depending on watch state |

### Known Firmware Behaviors
- **GATT Battery (0x2A19)** always returns 100% — intentional firmware behavior
- **uRPC** is watch-internal only — cannot reach from BLE
- **Yucheng OTA (34f1)** and uRPC are separate protocol planes
- **Watchface .bin** data is write-only — cannot read back from watch
- **`_link_up` timeout** is NOT a bug — uRPC daemon only accepts watch-internal MCF clients

### Bluetooth Stack Notes
- `bluetooth_btsnoop_default_mode` resets to `empty` when BT stack restarts
- On Android 13+, use `-b all` and grep for `bt_` or `l2c_` tags (no `-b bluetooth`)
- Phone BT must be OFF for PC BLE discovery (watch only advertises when disconnected from bonded phone)

### Test Script Safety
- Use >200ms delays between commands
- Rapid-fire unknown commands put watch in unpredictable states
- Design scripts for safe interruption
- Never assume watch state is stable between sessions

---

## Appendix A: Realtek RTL8763E Hardware Registers

Referenced hardware peripherals (from register access patterns):
- **Flash Controller:** SPI NOR flash, 4-bit mode, 160MHz clock
- **GPIO:** Input/output detection with timers
- **DMA:** UART RX/TX channels (`DMA uart_rx_ch_num = %d`)
- **UART:** Serial port for debug console (`root@BBPRO:/# `)
- **I2C/SPI:** Sensor interfaces (accelerometer, touch, HR sensor)
- **I2S:** Audio data path
- **Timer:** Hardware timers for system tick, PWM
- **Watchdog:** Watchdog timer interrupt
- **PLL:** Clock generation (`set_clock_gen_config`, `set_pllx_rate_rom`)
- **ADC/DAC:** Audio codec interface
- **USB:** USB semaphore (`usb_sem`)
- **OTP:** One-time programmable memory

### Debug Console
The firmware has a built-in debug console accessible via serial port:
```
^^^ Welcome to Realtek BBPRO Terminal      ^^^
^^^ Type help to view supported commands   ^^^
^^^                                        ^^^
root@BBPRO:/#
```

**Available console commands:**
- `help` — List all registered commands
- `help %s` — Show command-specific help
- Mode switching (string/binary)
- Memory dump (`[Mem Dump]`, `[Memory Dump]`)
- SRAM dump (`[Mem Dump]SRAM from addr 0x%x`)
- Exit terminal
- `root@BBPRO:%s` — Console prompt

---

## Appendix B: Firmware Build Artifacts

### Strings Indicating Build System
- `UTE2023DP0074` — UTE build identifier (2023, DP = development, build 0074)
- `2023/02/06` — Build date
- `SVN26685` — DSP config tool SVN revision
- `RH303LDV002985` — Hardware/firmware version
- `lfs.c` — LittleFS source file reference (`..\ute\thrid_lib\little_fs\lfs.c`)
- `WA22GTSA` — Device model identifier
- `QCY Watch GTS` — Product name

### URL Found in Firmware
```
https://qr.watch.qcy.com/qcy?pk=ReQ63E8AF4&mac=12:34:56:78:90:1a
```
This appears to be a QR code generation URL for app pairing.

### Hidden Feature
- `game/flyBird` — A Flappy Bird-style game is referenced in the filesystem!

---

## Appendix C: Complete String Categories Summary

| Category | Count | Examples |
|----------|-------|---------|
| System paths | 35+ | `systemparam/*`, `log/*` |
| Timer names | 50+ | All `*Timer` strings |
| Function names | 200+ | `audio_*`, `dsp_*`, `bt_*` |
| AT commands | 40+ | `AT+*` |
| App identifiers | 25+ | `Facebook`, `WhatsApp`, etc. |
| Error messages | 30+ | `*fail*`, `*error*` |
| Debug strings | 100+ | Format strings with `%d`, `%x` |
| UI labels | 20+ | Feature names |
| Hardware IDs | 10+ | `RTL8763E`, `STK8321`, etc. |
| Protocol strings | 30+ | BLE, HFP, ANCS |
| **Total unique strings** | **~2000+** | From all firmware sections |