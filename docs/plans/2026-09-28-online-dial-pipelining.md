# Online Dial Pipelining Plan — 2026-09-28

## Goal

Add a hardware-independent bounded write pipeline for online-dial packets. It may keep up to `MaxInFlight` writes submitted to the underlying transport, but must flush before every `26 03 04` ACK boundary and before the final `26 03 00` command.

## Safety boundary

This slice does not send BLE. It does not generate `26 01` or `26 02`, and it does not connect to `BleService`. A future platform adapter must explicitly preserve packet submission order and honor the flush boundary.

## TDD coverage

- window limit is respected;
- submission order is preserved;
- flush drains all pending writes;
- transport faults surface at flush;
- coordinator flushes before ACK wait and finish;
- existing raw coordinator behavior remains green.

## Verification

C# suite target: 95 passed, 0 failed, 0 skipped. Firmware hash unchanged. No device/write action.
