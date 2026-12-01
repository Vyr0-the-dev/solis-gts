# WinRT Coordinator Adapter — 2026-09-28

## Change

Added `WinRtOnlineDialCoordinatorAdapter` under the WPF protocol layer. It adapts the portable `WinRtOnlineDial.Core` session to the existing `IOnlineDialTransport` and `IOnlineDialResponseSource` contracts.

Behavior:

- All coordinator data packets go to `34F1` with `DataNoResponse` mode.
- `26 03 04` is awaited on `33F2` as `SectionReady`.
- `26 03 00` is awaited on `34F2` as `Finished`.
- Transport failures become rejected `OnlineDialTransportResult` values.
- The adapter never generates `33 02`, `26 01`, `d1 0c`, `26 02`, or any handshake bytes.

The real WinRT session remains in the platform project and is not automatically wired to the WPF upload button yet.

## Verification

- Full C# suite: **105 passed, 0 failed, 0 skipped**.
- No live control/data write was performed.
- Existing four CS0067 `BleService` warnings remain.
- Firmware/protected artifacts unchanged.
