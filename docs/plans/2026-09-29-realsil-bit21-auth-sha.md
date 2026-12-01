# RealSil Bit21 / Auth / SHA Investigation — Plan

## Scope

Offline only. No BLE, no writes, no firmware modification.

## Questions to answer

1. What is the `0x4D47` pack header layout (`f/a.java:88-125`) and how are the 10 subfile records (`12 bytes each`, `k*4=128` bank block) parsed?
2. Why does bit21 use an **alternate MP header** (TLV4=29980 instead of TLV20, TLV17=255, TLV254=1, TLV29=0x7314f564)?
3. What is the 304-byte "auth" region between the 512-byte MP header and the 12-byte DFU header (`BaseBinInputStream.f()` skips it)?
4. What does `parseImageHeaderEx()` (260-byte IC11 region + 32-byte SHA-256) actually verify, and can it be validated offline against the real firmware?
5. Is the SHA-256 / CRC16 in the per-image header computed over the image payload, and can we verify it against the extracted subfiles?

## Method

- Read the exact RealSil source paths: `f/a.java`, `h/a.java`, `h/c.java`, `h/d.java`, `k/a.java`, `BaseBinInputStream.java`, `g/a.java` (MP TLV parser), `r/b.java`.
- Apply the same parser to the 10 real subfiles in `firmware_downloaded.bin` and report which subfiles pass CRC16/SHA validation, which fail, and which are the legacy variants (bit21).
- Produce a per-subfile table: bit, IC type, imageId, version, size, CRC16 (declared vs computed), SHA-256 (declared vs computed), auth-region summary.

## Deliverable

`docs/RE_REALSIL_BIT21_AUTH_SHA_2026-09-29.md` with the per-subfile validation table and explicit open questions. No code changes to the parser unless a specific, testable correction is found.
