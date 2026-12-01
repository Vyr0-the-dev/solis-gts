# WinRT Read-Only GATT Probe — 2026-09-26

## Scope

Added a standalone Windows-platform probe without changing the active WPF/test TFMs:

- `kadran-studio-x/WinRtGattProbe.Core` — portable `net8.0` options/report models
- `kadran-studio-x/WinRtGattProbe` — `net8.0-windows10.0.19041.0` WinRT executable

The probe resolves an exact Bluetooth address, enumerates GATT services/characteristics/descriptors, and optionally reads only `2A00` and `2A19`. It has no write method, no CCCD subscription, no handshake, no OTA/DFU, and no upload path.

## API feasibility

A temporary compile probe verified that the installed Windows SDK projection supports:

- `Windows.Devices.Bluetooth.BluetoothLEDevice`
- `BluetoothLEAdvertisementWatcher`
- `Windows.Devices.Bluetooth.GenericAttributeProfile.GattCharacteristic`
- `Windows.Devices.Enumeration`

The first probe at plain `net8.0-windows` failed to resolve WinRT. The platform TFM `net8.0-windows10.0.19041.0` builds the real probe with 0 errors and 0 warnings. A separate `WinRtGattProbe.Core` project keeps portable parsing/testable models free of Windows dependencies and avoids changing the active WPF TFM.

## Verification

- Portable option tests: 6 passed
- Full C# suite: 91 passed, 0 failed, 0 skipped
- WinRT project build: 0 errors, 0 warnings
- No-argument safety check: exit code 2 with `--mac is required`
- No live device/BLE command was run in this slice
- No firmware/protected artifact changed

The `2A19` value, if read in a later explicitly approved run, must be treated as unreliable; the report model marks it non-authoritative.

## Live read-only verification

A live WinRT run with exact MAC `78:02:B7:E1:28:10` completed successfully with `--read-identity`:

- device name: `QCY Watch GTS-2810`
- GATT services/characteristics/descriptors enumerated
- identity name read from the correct `1800` Generic Attribute service / `2A00` characteristic
- battery value read as `100`, explicitly marked unreliable
- no write, CCCD subscription, handshake, OTA, DFU, or upload

The first live attempt exposed a real probe bug: the code looked for `2A00` under `180A` Device Information, but the live watch exposes it under `1800`. The service UUID was corrected and the read-only probe was rerun successfully. The unsupported spelling `--read` fails during argument parsing before any device I/O; the supported option is `--read-identity`.

## Next gate

A live read-only run can be performed separately with an exact MAC after the user confirms the watch/phone state. No write-capable transport is implemented yet. Any future write adapter requires a separate plan and explicit approval; `26 02` remains prohibited from PC-side code.
