# AGENTS.md — Operation GTS

> **Mandatory session context.** Read `./SPEC.md`, `./docs/HARDWARE_AND_PROTOCOL.md`, and `./docs/WATCHFACE_FORMAT.md` before making changes.

---

## 1. Project Overview

**Operation GTS** is the reverse-engineering, custom watchface compiler, and BLE tooling repository for the **QCY Watch GTS (`WA22GTSA`)** smartwatch. All legacy desktop Studio UIs (WPF, Tauri v1, `facelab/`, Python Qt/Web Studios) have been removed. Active deliverables are:

1. **Production Windows BLE CLI (`cli/winrt-ble/`):** Standalone .NET 8 `WinRtOnlineDial` (read-only query + pipelined depth-4 upload) and `WinRtGattProbe`, with `WinRtBle.Tests` (xUnit).
2. **Custom Watchface Builders (`watchfaces/builders/` & `watchfaces/custom/`):** Python RGB565-BE `.bin` compilers and structural verifier (`verify_watchface.py`).
3. **Read-Only Diagnostics & RE Tooling (`tools/ble/`, `tools/re/`, `tools/tests/`):** `watch_probe.py`, `enable_bt.py`, `parse_btsnoop.py`, and firmware/APK utilities.
4. **Next Major Deliverable:** Native **Flutter Android Companion & Watchface Uploader** (to be scaffolded under `mobile/`).

---

## 2. Confirmed Device Facts

- **SoC:** Realtek **RTL8763E** (`icType=0x0B`), MCU = Real-M300 (**ARMv8-M Mainline @ 100 MHz, no FPU, no TrustZone**). Never cite "Cortex-M4F @ 160 MHz" (that is RTL8773D).
- **Firmware:** `RH303LDV002985` (`research/firmware/firmware_downloaded.bin`, SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`).
- **BLE MAC:** `78:02:B7:E1:28:10` (`QCY Watch GTS-2810`), ATT MTU `247`, `34F1` max communication length = `244` B (BE u16 → `241` B `0x27` chunk payload).
- **Real Battery:** `A2` on `33F1`/`33F2` is confirmed real percentage (`Math.min(b[1], 100)`). GATT `180F/2A19` returns a fake constant `100%` — never rely on it.
- **Dial Identification:** `26 01` and `26 05 00` return the 4-byte `sn_no` from bytes `[0..3]` of the uploaded `.bin` header (`watchFaceCount=1`).
- **Unsupported / Non-Rendering / Conditional:**
  - **uRPC / FAL over BLE:** Confirmed absent (`0800/0813/0814` does not exist on this watch).
  - **Screen Readback:** None exists in firmware or APK.
  - **Type 6 (`CONFIG_MIAONUM_TYPE` seconds):** **Live-verified ticking (`0x04ABD4`)** when paired with a multi-frame animated entry (`cnt >= 2`, `anim_time >= 100`); freezes without one because it uses static blit (`0x31d9a`) rather than dynamic clock widget (`0x3263e`).
  - **Type 16 (`CONFIG_AMPMPIC_TYPE` AM/PM):** Implemented at `0x04AEAA` — skipped in 24-hour mode (`is_12h == 0`); renders frames `0/1` (CN) or `2/3` (EN) only in 12-hour mode.
  - **Hardware Compression (`header[19] = 2` or `3`):** **Live-verified on device (`0x04A78C` + `0x024B8A`)** via `watchfaces/builders/rle_codec.py` (76–82% smaller, ~4–6 s upload @ ~23.5 KiB/s).
  - **Animation Threshold (`0x04A7C6`):** `animation_time < 100 ms` divides tick rate by 10 (10× slower); fastest playback is `animation_time >= 100 ms`. Types `17, 18, 24, 29, 51` support multi-frame animation (`Type 18` is additionally gated by HR-measuring check `0x04A886: bl #0x188f4`; `17/24/29/51` run unconditionally).
  - **Screen Timeout (`A9`):** Hardware/firmware clamped to ~22–25 s regardless of `A9` writes (`list2 & 0x01` new parameter settings = OFF).
  - **OTA Bank Layout:** Single-bank OTA (`D0FF/FFE1` empty, `dualBank=false`) — no fallback bank on bad DFU.
- **Type IDs (APK `ConfigType.java`):** `19 (0x13) = Heart Rate`, `25 (0x19) = Steps`, `30 (0x1E) = Calories`, `33 (0x21) = Battery %`, `34 (0x22) = % Symbol`, `15 (0x0F) = Weekday` (`0..6` Chinese `SUN..SAT`, `7..13` English `SUN..SAT`).

---

## 3. Build & Verification Commands

### .NET 8 Production BLE CLI (`cli/winrt-ble/`)
> `dotnet` is at `C:\Program Files\dotnet\dotnet.exe` (may not be in `PATH`).

```powershell
& "C:\Program Files\dotnet\dotnet.exe" build cli/winrt-ble/WinRtBle.sln --nologo
& "C:\Program Files\dotnet\dotnet.exe" test  cli/winrt-ble/WinRtBle.sln --no-build --nologo
```

### Python Tools & Tests (`venv/`)

```powershell
# Unit & watchface integrity tests (NEVER run tools/legacy_probes/test_*.py as unit tests)
.\venv\Scripts\python.exe -m unittest discover -s tools/tests -p "test_*.py" -v

# Read-only live watch check
.\venv\Scripts\python.exe tools/ble/enable_bt.py --status
.\venv\Scripts\python.exe tools/ble/watch_probe.py
```

---

## 4. Protected Paths (Do Not Modify or Delete)

| Path | Reason |
|---|---|
| `research/backup/*` | Original `RH303LDV002985` firmware backup — **never overwrite** |
| `research/firmware/*.bin` | Downloaded firmware image — verify SHA-256 after layout/tooling work |
| `research/archives/*` | Original zipped bugreports, captures, and tools |
| `research/jadx/`, `research/platform-tools/`, `research/ghidra_project/` | External RE artifacts and tooling |
| `watchfaces/qcy_store/`, `watchfaces/reference/` | Official 110-dial corpus and extracted references |
| `.codegraph/` | User-retained local code graph index — **never delete** |
| `opencode.json` | Local secret-bearing file (gitignored) — **never commit or quote secrets** |

---

## 5. BLE Operational Safety Rules

1. **NEVER send `D0FF/FFD1 0x02`** (factory reset), **`D0FF/FFD1 0x11`** (disconnect/kick), **ANY write to `00006287-3c17-d293-8e48-14fe2e4da212` (`6387`/`6487`, RealSil Silent-Mode DFU OTA)**, or any other RealSil DFU write. The watch is single-bank OTA (`D0FF/FFE1` empty) — a bad DFU risks permanent bricking.
2. **`26 02` (upload trigger):** Authorized **only** through `cli/winrt-ble/WinRtOnlineDial` with explicit per-run user approval (`--confirm`), exact official sequence, zero retries, and a read-only probe afterward. Never use archived Python uploaders in `tools/legacy_probes/`.
3. **Read-Only First:** Always use `tools/ble/watch_probe.py`, `WinRtOnlineDial --query`, or `WinRtGattProbe` for inspection.
4. **Command Spacing:** Keep `>= 200 ms` between BLE control writes; design scripts for clean interruption.
5. **Phone BT Off:** The watch only advertises to PC when disconnected from its bonded phone.
6. **Never auto-run `tools/legacy_probes/`:** Many files there send experimental BLE commands to live hardware.

---

## 6. Test & Commit Policy

- **Always run tests before finishing:** Both `dotnet test cli/winrt-ble/WinRtBle.sln` and `unittest discover -s tools/tests` must pass 100%.
- **No blanket `git add .`:** Stage specific paths only so untracked secrets/binaries never enter git history.
- **Local commits only:** Never push to any remote without explicit user instruction.
