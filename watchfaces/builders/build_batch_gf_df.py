#!/usr/bin/env python3
"""Compile all 17 GloryFit (native UTE) + 38 unique Da Fit watchfaces to QCY Watch GTS 240x280 RLE."""
from __future__ import annotations

import json
import math
import os
import struct
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS")
BUILDERS = ROOT / "watchfaces" / "builders"
sys.path.insert(0, str(BUILDERS))

from build_cartier_santos import composite_rotated_hand
from lunar_common import (
    SCREEN_W,
    SCREEN_H,
    load_font,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)
from rle_codec import compress_watchface_bin, is_compressed_type_id

MA = ROOT / "research" / "multi_apps"
PICKS_DIR = MA / "picks_84"
BINS_DIR = PICKS_DIR / "bins"
DF_DIR = PICKS_DIR / "unpacked_df"
CUSTOM_DIR = ROOT / "watchfaces" / "custom"

CX, CY = 120, 140
BLACK = (0, 0, 0)

# Curated clean names for all 17 GF + 38 DF dials
GF_NAMES = {
    "GF-103221": "Neon Outline 0930",
    "GF-100538": "Crimson Chrono GTS",
    "GF-104453": "Guilloche Noir",
    "GF-104314": "Pop Skate Graphic",
    "GF-103117": "Bento Health Pro",
    "GF-112828": "Fuji Blossom",
    "GF-100546": "Retro Pop Strip",
    "GF-113476": "Royal Ornate Blue",
    "GF-103473": "Emerald Ring Dial",
    "GF-103214": "Bauhaus Color Pop",
    "GF-336":    "Dusk Stripes 1245",
    "GF-103194": "Lime Pop Analog",
    "GF-113484": "Forest Roman Steel",
    "GF-108263": "Violet Ring Minimal",
    "GF-107424": "Jazz Neon Arcade",
    "GF-107393": "Astro Casio LCD",
    "GF-107521": "Snow White Classic",
}

DF_NAMES = {
    "DF-20265": "Simple Timeless",
    "DF-20856": "Scorching Speed",
    "DF-20709": "Midnight Classic",
    "DF-2197":  "Isometric Pink 3D",
    "DF-2196":  "Confetti Pop",
    "DF-21133": "Volt Track Sport",
    "DF-21078": "Velocity Red HUD",
    "DF-21070": "Titanium Mesh",
    "DF-22041": "Cyber Runner Neon",
    "DF-2191":  "Acid Stencil 0945",
    "DF-20434": "Ice Chrome Glass",
    "DF-2133":  "Velocity Bold Slant",
    "DF-20352": "Magenta Liquid 3D",
    "DF-2132":  "Azure Block Stack",
    "DF-2242":  "Teal Lotus Analog",
    "DF-20548": "Alpine Peak Night",
    "DF-20476": "Iridescent Chrome",
    "DF-21270": "Lime Tactical Ring",
    "DF-20069": "Summit Climber",
    "DF-21732": "Glacier Lake View",
    "DF-24210": "Solar Yellow Sport",
    "DF-4470":  "Rose Vine Type",
    "DF-17951": "Cloud Bubble Type",
    "DF-11509": "Space Shuttle Launch",
    "DF-4107":  "Yellow Mask Play",
    "DF-22763": "Neon Green Bar",
    "DF-17967": "Moonlight Cruiser",
    "DF-21396": "Steel Matrix LCD",
    "DF-2252":  "Zebra Violet Pop",
    "DF-21772": "Monochrome Road",
    "DF-20903": "Tactical Compass LCD",
    "DF-14203": "Ribbon Wave Color",
    "DF-19919": "Silver Casio Classic",
    "DF-22622": "Olive Field Digital",
    "DF-19961": "Rugged Olive Casio",
    "DF-24015": "Floral Split Panel",
    "DF-22412": "Cyber Glow Ring",
    "DF-22977": "Starfield Metric",
}


def rgb565_be_to_img(buf: bytes, w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h))
    out = bytearray(w * h * 3)
    o = 0
    for i in range(0, min(len(buf), w * h * 2), 2):
        v = (buf[i] << 8) | buf[i + 1]
        out[o] = ((v >> 11) & 31) * 255 // 31
        out[o + 1] = ((v >> 5) & 63) * 255 // 63
        out[o + 2] = (v & 31) * 255 // 31
        o += 3
    return Image.frombytes("RGB", (w, h), bytes(out))


def img_to_rgb565_be(img: Image.Image) -> bytes:
    raw = img.convert("RGB").tobytes()
    out = bytearray((len(raw) // 3) * 2)
    j = 0
    for i in range(0, len(raw), 3):
        v = ((raw[i] & 0xF8) << 8) | ((raw[i + 1] & 0xFC) << 3) | (raw[i + 2] >> 3)
        out[j] = (v >> 8) & 0xFF
        out[j + 1] = v & 0xFF
        j += 2
    return bytes(out)


def scale_ck_rgb(im: Image.Image, tw: int, th: int, is_bg: bool = False) -> Image.Image:
    """Scale RGB image preserving #000000 colorkey cleanly (no dark-edge black bleed)."""
    if im.size == (tw, th):
        return im.convert("RGB")
    if is_bg:
        return im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
    # Build RGBA where pure black (<=6) is transparent so LANCZOS doesn't contaminate edges
    rgb = im.convert("RGB")
    raw = rgb.tobytes()
    rgba = bytearray((len(raw) // 3) * 4)
    j = 0
    for i in range(0, len(raw), 3):
        r, g, b = raw[i], raw[i + 1], raw[i + 2]
        if r <= 6 and g <= 6 and b <= 6:
            rgba[j] = rgba[j + 1] = rgba[j + 2] = rgba[j + 3] = 0
        else:
            rgba[j], rgba[j + 1], rgba[j + 2], rgba[j + 3] = r, g, b, 255
        j += 4
    src_a = Image.frombytes("RGBA", im.size, bytes(rgba))
    sm = src_a.resize((tw, th), Image.Resampling.LANCZOS)
    sraw = sm.tobytes()
    out = bytearray(tw * th * 3)
    for i in range(0, len(sraw), 4):
        if sraw[i + 3] >= 92:
            r, g, b = sraw[i], sraw[i + 1], sraw[i + 2]
            if (r >> 3) == 0 and (g >> 2) == 0 and (b >> 3) == 0:
                r, g, b = 16, 16, 16
            o = (i // 4) * 3
            out[o], out[o + 1], out[o + 2] = r, g, b
    return Image.frombytes("RGB", (tw, th), bytes(out))


def clamp_opaque_tile(im: Image.Image, tw: int, th: int) -> Image.Image:
    """Resize opaque tile (non-black background) clamping any RGB565-zero pixels to (16,16,16)."""
    sm = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
    raw = bytearray(sm.tobytes())
    for i in range(0, len(raw), 3):
        if (raw[i] >> 3) == 0 and (raw[i + 1] >> 2) == 0 and (raw[i + 2] >> 3) == 0:
            raw[i] = raw[i + 1] = raw[i + 2] = 16
    return Image.frombytes("RGB", (tw, th), bytes(raw))


def is_black_bg_sprite(im: Image.Image) -> bool:
    """Check if corners of a sprite are pure black (colorkey sprite vs opaque tile)."""
    rgb = im.convert("RGB")
    w, h = rgb.size
    pts = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    dark = sum(1 for x, y in pts if max(rgb.getpixel((x, y))) <= 12)
    return dark >= 3


def smart_scale_sprite(im: Image.Image, tw: int, th: int) -> Image.Image:
    if is_black_bg_sprite(im):
        return scale_ck_rgb(im, tw, th, is_bg=False)
    return clamp_opaque_tile(im, tw, th)


# ==============================================================================
# 1. GLORYFIT NATIVE UTE COMPILER (17 dials)
# ==============================================================================
def compile_gloryfit_one(uid: str, name: str, sn_no: int) -> dict:
    src = BINS_DIR / f"{uid}.bin"
    data = src.read_bytes()
    orig_sn, psz, crc, sw, sh = struct.unpack_from("<IIIHH", data, 0)
    tail5 = data[19:24]

    # Parse native UTE entry table
    entries = []
    off = 24
    while off + 24 <= len(data):
        tid = struct.unpack_from("<H", data, off)[0]
        if tid == 0:
            break
        w, addr, h, x, y, at, ac = struct.unpack_from("<HIHHHHB", data, off + 2)
        pad = data[off + 17 : off + 24]
        entries.append([tid, w, h, x, y, at, ac, addr, pad])
        off += 24

    out_dir = CUSTOM_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)
    bin_name = name.replace(" ", "_") + ".bin"
    out_bin = out_dir / bin_name
    out_prev = out_dir / "preview.png"

    # Always sequentially repack all GloryFit dials (even native 240x280) so shared pic_start pointers
    # become strictly contiguous address chains and 7-frame Type 15 weekdays expand to 14 frames for QCY GTS.
    entries.sort(key=lambda e: e[0])
    is_crop = (sw == 240 and sh in (280, 284, 286))
    crop_top = (sh - 280) // 2 if is_crop else 0
    sx = SCREEN_W / sw
    sy = SCREEN_H / sh

    new_recs = []
    pixel_buf = bytearray()
    hdr_size = 24 + len(entries) * 24 + 2
    cur_addr = hdr_size
    prev_im = None

    for tid, w, h, x, y, at, ac, addr, pad in entries:
        cnt = max(ac, 1)
        fsize = w * h * 2
        frames_im = [rgb565_be_to_img(data[addr + k * fsize : addr + (k + 1) * fsize], w, h) for k in range(cnt)]
        if tid == 15 and len(frames_im) == 7:
            frames_im = frames_im * 2
            ac = 14

        if tid in (10, 17):
            nw, nh, nx, ny = 240, 280, 0, 0
            npad = pad
            if is_crop:
                new_frames = frames_im if (sw, sh) == (240, 280) else [im.crop((0, crop_top, 240, crop_top + 280)) for im in frames_im]
            else:
                new_frames = [im.resize((240, 280), Image.Resampling.LANCZOS) for im in frames_im]
            if tid == 10:
                prev_im = new_frames[0]
        elif tid in (1, 2, 3):
            # Analog hand: QCY GTS UTE tail format is pad[4]=h, pad[5]=pivot_y, pad[6]=w; center is (120, 140)
            if is_crop:
                nw, nh = min(254, w), min(254, h)
                nx, ny = CX, CY
                p_list = list(pad)
                src_piv = p_list[5] if p_list[5] > 0 else int(round(nh * 0.85))
                p_list[4] = nh
                p_list[5] = max(4, min(nh - 1, 138, src_piv))
                p_list[6] = nw
                npad = bytes(p_list)
                new_frames = [im.crop((0, 0, nw, nh)) if (im.width != nw or im.height != nh) else im for im in frames_im]
            else:
                nw = max(4, min(254, int(round(w * sx))))
                nh = max(8, min(254, int(round(h * sy))))
                nx, ny = CX, CY
                p_list = list(pad)
                src_piv = p_list[5] if p_list[5] > 0 else int(round(h * 0.85))
                scaled_piv = max(4, min(nh - 1, 138, int(round(src_piv * sy))))
                p_list[4] = nh
                p_list[5] = scaled_piv
                p_list[6] = nw
                npad = bytes(p_list)
                new_frames = [scale_ck_rgb(im, nw, nh, is_bg=False) for im in frames_im]
        else:
            if is_crop:
                nw, nh = w, h
                nx = x
                ny = max(0, min(280 - nh, y - crop_top))
                npad = pad
                new_frames = frames_im
            else:
                nw = max(2, int(round(w * sx)))
                nh = max(2, int(round(h * sy)))
                nx = max(0, min(240 - nw, int(round(x * sx))))
                ny = max(0, min(280 - nh, int(round(y * sy))))
                npad = pad
                new_frames = [smart_scale_sprite(im, nw, nh) for im in frames_im]

        # Pack frames
        fb = bytearray()
        for im in new_frames:
            fb.extend(img_to_rgb565_be(im))
        rec = struct.pack("<HHIHHHHB7s", tid, nw, cur_addr, nh, nx, ny, at, ac, npad)
        new_recs.append(rec)
        pixel_buf.extend(fb)
        cur_addr += len(fb)

    body = b"".join(new_recs) + b"\x00\x00" + bytes(pixel_buf)
    new_crc = zlib.crc32(body) & 0xFFFFFFFF
    t5 = bytes([0]) + tail5[1:5]
    hdr = struct.pack("<IIIHHBBB5s", sn_no, len(body), new_crc, 240, 280, data[16], data[17], data[18], t5)
    rle_bin = compress_watchface_bin(hdr + body, compression_mode=2, sn_no_override=sn_no)
    out_bin.write_bytes(rle_bin)
    if prev_im is None:
        prev_im = Image.open(MA / "previews" / "gloryfit" / f"{uid[3:]}.png").convert("RGB").resize((240, 280), Image.Resampling.LANCZOS)
    prev_im.save(out_prev)

    return {
        "uid": uid,
        "snNo": sn_no,
        "snNoHex": f"0x{sn_no:08X}",
        "name": name,
        "file": f"{name}/{bin_name}",
        "preview": f"{name}/preview.png",
        "builder": "watchfaces/builders/build_batch_gf_df.py",
        "size_kb": round(out_bin.stat().st_size / 1024, 1),
    }


# ==============================================================================
# 2. DA FIT (MOYOUNG) COMPILER (38 dials)
# ==============================================================================
def load_df_meta(uid: str):
    d = DF_DIR / uid
    txt = (d / "watchface.txt").read_text(encoding="utf-8", errors="ignore")
    fds = []
    for l in txt.splitlines():
        if l.startswith("faceData"):
            parts = l.split()
            t = int(parts[1], 16) if parts[1].startswith("0x") else int(parts[1])
            idx, x, y, w, h = int(parts[2]), int(parts[3]), int(parts[4]), int(parts[5]), int(parts[6])
            fds.append({"type": t, "idx": idx, "x": x, "y": y, "w": w, "h": h})
    return d, fds


def load_df_bmp(d: Path, idx: int) -> Image.Image | None:
    p = d / f"{idx:03d}.bmp"
    if p.exists():
        return Image.open(p).convert("RGB")
    return None


def make_df_14_table(d: Path, idx: int, tw: int, th: int, has_dot: bool = False, cell_w: int | None = None) -> list[Image.Image]:
    """Pack Da Fit 10-sprite 0..9 sequence into QCY GTS 14-slot table (- . / 0..9 :)."""
    raws = [load_df_bmp(d, idx + k) for k in range(10)]
    present = [r for r in raws if r is not None]
    if not present:
        return []
    # Determine font-level colorkey vs opaque tile by majority across available sprites (prevents black '1'/'2' erasing on colored tiles!)
    black_votes = sum(1 for r in present if is_black_bg_sprite(r))
    is_ck = black_votes > (len(present) // 2)
    first = present[0]
    bg_col = BLACK if is_ck else first.getpixel((0, 0))
    if not is_ck and max(bg_col) <= 12:
        bg_col = (16, 16, 16)

    out_w = cell_w if (cell_w is not None and cell_w >= tw) else tw
    pad_l = (out_w - tw) // 2

    def fit_cell(im: Image.Image) -> Image.Image:
        sc = scale_ck_rgb(im, tw, th, is_bg=False) if is_ck else clamp_opaque_tile(im, tw, th)
        if out_w == tw:
            return sc
        canv = Image.new("RGB", (out_w, th), bg_col)
        canv.paste(sc, (pad_l, 0))
        return canv

    blank = Image.new("RGB", (out_w, th), bg_col)

    # If dawft only dumped sprite 0 (e.g. unknown 0x47/0x48 seconds), synthesize crisp matching 0..9 in exact foreground color!
    if len(present) == 1:
        # Sample dominant foreground color from sprite 0
        arr_raw = first.convert("RGB").tobytes()
        fg_r = fg_g = fg_b = cnt = 0
        for i in range(0, len(arr_raw), 3):
            r, g, b = arr_raw[i], arr_raw[i + 1], arr_raw[i + 2]
            if is_ck:
                if max(r, g, b) > 50:
                    fg_r += r; fg_g += g; fg_b += b; cnt += 1
            else:
                if abs(r - bg_col[0]) + abs(g - bg_col[1]) + abs(b - bg_col[2]) > 80:
                    fg_r += r; fg_g += g; fg_b += b; cnt += 1
        fg = (fg_r // cnt, fg_g // cnt, fg_b // cnt) if cnt > 0 else (240, 240, 240)
        if max(fg) < 20:
            fg = (18, 22, 18)
        fsz = max(10, int(th * 0.86))
        digits = []
        for ch in "0123456789":
            if is_ck:
                g_im = render_colorkey_text_frame(ch, out_w, th, "bahnschrift.ttf", fsz, fg, BLACK, axes=[700, 95])
            else:
                g_im = Image.new("RGB", (out_w, th), bg_col)
                fnt = load_font("bahnschrift.ttf", fsz, axes=[700, 95])
                dr = ImageDraw.Draw(g_im)
                bb = dr.textbbox((0, 0), ch, font=fnt)
                bw, bh = bb[2] - bb[0], bb[3] - bb[1]
                dr.text(((out_w - bw) // 2 - bb[0], (th - bh) // 2 - bb[1]), ch, font=fnt, fill=fg)
            digits.append(g_im)
    else:
        digits = [fit_cell(r if r is not None else first) for r in raws]

    dot_im = blank
    if has_dot:
        dot_src = load_df_bmp(d, idx + 10)
        if dot_src is not None:
            dot_im = fit_cell(dot_src)
        else:
            dot_im = blank.copy()
            dr = ImageDraw.Draw(dot_im)
            dr.ellipse([out_w // 2 - 1, th - 4, out_w // 2 + 1, th - 2], fill=(235, 235, 235))
    return [blank, dot_im, blank, *digits, blank]


def pad_hand_for_gts(im: Image.Image, src_x: int, src_y: int, src_cx: int, src_cy: int, sx: float, sy: float) -> tuple[Image.Image, int, int, int]:
    """Convert Da Fit analog hand sprite (pointing UP at 12 o'clock) into centered QCY GTS hand + pivot_y."""
    # Scale hand dimensions cleanly
    nw = max(4, min(250, int(round(im.width * sx))))
    nh = max(8, min(254, int(round(im.height * sy))))
    scaled = scale_ck_rgb(im, nw, nh, is_bg=False)
    # Pivot Y inside the hand image: distance from hand top (src_y) to watch center (src_cy)
    piv_y = int(round((src_cy - src_y) * sy))
    piv_y = max(0, min(nh - 1, piv_y))
    # Ensure hand is horizontally centered on its pivot x
    piv_x = int(round((src_cx - src_x) * sx))
    # Pad symmetrically so pivot_x == final_w // 2
    half_w = max(piv_x, nw - piv_x, 2)
    final_w = min(254, half_w * 2)
    if final_w != nw:
        canv = Image.new("RGB", (final_w, nh), BLACK)
        paste_x = max(0, min(final_w - nw, (final_w // 2) - piv_x))
        canv.paste(scaled, (paste_x, 0))
        scaled = canv
    return scaled, scaled.width, scaled.height, piv_y


def compile_dafit_one(uid: str, name: str, sn_no: int) -> dict:
    d, fds = load_df_meta(uid)
    bg_fd = next((f for f in fds if f["type"] == 0x01), fds[0])
    bg_src = load_df_bmp(d, bg_fd["idx"])
    if bg_src is None:
        bg_src = Image.open(MA / "previews" / "dafit" / f"{uid[3:]}.png").convert("RGB")
    sw, sh = bg_src.size
    sx, sy = SCREEN_W / sw, SCREEN_H / sh
    bg = bg_src.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    def sc_rect(fd):
        tw = max(2, int(round(fd["w"] * sx)))
        th = max(2, int(round(fd["h"] * sy)))
        tx = max(0, min(SCREEN_W - tw, int(round(fd["x"] * sx))))
        ty = max(0, min(SCREEN_H - th, int(round(fd["y"] * sy))))
        return tx, ty, tw, th

    by_t = {}
    for fd in fds:
        by_t.setdefault(fd["type"], []).append(fd)

    entries_by_id = {}
    prev = bg.copy()

    def put_entry(tid, entry):
        if tid not in entries_by_id:
            entries_by_id[tid] = entry

    # --- TIME (HH / MM / SS / AM-PM) ---
    h1 = by_t.get(0x40, [None])[0]
    h2 = by_t.get(0x41, [None])[0]
    m1 = by_t.get(0x43, [None])[0]
    m2 = by_t.get(0x44, [None])[0]

    if h1 and h2:
        x1, y1, w1, h1h = sc_rect(h1)
        x2, y2, w2, h2h = sc_rect(h2)
        gap = x2 - (x1 + w1)
        # Pack horizontal pair into single Type 4 (saves 50% RLE size on giant-digit faces!)
        if abs(y1 - y2) <= 3 and -4 <= gap <= 26 and w1 == w2 and h1h == h2h and h1["idx"] == h2["idx"] and (x1 + max(w1, x2 - x1) * 2 <= SCREEN_W + 4):
            cw = max(w1, x2 - x1)
            if x1 + cw * 2 > SCREEN_W:
                cw = (SCREEN_W - x1) // 2
            f_h = make_df_14_table(d, h1["idx"], min(w1, cw), h1h, cell_w=cw)
            if f_h:
                put_entry(4, {"type": 4, "w": cw, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": f_h})
                prev = paste_colorkey(prev, f_h[4], (x1, y1))
                prev = paste_colorkey(prev, f_h[3], (x1 + cw, y1))
        else:
            f_h1 = make_df_14_table(d, h1["idx"], w1, h1h)
            f_h2 = make_df_14_table(d, h2["idx"], w2, h2h)
            if f_h1 and f_h2:
                put_entry(57, {"type": 57, "w": w1, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": f_h1})
                put_entry(58, {"type": 58, "w": w2, "h": h2h, "x": x2, "y": y2, "anim_time": 0, "frames": f_h2})
                prev = paste_colorkey(prev, f_h1[4], (x1, y1))
                prev = paste_colorkey(prev, f_h2[3], (x2, y2))

    if m1 and m2:
        x1, y1, w1, h1h = sc_rect(m1)
        x2, y2, w2, h2h = sc_rect(m2)
        gap = x2 - (x1 + w1)
        if abs(y1 - y2) <= 3 and -4 <= gap <= 26 and w1 == w2 and h1h == h2h and m1["idx"] == m2["idx"] and (x1 + max(w1, x2 - x1) * 2 <= SCREEN_W + 4):
            cw = max(w1, x2 - x1)
            if x1 + cw * 2 > SCREEN_W:
                cw = (SCREEN_W - x1) // 2
            f_m = make_df_14_table(d, m1["idx"], min(w1, cw), h1h, cell_w=cw)
            if f_m:
                put_entry(5, {"type": 5, "w": cw, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": f_m})
                prev = paste_colorkey(prev, f_m[3], (x1, y1))
                prev = paste_colorkey(prev, f_m[12], (x1 + cw, y1))
        else:
            f_m1 = make_df_14_table(d, m1["idx"], w1, h1h)
            f_m2 = make_df_14_table(d, m2["idx"], w2, h2h)
            if f_m1 and f_m2:
                put_entry(59, {"type": 59, "w": w1, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": f_m1})
                put_entry(60, {"type": 60, "w": w2, "h": h2h, "x": x2, "y": y2, "anim_time": 0, "frames": f_m2})
                prev = paste_colorkey(prev, f_m1[3], (x1, y1))
                prev = paste_colorkey(prev, f_m2[12], (x2, y2))

    # Seconds (0x47 / 0x48)
    s1 = by_t.get(0x47, [None])[0]
    s2 = by_t.get(0x48, [None])[0]
    if s1 and s2:
        x1, y1, w1, h1h = sc_rect(s1)
        f_s = make_df_14_table(d, s1["idx"], w1, h1h)
        if f_s:
            put_entry(6, {"type": 6, "w": w1, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": f_s})
            # Invisible 2x2 Type 29 tick trigger keeps Type 6 live!
            trig = [Image.new("RGB", (2, 2), BLACK), Image.new("RGB", (2, 2), BLACK)]
            put_entry(29, {"type": 29, "w": 2, "h": 2, "x": 0, "y": 0, "anim_time": 500, "frames": trig})
            prev = paste_colorkey(prev, f_s[6], (x1, y1))       # 3
            prev = paste_colorkey(prev, f_s[3], (x1 + w1, y1))  # 0

    # AM / PM (0x45 / 0x46) -> Type 16 (4 frames)
    am_fd = by_t.get(0x45, [None])[0]
    pm_fd = by_t.get(0x46, [None])[0]
    if am_fd and pm_fd:
        x1, y1, w1, h1h = sc_rect(am_fd)
        am_im = load_df_bmp(d, am_fd["idx"])
        pm_im = load_df_bmp(d, pm_fd["idx"])
        if am_im and pm_im:
            am_s = smart_scale_sprite(am_im, w1, h1h)
            pm_s = smart_scale_sprite(pm_im, w1, h1h)
            put_entry(16, {"type": 16, "w": w1, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": [am_s, pm_s, am_s, pm_s]})
            prev = paste_colorkey(prev, am_s, (x1, y1))

    # Weekday (0x60) -> Type 15 (14 frames: 0..6 CN SUN..SAT, 7..13 EN SUN..SAT)
    wk_fd = by_t.get(0x60, [None])[0]
    if wk_fd:
        x1, y1, w1, h1h = sc_rect(wk_fd)
        wk_raws = [load_df_bmp(d, wk_fd["idx"] + k) for k in range(7)]
        if all(wk_raws):
            # Da Fit 0x60 order is SUN..SAT (0=SUN, 1=MON, ..., 6=SAT)
            wk_sc = [smart_scale_sprite(im, w1, h1h) for im in wk_raws]
            put_entry(15, {"type": 15, "w": w1, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": wk_sc * 2})
            prev = paste_colorkey(prev, wk_sc[3], (x1, y1))  # WED

    # Month Name (0x10) -> Type 12 (24 frames: JAN..DEC x2)
    mn_fd = by_t.get(0x10, [None])[0]
    if mn_fd:
        x1, y1, w1, h1h = sc_rect(mn_fd)
        m_raws = [load_df_bmp(d, mn_fd["idx"] + k) for k in range(12)]
        if all(m_raws):
            m_sc = [smart_scale_sprite(im, w1, h1h) for im in m_raws]
            put_entry(12, {"type": 12, "w": w1, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": m_sc * 2})
            prev = paste_colorkey(prev, m_sc[8], (x1, y1))  # SEP

    # Month Num (0x11 / 0x6b) -> Type 11
    mnum_fd = (by_t.get(0x11) or by_t.get(0x6b) or [None])[0]
    if mnum_fd:
        x1, y1, w1, h1h = sc_rect(mnum_fd)
        fm = make_df_14_table(d, mnum_fd["idx"], w1, h1h)
        if fm:
            put_entry(11, {"type": 11, "w": w1, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": fm})
            prev = paste_colorkey(prev, fm[3], (x1, y1))
            prev = paste_colorkey(prev, fm[12], (x1 + w1, y1))

    # Day Num (0x30 / 0x6c) -> Type 13
    dnum_fd = (by_t.get(0x30) or by_t.get(0x6c) or [None])[0]
    if dnum_fd:
        x1, y1, w1, h1h = sc_rect(dnum_fd)
        fd_t = make_df_14_table(d, dnum_fd["idx"], w1, h1h)
        if fd_t:
            put_entry(13, {"type": 13, "w": w1, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": fd_t})
            prev = paste_colorkey(prev, fd_t[5], (x1, y1))       # 2
            prev = paste_colorkey(prev, fd_t[11], (x1 + w1, y1)) # 8

    # Steps (0x62/63/64/72/73) -> Type 25 (5 digits centered on GTS)
    st_fd = None
    for code in (0x73, 0x72, 0x63, 0x62, 0x64):
        if code in by_t:
            st_fd = by_t[code][0]; break
    if st_fd:
        x1, y1, w1, h1h = sc_rect(st_fd)
        # In Da Fit, *_CA has x as center of text; QCY GTS Type 25 expects left x of 5-digit box!
        is_ca = st_fd["type"] in (0x73, 0x63)
        is_ra = st_fd["type"] in (0x64,)
        if uid == "DF-21396":
            w1, box_x = 9, 77
        else:
            box_x = max(2, min(SCREEN_W - w1 * 5 - 2, x1 - (w1 * 5) // 2 if is_ca else (x1 - w1 * 4 if is_ra else x1)))
        fst = make_df_14_table(d, st_fd["idx"], w1, h1h)
        if fst:
            put_entry(25, {"type": 25, "w": w1, "h": h1h, "x": box_x, "y": y1, "anim_time": 0, "frames": fst})
            for k, di in enumerate([4, 9, 6, 8, 11]):  # 16358
                prev = paste_colorkey(prev, fst[di], (box_x + k * w1, y1))

    # Heart Rate (0x66/82/83) -> Type 19 (3 digits centered on GTS)
    hr_fd = None
    for code in (0x83, 0x82, 0x66):
        if code in by_t:
            hr_fd = by_t[code][0]; break
    if hr_fd:
        x1, y1, w1, h1h = sc_rect(hr_fd)
        is_ca = hr_fd["type"] in (0x83, 0x66)
        box_x = max(2, min(SCREEN_W - w1 * 3 - 2, x1 - (w1 * 3) // 2 if is_ca else x1))
        fhr = make_df_14_table(d, hr_fd["idx"], w1, h1h)
        if fhr:
            put_entry(19, {"type": 19, "w": w1, "h": h1h, "x": box_x, "y": y1, "anim_time": 0, "frames": fhr})
            for k, di in enumerate([4, 3, 5]):  # 102
                prev = paste_colorkey(prev, fhr[di], (box_x + k * w1, y1))

    # Calories (0x92/93/94) -> Type 30 (4 digits)
    kc_fd = None
    for code in (0x93, 0x92, 0x94):
        if code in by_t:
            kc_fd = by_t[code][0]; break
    if kc_fd:
        x1, y1, w1, h1h = sc_rect(kc_fd)
        is_ca = kc_fd["type"] == 0x93
        is_ra = kc_fd["type"] == 0x94
        box_x = max(2, min(SCREEN_W - w1 * 4 - 2, x1 - (w1 * 3) // 2 if is_ca else (x1 - w1 * 3 if is_ra else x1)))
        fkc = make_df_14_table(d, kc_fd["idx"], w1, h1h)
        if fkc:
            put_entry(30, {"type": 30, "w": w1, "h": h1h, "x": box_x, "y": y1, "anim_time": 0, "frames": fkc})
            for k, di in enumerate([10, 11, 8]):  # 785
                prev = paste_colorkey(prev, fkc[di], (box_x + k * w1, y1))

    # Distance (0xa2/a3/a4) -> Type 47
    di_fd = None
    for code in (0xa3, 0xa2, 0xa4):
        if code in by_t:
            di_fd = by_t[code][0]; break
    if di_fd:
        x1, y1, w1, h1h = sc_rect(di_fd)
        is_ca = di_fd["type"] == 0xa3
        is_ra = di_fd["type"] == 0xa4
        box_x = max(2, min(SCREEN_W - w1 * 4 - 2, x1 - (w1 * 4) // 2 if is_ca else (x1 - w1 * 4 if is_ra else x1)))
        fdi = make_df_14_table(d, di_fd["idx"], w1, h1h, has_dot=True)
        if fdi:
            put_entry(47, {"type": 47, "w": w1, "h": h1h, "x": box_x, "y": y1, "anim_time": 0, "frames": fdi})
            for k, di in enumerate([4, 8, 1, 11]):  # 15.8
                prev = paste_colorkey(prev, fdi[di], (box_x + k * w1, y1))

    # Battery % (0xd3/d4) -> Type 33 + Type 34
    bt_fd = (by_t.get(0xd3) or by_t.get(0xd4) or [None])[0]
    if bt_fd:
        x1, y1, w1, h1h = sc_rect(bt_fd)
        is_ca = bt_fd["type"] == 0xd3
        box_x = max(2, min(SCREEN_W - w1 * 3 - 2, x1 - (w1 * 3) // 2 if is_ca else x1 - w1 * 3))
        fbt = make_df_14_table(d, bt_fd["idx"], w1, h1h)
        if fbt:
            put_entry(33, {"type": 33, "w": w1, "h": h1h, "x": box_x, "y": y1, "anim_time": 0, "frames": fbt})
            for k, di in enumerate([4, 3, 3]):  # 100
                prev = paste_colorkey(prev, fbt[di], (box_x + k * w1, y1))

    # Battery 5-level icon (0xda) -> Type 8
    bi_fd = by_t.get(0xda, [None])[0]
    if bi_fd:
        x1, y1, w1, h1h = sc_rect(bi_fd)
        b_imgs = [load_df_bmp(d, bi_fd["idx"] + k) for k in range(5)]
        if all(b_imgs):
            b_sc = [smart_scale_sprite(im, w1, h1h) for im in b_imgs]
            put_entry(8, {"type": 8, "w": w1, "h": h1h, "x": x1, "y": y1, "anim_time": 0, "frames": b_sc})
            prev = paste_colorkey(prev, b_sc[4], (x1, y1))

    # Analog hands (0xf1=Hour, 0xf2=Min, 0xf3=Sec) -> Types 1, 2, 3
    src_cx, src_cy = sw // 2, sh // 2
    for df_t, gts_t, ang in [(0xf1, 1, 305.0), (0xf2, 2, 60.0), (0xf3, 3, 195.0)]:
        hfd = by_t.get(df_t, [None])[0]
        if hfd:
            him = load_df_bmp(d, hfd["idx"])
            if him:
                hs, hw, hh, hpiv = pad_hand_for_gts(him, hfd["x"], hfd["y"], src_cx, src_cy, sx, sy)
                put_entry(gts_t, {"type": gts_t, "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [hs]})
                prev = composite_rotated_hand(prev, hs, hpiv, ang)

    # DF-2197 (Isometric Pink 3D): Replace static baked right-side sun with a REAL 16-frame live Type 20 Weather Icon!
    if uid == "DF-2197":
        ImageDraw.Draw(bg).rectangle([192, 120, 232, 160], fill=BLACK)
        ImageDraw.Draw(prev).rectangle([192, 120, 232, 160], fill=BLACK)
        w_frames: list[Image.Image] = []
        S = 4
        iw, ih = 32, 32
        pink = (255, 24, 132)
        white_c = (248, 248, 252)
        cyan_c = (72, 214, 255)
        for cond in range(16):
            hi = Image.new("RGB", (iw * S, ih * S), BLACK)
            dr = ImageDraw.Draw(hi)
            cx_i, cy_i = (iw * S) // 2, (ih * S) // 2
            # Helper for isometric 3D pink shadow offset (+6, +4) + crisp white wireframe front
            if cond in (0, 10):  # Clear Sun (matching original Isometric Pink 3D sun!) / Clear Night
                if cond == 0:
                    for off_x, off_y, col in [(6, 4, pink), (0, 0, white_c)]:
                        dr.ellipse([cx_i - 24 + off_x, cy_i - 24 + off_y, cx_i + 24 + off_x, cy_i + 24 + off_y], outline=col, width=7)
                        for k in range(8):
                            ang = k * math.pi / 4.0
                            p1 = (cx_i + off_x + int(math.cos(ang) * 32), cy_i + off_y + int(math.sin(ang) * 32))
                            p2 = (cx_i + off_x + int(math.cos(ang) * 44), cy_i + off_y + int(math.sin(ang) * 44))
                            dr.line([p1, p2], fill=col, width=7)
                else:
                    # Crescent moon (clear night)
                    for off_x, off_y, col in [(6, 4, pink), (0, 0, white_c)]:
                        dr.pieslice([cx_i - 30 + off_x, cy_i - 30 + off_y, cx_i + 30 + off_x, cy_i + 30 + off_y], 35, 310, fill=col)
                        dr.ellipse([cx_i - 12 + off_x, cy_i - 28 + off_y, cx_i + 34 + off_x, cy_i + 22 + off_y], fill=BLACK)
            else:
                if cond in (1, 11):  # Partly cloudy — sun peeking top-left
                    dr.ellipse([cx_i - 36, cy_i - 40, cx_i - 2, cy_i - 6], outline=pink, width=6)
                    dr.ellipse([cx_i - 40, cy_i - 42, cx_i - 6, cy_i - 8], outline=white_c, width=6)
                # Isometric 3D double-outlined cloud
                for off_x, off_y, col in [(6, 4, pink), (0, 0, white_c)]:
                    dr.rounded_rectangle([cx_i - 42 + off_x, cy_i - 10 + off_y, cx_i + 40 + off_x, cy_i + 22 + off_y], radius=16, outline=col, width=7)
                    dr.arc([cx_i - 26 + off_x, cy_i - 32 + off_y, cx_i + 22 + off_x, cy_i + 14 + off_y], 180, 360, fill=col, width=7)
                if cond in (3, 4, 5, 12, 13):  # Rain / Showers / Storm
                    for rx_d in (-22, 0, 22):
                        dr.line([(cx_i + rx_d, cy_i + 30), (cx_i + rx_d - 10, cy_i + 50)], fill=cyan_c, width=6)
                    if cond == 5:  # Lightning bolt
                        dr.line([(cx_i + 4, cy_i + 24), (cx_i - 8, cy_i + 40), (cx_i + 6, cy_i + 40), (cx_i - 6, cy_i + 56)], fill=pink, width=6)
                elif cond in (6, 7, 14):  # Snow
                    for rx_d in (-22, 0, 22):
                        dr.ellipse([cx_i + rx_d - 5, cy_i + 34, cx_i + rx_d + 5, cy_i + 44], fill=white_c)
                elif cond in (8, 9, 15):  # Fog / Wind horizontal stripes
                    dr.line([(cx_i - 34, cy_i + 34), (cx_i + 32, cy_i + 34)], fill=pink, width=6)
                    dr.line([(cx_i - 26, cy_i + 48), (cx_i + 24, cy_i + 48)], fill=white_c, width=6)
            w_frames.append(hi.resize((iw, ih), Image.Resampling.LANCZOS))
        put_entry(20, {"type": 20, "w": iw, "h": ih, "x": 195, "y": 124, "anim_time": 0, "frames": w_frames})
        prev = paste_colorkey(prev, w_frames[0], (195, 124))

    # Background (Type 17) & Preview (Type 10)
    put_entry(17, {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]})
    put_entry(10, {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]})

    entries_meta = [entries_by_id[k] for k in sorted(entries_by_id.keys())]

    out_dir = CUSTOM_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)
    bin_name = name.replace(" ", "_") + ".bin"
    out_bin = out_dir / bin_name
    out_prev = out_dir / "preview.png"
    pack_and_compress_watchface(entries_meta, sn_no, out_bin, prev, out_prev)

    return {
        "uid": uid,
        "snNo": sn_no,
        "snNoHex": f"0x{sn_no:08X}",
        "name": name,
        "file": f"{name}/{bin_name}",
        "preview": f"{name}/preview.png",
        "builder": "watchfaces/builders/build_batch_gf_df.py",
        "size_kb": round(out_bin.stat().st_size / 1024, 1),
    }


def main():
    sn = 0x00F00038
    results = []

    print("=== COMPILING 17 GLORYFIT DIALS ===", flush=True)
    for uid, name in GF_NAMES.items():
        r = compile_gloryfit_one(uid, name, sn)
        results.append(r)
        print(f"  OK {uid:10s} -> {r['snNoHex']} {name:24s} ({r['size_kb']:5.1f} KB)", flush=True)
        sn += 1

    print("\n=== COMPILING 38 DA FIT DIALS ===", flush=True)
    for uid, name in DF_NAMES.items():
        r = compile_dafit_one(uid, name, sn)
        results.append(r)
        print(f"  OK {uid:10s} -> {r['snNoHex']} {name:24s} ({r['size_kb']:5.1f} KB)", flush=True)
        sn += 1

    out_json = PICKS_DIR / "compiled_gf_df.json"
    out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nCompiled {len(results)} dials (next snNo = 0x{sn:08X}). Saved {out_json}", flush=True)

    # Render QA contact sheets (3 sheets of ~19 dials)
    cols, cw, ch = 6, 200, 256
    for s in range(math.ceil(len(results) / 18)):
        chunk = results[s*18 : (s+1)*18]
        rows = math.ceil(len(chunk) / cols)
        sh = Image.new("RGB", (cols*cw + 12, rows*ch + 12), (14, 15, 20))
        dr = ImageDraw.Draw(sh)
        for ci, r in enumerate(chunk):
            rr, cc = divmod(ci, cols)
            x0, y0 = 6 + cc*cw, 6 + rr*ch
            dr.rectangle([x0+2, y0+2, x0+cw-2, y0+ch-2], fill=(24,26,34), outline=(54,60,76))
            im = Image.open(CUSTOM_DIR / r["preview"]).convert("RGB").resize((180, 210), Image.Resampling.LANCZOS)
            sh.paste(im, (x0+10, y0+6))
            dr.text((x0+10, y0+220), f"{r['uid']} {r['name'][:16]}", fill=(240,240,240))
            dr.text((x0+10, y0+236), f"{r['snNoHex']} | {r['size_kb']:.0f} KB", fill=(130,220,175))
        p = PICKS_DIR / f"qa_gf_df_{s+1}.jpg"
        sh.save(p, "JPEG", quality=90)
        print(f"Saved {p}", flush=True)


if __name__ == "__main__":
    main()
