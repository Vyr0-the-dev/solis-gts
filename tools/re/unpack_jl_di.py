#!/usr/bin/env python3
"""
JieLi / Hello Watch 3+ `.di` watchface unpacker & library.

Decoded container format (verified against Pool Relax.di and spaceman.di):
  - 0x00: u16 LE record_count
  - 0x02: ASCII "JL"
  - 0x04: record_count x 24-byte records:
      <HHHBBHHHHII:
        wtype      : u16 (1=bg/static, 2=anim, 50=HH, 51=MM, 52=month, 53=day,
                          54=hour_hand, 55=min_hand, 59=SS, 100=weekday, 101=BT,
                          102=battery, 103=AM/PM, 150=steps, 152=HR, 153=dist,
                          154/155=sleep, 156=unread, 180=touch_zone)
        x, y       : u16, u16 (top-left, or pivot center for hands 54/55/56)
        nframes    : u8
        comp       : u8 (0=no pixel data, 2=RGB565-BE RLE, 8=ARGB8565-BE RLE)
        flags      : u16
        w, h       : u16, u16
        reserved   : u16
        data_offset: u32 (absolute offset to subframe offset table)
        param      : u32 (digit pitch, (pivot_y<<16)|pivot_x, or (interval_ms<<16)|frames)

  - Subframe table at data_offset:
      u32 table_bytes (= (nframes + 1) * 4)
      u32 subframe_rel_offsets[nframes + 1]

  - Pixel encoding per subframe:
      * Analog hands (wtype in {54, 55, 56}) or raw stride match:
        uncompressed 4-byte-aligned rows of RGB565-BE (comp=2) or A+RGB565-BE (comp=8).
      * RLE frames (comp=2 or comp=8):
        h x u32 LE row table: row_offset = entry & 0x1FFFFF, row_len = entry >> 21.
        Each row is PackBits-like RLE:
          tag & 0x80: repeat (tag & 0x7F) copies of next pixel (2B or 3B)
          else:       literal (tag) pixels (tag * 2B or tag * 3B)
"""

from __future__ import annotations

import argparse
import json
import struct
from dataclasses import asdict, dataclass
from pathlib import Path
from PIL import Image


@dataclass
class DiRecord:
    index: int
    wtype: int
    x: int
    y: int
    nframes: int
    comp: int
    flags: int
    w: int
    h: int
    reserved: int
    data_offset: int
    param: int


@dataclass
class DiWatchface:
    path: Path
    canvas_w: int
    canvas_h: int
    records: list[DiRecord]
    frames_by_offset: dict[int, list[Image.Image]]

    def get_frames(self, rec: DiRecord) -> list[Image.Image]:
        return self.frames_by_offset.get(rec.data_offset, [])

    def find_record(self, wtype: int, index: int | None = None) -> DiRecord:
        matches = [r for r in self.records if r.wtype == wtype]
        if index is not None:
            for r in matches:
                if r.index == index:
                    return r
        if not matches:
            raise KeyError(f"Record wtype={wtype} not found in {self.path.name}")
        return matches[0]


def rgb565_be_to_rgb(val: int) -> tuple[int, int, int]:
    r = ((val >> 11) & 0x1F) * 255 // 31
    g = ((val >> 5) & 0x3F) * 255 // 63
    b = (val & 0x1F) * 255 // 31
    return (r, g, b)


def decode_subframe(sf: bytes, w: int, h: int, comp: int, wtype: int) -> Image.Image:
    if comp == 5:
        # JL comp=5: 16 x 4B ARGB palette + h x u32 row table + 1-byte-per-pixel A4I4 PackBits RLE
        palette = [(sf[i * 4 + 1], sf[i * 4 + 2], sf[i * 4 + 3]) for i in range(16)]
        body = sf[64:]
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        px = img.load()
        for y in range(h):
            entry = struct.unpack_from("<I", body, y * 4)[0]
            ro = entry & 0x1FFFFF
            rl = entry >> 21
            row = body[ro : ro + rl]
            pos = 0
            x = 0
            while pos < len(row) and x < w:
                tag = row[pos]
                pos += 1
                if tag & 0x80:
                    cnt = tag & 0x7F
                    bval = row[pos]
                    pos += 1
                    a = (bval >> 4) * 17
                    r, g, b = palette[bval & 0x0F]
                    col = (r, g, b, a)
                    for _ in range(cnt):
                        if x < w:
                            px[x, y] = col
                            x += 1
                else:
                    cnt = tag
                    for _ in range(cnt):
                        bval = row[pos]
                        pos += 1
                        a = (bval >> 4) * 17
                        r, g, b = palette[bval & 0x0F]
                        if x < w:
                            px[x, y] = (r, g, b, a)
                            x += 1
            if x != w:
                raise ValueError(f"comp=5 Row {y} width mismatch: decoded {x} != expected {w}")
        return img

    if comp not in (2, 8):
        raise ValueError(f"Unsupported JL .di compression mode: {comp}")
    bpp = 2 if comp == 2 else 3
    stride4 = ((w * bpp + 3) // 4) * 4

    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    # Analog hands (54=hour, 55=min, 56/57=sec) and raw-stride blobs store uncompressed 4-byte-aligned rows
    is_raw = False
    if wtype in (54, 55, 56, 57):
        is_raw = True
    elif len(sf) == stride4 * h and len(sf) >= 4:
        e0 = struct.unpack_from("<I", sf, 0)[0]
        if (e0 & 0x1FFFFF) != h * 4:
            is_raw = True

    if is_raw:
        for y in range(h):
            row = sf[y * stride4 : y * stride4 + w * bpp]
            for x in range(w):
                off = x * bpp
                if comp == 2:
                    val = (row[off] << 8) | row[off + 1]
                    r, g, b = rgb565_be_to_rgb(val)
                    px[x, y] = (r, g, b, 255)
                else:
                    a = row[off]
                    val = (row[off + 1] << 8) | row[off + 2]
                    r, g, b = rgb565_be_to_rgb(val)
                    px[x, y] = (r, g, b, a)
        return img

    for y in range(h):
        entry = struct.unpack_from("<I", sf, y * 4)[0]
        ro = entry & 0x1FFFFF
        rl = entry >> 21
        row = sf[ro : ro + rl]
        pos = 0
        x = 0
        while pos < len(row) and x < w:
            tag = row[pos]
            pos += 1
            if tag & 0x80:
                cnt = tag & 0x7F
                if comp == 2:
                    val = (row[pos] << 8) | row[pos + 1]
                    pos += 2
                    r, g, b = rgb565_be_to_rgb(val)
                    col = (r, g, b, 255)
                else:
                    a = row[pos]
                    val = (row[pos + 1] << 8) | row[pos + 2]
                    pos += 3
                    r, g, b = rgb565_be_to_rgb(val)
                    col = (r, g, b, a)
                for _ in range(cnt):
                    if x < w:
                        px[x, y] = col
                        x += 1
            else:
                cnt = tag
                for _ in range(cnt):
                    if comp == 2:
                        val = (row[pos] << 8) | row[pos + 1]
                        pos += 2
                        r, g, b = rgb565_be_to_rgb(val)
                        col = (r, g, b, 255)
                    else:
                        a = row[pos]
                        val = (row[pos + 1] << 8) | row[pos + 2]
                        pos += 3
                        r, g, b = rgb565_be_to_rgb(val)
                        col = (r, g, b, a)
                    if x < w:
                        px[x, y] = col
                        x += 1
        if x != w:
            raise ValueError(f"Row {y} width mismatch: decoded {x} != expected {w}")
    return img


def decode_p71_comp2(data: bytes, doff: int, w: int, h: int) -> Image.Image:
    """Decode Colmi P71 (00 00 magic) comp=2 RGB565-BE run-length frame.

    Row table has h x u32 LE entries: (nruns << 24) | row_rel_offset.
    When nruns == w, the row is stored uncompressed as w x 2B RGB565-BE pixels;
    otherwise it holds nruns x 3B runs of [count: u8, rgb565_be: u16].
    """
    img = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    px = img.load()
    for y in range(h):
        entry = struct.unpack_from("<I", data, doff + y * 4)[0]
        ro = entry & 0xFFFFFF
        nruns = entry >> 24
        pos = doff + ro
        if nruns == w:
            for x in range(w):
                val = (data[pos] << 8) | data[pos + 1]
                pos += 2
                r, g, b = rgb565_be_to_rgb(val)
                px[x, y] = (r, g, b, 255)
            continue
        x = 0
        for _ in range(nruns):
            cnt = data[pos]
            val = (data[pos + 1] << 8) | data[pos + 2]
            pos += 3
            r, g, b = rgb565_be_to_rgb(val)
            col = (r, g, b, 255)
            for _ in range(cnt):
                if x < w:
                    px[x, y] = col
                    x += 1
    return img


def decode_p71_comp5_frame0(data: bytes, doff: int, cx: int, cy: int) -> tuple[Image.Image, int, int]:
    """Decode Colmi P71 comp=5 quadrant-rotated analog hand Frame 0 (0 deg upright).

    Layout at doff:
      - 16 x 8B angle table: <IHH (frame_rel_off, y0, y1)
      - Frame 0 at doff + frame_rel_off:
          (y1 - y0 + 1) x 4B row table: <HBB (row_rel_off, x0, width)
          Each row payload: [width alpha bytes] + [width x 2B RGB565-BE pixels]
    Returns (cropped RGBA image, piv_x, piv_y).
    """
    f0_off, y0, y1 = struct.unpack_from("<IHH", data, doff)
    nrows = y1 - y0 + 1
    f0 = data[doff + f0_off :]
    rows = [struct.unpack_from("<HBB", f0, r * 4) for r in range(nrows)]
    non_empty = [(x0, rw) for _, x0, rw in rows if rw > 0]
    min_x = min(x0 for x0, _ in non_empty)
    max_x = max(x0 + rw for x0, rw in non_empty)
    w = max_x - min_x
    img = Image.new("RGBA", (w, nrows), (0, 0, 0, 0))
    px = img.load()
    for r, (roff, x0, rw) in enumerate(rows):
        if rw == 0:
            continue
        alpha_base = roff
        rgb_base = roff + rw
        for dx in range(rw):
            a = f0[alpha_base + dx]
            p = rgb_base + dx * 2
            val = (f0[p] << 8) | f0[p + 1]
            rc, gc, bc = rgb565_be_to_rgb(val)
            px[x0 - min_x + dx, r] = (rc, gc, bc, a)
    piv_x = max(0, min(w - 1, cx - min_x))
    piv_y = max(0, min(nrows - 1, cy - y0))
    return img, piv_x, piv_y


def load_di(path: Path) -> DiWatchface:
    data = path.read_bytes()
    if len(data) < 28 or data[2:4] not in (b"JL", b"\x00\x00"):
        raise ValueError(f"Invalid JL/P71 .di watchface: {path}")
    is_p71 = data[2:4] == b"\x00\x00"
    count = struct.unpack_from("<H", data, 0)[0]
    records: list[DiRecord] = []
    frames_by_offset: dict[int, list[Image.Image]] = {}

    for i in range(count):
        off = 4 + i * 24
        wtype, x, y, nframes, comp, flags, w, h, res, doff, param = struct.unpack_from("<HHHBBHHHHII", data, off)
        if is_p71:
            if comp == 2:
                if doff not in frames_by_offset:
                    frames_by_offset[doff] = [decode_p71_comp2(data, doff, w, h)]
                rec = DiRecord(i, wtype, x, y, max(1, nframes), comp, flags, w, h, res, doff, param)
            elif comp == 5:
                hand_img, piv_x, piv_y = decode_p71_comp5_frame0(data, doff, x, y)
                frames_by_offset[doff] = [hand_img]
                rec = DiRecord(i, wtype, x, y, 1, comp, flags, hand_img.width, hand_img.height, res, doff, (piv_y << 16) | piv_x)
            else:
                rec = DiRecord(i, wtype, x, y, nframes, comp, flags, w, h, res, doff, param)
            records.append(rec)
            continue

        rec = DiRecord(i, wtype, x, y, nframes, comp, flags, w, h, res, doff, param)
        records.append(rec)
        if comp != 0 and nframes > 0 and doff not in frames_by_offset:
            t_bytes = struct.unpack_from("<I", data, doff)[0]
            offs = struct.unpack_from(f"<{t_bytes // 4}I", data, doff)
            frames: list[Image.Image] = []
            for fi in range(len(offs) - 1):
                sf = data[doff + offs[fi] : doff + offs[fi + 1]]
                frames.append(decode_subframe(sf, w, h, comp, wtype))
            frames_by_offset[doff] = frames

    canvas_w = records[0].w if records else 0
    canvas_h = records[0].h if records else 0
    return DiWatchface(path=path, canvas_w=canvas_w, canvas_h=canvas_h, records=records, frames_by_offset=frames_by_offset)


def main() -> int:
    parser = argparse.ArgumentParser(description="Unpack JieLi/HelloWatch .di watchface to PNG layers + manifest")
    parser.add_argument("di_file", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    wf = load_di(args.di_file)
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source": str(args.di_file),
        "canvas": [wf.canvas_w, wf.canvas_h],
        "records": [asdict(r) for r in wf.records],
    }
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    saved = 0
    seen: set[int] = set()
    for rec in wf.records:
        if rec.comp == 0 or rec.data_offset in seen:
            continue
        seen.add(rec.data_offset)
        for fi, im in enumerate(wf.get_frames(rec)):
            im.save(args.out / f"rec{rec.index:02d}_t{rec.wtype}_f{fi:02d}.png")
            saved += 1

    print(f"Unpacked {args.di_file.name} ({wf.canvas_w}x{wf.canvas_h}): {len(wf.records)} records, {saved} PNGs -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
