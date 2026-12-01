# C# Online Dial Flow Plan — 2026-09-26

## Source contract

`WriteCommandToBLE.sendSectionOnlineDialData(int section)` tracks cumulative payload bytes as `(section + 1) * chunkSize` and compares `cumulative / 4096` with the previous quotient for full sections. A changed quotient means the runtime waits for `26 03 04`. For the trailing partial section, the app returns before the boundary wait and proceeds to the separate `26 03 00` finish command.

## Implementation

`KadranStudio/Protocol/OnlineDialFlowPlanner.cs` consumes the pure `OnlineDialPacketPlan` and emits immutable `OnlineDialFlowStep` records:

- section number and packet bytes;
- cumulative payload bytes;
- `ExpectSectionReady` when a full packet crosses the 4096-byte quotient boundary;
- no wait on a trailing partial packet, matching the APK early return;
- a final non-waiting `IsFinish` step for `26 03 00`.

It does not perform BLE writes, waits, retries, delays, or filesystem I/O.

## Tests

In-memory tests cover small transfers, full-packet 4096-byte boundaries, trailing partial packets, exact multiples, and empty input. Fresh result after the trailing-partial correction:

```text
Passed: 78
Failed: 0
Skipped: 0
```

The existing CS0067 `BleService` warnings remain. No BLE, OTA, DFU, firmware, or protected artifact was changed; firmware hash remains `1748504` bytes / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`. The C# protocol classes remain intentionally orphaned from `BleService`; this model does not implement the observed `26 01`/`26 02` handshake or ACK subscription.
