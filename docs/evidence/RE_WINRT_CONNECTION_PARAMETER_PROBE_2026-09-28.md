# WinRT Connection Parameter Probe — 2026-09-28

## Purpose

The read-only WinRT probe now accepts `--prefer-throughput`. When explicitly requested, it attempts the Windows 11 `BluetoothLEDevice.RequestPreferredConnectionParameters(ThroughputOptimized)` API and reports the current connection interval, latency, timeout, and PHY.

This is a connection-level preference request, not a GATT write. The probe still:

- performs no characteristic write;
- subscribes no CCCD;
- sends no bind/time/handshake command;
- sends no `26 01`, `26 02`, `0x27`, or finish packet.

The current 19041 projection does not expose the Windows 11 request/preset types, so the session uses reflection and returns `unsupported` when the runtime API is absent.

## Verification

- C# suite: 96 passed, 0 failed, 0 skipped.
- WinRT build: 0 errors, 0 warnings.
- An explicitly approved read-only live probe was later run: GATT/identity enumeration succeeded, but the runtime returned `connection.supported=false`, `requestStatus=unsupported`.
- The live probe sent no GATT write, CCCD subscription, `26 01`, or `26 02`.

A future Windows 11 build/runtime may expose the API; the current runtime did not.

## Live result (approved read-only run)

With the user-approved `--mac 78:02:B7:E1:28:10 --read-identity --prefer-throughput` invocation:

- GATT enumeration succeeded.
- Identity name: `QCY Watch GTS-2810`.
- Battery: 100, explicitly unreliable.
- Connection report: `supported=false`, `requestStatus="unsupported"`.
- No interval/latency/PHY values were available from the current runtime projection.
- No GATT write, CCCD subscription, `26 01`, or `26 02` was sent.

The negative result means the documented Windows 11 API was not available through the current runtime/SDK surface; it is not evidence that the peripheral rejected the request.
