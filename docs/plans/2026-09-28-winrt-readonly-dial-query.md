# WinRT Read-Only Dial Query Plan — 2026-09-28

## Goal

Add an opt-in `--query` mode to the standalone `WinRtOnlineDial` app that runs **read-only** control queries and prints raw JSON results. No `26 02`, no `0x27` data, no finish command, no retry.

## Queries (all proven read-only in APK source + historical captures)

| Query | Send on 33F1 (WriteWithResponse) | Expected on 33F2 | Value |
|---|---|---|---|
| config | `26 01` | 20 bytes | dial number, 240×280, max dial size, compatibility level, watchface count |
| firmware | `A1` | `A1` + ASCII | e.g. `RH303LDV002985` |
| battery-a2 | `A2` | `A2 <pct?>` | observed `A2 2B` = 43 (conflicts with `E5 11`) |
| battery-e511 | (passive) | `E5 11 00 XX` | observed 81→64 over time |

## Safety

- Gating: explicit `--query` + `--confirm` for any control write; default is a dry-run plan.
- Never send `26 02`, `26 03 00`, `26 05`, `26 06`, `33 01/33 02`, `AB`, `F6`, or anything on `FFD1`.
- No retry. No background/auto flow.
- Log raw bytes for every response so the `A2` vs `E5 11` battery contradiction can be settled.

## Follow-up

After a single live run, add a `FaceLab` "Device Info" panel that surfaces the decoded config, firmware, and the **unreliable** battery readings.
