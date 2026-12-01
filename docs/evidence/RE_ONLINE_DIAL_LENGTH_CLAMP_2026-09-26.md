# Online Dial Length Clamp Correction — 2026-09-26

## Finding

`WriteCommandToBLE.java:527-532` clamps `maxCommunicationLength` values below 40 to 100 before calculating the section payload size. The C# `OnlineDialPacketBuilder` previously went directly to its 240-byte defensive fallback for small values, which did not match the APK for a real non-negative MTU value.

## Correction

`OnlineDialPacketBuilder` now applies the APK clamp first:

```text
effective max = 100 when requested max < 40
payload chunk = effective max - 3
```

The defensive 240-byte fallback remains for an impossible non-positive effective chunk. Regression tests now use MTU 48 for ordinary multi-packet cases and verify that `maxCommunicationLength = 3` produces a 97-byte payload chunk and three packets.

## Verification

Fresh C# suite:

```text
Passed: 85
Failed: 0
Skipped: 0
```

No BLE, upload, OTA, DFU, or protected artifact was touched. Firmware hash remains `1748504` bytes / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`. Committed as the `fix: match APK communication length clamp` slice; post-commit verification passed 85/85.
