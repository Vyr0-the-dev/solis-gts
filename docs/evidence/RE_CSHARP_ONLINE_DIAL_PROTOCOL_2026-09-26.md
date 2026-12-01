# C# Online Dial Protocol Framing — 2026-09-26

## Source contract

`jadx/output/classes5/sources/com/yc/pedometer/sdk/WriteCommandToBLE.java` defines the deterministic online-dial framing:

- `sendOnlineDialData` starts at section `0`.
- `chunk = maxCommunicationLength - 3`; invalid values fall back to `240`.
- Each data packet is `0x27`, big-endian 16-bit section, payload chunk.
- Exact multiples produce full sections only, followed by `26 03 00`.
- A remainder produces one final partial `0x27` packet before `26 03 00`.
- `260304` waits and ten-section delays are runtime flow control, outside this pure module.

## Implementation

`KadranStudio/Protocol/OnlineDialPacketBuilder.cs` returns an immutable `OnlineDialPacketPlan` containing copied data packets and the finish packet. It performs no BLE, filesystem, or firmware I/O.

## Tests

Added in-memory tests for exact multiples, remainders, fallback chunk size, empty input, and negative length validation.

Fresh result:

```text
Passed: 68
Failed: 0
Skipped: 0
```

The existing CS0067 `BleService` warnings remain. No BLE, OTA, DFU, firmware, or protected artifact was changed; the firmware hash remains `1748504` bytes / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
