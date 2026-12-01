# C# Online Dial Response Parsing — 2026-09-26

## Source contract

`jadx/output/classes5/sources/com/yc/pedometer/sdk/WriteCommandToBLE.java` uses:

- `26 03 04` as the section-boundary acknowledgement observed in the online-dial flow;
- `26 03 00` as the final command written by `utedayelse()`.

The decompiled notification callback does not expose a reliable section-number field, so this module does not infer one.

## Implementation

`KadranStudio/Protocol/OnlineDialResponseParser.cs` accepts exactly three bytes and returns an immutable `OnlineDialResponse`:

- `SectionReady` for `26 03 04`;
- `Finished` for `26 03 00`;
- `Unknown` for any other three-byte frame;
- `OnlineDialProtocolException` for any other length.

The parser performs no BLE write, notification subscription, wait, retry, or device action.

## Tests

Added deterministic in-memory tests for both known responses, an unknown frame, and a short frame.

```text
Passed: 72
Failed: 0
Skipped: 0
```

The existing CS0067 `BleService.DeviceLost`/`RssiUpdated` warnings remain. No BLE, OTA, DFU, firmware, or protected artifact was changed. Firmware hash remains `1748504` bytes / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
