# Online Dial Coordinator — 2026-09-26

## Scope

`OnlineDialUploadCoordinator` connects the existing pure packet builder, flow planner, transport seam, and response parser without introducing Bluetooth, WinRT, Bleak, or filesystem I/O.

It starts **after** the official handshake. It never generates `26 01` or `26 02`, and it does not connect to `BleService`.

## Behavior

- Builds the packet/flow plan for a dial byte buffer.
- Sends data packets in section order through `IOnlineDialTransport`.
- Waits for `26 03 04` only when the flow planner marks a boundary.
- Sends the final `26 03 00` without inventing a finish ACK requirement.
- Stops on transport rejection or an unexpected response kind.
- Returns sent-packet, SectionReady, and finish counters; it does not claim device success.

## Tests

In-memory tests cover:

- packet order and boundary ACK waiting;
- absence of handshake generation;
- transport rejection stopping before finish;
- wrong ACK kind stopping before finish.

Fresh result:

```text
Passed: 85
Failed: 0
Skipped: 0
```

The existing CS0067 `BleService` warnings remain. No BLE, OTA, DFU, firmware, or protected artifact was changed. Firmware hash remains `1748504` bytes / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
