# Live Online-Dial Upload — Safety Gate — 2026-09-26

## Dry-run result

The official artifact was validated read-only:

```text
File: watchfaces/qcy_store/WA22GTSA_35572/bin/7534_Blue_Dial.bin
Size: 1,017,742 bytes
SHA-256: 566adcd58545adadd4e1021fec103eac2dbc1f4a30d9692f4d52c953c0e2a0ae
Chunk size: 241 bytes
Packets: 4,223
Final payload: 240 bytes
```

The C# packet plan and historical capture both use `0x27`, big-endian section numbers, and a final `26 03 00`.

## Why no live upload was sent

The inspected uploaders (`tools/ble_worker.py`, `tools/watchface_studio.py`, and `tools/upload_anim_test.py`) all require the normal phone flow before data packets:

1. bind `33 01`
2. time sync `A3 ...`
3. OTA trigger `26 02`
4. `0x27` data packets
5. `26 03 00` finish

`AGENTS.md` explicitly prohibits sending `26 02` because it may start an OTA/reset path. Sending only the later `0x27` packets without the required handshake would not be a valid controlled upload and could leave the watch in an unpredictable state. No existing uploader was executed, and no partial packet sequence was sent.

## Current device state

Read-only GATT and identity reads completed successfully before this dry-run. No write, OTA, DFU, upload, reset, or factory-reset command was sent.

A real upload remains blocked until the safety policy is explicitly revisited or a verified non-`26 02` transport is discovered from primary evidence.
