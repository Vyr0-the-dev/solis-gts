# JL .di Import Compatibility Research

Date: 2026-06-09

## Short Answer

`Pool Relax.di` and `spaceman.di` are valid JL/Jieli-style `.di` watchfaces, not QCY/UTE `.bin` watchfaces. They are not directly upload-compatible with QCY Watch GTS.

They are still useful for FaceLab: we can import them as a foreign watchface format, extract the visual assets/layer layout, scale/recompose to the QCY 240 x 280 canvas, then compile a new QCY-compatible `.bin`.

## Sources Checked

- XDA thread: "JL Cli - Hello Watch 3 Watchface tool" documents `jlcli --unpack watchface.di`, `jlcli --pack watchface.json`, Hello Watch 3+ support, and notes that `frame_type` and `compression` matter.
- JL gallery: `https://jlide.myddns.me/wf`
  - Public watch list: `GET /api/watch/list`
  - Public catalog page data: `POST /catalog/paginate/{watch_id}`
  - Preview/download URLs: `/wf/preview/{guid}.{ext}` and `/wf/bin/{guid}.di`

## Local Samples

### Pool Relax.di

- SHA256: `B7E17315307B1DF1BD4CEE678C7F1AD180A23B8390A0B17B43D821D84367F7A4`
- File size: 245,768 bytes
- Magic: `JL`
- Canvas: 410 x 502
- Record count: 8 total, 7 visual
- Data start: `0xC4`
- Observed behavior/compression bytes:
  - behavior byte `0x0A`: 3 records
  - behavior byte `0x01`: 3 records
  - behavior byte `0x07`: 1 record
  - compression byte `0x08`: all visual records
- JL gallery match:
  - watch id: `4`
  - name: `Pool Relax`
  - guid: `4ba9cfefac4244be`
  - bin: `https://jlide.myddns.me/wf/bin/4ba9cfefac4244be.di`
- Remote download hash matches the local file exactly.

### spaceman.di

- File size: 306,712 bytes
- Magic: `JL`
- Canvas: 368 x 448
- Record count: 23 total, 22 visual/reference records
- Data start: `0x22C`
- Observed behavior/compression bytes:
  - behavior byte `0x0A`: 9 records
  - behavior byte `0x00`: 6 records
  - behavior byte `0x02`: 2 records
  - behavior bytes `0x05`, `0x14`, `0x0E`, `0x0B`, `0x0F`: 1 record each
  - compression byte `0x02`: 16 records
  - compression byte `0x00`: 6 records
- Likely device family: Hello Watch 3 / Hello Watch 3+ 368 x 448 profile.

## Observed `.di` Layout

From both local files:

```text
0x00 u16   record_count
0x02 char  "JL"
0x04       record table, record_count * 24 bytes
```

Record 0 appears to be global metadata:

```text
u32 version
...
u16 canvas_width
u16 canvas_height
...
u32 data_start
```

Records 1..N appear to be layer/resource records:

```text
u16 x
u16 y
u16 frame_or_resource_id
u8  behavior/type byte
u8  compression byte
u16 flags
u16 width
u16 height
u16 reserved
u32 data_offset
u32 param/index
```

The final `u32` is not blob size. Real blob sizes are derived by sorting unique `data_offset` values and measuring to the next offset or EOF.

## Compatibility With FaceLab/QCY

Direct compatibility: no.

Reason:

- QCY Watch GTS uses UTE/Yucheng watchface `.bin` files uploaded over the 33f1/34f1 BLE path.
- JL `.di` is a different container used by Hello Watch/JL/Jieli family devices.
- The canvases are different:
  - QCY: 240 x 280
  - Pool Relax: 410 x 502
  - spaceman: 368 x 448

Conversion compatibility: yes, likely.

Minimum conversion path:

1. Parse `.di` table and identify records/assets.
2. Decode compression `0x02` and `0x08`, or use `jlcli --unpack` if we can obtain/trust the binary.
3. Export each frame/layer as PNG.
4. Recompose on a 240 x 280 FaceLab canvas.
5. Map supported dynamic widgets into QCY watchface entries.
6. Compile a new QCY `.bin`.
7. Upload only the generated QCY `.bin`, never the original `.di`.

Fast smoke-test path:

1. Use JL gallery preview image as a static background.
2. Fit-to-height into QCY 240 x 280, leaving about 5 px side padding for these aspect ratios.
3. Compile a static QCY `.bin`.
4. Upload to validate visual scaling only.

That smoke test will not preserve dynamic time/battery/steps; it only proves the artwork can be carried over.

## FaceLab Import Plan

Recommended importer stages:

1. `JlDiAnalyzer`
   - Validate magic/count/data start.
   - Read record table.
   - Emit a safe JSON summary.

2. `JlGalleryClient`
   - List public watches via `/api/watch/list`.
   - Page catalog via `/catalog/paginate/{watch_id}`.
   - Whitelist returned fields only: name, guid, preview URL, bin URL, dimensions, download count.
   - Do not store author email/password-hash metadata returned by the public API.

3. `JlAssetExtractor`
   - First try official `jlcli --unpack`.
   - If unavailable, implement decompression for observed compression bytes `0x02` and `0x08`.
   - Save PNG frames and a FaceLab import manifest.

4. `QcyPorter`
   - Scale/crop assets to 240 x 280.
   - Convert known dynamic widgets to QCY entries.
   - Fallback unsupported widgets to static images/placeholders.

## Current Tooling Added

- `tools/analyze_jl_di.py`
  - Read-only `.di` parser/analyzer.
  - Produces Markdown reports:
    - `docs/Pool Relax.jl-di-analysis.md`
    - `docs/spaceman.jl-di-analysis.md`
- `tools/jl_catalog_probe.py`
  - Read-only JL gallery probe.
  - Lists public device profiles and catalog watchfaces.
  - Stores only sanitized fields needed for FaceLab research.
  - Supports client-side `--contains` filtering because the site search can return broad matches.

## Next Best Test

Start with Pool Relax because the remote catalog match is confirmed and the file is smaller/simple:

1. Make a static QCY port from the JL preview.
2. Upload that QCY `.bin` to confirm visual scaling on the watch.
3. Then extract real `.di` assets and replace the static preview with actual layers.
