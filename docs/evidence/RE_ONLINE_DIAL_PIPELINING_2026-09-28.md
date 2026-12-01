# Online Dial Pipelining — 2026-09-28

## Change

Added `PipelinedOnlineDialTransport`, a hardware-independent bounded write pipeline:

- preserves packet submission order;
- limits in-flight writes with `MaxInFlight`;
- surfaces inner transport failures during `FlushAsync`;
- exposes `IOnlineDialPipelinedTransport` for the coordinator.

`OnlineDialUploadCoordinator` now flushes the pipeline before waiting for each `SectionReady` boundary and before returning after the finish packet. It still does not generate or send `26 01`/`26 02`.

## Why this can help

The official APK serializes packets through a Handler and adds 20 ms delays after ACKs and every tenth section. A bounded pipeline can keep the Windows GATT write queue occupied while preserving the firmware’s 4096-byte ACK barrier. It does not assume a larger MTU and does not permit writes to cross an ACK boundary.

## Verification

- Full C# suite: 95 passed, 0 failed, 0 skipped.
- No live BLE, no `26 02`, no firmware change.
- Actual throughput improvement remains unproven until a future explicitly approved transport benchmark measures it.
