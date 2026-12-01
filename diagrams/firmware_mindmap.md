# QCY Watch GTS Firmware

## 🔧 Hardware
### Realtek RTL8763E
- ARM Cortex-M4F @ 160 MHz
- BLE 5.3 SoC
- RXI300 Radio
- DSP Core (HiFi2)
### Display
- ST7789v3 Controller
- 240×280 LCD TFT
- RGB565 / ARGB
### Touch
- CST816D/S/T
- Capacitive
### Sensors
- STK8321/8325 Accelerometer
- PPG Optical (HR + SpO2)
- IR Thermistor (Temp)
- Ambient Light
### Storage
- SPI NOR Flash 1.67 MB
- 4-bit mode @ 160MHz

## ⚡ Boot Sequence
### FSBL (ROM)
- RSA-2048 Secure Boot
- Image verification
- Bank switching
### Second Stage BL
- 0x1000-0x2BC0
- ROM Patches
- PLL 160MHz setup
- Flash 4-bit mode
- DMA config
### App Entry
- 0x002CA0
- ARM Thumb mode
- FreeRTOS init
- 938 functions

## 📦 Firmware Sections
### Boot Region (~11 KB)
- OTA Header (512 B) — Magic 0x474DF493
- TLV Config (3 KB) — MAC, RF cal
- Vector Table (512 B) — Cortex-M4
- Bootloader (7 KB) — ROM patch
- Config Data (224 B) — Calibration
### Code (~645 KB)
- App FW ARM Thumb (~205 KB)
- App FW Main (~393 KB) — Core logic
- More Code (~47 KB) — Debug console
### Protocol (~22 KB)
- UTE App Layer (~14 KB) — Yucheng SDK
- BLE Stack (~8 KB) — GATT/GAP
### Data (~143 KB)
- Data + Patch (~135 KB) — LUTs, CRC
- Runtime Data (~8 KB) — RAM init
### Visual (~479 KB)
- Graphics + GUI (~343 KB) — ★ Largest
- Font + Resource (~40 KB) — Bitmap fonts
- String Table (~4 KB) — ~2000 strings
- Resource Data (~92 KB) — Icons, sounds
### Audio (~75 KB)
- DSP Config + APP4 GUI (~58 KB)
- DSP Binary Config (~17 KB) — EQ, ANC
### Storage (~284 KB)
- LittleFS — Wear leveling
- 39 systemparam files
### Padding (~48 KB)
- Erased flash (0xFF)

## 📡 BLE Stack
### Classic BT Profiles
- **HFP** — Hands-Free (calls)
- **A2DP** — Audio streaming
- **AVRCP** — Media control
- **PBAP** — Phone book
- **MAP** — Message access
- **SPP** — Serial port (debug)
### BLE Profiles
- **ANCS** — Apple notifications
- **iAP2** — Apple iPod accessory
- **HID** — Input device
- **GATT** — Custom services
### GATT Services
- Battery (0x180F) — ⚠️ Always 100%
- Heart Rate (0x180D)
- Device Info (0x180A)
- Custom UTE (d0ff prefix)
- OTA DFU (proprietary)
### Device Names
- QCY Watch GTS
- BB2 Watch
- BB2 Watch LE
- BB2Watch

## 🏥 Health Features
### Heart Rate
- heartAutoData (continuous)
- weekDayStaticHeart (weekly stats)
- PPG optical sensor
- Alert thresholds
### SpO2 (Blood Oxygen)
- spo2_v_1_5_1_B30_int_passive
- bloodoxygenAutoData
- PPG optical sensor
### Blood Pressure
- Algorithmic estimation
- Not real measurement
- FW typo: "booldpressure"
### Breathing Rate
- breathrateAutoData
- Breathing exercise timer
- FW typo: "breath Trianing"
### Temperature
- IR thermistor sensor
- Body temp measurement
### Sleep Tracking
- sleepDebug data
- sleepSampleData
- sleepTmpData
### Stress
- Emoji counter
- emo values
### Steps / Sport
- Accelerometer (STK8321)
- Hourly aggregation
- Multiple sport modes
- Stopwatch / countdown

## 🎵 Audio Subsystem
### Architecture
- Bluetooth → Audio Router → Speaker
- DSP Core ↔ EQ/WDRC ↔ Mic
### Profiles
- HFP SCO (calls)
- A2DP (streaming)
- Local ringtone
- Voice recording
### DSP Features
- HiFi2 MP3 Decoder
- Multi-band EQ
- WDRC (Wide Dynamic Range)
- ANC (Active Noise Cancel)
- ASRC (gaming mode)
- Dynamic latency
- Jitter buffer
### Init Chain
- audio_mgr_init
- audio_route_init
- audio_path_create
- audio_plugin_create
- codec_drv_init
- dsp_hal_init

## 📱 Notifications
### Social Media
- Facebook / Messenger
- Instagram
- Twitter (Tweetie)
- LinkedIn
- Pinterest
- Tumblr
- Flickr
### Messaging
- WhatsApp
- Telegram
- LINE
- Viber
- Skype / TomSkype
- VK Client
### Chinese Apps
- QQ (com.tencent.qq)
- WeChat (com.tencent.xin)
### Video
- YouTube
### System
- SMS (MobileSMS)
- Phone calls
- Google+
- Hangouts
- Snapchat? (picaboo)
### Quick Reply
- Preset messages
- systemparam/quickReplyInfo

## 📞 AT Commands (HFP)
### Call Control
- ATD — Dial number
- AT+CHUP — Hang up
- AT+BLDN — Redial
- AT+CLCC — List calls
- AT+CHLD — Call hold
### Setup
- AT+BRSF — Report features
- AT+CIND — Indicators
- AT+CMER — Enable reporting
- AT+CMEE — Extended errors
- AT+CLIP — Caller ID
- AT+CCWA — Call waiting
### Audio
- AT+VGS — Speaker volume
- AT+VGM — Mic volume
- AT+VTS — DTMF tone
- AT+BCC — Codec connect
- AT+BCS — Codec select
### Apple-Specific
- AT+XAPL — Accessory ID
- AT+IPHONEACCEV — Accessory event
- AT+XEVENT=BATTERY — Battery report
### Indicators (CIND)
- service (0-1)
- call (0-1)
- callsetup (0-3)
- callheld (0-2)
- signal (0-6)
- roam (0-1)
- battchg (0-5)

## 🎨 GUI Framework
### Display
- ST7789v3 controller
- 240×280 pixels
- 223 widget definitions
### Screen Types
- 0x0700 — Full screen
- 0x0701 — Dialog/popup
- 0x0702 — Standard screen
### Image Formats
- RGB565 (16-bit color)
- ARGB (32-bit alpha)
- RLE/LZ compressed
### Watchface
- Custom .bin upload from phone
- Write-only (no readback)
- APP4 secondary GUI engine
### Animation Timers
- Page switch
- Alarm settings
- Display timeout
- Countdown
- DND mode
- Vibration selection
- Breathing exercise

## 💾 Storage (LittleFS)
### systemparam/ (39 files)
- personalInfo — User profile
- softVersion — FW version
- displayinfo — Display settings
- timeFormat — 12h/24h
- weatherInfo — Weather cache
- heartSetInfo — HR settings
- heartWarningInfo — HR alerts
- heartMaxMinAvgInfo — HR stats
- bloodoxygenSetInfo — SpO2 settings
- breathrateSetInfo — Breathing settings
- temperatureInfo — Temp settings
- menstrualcycleInfo — Cycle tracking
- sportInfo — Sport settings
- drinkWaterInfo — Hydration reminder
- notDisturbInfo — DND settings
- quickReplyInfo — Quick replies
- lockScreenInfo — Lock screen
- motorVibration — Vibration patterns
- callInfo — Call history
- localringtone — Ringtone selection
- recordBattery — Battery logging
- shipMode — Shipping mode
- btAutoClose — Auto-disconnect
- liftWristInfo — Lift-to-wake
- appBinding — App connection state
- *...and 14 more*
### log/
- sleepDebug
- sleepSampleData
- sleepTmpData
### Special
- game/flyBird 🎮 (hidden game!)

## ⏱️ Timers & Tasks
### RTOS Tasks
- app_main_task
- dfu_main_task
- console task
### Queues
- binloadQ, pathQ, pluginQ
- evtQ, dspQ, sys_timerQ
- ancsQ, ancQ, noti_bufQ
### System Timers
- SYS Timer / SYS_TOPIC
- BT_TOPIC
### BLE Timers
- UpdateConnectionParamTimer
- ACL reconnect (×2)
- Ext advertising monitor
- Seamless join
### Health Timers
- heartAutoData
- bloodoxygenAutoData
- breathrateAutoData
- SYNC DATA timer
- Stopwatch
### UI Timers
- Page switch animation
- Alarm settings
- Display timeout
- Countdown
- DND mode
- Vibration
- Breathing exercise
### Hardware Timers
- Button scan/release
- IO detect (in/out)
- ADC/DAC halt
- ANC fade
- DSP power mgmt
- Record write flush
### Call Timers
- Dial / OnGoing / Active
- SCO change
- Disconnect confirm
- Ringtone play

## 🔐 Security
### Secure Boot
- RSA-2048 code signing
- Image verification
- Bank image check
### OTA Security
- AES-256 encryption
- Package ID validation
- Feature bitmap check
- DFU unlock protection
### Flash Protection
- WIP status register
- Erase suspend/resume
- 4-bit mode lock
### iAP2 (Apple)
- Certificate auth
- Challenge-response
- Signature verification
- Role swap

## ⚠️ Dangerous Commands
### NEVER Send
- `d0ff ffd1 0x02` — **FACTORY RESET**
- `d0ff ffd1 0x11` — **DISCONNECT/KICK**
- `26 02` — **OTA START** (may reset)
### Known Issues
- GATT Battery always 100%
- uRPC watch-internal only
- Watchface write-only
- _link_up timeout (not a bug)
### Safety Rules
- >200ms between commands
- No rapid-fire unknown cmds
- Phone BT OFF for PC discovery
- Design for safe interruption

## 🔍 Debug Console
### Access
- UART serial port
- `root@BBPRO:/#` prompt
### Commands
- help — List commands
- Memory dump (SRAM)
- Mode switch (string/binary)
- Exit terminal
### Error Dump
- HardFault: all registers
- Watchdog: interrupt log
- DSP: PC + mailbox exception