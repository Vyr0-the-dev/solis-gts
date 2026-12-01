# Online Dial Trailing-ACK Correction — 2026-09-26

## Finding

The first flow model applied the 4096-byte ACK rule to every data packet. The APK’s `sendSectionOnlineDialData()` early-returns for the trailing partial section, so the final partial packet must not generate an ACK wait. The official capture audit confirmed a 240-byte final packet with no trailing `26 03 04`.

## Correction

`OnlineDialFlowPlanner` now detects:

```csharp
section == last && packet.Length - 3 < packetPlan.PayloadChunkSize
```

and suppresses `ExpectSectionReady` only for that trailing partial packet. Full packets at the same boundary still wait, and exact-multiple transfers are unchanged.

## Regression tests

Added/updated cases:

- 4097 bytes with chunk 100: trailing section 40 has no wait even though the cumulative formula crosses 4096.
- 4197 bytes: full section 40 waits; trailing partial section 41 does not.
- 4100 bytes: exact-multiple final full section 40 still waits.

Fresh result:

```text
Passed: 78
Failed: 0
Skipped: 0
```

The four existing CS0067 `BleService` warnings remain. The C# protocol classes are still not connected to a real BLE transport, and no device write was performed. The firmware hash remains `1748504` bytes / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`. Commit: `e139e52 fix: avoid trailing dial ack wait`.
