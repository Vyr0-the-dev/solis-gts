# WinRT Online Dial Benchmark — 2026-09-28

## Scope

Added a dry-run-by-default `--benchmark` mode to the standalone WinRT online-dial project. It uses the verified channel split:

- `33F1` control: `WriteWithResponse`
- `34F1` data: `WriteWithoutResponse`
- notifications: `33F2`/`34F2`

The mode does not wire into WPF or `BleService`.

## TDD/implementation

- Portable packet planner in `WinRtOnlineDial.Core` with 241-byte chunks, exact section numbers, final partial packet, and 4096-byte boundary helper.
- Pure packet-planner tests added to the existing C# suite.
- WinRT benchmark runner performs the explicit control handshake, optional single `26 02` trigger, bounded depth-4 data writes, ACK waits at boundaries, and one finish command.
- No automatic retry exists.

## Verification

- Full C# suite: 108 passed, 0 failed, 0 skipped.
- WinRT project build: 0 errors, 0 warnings.
- Dry-run against official `7534_Blue_Dial.bin`:
  - size `1,017,742`
  - SHA-256 `566ADCD58545ADADD4E1021FEC103EAC2DBC1F4A30D9692F4D52C953C0E2A0AE`
  - 4,223 packets
  - 241-byte chunk
  - depth 4
  - `writesPerformed: 0`

## Live benchmark result (approved)

The production WinRT benchmark was run once with explicit approval:

- Blue Dial size: `1,017,742`
- SHA-256: `566ADCD58545ADADD4E1021FEC103EAC2DBC1F4A30D9692F4D52C953C0E2A0AE`
- 4,223 packets
- 248 `26 03 04` ACKs
- depth 4
- handshake: `1.8819793 s`
- data: `46.8079611 s`
- total: `49.2075057 s`
- throughput: `21.233325454011283 KiB/s`
- trigger and finish: sent successfully
- no retry

Compared with the official-app capture baseline (`100.221 s`, `9.92 KiB/s`), this is approximately **2.04× faster** under the measured PC/WinRT conditions. The post-upload read-only WinRT probe reconnected successfully with `writesPerformed: 0`.

The earlier Python/Bleak failures were due to the control-write mode mismatch; the production WinRT path uses `33F1` `WriteWithResponse` and `34F1` `WriteWithoutResponse` correctly.
