# PC-Side Official-Sequence Blue Dial Upload — 2026-09-28

## Authorization and scope

The user explicitly authorized one live PC-side send using the verified official-app sequence and accepted the `26 02` reset/OTA risk. The send was executed once only, with no retries.

A temporary one-shot script was used from `%TEMP%\opencode`; the repository’s legacy `tools/ble_worker.py` was **not** executed because it does not match the captured protocol.

## Exact sequence executed

1. `33F1`: bind `33 02 01 68 75 19`
2. `33F2`: bind response `33 04 01`
3. `33F1`: local time sync `A3 ...`
4. `33F1`: capability query `26 01`
5. `33F2`: capability response (20 bytes)
6. `33F1`/`33F2`: `d1 0c 02` → `d1 0c 00`, repeated 14 times
7. `33F1`: single authorized trigger `26 02`
8. `34F1`: 4,223 `0x27` packets
9. `33F2`: 248 `26 03 04` ACKs at the expected 4096-byte boundaries
10. `34F1`: final `26 03 00` sent exactly once

## Data integrity

- File: verified `Blue Dial.bin`
- Size: `1,017,742` bytes
- SHA-256: `566adcd58545adadd4e1021fec103eac2dbc1f4a30d9692f4d52c953c0e2a0ae`
- Packets: `4,223`
- Payload chunk: 241 bytes
- Final payload: 240 bytes
- No timeout, abort, or retry occurred
- Finish command was sent once

## Post-send read-only check

A separate WinRT read-only probe reconnected after the send:

- Device name: `QCY Watch GTS-2810`
- GATT enumeration succeeded
- Battery characteristic returned 100, marked unreliable
- No additional write/handshake was sent

Transport-level upload completion is confirmed. Visual confirmation that the watch screen changed to Blue Dial is still a human observation and is not inferred from GATT identity data.

## Evidence status

This upgrades the PC-side official-sequence transport from source-derived to **confirmed for one Blue Dial transfer**. It does not prove that every firmware revision accepts the same handshake, that all dial sizes work, or that the watchface is visually identical to the reference.

No firmware, protected binary, layout, or unrelated repository file was modified. The temporary sending script was outside the repository and is not a supported production uploader.

@1988@