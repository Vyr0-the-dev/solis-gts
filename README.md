# SOLIS GTS (`Operation GTS`) — QCY Watch GTS Companion App, Watchface Studio & Reverse Engineering

Open-source Android companion app (**SOLIS**), **37 custom hardware-RLE watchfaces**, Python watchface compiler toolchain, and verified Windows WinRT BLE CLI for the **QCY Watch GTS (`WA22GTSA`, firmware `RH303LDV002985`)**.

---

## Highlights

- **SOLIS Android App (`mobile/`, Flutter + Native Kotlin BLE):**
  - **37 bundled custom RLE watchfaces** (`0x00F00001..0x00F00029`) + `.bin` importer + official anonymous QCY store browser.
  - **On-device Depth Watchface Studio** with Google ML Kit Subject Segmentation (`Type 49` foreground depth layer), interactive full-screen layout canvas editor, live `Type 6` seconds, 5 date formats, and all 10 hardware telemetry widgets.
  - **Full Health & Biometrics Center:** Hourly steps/calories/distance, 24h heart rate, Sleep + REM hypnogram, SpO2, stress, 122 sports, and Google Health Connect sync.
  - **Daily Flow & Watch Controls:** Real-time Android notifications, media push, 7-day Open-Meteo weather with GPS, remote camera shutter, Find Watch/Phone, alarms, DND, and full watch settings.
  - **Hardware Safety Firewall (`GtsSafetyFirewall`):** Permanently blocks single-bank DFU/OTA GATT services (`D0FF/FFD1`, `6287/6387/6487`, `02FD`) so normal BLE operation can never risk bricking the watch.
- **Watchface Toolchain (`watchfaces/` & `tools/`):**
  - Lossless hardware RLE codec (`header[19]=2`, 60–89% size reduction, ~4–6 s BLE transfer).
  - JieLi `.di` (`"JL"` `comp=2/5/8` & Colmi P71 `00 00` `comp=2/5`) unpacker (`tools/re/unpack_jl_di.py`) and reproducible Python watchface builders.
- **Windows WinRT BLE CLI (`cli/winrt-ble/`, .NET 8):**
  - `WinRtOnlineDial` (read-only `--query` + `--benchmark --confirm` uploader) and `WinRtGattProbe` with xUnit test suite.

## Hardware Snapshot

- **SoC:** Realtek `RTL8763E` (Real-M300, ARMv8-M Mainline @ 100 MHz)
- **Display:** `240 × 280` Big-Endian RGB565 with hardware RLE (`header[19]=2`)
- **BLE Protocol:** UTE / Yucheng (`55FF` control `33F1/33F2`, `56FF` BLE5 bulk data `34F1/34F2`, ATT MTU `247`, max chunk `241` B)
- **Verified Limits:** `1 MiB` max online dial slot (`watchFaceCount=1`), real battery via `A2` (GATT `2A19` reports fake `100%`), screen timeout clamped to ~22–25 s.

See [docs/HARDWARE_AND_PROTOCOL.md](docs/HARDWARE_AND_PROTOCOL.md) and [docs/WATCHFACE_FORMAT.md](docs/WATCHFACE_FORMAT.md) for the complete technical reference.

---

## Repository Layout

```text
solis-gts/
├── .github/workflows/   # CI: Python tests, .NET CLI tests, Flutter tests + Android Release APK build
├── mobile/              # SOLIS Android app (Flutter + Kotlin BLE/ML Kit/Health Connect) + 37 bundled RLE watchfaces
├── cli/winrt-ble/       # .NET 8 Windows WinRT BLE CLI (WinRtOnlineDial + WinRtGattProbe + xUnit tests)
├── watchfaces/
│   ├── custom/          # 37 compiled RLE custom watchfaces + preview.png + catalog.json
│   └── builders/        # Python watchface compilers, RLE codec & binary verifier
├── tools/
│   ├── ble/             # Read-only watch_probe.py, enable_bt.py, btsnoop parsers
│   ├── re/              # JieLi/Colmi P71 .di unpacker, firmware/APK analysis scripts
│   └── tests/           # Python unittest suite (watchface integrity, RLE roundtrip, BLE decoders)
├── docs/                # Protocol & watchface binary specs, evidence reports
├── assets/              # Shared builder fonts & images
└── diagrams/            # Architecture & flash layout diagrams
```

---

## Download Android APK

Every push to `main` automatically builds and tests the Android release APKs via GitHub Actions (**Actions → SOLIS GTS CI & Android APK → Artifacts → `solis-gts-android-apk`**):
- `solis-gts-arm64-v8a.apk` (recommended for modern Android phones)
- `solis-gts-universal.apk` (all ABIs)

---

## Local Build & Verification

### 1. SOLIS Android App (Flutter + JDK 17)

```bash
cd mobile
flutter pub get
flutter analyze --no-fatal-infos
flutter test
flutter build apk --release --split-per-abi
```

### 2. Python Watchface Integrity & RLE Tests

```bash
pip install pillow
python -m unittest discover -s tools/tests -p "test_*.py" -v
```

### 3. Windows WinRT BLE CLI (.NET 8)

```powershell
dotnet build cli/winrt-ble/WinRtBle.sln --nologo
dotnet test  cli/winrt-ble/WinRtBle.sln --no-build --nologo

# Read-only watch query
dotnet run --project cli/winrt-ble/WinRtOnlineDial -- --query --mac AA:BB:CC:DD:EE:FF --confirm

# Upload a compiled RLE watchface
dotnet run --project cli/winrt-ble/WinRtOnlineDial -- `
  --benchmark --mac AA:BB:CC:DD:EE:FF --file "watchfaces/custom/FeazOS/FeazOS.bin" --depth 4 --confirm
```
