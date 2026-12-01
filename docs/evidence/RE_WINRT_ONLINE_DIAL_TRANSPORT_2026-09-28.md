# WinRT Online Dial Transport — 2026-09-28

## Implemented

Created a standalone production-shaped transport, separate from the read-only probe:

- `kadran-studio-x/WinRtOnlineDial.Core` (`net8.0`)
  - channel policy (`33F1`, `33F2`, `34F1`, `34F2`)
  - control/data write-mode separation
  - injectable session/notification interface
  - no handshake generation
- `kadran-studio-x/WinRtOnlineDial` (`net8.0-windows10.0.19041.0`)
  - direct `BluetoothLEDevice.FromBluetoothAddressAsync`
  - GATT discovery and CCCD notification enable
  - `33F1` uses `WriteWithResponse`
  - `34F1` uses `WriteWithoutResponse`
  - notification channel preserves raw bytes
  - transport/write/CCCD failures surface as exceptions

The WPF app, `BleService`, upload button, and automatic handshake wiring remain unchanged.

## Verification

- C# suite: **101 passed, 0 failed, 0 skipped**.
- WinRT project build: **0 errors, 0 warnings**.
- No-argument CLI safety check: exit 2 (`--mac is required`).
- Safe live session with exact MAC: connected, discovered endpoints, enabled `33F2`/`34F2` CCCD, and reported `writesPerformed: 0`.
- No `26 01`, `26 02`, bulk data, finish, OTA, or DFU command was sent in this transport verification.

## Follow-up

The transport is ready for a future, separately approved benchmark that supplies the official control handshake and depth-4 pipeline. It does not automatically generate or send the trigger.
