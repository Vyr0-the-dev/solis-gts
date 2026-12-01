# RealSil Deep Analysis Phase 2 — Method Notes

Goal: resolve the four open questions from `RE_REALSIL_BIT21_AUTH_SHA_2026-09-29.md` using offline evidence only.

## Q1 — CRC16 position in the 12-byte DFU header

Hypothesis to test: the decompiled `h/a.java` `c()` method is misaligned. Test by:

1. Re-decompiling `h/a.java` with `--show-bad-code` if jadx CLI is available; otherwise
2. Cross-checking the 16-bit field against the `r` field in `BaseBinInputStream` by reading `h/c.java`, `h/d.java` (the other per-image parsers) and finding the only consistent layout across all 10 subfiles, then
3. Brute-forcing CRC-16 variants over multiple candidate payload windows for each 16-bit field in the header (not just offset 6-7).

## Q2 — TLV254 meaning on bit21

`g/a.java:25-47` accepts 254 as a known type. `BaseBinInputStream.d()` has no `case 254`, so the value is parsed then discarded. Test whether 254=1 appears on any *other* subfile/bank in other RealSil packs, or only on bit21 — that tells us if it is a legacy-selector or a generic flag.

## Q3 — SHA-256 hashed range

`parseImageHeaderEx()` reads `260` (icType 11) or `360` bytes plus 32 bytes, with no hashing. Test by computing SHA-256 over: auth(304), post-DFU payload, the 260-byte image header, and combinations, comparing against the 32 bytes at the tail of that read for all 10 subfiles.

## Q4 — Auth region verifiability

The 304-byte region is opaque to the SDK. Test whether it decrypts/verifies as AES-CTR/GCM/CCM with any key derivable from the pack header, or whether it is a fixed signature blob (compare bit3 vs bit5 prefixes). If neither, record as firmware-internal and stop.
