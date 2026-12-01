# JL .di Local Feasibility

Date: 2026-06-09

Scope: local files only.

- `Pool Relax.di`
- `spaceman.di`

## Verdict

These files cannot be uploaded directly to QCY Watch GTS.

They can be ported into FaceLab/QCY format if we decode JL subframe compression.

The FaceLab/QCY side is not the blocker. Our QCY compiler already accepts PNG frames and outputs uncompressed RGB565 `.bin` entries. The missing piece is extracting the JL `.di` subframes as real images.

## What Is Confirmed

Both files are valid JL/Jieli-style `.di` containers:

```text
0x00 u16   record_count
0x02 char  "JL"
0x04       24-byte record table
```

Record 0 is global metadata. Records 1..N are layer/resource records.

Each resource blob starts with a second table:

```text
u32 subframe_table_size
u32 subframe_end_offsets[]
bytes compressed_subframes
```

So we can already identify:

- canvas size
- layer position
- layer dimensions
- resource/dynamic type byte
- compression byte
- repeated/shared assets
- number of subframes/digits/icons inside each resource

The subframe payloads were tested against common compressors (`zlib`, `gzip`,
`bz2`, `lzma`) and did not decode. This points to a JL-specific bitmap command
stream rather than a generic compressor.

## Pool Relax.di

- Canvas: 410 x 502
- QCY fit scale: 0.5578
- Fit result on 240 x 280: about 229 x 280, with about 6 px side padding
- Records: 8 total, 7 visual
- Compression: `0x08`
- Unique decoded asset size estimate after QCY scaling: about 59,590 RGB565 bytes
- Full static background fallback: 134,400 RGB565 bytes

Important records:

| JL type | Frames | Size | Meaning guess |
|---:|---:|---:|---|
| `0x0A` | 10 | 63 x 78 | digit set |
| `0x01` | 1 | 63 x 78 | static image |
| `0x07` | 7 | 70 x 23 | weekday/7-frame indicator candidate |
| `0x0A` | 10 | 20 x 23 | small digit set |
| `0x01` | 1 | 114 x 143 | static art |
| `0x01` | 1 | 46 x 190 | static art |

Feasibility: high. It is small, mostly static/digits, and should be the first real port target.

## spaceman.di

- Canvas: 368 x 448
- QCY fit scale: 0.625
- Fit result on 240 x 280: about 230 x 280, with about 5 px side padding
- Records: 23 total, 22 visual/reference records
- Compression: mostly `0x02`, plus shared `0x00` records
- Unique decoded asset size estimate after QCY scaling: about 324,010 RGB565 bytes
- Full static background fallback: 134,400 RGB565 bytes

Important records:

| JL type | Frames | Size | Meaning guess |
|---:|---:|---:|---|
| `0x05` | 5 | 44 x 24 | 5-frame indicator candidate |
| `0x14` | 20 | 63 x 45 | 20-frame indicator candidate |
| `0x02` | 2 | 43 x 24 | 2-frame indicator candidate |
| `0x0A` | 10 | 48 x 85 | digit set |
| `0x0A` | 10 | 29 x 51 | digit set |
| `0x0E` | 14 | 72 x 29 | 14-frame indicator candidate |
| `0x0B` | 11 | 17 x 22 | 11-frame set |
| `0x0F` | 15 | 94 x 97 | 15-frame set |

Feasibility: medium-high. It is larger and has more dynamic packs, but still fits QCY size limits after scaling.

## Why It Should Fit QCY

QCY hard watchface limit is 1,048,576 bytes.

Estimated decoded/scaled asset payloads:

- Pool Relax layer port: about 60 KiB plus headers
- Pool Relax static fallback: about 132 KiB plus headers
- spaceman layer port: about 317 KiB plus headers
- spaceman static fallback: about 132 KiB plus headers

All are comfortably below the safe target of 900 KiB.

## Main Blocker

The JL compressed subframes are not raw RGB565 and not PNG/JPEG/BMP.

Observed compression bytes:

- `0x08` in Pool Relax
- `0x02` in spaceman
- `0x00` shared/reference records in spaceman

Next technical task: implement or obtain a decoder for compression `0x02` and `0x08`.
The container/layer part is already solved enough for import planning.

## Practical Plan

1. Keep `.di` upload disabled. Never send `.di` to the QCY watch.
2. Implement `JlDiExtractor`:
   - split blobs into subframes using the confirmed offset table
   - decode compression `0x02` and `0x08`
   - export PNGs
3. Build `JlDiToFaceLabProject`:
   - scale coordinates to 240 x 280
   - import decoded PNGs as FaceLab assets
   - map obvious digit sets first
4. Compile with the existing QCY compiler to `.bin`.
5. Test Pool Relax first, then spaceman.

## Bottom Line

This is worth doing. The format is structured enough that import is realistic. It is not a blind binary blob problem anymore; it is now specifically a JL subframe compression decoder problem.
