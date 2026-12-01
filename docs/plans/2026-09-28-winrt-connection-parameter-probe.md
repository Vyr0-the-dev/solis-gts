# WinRT Connection Parameter Probe Plan — 2026-09-28

## Goal

Add an opt-in `--prefer-throughput` mode to the existing read-only WinRT probe. It may request Windows 11 `ThroughputOptimized` preferred connection parameters and report the observed interval/latency/timeout/PHY. It must not write GATT, subscribe CCCD, or send handshake/upload bytes.

## Implementation

- Portable option/report models remain in `WinRtGattProbe.Core`.
- The platform probe uses reflection because the current 19041 projection does not expose the Windows 11 request/preset types at compile time.
- Unsupported OS/SDK returns an explicit `unsupported` report.
- The request object is retained for the session lifetime and disposed safely.

## Verification before any live run

- C# suite: 96 passed, 0 failed, 0 skipped.
- WinRT build: 0 errors, 0 warnings.
- An approved read-only live probe was run; the current runtime reported the connection-parameter API as unsupported. No GATT write/handshake was sent.
