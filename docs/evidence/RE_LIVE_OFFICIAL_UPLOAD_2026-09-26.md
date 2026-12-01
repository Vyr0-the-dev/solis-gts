# Live Official QCY Upload Capture — 2026-09-26

## Session

- Session: `recon/snoop_sessions/20260926_014106_official_dial_upload`
- Actor: the official QCY Android app, operated by the user on the phone
- Agent action: ADB launch of `FirstStartActivityV2`; the agent did not tap the upload confirmation
- Agent BLE writes: none

The phone-side official flow performed the actual watch upload. The repository’s prohibited `26 02` command was observed only as a phone-app write; the PC-side uploader was not used.

## Confirmed capture observations

After filtering the `h=0018` `WCMD` stream to actual `0x27` packets:

- 4,223 dial packets
- section numbers contiguous `0..4222`
- 4,222 packets of 244 bytes (3-byte header + 241-byte payload)
- 1 final packet of 243 bytes (3-byte header + 240-byte payload)
- reconstructed payload: 1,017,742 bytes
- reconstructed SHA-256: `566adcd58545adadd4e1021fec103eac2dbc1f4a30d9692f4d52c953c0e2a0ae`
- byte-for-byte equal to `qcy_files_after/Blue Dial.bin`
- 248 `26 03 04` notifications and one `26 03 00` notification
- ACK boundary count matches `((section + 1) * 241) // 4096`
- `26 01` capability response observed; its compatibility byte is `2`
- one phone-app `26 02` write observed
- 14 `d10c02` writes observed
- no `fc00`, `urpc`, `_link_up`, `lsdir_svc`, `msh_exec`, or `fal` signature observed
- no events on the candidate FAL/uRPC handles (`6001/6002/6101/6102/ffd1/6387/6487/fd03/fd04`)

## Confidence interpretation

This is a **confirmed historical official-app capture for one session**. It confirms the 0x27 framing, section numbering, ACK cadence, finish frame, and the watch-bound Blue Dial bytes for that session. It does not prove that every firmware variant uses the same handshake or that the watch accepted every possible dial.

The observed `26 02` is evidence that the official app uses a trigger/handshake step, not permission for the PC-side uploader to send it. `AGENTS.md` still prohibits PC-side `26 02`.

## Collection issue and fix

The first `finish_snoop_session.ps1` run collected the bugreport, normalized 3,625,423 bytes of btsnoop, and pulled the QCY files, but `parse_btsnoop.py` crashed on a truncated ATT discovery frame with `attr_len=3`. The crash was in the offline parser, not the capture or watch.

Fixes:

- malformed ATT group lengths now return no entries;
- the caller consumes the entry list safely;
- a stdlib regression suite covers malformed, complete, and truncated group records;
- PowerShell native-command output is written as UTF-8 instead of mixed UTF-16 redirection.

Verification: `python -m unittest discover -s tools/tests -p 'test_*.py' -v` → 3 passed; PowerShell syntax parse → OK. A manual retry parsed the full capture and produced 4,636 ATT events and the upload statistics above.

The repaired `finish_snoop_session.ps1` was rerun successfully after the parser fix; it regenerated UTF-8 `decoded_att.txt`, `att_summary.md`, and `SHA256SUMS.txt` without a parser traceback. The offline packet comparison and the C# suite remain independent of device writes. Post-fix verification: 82 C# tests passed, 3 stdlib parser tests passed, and the full 3,625,423-byte normalized capture parsed with exit code 0.

No BLE write, OTA, DFU, upload, reset, or factory-reset command was sent by the agent. No firmware/protected artifact was modified.
