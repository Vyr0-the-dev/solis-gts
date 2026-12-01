# WinRT Online Dial Benchmark Plan — 2026-09-28

## Goal

Add a dry-run-by-default benchmark mode to the standalone WinRT online-dial project. With explicit confirmation it may execute the exact control handshake, one `26 02`, bounded depth-4 data writes, ACK-boundary waits, and one finish command. It is not wired to WPF.

## TDD coverage

- packet plan produces 4,223 packets for Blue Dial;
- section numbers and final partial packet are exact;
- benchmark plan never contains handshake/trigger bytes;
- control/data write modes remain separated;
- bounded flush waits for pending writes;
- ACK boundaries are counted;
- no live write occurs without confirmation.

## Safety

- Default is dry-run and does not open a device session.
- `--confirm` is the only gate for `26 02`/data.
- No retry of the trigger or any packet.
- ACK timeout aborts before finish.
- Existing WPF upload path remains untouched.

## Verification

Pure planner/runner tests and a platform build must pass before any live benchmark. A live run requires a new explicit user approval after reporting the dry-run.
