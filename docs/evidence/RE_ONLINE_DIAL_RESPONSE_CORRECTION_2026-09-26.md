# Online Dial Response Frame Correction — 2026-09-26

## Finding

The historical capture contains valid 2-byte `26 02` and 20-byte `26 01` frames, but `OnlineDialResponseParser` rejected every input whose length was not exactly 3 bytes. That conflated “not a typed ACK/finish frame” with “invalid transport data.”

## Correction

`OnlineDialResponseParser.Parse` now preserves every input length and returns `Unknown` unless the exact 3-byte `26 03 04` or `26 03 00` shape matches. No command bytes are generated or sent; `26 02` remains informational/unknown and is not treated as a safe OTA action.

## Tests

Added short-frame, 20-byte handshake-shaped, and empty-frame regression tests. Fresh result:

```text
Passed: 80
Failed: 0
Skipped: 0
```

The existing CS0067 `BleService` warnings remain. No BLE, firmware, OTA, DFU, or protected artifact was changed. Firmware hash remains `1748504` bytes / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
