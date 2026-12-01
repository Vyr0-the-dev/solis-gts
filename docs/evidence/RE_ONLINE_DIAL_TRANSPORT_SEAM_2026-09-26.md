# Online Dial Transport Seam — 2026-09-26

## Scope

Added a hardware-independent transport seam for future platform adapters:

- `IOnlineDialTransport`
- `OnlineDialTransportResult`
- `RecordingOnlineDialTransport`

The recording adapter stores copied packet bytes in memory and performs no Bluetooth, filesystem, or network I/O. It is not connected to `BleService` and does not execute packets automatically.

## Tests

Two in-memory tests verify packet byte/order preservation and the no-I/O contract. Fresh result:

```text
Passed: 82
Failed: 0
Skipped: 0
```

The existing CS0067 `BleService` warnings remain. No BLE, OTA, DFU, firmware, or protected artifact was changed. Firmware hash remains `1748504` bytes / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.

## Boundary

This is a seam and test double only. A future WinRT adapter or Bleak adapter must implement `IOnlineDialTransport` separately and remains subject to explicit live-write approval and the dangerous-command rules.
