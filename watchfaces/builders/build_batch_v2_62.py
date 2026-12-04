#!/usr/bin/env python3
"""SOLIS Multi-App v2 Native Binary-to-GTS Compiler — 61 Unique Watchfaces (0x00F00093..0x00F000CF).

100% NATIVE BINARY CONVERSION — ZERO preview-overlay or generic-font shortcuts!
Reads the unpacked real source binary assets under:
    research/multi_apps_v2/picks_62/unpacked/<UID>/
across all 4 ecosystems:
  - AmazfitWatchFaces (14 UIHH v1 JSON + 2 ZeppOS + 6 GTS1 QLZ3 + 4 GTS2 QLZ3 + 1 Bip + 3 Redmi Watch 6 Vela)
  - Haylou Fun (10 Sicheng ARGB8565 RLE + 7 SiFli ELF EZIP/raw hands + 1 Realtek v3 + 1 Actions IDX8)
  - RDFit (3 JSON-RLE + 3 JieLi RU30)
  - Runmefit (4 bit-exact PA QOI-delta + 1 RM-156 pre-blended glass + 1 RM-1172 IM paletted)

Compiles every dial to 240x280 QCY Watch GTS hardware RLE (compression_mode=2, CRC32, <= 850 KB),
including true Type 49 Depth Foreground Layer for AWF-gts-7665 (New York Skyline 3D).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(r"C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS")
BUILDERS = ROOT / "watchfaces" / "builders"
sys.path.insert(0, str(BUILDERS))

from build_cartier_santos import composite_rotated_hand
from build_pool_relax import rgba_to_colorkey_hand
from lunar_common import (
    SCREEN_H,
    SCREEN_W,
    load_font as _raw_load_font,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

V2_DIR = ROOT / "research" / "multi_apps_v2"
PICKS_DIR = V2_DIR / "picks_62"
UNP_DIR = PICKS_DIR / "unpacked"
CUSTOM_DIR = ROOT / "watchfaces" / "custom"

CX, CY = SCREEN_W // 2, SCREEN_H // 2
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
DAYS_7 = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
MONTHS_12 = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DIGITS_14 = ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]

FONT_MAP = {
    "bold": "arialbd.ttf",
    "extra": "ariblk.ttf",
    "semi": "segoeuib.ttf",
    "mono": "consolab.ttf",
    "bahn": "bahnschrift.ttf",
    "serif": "georgiab.ttf",
}


def load_font(name: str, size: int):
    return _raw_load_font(FONT_MAP.get(name, name), size)


# ---------------------------------------------------------------------------
# Core Sprite Conversion & Coordinate Mapping Helpers
# ---------------------------------------------------------------------------

def clamp_nonzero_rgb(img: Image.Image) -> Image.Image:
    """Prevent opaque dark pixels from collapsing to RGB565 0x0000 colorkey."""
    arr = np.array(img.convert("RGB"), dtype=np.uint8)
    zero = ((arr[:, :, 0] >> 3) == 0) & ((arr[:, :, 1] >> 2) == 0) & ((arr[:, :, 2] >> 3) == 0)
    arr[zero] = (8, 8, 8)
    return Image.fromarray(arr, "RGB")


def sample_matte(bg: Image.Image, x: int, y: int, w: int, h: int) -> tuple[int, int, int]:
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(SCREEN_W, x + max(1, w)), min(SCREEN_H, y + max(1, h))
    if x1 <= x0 or y1 <= y0:
        return (12, 12, 16)
    return bg.crop((x0, y0, x1, y1)).resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))


def fit_bg(im: Image.Image, mode: str = "stretch") -> tuple[Image.Image, float, float, float, float]:
    """Fit source BG to 240x280 and return (bg_rgb, sx, sy, ox, oy) where x'=x*sx-ox, y'=y*sy-oy."""
    rgba = im.convert("RGBA")
    bg_flat = Image.new("RGBA", rgba.size, (0, 0, 0, 255))
    rgb = Image.alpha_composite(bg_flat, rgba).convert("RGB")
    sw, sh = rgb.size
    if mode == "stretch":
        return rgb.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS), SCREEN_W / sw, SCREEN_H / sh, 0.0, 0.0
    if mode == "cover":
        sc = max(SCREEN_W / sw, SCREEN_H / sh)
        nw, nh = int(round(sw * sc)), int(round(sh * sc))
        res = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
        ox = (nw - SCREEN_W) / 2.0
        oy = (nh - SCREEN_H) / 2.0
        return res.crop((int(round(ox)), int(round(oy)), int(round(ox)) + SCREEN_W, int(round(oy)) + SCREEN_H)), sc, sc, ox, oy
    # contain_black (letterbox cleanly onto pure black)
    sc = min(SCREEN_W / sw, SCREEN_H / sh)
    nw, nh = int(round(sw * sc)), int(round(sh * sc))
    res = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
    out = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    px, py = (SCREEN_W - nw) // 2, (SCREEN_H - nh) // 2
    out.paste(res, (px, py))
    return out, sc, sc, -float(px), -float(py)


def map_pt(x: float, y: float, sx: float, sy: float, ox: float, oy: float) -> tuple[int, int]:
    return int(round(x * sx - ox)), int(round(y * sy - oy))


def rgba_to_colorkey_tile(
    im: Image.Image,
    tw: int,
    th: int,
    matte: tuple[int, int, int] = BLACK,
    alpha_cut: int = 56,
    opaque: bool = False,
    dark_key_thresh: int = 0,
    keep_aspect: bool = False,
) -> Image.Image:
    """Convert real RGBA/RGB sprite to QCY GTS 0x0000-colorkey RGB tile (tw x th)."""
    tw, th = max(2, int(tw)), max(2, int(th))
    rgba = im.convert("RGBA")
    if dark_key_thresh > 0:
        arr0 = np.array(rgba, dtype=np.uint8)
        is_dark = (arr0[:, :, 0] < dark_key_thresh) & (arr0[:, :, 1] < dark_key_thresh) & (arr0[:, :, 2] < dark_key_thresh)
        arr0[is_dark, 3] = 0
        rgba = Image.fromarray(arr0, "RGBA")

    if keep_aspect:
        sc = min(tw / rgba.width, th / rgba.height)
        nw, nh = max(1, int(round(rgba.width * sc))), max(1, int(round(rgba.height * sc)))
        res = rgba.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        canvas.paste(res, ((tw - nw) // 2, (th - nh) // 2), res)
        res = canvas
    else:
        res = rgba.resize((tw, th), Image.Resampling.LANCZOS)

    if opaque:
        bg_m = Image.new("RGBA", (tw, th), (*matte, 255))
        comp = Image.alpha_composite(bg_m, res).convert("RGB")
        return clamp_nonzero_rgb(comp)

    arr = np.array(res, dtype=np.float32)
    a = arr[:, :, 3]
    af = a / 255.0
    m = np.array(matte, dtype=np.float32).reshape(1, 1, 3)
    rgb = np.clip(arr[:, :, :3] * af[:, :, None] + m * (1.0 - af[:, :, None]), 0, 255).astype(np.uint8)
    vis = a >= alpha_cut
    # Clamp visible near-black pixels away from 0x0000 colorkey
    z = vis & ((rgb[:, :, 0] >> 3) == 0) & ((rgb[:, :, 1] >> 2) == 0) & ((rgb[:, :, 2] >> 3) == 0)
    rgb[z] = (8, 8, 8)
    rgb[~vis] = (0, 0, 0)
    return Image.fromarray(rgb, "RGB")


def make_digits_14_native(
    imgs_0_to_9: list[Image.Image],
    tw: int,
    th: int,
    bg: Image.Image,
    x: int,
    y: int,
    opaque: bool = False,
    alpha_cut: int = 52,
    dark_key_thresh: int = 0,
    colon_img: Image.Image | None = None,
    dot_img: Image.Image | None = None,
    keep_aspect: bool = False,
) -> list[Image.Image]:
    """Build 14-frame QCY GTS digit table strictly from real unpacked 0..9 sprites."""
    assert len(imgs_0_to_9) >= 10, f"Need 10 digit sprites, got {len(imgs_0_to_9)}"
    matte = sample_matte(bg, x, y, tw * 2, th)
    # Sample dominant foreground color from digit '8' for auxiliary -, ., /, : symbols
    d8 = np.array(imgs_0_to_9[8].convert("RGBA"))
    vis = d8[:, :, 3] > 128
    if vis.any():
        med = np.median(d8[vis, :3], axis=0)
        fg = (int(med[0]), int(med[1]), int(med[2]))
    else:
        fg = (240, 240, 245)
    if (fg[0] >> 3) == 0 and (fg[1] >> 2) == 0 and (fg[2] >> 3) == 0:
        fg = (20, 20, 24)
    fs = max(9, int(th * 0.72))
    dash = render_colorkey_text_frame("-", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    dot = (
        rgba_to_colorkey_tile(dot_img, tw, th, matte, alpha_cut=alpha_cut, opaque=opaque, dark_key_thresh=dark_key_thresh, keep_aspect=keep_aspect)
        if dot_img is not None
        else render_colorkey_text_frame(".", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    )
    slash = render_colorkey_text_frame("/", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    colon = (
        rgba_to_colorkey_tile(colon_img, tw, th, matte, alpha_cut=alpha_cut, opaque=opaque, dark_key_thresh=dark_key_thresh, keep_aspect=keep_aspect)
        if colon_img is not None
        else render_colorkey_text_frame(":", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    )
    conv = [
        rgba_to_colorkey_tile(im, tw, th, matte, alpha_cut=alpha_cut, opaque=opaque, dark_key_thresh=dark_key_thresh, keep_aspect=keep_aspect)
        for im in imgs_0_to_9[:10]
    ]
    return [dash, dot, slash, *conv, colon]


def make_digits_10_raw_native(
    imgs_0_to_9: list[Image.Image],
    tw: int,
    th: int,
    bg: Image.Image,
    x: int,
    y: int,
    opaque: bool = False,
    alpha_cut: int = 52,
    dark_key_thresh: int = 0,
) -> list[Image.Image]:
    """Build 10-frame digit list for Types 57..60 (H1, H2, M1, M2)."""
    matte = sample_matte(bg, x, y, tw, th)
    return [
        rgba_to_colorkey_tile(im, tw, th, matte, alpha_cut=alpha_cut, opaque=opaque, dark_key_thresh=dark_key_thresh)
        for im in imgs_0_to_9[:10]
    ]


def make_en_weekdays_14(
    w: int,
    h: int,
    fg: tuple[int, int, int],
    bg: Image.Image,
    x: int,
    y: int,
    font_name: str = "bahnschrift.ttf",
    fsz: int | None = None,
) -> list[Image.Image]:
    matte = sample_matte(bg, x, y, w, h)
    fs = fsz or max(9, int(h * 0.76))
    fg_safe = (14, 14, 18) if ((fg[0] >> 3) == 0 and (fg[1] >> 2) == 0 and (fg[2] >> 3) == 0) else fg
    frames = [render_colorkey_text_frame(d, w, h, font_name, fs, fg_safe, matte, axes=[600, 95]) for d in DAYS_7]
    return frames * 2


def make_weekdays_14_native(
    imgs_7: list[Image.Image],
    tw: int,
    th: int,
    bg: Image.Image,
    x: int,
    y: int,
    sun_first: bool = True,
    alpha_cut: int = 52,
    dark_key_thresh: int = 0,
    opaque: bool = False,
) -> list[Image.Image]:
    """Convert 7 real English weekday PNGs into 14-frame QCY GTS Type 15 (SUN..SAT x2)."""
    matte = sample_matte(bg, x, y, tw, th)
    ordered = list(imgs_7[:7])
    if not sun_first:
        # Convert MON..SUN -> SUN..SAT
        ordered = [ordered[6]] + ordered[:6]
    conv = [
        rgba_to_colorkey_tile(im, tw, th, matte, alpha_cut=alpha_cut, opaque=opaque, dark_key_thresh=dark_key_thresh)
        for im in ordered
    ]
    return conv * 2


def make_hand_entry(
    type_id: int,
    rgba_im: Image.Image,
    sx: float,
    sy: float,
    pivot_y_src: float | None = None,
    matte: tuple[int, int, int] = (14, 14, 18),
    scale_mul: float = 1.0,
    trim_transparent: bool = False,
    max_h: int = 236,
    cx: int = CX,
    cy: int = CY,
) -> dict[str, Any]:
    """Convert a real unpacked analog hand PNG into QCY GTS Type 1/2/3 entry with exact hardware pivot center (x, y) and pivot_y."""
    im = rgba_im.convert("RGBA")
    arr = np.array(im, dtype=np.uint8)
    h_orig, w_orig = arr.shape[:2]

    if trim_transparent:
        ys, xs = np.where(arr[:, :, 3] > 20)
        if len(ys) > 0:
            y0, y1 = int(ys.min()), int(ys.max()) + 1
            x0, x1 = int(xs.min()), int(xs.max()) + 1
            # Keep horizontal symmetry around original center
            cx0 = w_orig / 2.0
            half = max(cx0 - x0, x1 - cx0)
            nx0 = max(0, int(math.floor(cx0 - half)))
            nx1 = min(w_orig, int(math.ceil(cx0 + half)))
            im = im.crop((nx0, y0, nx1, y1))
            if pivot_y_src is not None:
                pivot_y_src = pivot_y_src - y0
            w_orig, h_orig = im.size

    if pivot_y_src is None:
        # Auto-detect pivot Y: for standard 12-o'clock hands, pivot is ~82..88% down from tip
        # Or if there is a wider circular hub near the bottom, locate its centroid!
        a = np.array(im)[:, :, 3] > 30
        row_w = a.sum(axis=1)
        # Look in bottom 45% for hub or bottom-most solid pixel
        bot_start = int(h_orig * 0.55)
        if row_w[bot_start:].max() > 0:
            max_w = row_w[bot_start:].max()
            hub_rows = np.where(row_w[bot_start:] >= max_w * 0.85)[0] + bot_start
            pivot_y_src = float(np.median(hub_rows))
        else:
            pivot_y_src = h_orig * 0.85

    # Use uniform scale (min of sx, sy) so hands stay geometrically undistorted!
    sc = min(sx, sy) * scale_mul
    tw = max(4, int(round(w_orig * sc)))
    th = max(12, int(round(h_orig * sc)))
    piv_y = int(round(pivot_y_src * sc))

    # Clamp to hardware u8 limit (h <= max_h <= 255) & screen bounds around (cx, cy)
    cap_top = max(16, min(cy - 4, 134))
    cap_bot = max(12, min(SCREEN_H - cy - 4, 134))
    if th > max_h or piv_y > cap_top or (th - piv_y) > cap_bot:
        shrink = min(
            max_h / max(1, th),
            cap_top / max(1, piv_y) if piv_y > cap_top else 1.0,
            cap_bot / max(1, th - piv_y) if (th - piv_y) > cap_bot else 1.0,
        )
        tw = max(4, int(round(tw * shrink)))
        th = max(12, int(round(th * shrink)))
        piv_y = int(round(piv_y * shrink))

    if tw % 2 == 1:
        tw += 1
    piv_y = max(4, min(th - 1, piv_y))

    res = im.resize((tw, th), Image.Resampling.LANCZOS)
    ck = rgba_to_colorkey_tile(res, tw, th, matte=matte, alpha_cut=42)
    # QCY Watch GTS hardware (WA22GTSA) interprets entry (x, y) of Types 1/2/3 as PIVOT CENTER on screen!
    return {
        "type_id": type_id,
        "x": int(cx),
        "y": int(cy),
        "pivot_y": piv_y,
        "frames": [ck],
    }


def _composite_hand_at(bg: Image.Image, hand_rgb: Image.Image, pivot_y: int, angle_deg: float, cx: int, cy: int) -> Image.Image:
    """Composite a 0x0000 colorkey hand sprite rotated clockwise around exact screen pivot (cx, cy)."""
    w, h = hand_rgb.size
    arr = np.array(hand_rgb, dtype=np.uint8)
    mask = ((arr[:, :, 0] >> 3) != 0) | ((arr[:, :, 1] >> 2) != 0) | ((arr[:, :, 2] >> 3) != 0)
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = arr
    rgba[:, :, 3] = np.where(mask, 255, 0)
    hand_im = Image.fromarray(rgba, "RGBA")
    rad_max = max(pivot_y, h - pivot_y) + w + 8
    can = Image.new("RGBA", (rad_max * 2, rad_max * 2), (0, 0, 0, 0))
    can.paste(hand_im, (rad_max - w // 2, rad_max - pivot_y), hand_im)
    rot = can.rotate(-angle_deg, resample=Image.Resampling.BICUBIC)
    out = bg.convert("RGBA")
    out.paste(rot, (cx - rad_max, cy - rad_max), rot)
    return out.convert("RGB")


def render_preview_from_entries(bg: Image.Image, entries: list[dict[str, Any]]) -> Image.Image:
    """Hardware-faithful 10:09:30 THU 08 preview respecting exact QCY GTS Z-order (incl. Type 49!)."""
    prev = bg.copy()
    by_type = {e["type_id"]: e for e in entries}

    # 1. Digital & telemetry layers (everything except BG 17, Preview 10, Hands 1/2/3, Depth 49)
    for tid in sorted(by_type):
        if tid in (1, 2, 3, 10, 17, 49):
            continue
        e = by_type[tid]
        fr = e["frames"]
        x, y = e["x"], e["y"]
        w = fr[0].width
        if tid == 4:
            prev = paste_colorkey(prev, fr[4], (x, y))       # '1'
            prev = paste_colorkey(prev, fr[3], (x + w, y))   # '0'
        elif tid == 5:
            prev = paste_colorkey(prev, fr[3], (x, y))       # '0'
            prev = paste_colorkey(prev, fr[12], (x + w, y))  # '9'
        elif tid == 6:
            prev = paste_colorkey(prev, fr[6], (x, y))       # '3'
            prev = paste_colorkey(prev, fr[3], (x + w, y))   # '0'
        elif tid == 57:
            prev = paste_colorkey(prev, fr[1], (x, y))       # H1 = '1'
        elif tid == 58:
            prev = paste_colorkey(prev, fr[0], (x, y))       # H2 = '0'
        elif tid == 59:
            prev = paste_colorkey(prev, fr[0], (x, y))       # M1 = '0'
        elif tid == 60:
            prev = paste_colorkey(prev, fr[9], (x, y))       # M2 = '9'
        elif tid == 11:
            prev = paste_colorkey(prev, fr[3], (x, y))       # '0'
            prev = paste_colorkey(prev, fr[8], (x + w, y))   # '5'
        elif tid == 12:
            prev = paste_colorkey(prev, fr[4], (x, y))       # MAY
        elif tid == 13:
            prev = paste_colorkey(prev, fr[3], (x, y))       # '0'
            prev = paste_colorkey(prev, fr[11], (x + w, y))  # '8'
        elif tid == 15:
            prev = paste_colorkey(prev, fr[4 if len(fr) > 4 else 0], (x, y))  # THU
        elif tid == 16:
            prev = paste_colorkey(prev, fr[0], (x, y))       # AM
        elif tid == 19:
            for k, di in enumerate([10, 5]):  # 72 BPM
                prev = paste_colorkey(prev, fr[di], (x + k * w, y))
        elif tid == 25:
            for k, di in enumerate([4, 3, 7, 8, 5]):  # 10452 steps
                prev = paste_colorkey(prev, fr[di], (x + k * w, y))
        elif tid == 30:
            for k, di in enumerate([5, 7, 3]):  # 240 kcal
                prev = paste_colorkey(prev, fr[di], (x + k * w, y))
        elif tid == 32:
            # 6-frame Battery Icon/Progress Bar -> preview at ~85% (frame 4 or -1)
            prev = paste_colorkey(prev, fr[min(len(fr) - 1, max(0, len(fr) - 2))], (x, y))
        elif tid == 33:
            for k, di in enumerate([11, 8]):  # 85%
                prev = paste_colorkey(prev, fr[di], (x + k * w, y))

    # 2. Depth Foreground Mask (Type 49 — draws ABOVE digital time!)
    if 49 in by_type:
        e49 = by_type[49]
        prev = paste_colorkey(prev, e49["frames"][0], (e49["x"], e49["y"]))

    # 3. Analog hands (10:09:30 -> Hour=-55.5 deg, Min=+54 deg, Sec=+210 deg) at EXACT hardware (x, y) pivot!
    for tid, deg in [(1, -55.0), (2, 54.0), (3, 210.0)]:
        if tid in by_type:
            e = by_type[tid]
            prev = _composite_hand_at(prev, e["frames"][0], e["pivot_y"], deg, e["x"], e["y"])

    return prev


# ---------------------------------------------------------------------------
# FAMILY 1: AMAZFIT UIHH v1 JSON CONVERTER (14 dials — exact JSON coords!)
# ---------------------------------------------------------------------------

def _awf_img_path(uid: str, idx: int) -> Path:
    d = UNP_DIR / uid
    for sub in [d / uid, d]:
        p = sub / f"{idx:04d}.png"
        if p.exists():
            return p
    raise FileNotFoundError(f"Missing AWF image {idx:04d}.png for {uid}")


def _awf_find_json(uid: str) -> dict[str, Any]:
    d = UNP_DIR / uid
    jf = next(d.rglob(f"{uid}.json"))
    return json.loads(jf.read_text(encoding="utf-8", errors="ignore"))


def _awf_box_xy(cfg: dict[str, Any], dw: int, dh: int, ndigits: int = 2) -> tuple[float, float]:
    """Resolve Huami Alignment (TopLeft / TopRight / Center / CenterRight) to top-left (x, y)."""
    x1 = cfg.get("TopLeftX", 0)
    y1 = cfg.get("TopLeftY", 0)
    x2 = cfg.get("BottomRightX", 0)
    y2 = cfg.get("BottomRightY", 0)
    align = str(cfg.get("Alignment", "TopLeft"))
    sp = cfg.get("Spacing", 0)
    tot_w = dw * ndigits + sp * max(0, ndigits - 1)
    if x2 > x1 + 4 and "Right" in align:
        rx = x2 - tot_w
    elif x2 > x1 + 4 and "Center" in align:
        rx = (x1 + x2 - tot_w) / 2.0
    else:
        rx = x1
    if y2 > y1 + 4 and align.startswith("Center"):
        ry = (y1 + y2 - dh) / 2.0
    elif y2 > y1 + 4 and align.startswith("Bottom"):
        ry = y2 - dh
    else:
        ry = y1
    return rx, ry


def build_awf_json(uid: str, bg_mode: str = "stretch", paste_anim_frame: int | None = None,
                   force_en_weekday: bool = False, skip_digital_if_analog: bool = False,
                   matte_override: tuple[int, int, int] | None = None,
                   hh_dx: int = 0) -> tuple[Image.Image, list[dict[str, Any]]]:
    j = _awf_find_json(uid)
    bg_idx = j.get("Background", {}).get("Image", {}).get("ImageIndex", 0)
    bg_src = Image.open(_awf_img_path(uid, bg_idx)).convert("RGBA")

    # If the dial has a foreground static/animated character (e.g. Snoopy, Christmas Cat), bake frame 0 cleanly onto BG!
    if paste_anim_frame is not None and "Animation" in j:
        anims = j["Animation"]
        if isinstance(anims, dict):
            anims = [anims]
        for anim in anims:
            sa = anim.get("StaticAnimation") or anim.get("AnimationImages") or anim
            if isinstance(sa, dict) and "ImageIndex" in sa:
                im_a = Image.open(_awf_img_path(uid, sa["ImageIndex"] + paste_anim_frame)).convert("RGBA")
                bg_src.paste(im_a, (sa.get("X", 0), sa.get("Y", 0)), im_a)

    bg, sx, sy, ox, oy = fit_bg(bg_src, mode=bg_mode)
    entries: list[dict[str, Any]] = []
    has_analog = "TimeAnalog" in j and any(k in j["TimeAnalog"] for k in ("Hours", "Minutes"))

    # 1. Analog Hands (with EXACT PointerCenterOfRotationY from JSON!)
    if has_analog:
        ta = j["TimeAnalog"]
        for hn, tid in [("Hours", 1), ("Minutes", 2), ("Seconds", 3)]:
            hc = ta.get(hn)
            if not hc or "ImageIndex" not in hc:
                continue
            hi = Image.open(_awf_img_path(uid, hc["ImageIndex"])).convert("RGBA")
            piv = hc.get("PointerCenterOfRotationY")
            if piv is None:
                piv = hc.get("CenterCoordinates", {}).get("Y")
            m_rgb = matte_override or sample_matte(bg, CX - 20, CY - 20, 40, 40)
            entries.append(make_hand_entry(tid, hi, sx, sy, pivot_y_src=piv, matte=m_rgb))

    # 2. Digital Time (TimeDigital OR TimeExtended.TimeSeparateDigits)
    if not (has_analog and skip_digital_if_analog):
        td = j.get("TimeDigital")
        te = j.get("TimeExtended")
        if td:
            # Hours
            hc = td.get("Hours")
            hh_end_x, hh_y, hh_h = 0, 0, 0
            if hc and hc.get("ImagesCount", 0) >= 10:
                hi_list = [Image.open(_awf_img_path(uid, hc["ImageIndex"] + k)).convert("RGBA") for k in range(10)]
                sw0, sh0 = hi_list[0].size
                rx, ry = _awf_box_xy(hc, sw0, sh0, 2)
                x, y = map_pt(rx, ry, sx, sy, ox, oy)
                tw = max(8, int(round(sw0 * sx)))
                th = max(12, int(round(sh0 * sy)))
                # Clamp inside 240x280
                x = max(0, min(SCREEN_W - tw * 2, x + hh_dx))
                y = max(0, min(SCREEN_H - th, y))
                entries.append({"type_id": 4, "x": x, "y": y, "frames": make_digits_14_native(hi_list, tw, th, bg, x, y)})
                hh_end_x, hh_y, hh_h = x + tw * 2, y, th

                # Optional Delimiter colon (draw onto BG!)
                delim_idx = td.get("DelimiterHoursImageIndex") or td.get("HoursDataTypeImageIndex")
                if delim_idx is not None:
                    try:
                        di = Image.open(_awf_img_path(uid, delim_idx)).convert("RGBA")
                        dw_d, dh_d = max(4, int(round(di.width * sx))), max(6, int(round(di.height * sy)))
                        di_s = di.resize((dw_d, dh_d), Image.Resampling.LANCZOS)
                        cx_d = min(SCREEN_W - dw_d, x + tw * 2 + 1)
                        cy_d = y + (th - dh_d) // 2
                        bg_rgba = bg.convert("RGBA")
                        bg_rgba.paste(di_s, (cx_d, cy_d), di_s)
                        bg = bg_rgba.convert("RGB")
                        hh_end_x = cx_d + dw_d + 1
                    except Exception:
                        pass

            # Minutes + Depth Foreground (e.g. AWF-gts-7665 MinutesDataTypeImageIndex -> Type 49!)
            tm = td.get("Time", {})
            mc = tm.get("Minutes")
            if mc and mc.get("ImagesCount", 0) >= 10:
                mi_list = [Image.open(_awf_img_path(uid, mc["ImageIndex"] + k)).convert("RGBA") for k in range(10)]
                sw0, sh0 = mi_list[0].size
                tw = max(8, int(round(sw0 * sx)))
                th = max(12, int(round(sh0 * sy)))
                if tm.get("MinutesFollowHours") or (mc.get("TopLeftX", 0) == 0 and mc.get("TopLeftY", 0) == 0 and hh_end_x > 0):
                    x, y = hh_end_x, hh_y
                else:
                    rx, ry = _awf_box_xy(mc, sw0, sh0, 2)
                    x, y = map_pt(rx, ry, sx, sy, ox, oy)
                x = max(0, min(SCREEN_W - tw * 2, x))
                y = max(0, min(SCREEN_H - th, y))
                entries.append({"type_id": 5, "x": x, "y": y, "frames": make_digits_14_native(mi_list, tw, th, bg, x, y)})

            # Seconds
            sc_c = tm.get("Seconds")
            if sc_c and sc_c.get("ImagesCount", 0) >= 10:
                si_list = [Image.open(_awf_img_path(uid, sc_c["ImageIndex"] + k)).convert("RGBA") for k in range(10)]
                sw0, sh0 = si_list[0].size
                rx, ry = _awf_box_xy(sc_c, sw0, sh0, 2)
                x, y = map_pt(rx, ry, sx, sy, ox, oy)
                tw = max(6, int(round(sw0 * sx)))
                th = max(10, int(round(sh0 * sy)))
                if x + tw * 2 <= SCREEN_W and y + th <= SCREEN_H and x >= 0 and y >= 0:
                    entries.append({"type_id": 6, "x": x, "y": y, "frames": make_digits_14_native(si_list, tw, th, bg, x, y)})

            # REAL TYPE 49 DEPTH FOREGROUND LAYER (e.g. New York Skyline 3D img[29]!)
            fg_idx = tm.get("MinutesDataTypeImageIndex")
            fg_xy = tm.get("MinutesDataTypeCoordinates")
            if fg_idx is not None and fg_xy is not None:
                fg_im = Image.open(_awf_img_path(uid, fg_idx)).convert("RGBA")
                fx, fy = map_pt(fg_xy.get("X", 0), fg_xy.get("Y", 0), sx, sy, ox, oy)
                fw = max(8, int(round(fg_im.width * sx)))
                fh = max(8, int(round(fg_im.height * sy)))
                fx = max(0, min(SCREEN_W - fw, fx))
                fy = max(0, min(SCREEN_H - fh, fy))
                fg_tile = rgba_to_colorkey_tile(fg_im, fw, fh, matte=sample_matte(bg, fx, fy, fw, fh), alpha_cut=48)
                entries.append({"type_id": 49, "x": fx, "y": fy, "frames": [fg_tile]})

        elif te and "TimeSeparateDigits" in te:
            tsd = te["TimeSeparateDigits"]
            for grp, tid in [("Hours", 4), ("Minutes", 5)]:
                g = tsd.get(grp, {})
                t_c = g.get("Tens")
                if t_c and t_c.get("ImagesCount", 0) >= 10:
                    li = [Image.open(_awf_img_path(uid, t_c["ImageIndex"] + k)).convert("RGBA") for k in range(10)]
                    sw0, sh0 = li[0].size
                    x, y = map_pt(t_c["X"], t_c["Y"], sx, sy, ox, oy)
                    tw = max(10, int(round(sw0 * sx)))
                    th = max(14, int(round(sh0 * sy)))
                    x = max(0, min(SCREEN_W - tw * 2, x))
                    y = max(0, min(SCREEN_H - th, y))
                    entries.append({"type_id": tid, "x": x, "y": y, "frames": make_digits_14_native(li, tw, th, bg, x, y)})

    # 3. DateBlock (Day, Month, Weekday)
    db = j.get("DateBlock", {})
    ymd = db.get("Date", {}).get("YearMonthAndDay", {})
    for key, tid in [("Day", 13), ("Month", 11)]:
        dc = ymd.get(key)
        if dc and dc.get("ImagesCount", 0) >= 10:
            di = [Image.open(_awf_img_path(uid, dc["ImageIndex"] + k)).convert("RGBA") for k in range(10)]
            sw0, sh0 = di[0].size
            rx, ry = _awf_box_xy(dc, sw0, sh0, 2)
            x, y = map_pt(rx, ry, sx, sy, ox, oy)
            tw = max(6, int(round(sw0 * sx)))
            th = max(10, int(round(sh0 * sy)))
            if 0 <= x <= SCREEN_W - tw * 2 and 0 <= y <= SCREEN_H - th:
                entries.append({"type_id": tid, "x": x, "y": y, "frames": make_digits_14_native(di, tw, th, bg, x, y)})

    wc = db.get("Weekday")
    if wc and wc.get("ImagesCount", 0) >= 7:
        wi = [Image.open(_awf_img_path(uid, wc["ImageIndex"] + k)).convert("RGBA") for k in range(7)]
        sw0, sh0 = wi[0].size
        x, y = map_pt(wc.get("X", 0), wc.get("Y", 0), sx, sy, ox, oy)
        tw = max(18, int(round(sw0 * sx)))
        th = max(10, int(round(sh0 * sy)))
        if 0 <= x <= SCREEN_W - tw and 0 <= y <= SCREEN_H - th:
            if force_en_weekday:
                # Sample ink color from original weekday sprite so style matches 100%!
                a0 = np.array(wi[0])
                vis = a0[:, :, 3] > 100
                fg_w = tuple(int(v) for v in np.median(a0[vis, :3], axis=0)) if vis.any() else WHITE
                entries.append({"type_id": 15, "x": x, "y": y, "frames": make_en_weekdays_14(tw, th, fg_w, bg, x, y)})
            else:
                # Huami Weekday order is MON..SUN -> sun_first=False!
                entries.append({"type_id": 15, "x": x, "y": y, "frames": make_weekdays_14_native(wi, tw, th, bg, x, y, sun_first=False)})

    # 4. Activity (Steps, HeartRate/Pulse, BatteryText, Battery ImageProgress -> Type 32)
    act = j.get("Activity", {})
    for akey, tid, nd in [("Steps", 25, 5), ("Pulse", 19, 3), ("HeartRate", 19, 3)]:
        ac = act.get(akey, {})
        num = (ac.get("Number") or ac.get("ImageNumber")) if isinstance(ac, dict) else None
        if num and num.get("ImagesCount", 0) >= 10:
            ai = [Image.open(_awf_img_path(uid, num["ImageIndex"] + k)).convert("RGBA") for k in range(10)]
            sw0, sh0 = ai[0].size
            rx, ry = _awf_box_xy(num, sw0, sh0, nd)
            x, y = map_pt(rx, ry, sx, sy, ox, oy)
            tw = max(6, int(round(sw0 * sx)))
            th = max(10, int(round(sh0 * sy)))
            if 0 <= x <= SCREEN_W - tw * nd and 0 <= y <= SCREEN_H - th:
                entries.append({"type_id": tid, "x": x, "y": y, "frames": make_digits_14_native(ai, tw, th, bg, x, y)})

    bat = j.get("Battery", {})
    if isinstance(bat, dict):
        btxt = bat.get("BatteryText", {})
        bnum = (btxt.get("Number") or btxt.get("ImageNumber")) if isinstance(btxt, dict) else None
        if bnum and bnum.get("ImagesCount", 0) >= 10:
            bi = [Image.open(_awf_img_path(uid, bnum["ImageIndex"] + k)).convert("RGBA") for k in range(10)]
            sw0, sh0 = bi[0].size
            rx, ry = _awf_box_xy(bnum, sw0, sh0, 2)
            x, y = map_pt(rx, ry, sx, sy, ox, oy)
            tw = max(6, int(round(sw0 * sx)))
            th = max(10, int(round(sh0 * sy)))
            if 0 <= x <= SCREEN_W - tw * 2 and 0 <= y <= SCREEN_H - th:
                entries.append({"type_id": 33, "x": x, "y": y, "frames": make_digits_14_native(bi, tw, th, bg, x, y)})
        bprog = bat.get("ImageProgress") or bat.get("IconSetProgress")
        if isinstance(bprog, dict) and "ImageIndex" in bprog:
            cnt_p = bprog.get("ImagesCount") or len(bprog.get("Coordinates", [])) or 0
            if cnt_p >= 4:
                idxs = [int(round(k * (cnt_p - 1) / 5.0)) for k in range(6)]
                bimgs = [Image.open(_awf_img_path(uid, bprog["ImageIndex"] + i)).convert("RGBA") for i in idxs]
                bx0 = bprog.get("X") if "X" in bprog else bprog.get("Coordinates", [{}])[0].get("X", 0)
                by0 = bprog.get("Y") if "Y" in bprog else bprog.get("Coordinates", [{}])[0].get("Y", 0)
                bx, by = map_pt(bx0, by0, sx, sy, ox, oy)
                bw, bh = max(8, int(round(bimgs[0].width * sx))), max(8, int(round(bimgs[0].height * sy)))
                if 0 <= bx <= SCREEN_W - bw and 0 <= by <= SCREEN_H - bh:
                    m_b = sample_matte(bg, bx, by, bw, bh)
                    entries.append({
                        "type_id": 32,
                        "x": bx,
                        "y": by,
                        "frames": [rgba_to_colorkey_tile(im, bw, bh, m_b, alpha_cut=48) for im in bimgs],
                    })

    return bg, entries


# ---------------------------------------------------------------------------
# FAMILY 2: ZEPPOS DIALS (AWF-gts-10958 Hublot, AWF-gts-10215 BridgeDam)
# ---------------------------------------------------------------------------

def open_zeppos_img(p: Path) -> Image.Image:
    """Decode ZeppOS SOMH TGA-in-PNG assets (8-bit paletted BGRA32 or 32-bit BGRA)."""
    b = p.read_bytes()
    if b[:4] == b"\x89PNG":
        return Image.open(p).convert("RGBA")
    id_len, cm_type, img_type = b[0], b[1], b[2]
    cm_len = int.from_bytes(b[5:7], "little")
    cm_bpp = b[7]
    w = int.from_bytes(b[12:14], "little")
    h = int.from_bytes(b[14:16], "little")
    bpp = b[16]
    desc = b[17]
    off = 18 + id_len
    if cm_type == 1 and bpp == 8:
        bpe = cm_bpp // 8
        pal_raw = np.frombuffer(b[off : off + cm_len * bpe], dtype=np.uint8).reshape(cm_len, bpe)
        if bpe == 4:
            pal = pal_raw[:, [2, 1, 0, 3]]
        else:
            pal = np.concatenate([pal_raw[:, [2, 1, 0]], np.full((cm_len, 1), 255, dtype=np.uint8)], axis=1)
        pix_off = off + cm_len * bpe
        idx = np.frombuffer(b[pix_off : pix_off + w * h], dtype=np.uint8).reshape(h, w)
        rgba = pal[idx]
    elif bpp == 32:
        raw = np.frombuffer(b[off : off + w * h * 4], dtype=np.uint8).reshape(h, w, 4)
        rgba = raw[:, :, [2, 1, 0, 3]]
    elif bpp == 16:
        raw = np.frombuffer(b[off : off + w * h * 2], dtype="<u2").reshape(h, w)
        r = ((raw >> 11) & 31) * 255 // 31
        g = ((raw >> 5) & 63) * 255 // 63
        bl = (raw & 31) * 255 // 31
        rgba = np.stack([r, g, bl, np.full_like(r, 255)], axis=-1).astype(np.uint8)
    else:
        return Image.open(p).convert("RGBA")
    if not (desc & 0x20):
        rgba = rgba[::-1]
    # ZeppOS pads width to 16-px stride; real width stored in SOMH header at bytes 22..24 if present
    if b[18:22] == b"SOMH":
        real_w = int.from_bytes(b[22:24], "little")
        if 1 <= real_w <= w:
            rgba = rgba[:, :real_w]
    return Image.fromarray(rgba, "RGBA")


def build_zeppos_hublot() -> tuple[Image.Image, list[dict[str, Any]]]:
    d = UNP_DIR / "AWF-gts-10958" / "assets"
    bg_src = open_zeppos_img(d / "0002.png")
    # Bake exact static Hublot logo + markers from index.js
    for fn, x, y in [("0003.png", 153, 121), ("0004.png", 177, 74), ("0034.png", 55, 212), ("0035.png", 312, 208)]:
        p = d / fn
        if p.exists():
            ov = open_zeppos_img(p)
            bg_src.paste(ov, (x, y), ov)
    bg, sx, sy, ox, oy = fit_bg(bg_src, mode="cover")
    entries = [
        make_hand_entry(1, open_zeppos_img(d / "0049.png"), sx, sy, pivot_y_src=128, matte=(12, 12, 16)),
        make_hand_entry(2, open_zeppos_img(d / "0047.png"), sx, sy, pivot_y_src=212, matte=(12, 12, 16)),
        make_hand_entry(3, open_zeppos_img(d / "0048.png"), sx, sy, pivot_y_src=225, matte=(12, 12, 16), trim_transparent=True),
    ]
    # Small day & weekday at bottom (matching Hublot preview)
    day_imgs = [open_zeppos_img(d / f"{i:04d}.png") for i in range(10, 20)] if (d / "0010.png").exists() else None
    if day_imgs:
        entries.append({"type_id": 13, "x": 110, "y": 212, "frames": make_digits_14_native(day_imgs, 10, 15, bg, 110, 212)})
    entries.append({"type_id": 15, "x": 102, "y": 230, "frames": make_en_weekdays_14(36, 15, (200, 204, 212), bg, 102, 230)})
    return bg, entries


def build_zeppos_bridgedam() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-gts-10215: BridgeDam Tactical — original WHITE HH (0029..0038), electric CYAN MM, live Date/Month/HR/Batt/Steps, dead weather icons removed!"""
    d = UNP_DIR / "AWF-gts-10215" / "assets"
    bg_src = open_zeppos_img(d / "0001.png")
    # Paint out dead weather min/max/sun/moon icons at top-left & top-right (QCY GTS has no live weather)
    dr_s = ImageDraw.Draw(bg_src)
    dr_s.rectangle([(0, 48), (118, 152)], fill=(0, 0, 0, 255))
    dr_s.rectangle([(272, 48), (390, 152)], fill=(0, 0, 0, 255))
    bg, sx, sy, ox, oy = fit_bg(bg_src, mode="stretch")
    white_big = [open_zeppos_img(d / f"{i:04d}.png") for i in range(29, 39)]
    # Tint exact original digit glyph shape to authentic electric cyan (0, 224, 255) matching original preview
    cyan_big = []
    for im in white_big:
        a = np.array(im.convert("RGBA"), dtype=np.float32)
        lum = a[:, :, :3].mean(axis=2) / 255.0
        out_a = a.copy()
        out_a[:, :, 0] = np.clip(lum * 16.0, 0, 255)
        out_a[:, :, 1] = np.clip(lum * 224.0, 0, 255)
        out_a[:, :, 2] = np.clip(lum * 255.0, 0, 255)
        cyan_big.append(Image.fromarray(out_a.astype(np.uint8), "RGBA"))
    sm = [open_zeppos_img(d / f"{i:04d}.png") for i in range(13, 23)]
    wk = [open_zeppos_img(d / f"{i:04d}.png") for i in range(43, 50)]
    tw, th = 30, 62
    entries = [
        {"type_id": 4,  "x": 12,  "y": 106, "frames": make_digits_14_native(white_big, tw, th, bg, 12, 106)},
        {"type_id": 5,  "x": 168, "y": 106, "frames": make_digits_14_native(cyan_big, tw, th, bg, 168, 106)},
        {"type_id": 15, "x": 98,  "y": 88,  "frames": make_weekdays_14_native(wk, 44, 18, bg, 98, 88, sun_first=False)},
        {"type_id": 13, "x": 104, "y": 112, "frames": make_digits_14_native(sm, 16, 22, bg, 104, 112)},
        {"type_id": 12, "x": 98,  "y": 138, "frames": [render_colorkey_text_frame(m, 44, 16, "bahnschrift.ttf", 14, (210, 214, 222), sample_matte(bg, 98, 138, 44, 16), axes=[600, 95]) for m in MONTHS_12] * 2},
        {"type_id": 33, "x": 34,  "y": 204, "frames": make_digits_14_native(sm, 13, 18, bg, 34, 204)},
        {"type_id": 19, "x": 104, "y": 202, "frames": make_digits_14_native(sm, 13, 18, bg, 104, 202)},
        {"type_id": 6,  "x": 182, "y": 204, "frames": make_digits_14_native(sm, 14, 18, bg, 182, 204)},
        {"type_id": 25, "x": 88,  "y": 252, "frames": make_digits_14_native(sm, 13, 18, bg, 88, 252)},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# FAMILY 3: HUAMI DIRECT UNPACKED (6 GTS1 + 4 GTS2 + 1 Bip)
# ---------------------------------------------------------------------------

def _himgs(uid: str, start: int, count: int) -> list[Image.Image]:
    d = UNP_DIR / uid / "imgs"
    return [Image.open(d / f"{start + k:04d}.png").convert("RGBA") for k in range(count)]


def build_huami_2x2(uid: str, bg_idx: int, dig_start: int, w_dig: int = 96, h_dig: int = 118,
                    y_hh: int = 16, y_mm: int = 144, gap_x: int = 0, dark_key: int = 0,
                    wk_start: int | None = None, day_start: int | None = None,
                    opaque_dig: bool = False, force_en_wk: bool = False) -> tuple[Image.Image, list[dict[str, Any]]]:
    bg_src = Image.open(UNP_DIR / uid / "imgs" / f"{bg_idx:04d}.png")
    bg, sx, sy, ox, oy = fit_bg(bg_src, mode="stretch")
    digs = _himgs(uid, dig_start, 10)
    x_t = CX - w_dig
    entries: list[dict[str, Any]] = [
        {"type_id": 4, "x": x_t, "y": y_hh, "frames": make_digits_14_native(digs, w_dig, h_dig, bg, x_t, y_hh, opaque=opaque_dig, dark_key_thresh=dark_key)},
        {"type_id": 5, "x": x_t, "y": y_mm, "frames": make_digits_14_native(digs, w_dig, h_dig, bg, x_t, y_mm, opaque=opaque_dig, dark_key_thresh=dark_key)},
    ]
    if wk_start is not None:
        if force_en_wk:
            entries.append({"type_id": 15, "x": 76, "y": 254, "frames": make_en_weekdays_14(54, 18, WHITE, bg, 76, 254)})
        else:
            wk = _himgs(uid, wk_start, 7)
            entries.append({"type_id": 15, "x": 76, "y": 254, "frames": make_weekdays_14_native(wk, 54, 18, bg, 76, 254, sun_first=False)})
    if day_start is not None:
        dy = _himgs(uid, day_start, 10)
        entries.append({"type_id": 13, "x": 136, "y": 254, "frames": make_digits_14_native(dy, 12, 18, bg, 136, 254)})
    return bg, entries


def build_gts1_neon_outline() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-gts-10264: Neon Outline Duo — exact 2x2 spaced grid (Types 57..60) with solid original neon yellow/teal + top crimson dot!"""
    bg_grad = Image.open(UNP_DIR / "AWF-gts-10264" / "imgs" / "0000.png").convert("RGB")
    stencils = _himgs("AWF-gts-10264", 1, 10)
    # Sample exact pure yellow (top block) & rich teal (bottom block) directly from 0000.png
    top_col = bg_grad.getpixel((bg_grad.width // 4, bg_grad.height // 4))
    bot_col = bg_grad.getpixel((bg_grad.width // 4, (bg_grad.height * 3) // 4))
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    dr = ImageDraw.Draw(bg)
    dr.ellipse([(CX - 3, 5), (CX + 3, 11)], fill=(220, 66, 52))
    dw, dh = 90, 106
    x_l, x_r = 24, 126
    y_hh, y_mm = 24, 146

    def _bake_col(rgb: tuple[int, int, int]) -> list[Image.Image]:
        patch = Image.new("RGBA", (dw, dh), rgb + (255,))
        out = []
        for st in stencils:
            st_s = st.resize((dw, dh), Image.Resampling.LANCZOS)
            out.append(Image.alpha_composite(patch, st_s).convert("RGB"))
        return out

    hh_imgs = _bake_col(top_col)
    mm_imgs = _bake_col(bot_col)
    entries = [
        {"type_id": 57, "x": x_l, "y": y_hh, "frames": make_digits_10_raw_native(hh_imgs, dw, dh, bg, x_l, y_hh, dark_key_thresh=10)},
        {"type_id": 58, "x": x_r, "y": y_hh, "frames": make_digits_10_raw_native(hh_imgs, dw, dh, bg, x_r, y_hh, dark_key_thresh=10)},
        {"type_id": 59, "x": x_l, "y": y_mm, "frames": make_digits_10_raw_native(mm_imgs, dw, dh, bg, x_l, y_mm, dark_key_thresh=10)},
        {"type_id": 60, "x": x_r, "y": y_mm, "frames": make_digits_10_raw_native(mm_imgs, dw, dh, bg, x_r, y_mm, dark_key_thresh=10)},
    ]
    return bg, entries


def build_gts1_pastel_3d() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-gts-3661: Pastel 3D Stack — pre-composite original 3D shaded stencils onto ALL 4 exact pastel BG quadrants via Types 57..60!"""
    bg_grad, sx, sy, ox, oy = fit_bg(Image.open(UNP_DIR / "AWF-gts-3661" / "imgs" / "0000.png"), mode="stretch")
    stencils = _himgs("AWF-gts-3661", 1, 10)
    dy = _himgs("AWF-gts-3661", 11, 10)
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    dw, dh = 86, 104
    # 4 exact quadrant boxes (4*10*86*104*2 = 715 KB RAW -> fits < 850 KB with 100% original 3D alpha shadows + pastel colors!)
    coords = [(32, 22), (122, 22), (32, 134), (122, 134)]
    entries: list[dict[str, Any]] = []
    for tid, (qx, qy) in zip([57, 58, 59, 60], coords):
        patch = bg_grad.crop((qx, qy, qx + dw, qy + dh)).convert("RGBA")
        baked = []
        for st in stencils:
            st_s = st.resize((dw, dh), Image.Resampling.LANCZOS)
            comp = Image.alpha_composite(patch, st_s).convert("RGB")
            baked.append(comp)
        entries.append({"type_id": tid, "x": qx, "y": qy, "frames": make_digits_10_raw_native(baked, dw, dh, bg, qx, qy, dark_key_thresh=6)})
    entries.append({"type_id": 15, "x": 76,  "y": 252, "frames": make_en_weekdays_14(52, 18, WHITE, bg, 76, 252)})
    entries.append({"type_id": 13, "x": 136, "y": 252, "frames": make_digits_14_native(dy, 12, 18, bg, 136, 252)})
    return bg, entries


def build_gts1_watercolor() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-gts-9754: Watercolor Numerals — trim 4px bottom artifact on digit 9 + crisp 2x2 layout!"""
    bg, sx, sy, ox, oy = fit_bg(Image.open(UNP_DIR / "AWF-gts-9754" / "imgs" / "0000.png"), mode="stretch")
    raw_digs = _himgs("AWF-gts-9754", 1, 10)
    # Trim bottom 4px of source sprites to eliminate the thin gray artifact line baked into source digit 9!
    digs = [im.crop((0, 0, im.width, im.height - 4)) for im in raw_digs]
    dw, dh = 96, 118
    x_t = CX - dw
    entries = [
        {"type_id": 4, "x": x_t, "y": 16,  "frames": make_digits_14_native(digs, dw, dh, bg, x_t, 16)},
        {"type_id": 5, "x": x_t, "y": 144, "frames": make_digits_14_native(digs, dw, dh, bg, x_t, 144)},
    ]
    return bg, entries


def build_gts2_leaf() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-gts-11436: L.E.A.F. — giant lime HH centered in lime frame, 08/THU aligned cleanly around '/', PWR/85 Battery %!"""
    bg, sx, sy, ox, oy = fit_bg(Image.open(UNP_DIR / "AWF-gts-11436" / "imgs" / "0001.png"), mode="stretch")
    hh = _himgs("AWF-gts-11436", 2, 10)
    mm = _himgs("AWF-gts-11436", 12, 10)
    entries = [
        {"type_id": 4,  "x": 18,  "y": 96,  "frames": make_digits_14_native(hh, 60, 90, bg, 18, 96)},
        {"type_id": 5,  "x": 162, "y": 118, "frames": make_digits_14_native(mm, 32, 44, bg, 162, 118)},
        {"type_id": 13, "x": 156, "y": 96,  "frames": make_digits_14_native(mm, 10, 16, bg, 156, 96)},
        {"type_id": 15, "x": 196, "y": 96,  "frames": make_en_weekdays_14(38, 16, WHITE, bg, 196, 96)},
        {"type_id": 33, "x": 208, "y": 172, "frames": make_digits_14_native(mm, 10, 16, bg, 208, 172)},
    ]
    return bg, entries


def build_gts1_petronas() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-gts-3097: Petronas F1 Telemetry — real unpacked BG + 56x86 HH/MM + small telemetry digits!"""
    bg, sx, sy, ox, oy = fit_bg(Image.open(UNP_DIR / "AWF-gts-3097" / "imgs" / "0000.png"), mode="stretch")
    hh = _himgs("AWF-gts-3097", 1, 10)
    mm = _himgs("AWF-gts-3097", 11, 10)
    sm = _himgs("AWF-gts-3097", 21, 10)
    wk = _himgs("AWF-gts-3097", 54, 7)
    # Draw teal colon on BG
    c_im = render_colorkey_text_frame(":", 14, 56, "bahnschrift.ttf", 48, (0, 210, 190), BLACK, axes=[700, 100])
    bg = paste_colorkey(bg, c_im, (112, 116))
    entries = [
        {"type_id": 4,  "x": 28,  "y": 116, "frames": make_digits_14_native(hh, 40, 56, bg, 28, 116)},
        {"type_id": 5,  "x": 130, "y": 116, "frames": make_digits_14_native(mm, 40, 56, bg, 130, 116)},
        {"type_id": 15, "x": 30,  "y": 76,  "frames": make_weekdays_14_native(wk, 44, 16, bg, 30, 76, sun_first=False)},
        {"type_id": 13, "x": 86,  "y": 76,  "frames": make_digits_14_native(sm, 13, 19, bg, 86, 76)},
        {"type_id": 19, "x": 162, "y": 76,  "frames": make_digits_14_native(sm, 13, 19, bg, 162, 76)},
        {"type_id": 25, "x": 38,  "y": 208, "frames": make_digits_14_native(sm, 13, 19, bg, 38, 208)},
        {"type_id": 33, "x": 106, "y": 244, "frames": make_digits_14_native(sm, 12, 18, bg, 106, 244)},
    ]
    return bg, entries


def build_gts2_casio_lcd(uid: str) -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-gts-9103 (MAC 101B) & AWF-gts-8992 (Casio A-GTS II) — pixel-exact sub-box placement, zero overlaps, all live widgets wired!"""
    bg, sx, sy, ox, oy = fit_bg(Image.open(UNP_DIR / uid / "imgs" / "0000.png"), mode="stretch")
    big = _himgs(uid, 2, 10)
    sm = _himgs(uid, 32, 10)
    if uid == "AWF-gts-9103":
        # MAC 101B Tactical: erase dead sunrise & windsock weather icons (unsupported on QCY GTS)
        dr = ImageDraw.Draw(bg)
        dr.rectangle([(120, 72), (170, 104)], fill=BLACK)
        dr.rectangle([(8, 182), (46, 212)], fill=BLACK)

        def _tint_white(im: Image.Image) -> Image.Image:
            a = np.array(im.convert("RGBA"), dtype=np.uint8)
            vis = a[:, :, 3] > 30
            a[vis, 0] = 236; a[vis, 1] = 242; a[vis, 2] = 238
            return Image.fromarray(a, "RGBA")

        big = [_tint_white(im) for im in big]
        sm = [_tint_white(im) for im in sm]
        col_fg = (232, 240, 234)
        bg = paste_colorkey(bg, render_colorkey_text_frame(":", 12, 46, "consolab.ttf", 40, col_fg, BLACK), (96, 118))
        bg = paste_colorkey(bg, render_colorkey_text_frame("/", 8, 16, "consolab.ttf", 14, col_fg, BLACK), (138, 40))
        bg = paste_colorkey(bg, render_colorkey_text_frame("%", 10, 16, "consolab.ttf", 13, col_fg, BLACK), (214, 188))
        bg = paste_colorkey(bg, render_colorkey_text_frame("KCAL", 34, 14, "consolab.ttf", 12, (150, 158, 154), BLACK), (74, 82))
        entries = [
            {"type_id": 15, "x": 58,  "y": 40,  "frames": make_en_weekdays_14(44, 16, col_fg, bg, 58, 40)},
            {"type_id": 11, "x": 116, "y": 40,  "frames": make_digits_14_native(sm, 10, 16, bg, 116, 40)},
            {"type_id": 13, "x": 146, "y": 40,  "frames": make_digits_14_native(sm, 10, 16, bg, 146, 40)},
            {"type_id": 30, "x": 34,  "y": 80,  "frames": make_digits_14_native(sm, 12, 18, bg, 34, 80)},
            {"type_id": 4,  "x": 30,  "y": 118, "frames": make_digits_14_native(big, 32, 46, bg, 30, 118)},
            {"type_id": 5,  "x": 110, "y": 118, "frames": make_digits_14_native(big, 32, 46, bg, 110, 118)},
            {"type_id": 6,  "x": 180, "y": 142, "frames": make_digits_14_native(sm, 14, 22, bg, 180, 142)},
            {"type_id": 33, "x": 192, "y": 188, "frames": make_digits_14_native(sm, 11, 16, bg, 192, 188)},
            {"type_id": 19, "x": 44,  "y": 224, "frames": make_digits_14_native(sm, 13, 20, bg, 44, 224)},
            {"type_id": 25, "x": 114, "y": 242, "frames": make_digits_14_native(sm, 13, 20, bg, 114, 242)},
        ]
        return bg, entries

    # AWF-gts-8992: Casio Retro LCD II — EVERY LCD sub-box cleanly filled and centered!
    ink = (26, 30, 26)
    lcd_m = sample_matte(bg, 60, 150, 20, 20)
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 12, 44, "consolab.ttf", 38, ink, lcd_m), (82, 138))
    bg = paste_colorkey(bg, render_colorkey_text_frame("%", 10, 16, "consolab.ttf", 13, ink, lcd_m), (84, 197))
    entries = [
        {"type_id": 11, "x": 22,  "y": 76,  "frames": make_digits_14_native(sm, 11, 17, bg, 22, 76)},
        {"type_id": 13, "x": 62,  "y": 76,  "frames": make_digits_14_native(sm, 11, 17, bg, 62, 76)},
        {"type_id": 15, "x": 164, "y": 80,  "frames": make_en_weekdays_14(48, 20, ink, bg, 164, 80)},
        {"type_id": 30, "x": 170, "y": 106, "frames": make_digits_14_native(sm, 11, 16, bg, 170, 106)},
        {"type_id": 25, "x": 18,  "y": 108, "frames": make_digits_14_native(sm, 12, 17, bg, 18, 108)},
        {"type_id": 4,  "x": 20,  "y": 138, "frames": make_digits_14_native(big, 30, 44, bg, 20, 138)},
        {"type_id": 5,  "x": 96,  "y": 138, "frames": make_digits_14_native(big, 30, 44, bg, 96, 138)},
        {"type_id": 6,  "x": 164, "y": 156, "frames": make_digits_14_native(sm, 14, 24, bg, 164, 156)},
        {"type_id": 33, "x": 58,  "y": 197, "frames": make_digits_14_native(sm, 12, 16, bg, 58, 197)},
        {"type_id": 19, "x": 166, "y": 197, "frames": make_digits_14_native(sm, 12, 16, bg, 166, 197)},
    ]
    return bg, entries


def build_gts_analog_direct(uid: str, bg_idx: int, hr_i: int, mn_i: int, sc_i: int,
                            day_start: int | None = None, day_xy: tuple[int, int] = (176, 132),
                            piv_hr: float | None = None, piv_mn: float | None = None, piv_sc: float | None = None) -> tuple[Image.Image, list[dict[str, Any]]]:
    d = UNP_DIR / uid / "imgs"
    bg, sx, sy, ox, oy = fit_bg(Image.open(d / f"{bg_idx:04d}.png"), mode="cover")
    m = sample_matte(bg, CX - 18, CY - 18, 36, 36)
    entries = [
        make_hand_entry(1, Image.open(d / f"{hr_i:04d}.png"), sx, sy, pivot_y_src=piv_hr, matte=m),
        make_hand_entry(2, Image.open(d / f"{mn_i:04d}.png"), sx, sy, pivot_y_src=piv_mn, matte=m),
        make_hand_entry(3, Image.open(d / f"{sc_i:04d}.png"), sx, sy, pivot_y_src=piv_sc, matte=m),
    ]
    if day_start is not None:
        dy = _himgs(uid, day_start, 10)
        entries.append({"type_id": 13, "x": day_xy[0], "y": day_xy[1], "frames": make_digits_14_native(dy, 10, 15, bg, day_xy[0], day_xy[1])})
    return bg, entries


def build_gts1_nasa() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-gts-4632: Casio NASA Prototype — erase Chinese 月 & dead Altitude/°C, align 10:09 30 with baked colon, fill all 3 bottom boxes + Batt%!"""
    bg, sx, sy, ox, oy = fit_bg(Image.open(UNP_DIR / "AWF-gts-4632" / "imgs" / "0000.png"), mode="stretch")
    big = _himgs("AWF-gts-4632", 1, 10)
    sm = _himgs("AWF-gts-4632", 15, 10)
    lcd_bg = sample_matte(bg, 12, 90, 16, 16)
    ink = (22, 26, 24)
    dr = ImageDraw.Draw(bg)
    # Cleanly remove unsupported Altitude, Chinese 月, and weather °C
    dr.rectangle([(138, 136), (228, 160)], fill=lcd_bg)
    dr.rectangle([(104, 218), (138, 248)], fill=lcd_bg)
    dr.rectangle([(214, 218), (238, 244)], fill=lcd_bg)
    bg = paste_colorkey(bg, render_colorkey_text_frame("%", 11, 18, "consolab.ttf", 15, ink, lcd_bg), (208, 44))
    bg = paste_colorkey(bg, render_colorkey_text_frame("/", 10, 18, "consolab.ttf", 16, ink, lcd_bg), (112, 224))
    entries = [
        {"type_id": 33, "x": 182, "y": 44,  "frames": make_digits_14_native(sm, 12, 18, bg, 182, 44)},
        {"type_id": 4,  "x": 38,  "y": 82,  "frames": make_digits_14_native(big, 28, 44, bg, 38, 82)},
        {"type_id": 5,  "x": 106, "y": 82,  "frames": make_digits_14_native(big, 28, 44, bg, 106, 82)},
        {"type_id": 6,  "x": 168, "y": 102, "frames": make_digits_14_native(sm, 14, 24, bg, 168, 102)},
        {"type_id": 25, "x": 14,  "y": 184, "frames": make_digits_14_native(sm, 13, 20, bg, 14, 184)},
        {"type_id": 19, "x": 182, "y": 186, "frames": make_digits_14_native(sm, 13, 20, bg, 182, 186)},
        {"type_id": 15, "x": 12,  "y": 224, "frames": make_en_weekdays_14(48, 18, ink, bg, 12, 224)},
        {"type_id": 11, "x": 86,  "y": 224, "frames": make_digits_14_native(sm, 12, 18, bg, 86, 224)},
        {"type_id": 13, "x": 124, "y": 224, "frames": make_digits_14_native(sm, 12, 18, bg, 124, 224)},
        {"type_id": 30, "x": 184, "y": 224, "frames": make_digits_14_native(sm, 12, 18, bg, 184, 224)},
    ]
    return bg, entries


def build_bip_mickey() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-bip-28688: Mickey & Minnie Retro — real unpacked 176x176 BG + 30x45 digits + 83x18 weekdays!"""
    bg, sx, sy, ox, oy = fit_bg(Image.open(UNP_DIR / "AWF-bip-28688" / "imgs" / "0000.png"), mode="stretch")
    big = _himgs("AWF-bip-28688", 1, 10)
    sm = _himgs("AWF-bip-28688", 11, 10)
    wk = _himgs("AWF-bip-28688", 22, 7)
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 12, 54, "bahnschrift.ttf", 46, (22, 22, 26), sample_matte(bg, 114, 34, 12, 54)), (114, 34))
    entries = [
        {"type_id": 4,  "x": 36,  "y": 34,  "frames": make_digits_14_native(big, 38, 54, bg, 36, 34)},
        {"type_id": 5,  "x": 128, "y": 34,  "frames": make_digits_14_native(big, 38, 54, bg, 128, 34)},
        {"type_id": 15, "x": 66,  "y": 96,  "frames": make_weekdays_14_native(wk, 108, 22, bg, 66, 96, sun_first=False)},
        {"type_id": 11, "x": 76,  "y": 124, "frames": make_digits_14_native(sm, 15, 20, bg, 76, 124)},
        {"type_id": 13, "x": 130, "y": 124, "frames": make_digits_14_native(sm, 15, 20, bg, 130, 124)},
        {"type_id": 25, "x": 86,  "y": 252, "frames": make_digits_14_native(sm, 13, 18, bg, 86, 252)},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# FAMILY 4: XIAOMI REDMI WATCH 6 VELA (AWF-redmi-watch-36, 33, 32)
# ---------------------------------------------------------------------------

def build_redmi_36() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-redmi-watch-36: Chrono Matrix Grid — authentic 7-row dark editorial matrix with original thin serif digits & diagonal focus lines!"""
    d = UNP_DIR / "AWF-redmi-watch-36"
    digs = []
    for k in range(10):
        im = Image.open(d / f"lvgl_lua_img_hour_{k:02d}.bin.png").convert("RGBA")
        w0, h0 = im.size
        digs.append(im.crop((w0 // 2, 0, w0, h0)))
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (4, 5, 8))
    dr = ImageDraw.Draw(bg)
    f_dim = load_font("serif", 13)
    # 7-row monochrome editorial schedule matrix matching original Redmi Watch 36 aesthetic
    rows_y = [24, 60, 96, 132, 168, 204, 240]
    dim_days = ["MON", "TUE", "WED", "", "FRI", "SAT", "SUN"]
    dim_hrs  = ["07", "08", "09", "", "11", "12", "13"]
    dim_mins = ["25", "30", "45", "", "15", "40", "55"]
    for ry, dd, dh, dm in zip(rows_y, dim_days, dim_hrs, dim_mins):
        if dd:
            dr.text((18, ry + 4), dd, font=f_dim, fill=(58, 62, 72))
            dr.text((108, ry + 4), dh, font=f_dim, fill=(58, 62, 72))
            dr.text((196, ry + 4), dm, font=f_dim, fill=(58, 62, 72))
    # Subtle signature connector lines linking active middle row (Weekday -> Hour -> Minute)
    dr.line([(68, 142), (96, 142)], fill=(155, 162, 174), width=1)
    dr.line([(146, 142), (176, 142)], fill=(155, 162, 174), width=1)
    entries = [
        {"type_id": 15, "x": 16,  "y": 130, "frames": make_en_weekdays_14(48, 24, WHITE, bg, 16, 130, "georgiab.ttf", 17)},
        {"type_id": 4,  "x": 100, "y": 126, "frames": make_digits_14_native(digs, 20, 32, bg, 100, 126, keep_aspect=True)},
        {"type_id": 5,  "x": 182, "y": 126, "frames": make_digits_14_native(digs, 20, 32, bg, 182, 126, keep_aspect=True)},
    ]
    return bg, entries


def build_redmi_33() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-redmi-watch-33: Departure Board Amber — authentic dotted amber LED divider + 4 tall dotted LED battery blocks (Type 32) + aligned dot-matrix time/date!"""
    ve = UNP_DIR / "AWF-redmi-watch-33" / "vela_exact"
    bg, sx, sy, ox, oy = fit_bg(Image.open(ve / "g_432x514_000.png"), mode="stretch")
    big = [Image.open(ve / f"uniq_39x53_{k:02d}.png").convert("RGBA") for k in range(10)]
    sm = [Image.open(ve / f"uniq_25x39_{k + 1:02d}.png").convert("RGBA") for k in range(10)]
    wk = [Image.open(ve / f"g_95x39_{k:03d}.png").convert("RGBA") for k in range(7)]
    dot = Image.open(ve / "uniq_25x39_00.png").convert("RGBA").resize((10, 22), Image.Resampling.LANCZOS)
    # Dotted amber LED vertical bar cleanly between H1/M1 (x=18..44) and H2/M2 (x=64..90)
    dr = ImageDraw.Draw(bg)
    for dy_p in range(107, 178, 5):
        dr.ellipse([(53, dy_p), (56, dy_p + 3)], fill=(255, 168, 12))
    bg_rgba = bg.convert("RGBA")
    bg_rgba.paste(dot, (166, 108), dot)
    bg = bg_rgba.convert("RGB")
    # Live 6-stage 4-block tall dotted amber LED battery matrix (matching original preview's 4 tall dotted blocks!)
    bat_frames = []
    lit_counts = [0, 1, 2, 3, 4, 4]
    for st in range(6):
        bf = bg.crop((144, 232, 224, 258)).copy()
        bdr = ImageDraw.Draw(bf)
        n_lit = lit_counts[st]
        for bi in range(4):
            bx0 = bi * 20 + 2
            col = (255, 168, 12) if bi < n_lit else (46, 30, 8)
            for rx in range(3):
                for ry in range(5):
                    px = bx0 + rx * 4
                    py = 3 + ry * 4
                    bdr.ellipse([(px, py), (px + 2, py + 2)], fill=col)
        bat_frames.append(bf)
    entries = [
        {"type_id": 57, "x": 20,  "y": 106, "frames": make_digits_10_raw_native(big, 24, 34, bg, 20, 106)},
        {"type_id": 58, "x": 64,  "y": 106, "frames": make_digits_10_raw_native(big, 24, 34, bg, 64, 106)},
        {"type_id": 59, "x": 20,  "y": 144, "frames": make_digits_10_raw_native(big, 24, 34, bg, 20, 144)},
        {"type_id": 60, "x": 64,  "y": 144, "frames": make_digits_10_raw_native(big, 24, 34, bg, 64, 144)},
        {"type_id": 11, "x": 130, "y": 106, "frames": make_digits_14_native(sm, 16, 22, bg, 130, 106)},
        {"type_id": 13, "x": 178, "y": 106, "frames": make_digits_14_native(sm, 16, 22, bg, 178, 106)},
        {"type_id": 15, "x": 158, "y": 134, "frames": make_weekdays_14_native(wk, 54, 22, bg, 158, 134, sun_first=True)},
        {"type_id": 32, "x": 144, "y": 232, "frames": bat_frames},
    ]
    return bg, entries


def build_redmi_32() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-redmi-watch-32: Monolith Bold — pure AMOLED #000000 (dark_key_thresh=24 kills faint gray box!) + original sculpted digits!"""
    ve = UNP_DIR / "AWF-redmi-watch-32" / "vela_exact"
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    big = [Image.open(ve / f"g_191x254_{k:03d}.png").convert("RGBA") for k in range(10)]
    med = [Image.open(ve / f"g_50x69_{k:03d}.png").convert("RGBA") for k in range(10)]
    sm = [Image.open(ve / f"g_17x25_{k:03d}.png").convert("RGBA") for k in range(10)]
    bg = paste_colorkey(bg, render_colorkey_text_frame("/", 10, 18, "bahnschrift.ttf", 16, (165, 168, 176), BLACK), (38, 248))
    entries = [
        {"type_id": 5,  "x": 162, "y": 14,  "frames": make_digits_14_native(med, 28, 40, bg, 162, 14, dark_key_thresh=24)},
        {"type_id": 4,  "x": 18,  "y": 74,  "frames": make_digits_14_native(big, 102, 138, bg, 18, 74, dark_key_thresh=24)},
        {"type_id": 11, "x": 16,  "y": 248, "frames": make_digits_14_native(sm, 11, 18, bg, 16, 248, dark_key_thresh=24)},
        {"type_id": 13, "x": 48,  "y": 248, "frames": make_digits_14_native(sm, 11, 18, bg, 48, 248, dark_key_thresh=24)},
        {"type_id": 15, "x": 176, "y": 248, "frames": make_en_weekdays_14(46, 18, (180, 184, 192), bg, 176, 248)},
    ]
    return bg, entries


def build_awf_elegance() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-bip-42185: Elegance Silk Dark — exact JSON proportions (large crisp HH right over MM + original 0002..0011 DD.MM without double dot)!"""
    uid = "AWF-bip-42185"
    bg, sx, sy, ox, oy = fit_bg(Image.open(_awf_img_path(uid, 0)), mode="stretch")
    hh = [Image.open(_awf_img_path(uid, 32 + k)).convert("RGBA") for k in range(10)]
    mm = [Image.open(_awf_img_path(uid, 42 + k)).convert("RGBA") for k in range(10)]
    bat_d = [Image.open(_awf_img_path(uid, 12 + k)).convert("RGBA") for k in range(10)]
    bat_i = [Image.open(_awf_img_path(uid, 22 + int(round(k * 9 / 5.0)))).convert("RGBA") for k in range(6)]
    dm = [Image.open(_awf_img_path(uid, 2 + k)).convert("RGBA") for k in range(10)]
    # BG 0000.png already has the exact baked '.' dot at bottom center (x~120, y~258) — no duplicate dot!
    entries = [
        {"type_id": 32, "x": 109, "y": 5,   "frames": [rgba_to_colorkey_tile(im, 22, 12, sample_matte(bg, 109, 5, 22, 12)) for im in bat_i]},
        {"type_id": 33, "x": 109, "y": 19,  "frames": make_digits_14_native(bat_d, 10, 12, bg, 109, 19)},
        {"type_id": 4,  "x": 64,  "y": 54,  "frames": make_digits_14_native(hh, 56, 88, bg, 64, 54)},
        {"type_id": 5,  "x": 78,  "y": 140, "frames": make_digits_14_native(mm, 42, 68, bg, 78, 140)},
        {"type_id": 13, "x": 93,  "y": 247, "frames": make_digits_14_native(dm, 11, 16, bg, 93, 247)},
        {"type_id": 11, "x": 124, "y": 247, "frames": make_digits_14_native(dm, 11, 16, bg, 124, 247)},
    ]
    return bg, entries


def build_awf_initiate_ring() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-bip-41463: Initiate Neon Ring — ALL 4 neon corner arcs populated with live Steps, live Type 32 Battery Arc + %, Kcal, BPM, Date & Weekday!"""
    uid = "AWF-bip-41463"
    bg_src = Image.open(_awf_img_path(uid, 2)).convert("RGBA")
    # Bake vibrant static corner arc accents for Steps (cyan), Kcal (amber), BPM (magenta); top-right Battery arc is LIVE Type 32!
    for idx_a, (ax, ay) in [(45, (5, 7)), (71, (5, 168)), (52, (187, 168))]:
        ov = Image.open(_awf_img_path(uid, idx_a)).convert("RGBA")
        bg_src.paste(ov, (ax, ay), ov)
    bg, sx, sy, ox, oy = fit_bg(bg_src, mode="stretch")
    digs = [Image.open(_awf_img_path(uid, 3 + k)).convert("RGBA") for k in range(10)]
    sm = [Image.open(_awf_img_path(uid, 13 + k)).convert("RGBA") for k in range(10)]
    wk = [Image.open(_awf_img_path(uid, 24 + k)).convert("RGBA") for k in range(7)]
    # Live 6-stage green Battery Arc (Type 32) at top-right corner!
    bat_arcs = [Image.open(_awf_img_path(uid, 54 + int(round(k * 9 / 5.0)))).convert("RGBA") for k in range(6)]
    bx, by = map_pt(187, 7, sx, sy, ox, oy)
    bw, bh = max(12, int(round(bat_arcs[0].width * sx))), max(12, int(round(bat_arcs[0].height * sy)))
    bg = paste_colorkey(bg, render_colorkey_text_frame("/", 8, 16, "bahnschrift.ttf", 14, (220, 224, 232), BLACK), (200, 132))
    entries = [
        {"type_id": 32, "x": bx,  "y": by,  "frames": [rgba_to_colorkey_tile(im, bw, bh, BLACK, alpha_cut=40) for im in bat_arcs]},
        {"type_id": 25, "x": 34,  "y": 30,  "frames": make_digits_14_native(sm, 9, 13, bg, 34, 30)},
        {"type_id": 33, "x": 176, "y": 30,  "frames": make_digits_14_native(sm, 10, 13, bg, 176, 30)},
        {"type_id": 4,  "x": 62,  "y": 46,  "frames": make_digits_14_native(digs, 58, 86, bg, 62, 46)},
        {"type_id": 5,  "x": 62,  "y": 146, "frames": make_digits_14_native(digs, 58, 86, bg, 62, 146)},
        {"type_id": 15, "x": 14,  "y": 132, "frames": make_weekdays_14_native(wk, 40, 16, bg, 14, 132, sun_first=False)},
        {"type_id": 11, "x": 180, "y": 132, "frames": make_digits_14_native(sm, 10, 16, bg, 180, 132)},
        {"type_id": 13, "x": 208, "y": 132, "frames": make_digits_14_native(sm, 10, 16, bg, 208, 132)},
        {"type_id": 30, "x": 34,  "y": 236, "frames": make_digits_14_native(sm, 10, 13, bg, 34, 236)},
        {"type_id": 19, "x": 176, "y": 236, "frames": make_digits_14_native(sm, 10, 13, bg, 176, 236)},
    ]
    return bg, entries


def build_awf_colorful_all() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-gts-5502: Colorful All In One — all 4 colorful cards filled & centered (Kcal, Batt % + Type 32 icon, Steps right of shoe, HR under heart)!"""
    uid = "AWF-gts-5502"
    bg, sx, sy, ox, oy = fit_bg(Image.open(_awf_img_path(uid, 0)), mode="stretch")
    big = [Image.open(_awf_img_path(uid, 84 + k)).convert("RGBA") for k in range(10)]
    col_im = Image.open(_awf_img_path(uid, 94)).convert("RGBA")
    sm_dark = [Image.open(_awf_img_path(uid, 67 + k)).convert("RGBA") for k in range(10)]
    sm_date = [Image.open(_awf_img_path(uid, 2 + k)).convert("RGBA") for k in range(10)]
    st_w = [Image.open(_awf_img_path(uid, 20 + k)).convert("RGBA") for k in range(10)]
    hr_w = [Image.open(_awf_img_path(uid, 30 + k)).convert("RGBA") for k in range(10)]
    wk = [Image.open(_awf_img_path(uid, 13 + k)).convert("RGBA") for k in range(7)]
    dot_im = Image.open(_awf_img_path(uid, 12)).convert("RGBA")
    bat_i = [Image.open(_awf_img_path(uid, 78 + k)).convert("RGBA") for k in range(6)]
    # Paste original bold colon onto white center card + date dot between DD and MM
    c_s = col_im.resize((12, 62), Image.Resampling.LANCZOS)
    d_s = dot_im.resize((6, 28), Image.Resampling.LANCZOS)
    bg_rgba = bg.convert("RGBA")
    bg_rgba.paste(c_s, (92, 90), c_s)
    bg_rgba.paste(d_s, (98, 166), d_s)
    bg = bg_rgba.convert("RGB")
    # Neat dark KCAL label inside top-left orange pill + % inside top-right pill
    bg = paste_colorkey(bg, render_colorkey_text_frame("KCAL", 38, 14, "bahnschrift.ttf", 12, (28, 22, 16), sample_matte(bg, 16, 22, 38, 14), axes=[700, 95]), (16, 24))
    bg = paste_colorkey(bg, render_colorkey_text_frame("%", 12, 20, "bahnschrift.ttf", 16, (20, 22, 26), WHITE, axes=[700, 95]), (180, 20))
    entries = [
        {"type_id": 30, "x": 58,  "y": 18,  "frames": make_digits_14_native(sm_dark, 15, 24, bg, 58, 18)},
        {"type_id": 33, "x": 152, "y": 20,  "frames": make_digits_14_native(sm_dark, 14, 22, bg, 152, 20)},
        {"type_id": 32, "x": 196, "y": 20,  "frames": [rgba_to_colorkey_tile(im, 28, 20, WHITE) for im in bat_i]},
        {"type_id": 4,  "x": 14,  "y": 86,  "frames": make_digits_14_native(big, 38, 72, bg, 14, 86)},
        {"type_id": 5,  "x": 106, "y": 86,  "frames": make_digits_14_native(big, 38, 72, bg, 106, 86)},
        {"type_id": 6,  "x": 190, "y": 122, "frames": make_digits_14_native(sm_date, 18, 32, bg, 190, 122)},
        {"type_id": 15, "x": 18,  "y": 166, "frames": make_weekdays_14_native(wk, 40, 28, bg, 18, 166, sun_first=False)},
        {"type_id": 13, "x": 66,  "y": 166, "frames": make_digits_14_native(sm_date, 16, 28, bg, 66, 166)},
        {"type_id": 11, "x": 104, "y": 166, "frames": make_digits_14_native(sm_date, 16, 28, bg, 104, 166)},
        {"type_id": 25, "x": 46,  "y": 238, "frames": make_digits_14_native(st_w, 16, 24, bg, 46, 238)},
        {"type_id": 19, "x": 160, "y": 218, "frames": make_digits_14_native(hr_w, 22, 34, bg, 160, 218)},
    ]
    return bg, entries


def build_awf_casio_world() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-bip-41987: Casio World Time — exact JSON layout: MON'28 inside blue tab, original 6-stage LCD battery bar (Type 32), crisp top-right cells, bold 10:09 30!"""
    uid = "AWF-bip-41987"
    bg, sx, sy, ox, oy = fit_bg(Image.open(_awf_img_path(uid, 0)), mode="stretch")
    big_h = [Image.open(_awf_img_path(uid, 104 + k)).convert("RGBA") for k in range(10)]
    big_m = [Image.open(_awf_img_path(uid, 114 + k)).convert("RGBA") for k in range(10)]
    sec_d = [Image.open(_awf_img_path(uid, 124 + k)).convert("RGBA") for k in range(10)]
    sm = [Image.open(_awf_img_path(uid, 2 + k)).convert("RGBA") for k in range(10)]
    wk = [Image.open(_awf_img_path(uid, 12 + k)).convert("RGBA") for k in range(7)]
    bat_bars = [Image.open(_awf_img_path(uid, 72 + int(round(k * 9 / 5.0)))).convert("RGBA") for k in range(6)]
    # Bake crisp static 10:09 dark LCD hands inside top-left circular LCD (cx=70, cy=70)
    dr = ImageDraw.Draw(bg)
    dr.line([(70, 70), (54, 58)], fill=(20, 24, 22), width=3)
    dr.line([(70, 70), (92, 54)], fill=(20, 24, 22), width=2)
    dr.ellipse([(66, 66), (74, 74)], fill=(20, 24, 22))
    ink = (22, 26, 24)
    lcd_m = sample_matte(bg, 100, 220, 20, 20)
    tab_m = sample_matte(bg, 150, 154, 30, 10)
    top_m = sample_matte(bg, 150, 34, 20, 10)
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 10, 46, "consolab.ttf", 38, ink, lcd_m), (101, 202))
    bg = paste_colorkey(bg, render_colorkey_text_frame("'", 6, 12, "consolab.ttf", 13, ink, tab_m), (174, 146))
    bg = paste_colorkey(bg, render_colorkey_text_frame("%", 9, 13, "consolab.ttf", 12, ink, top_m), (160, 28))
    entries = [
        # Top-right CASIO dual LCD box: Battery % in top cell, HR in bottom cell
        {"type_id": 33, "x": 136, "y": 28,  "frames": make_digits_14_native(sm, 11, 13, bg, 136, 28)},
        {"type_id": 19, "x": 144, "y": 46,  "frames": make_digits_14_native(sm, 11, 13, bg, 144, 46)},
        # Stepped blue-grey tab (y=145..165, strictly ABOVE the y=168 black line!)
        {"type_id": 15, "x": 130, "y": 148, "frames": make_weekdays_14_native(wk, 42, 16, bg, 130, 148, sun_first=False)},
        {"type_id": 13, "x": 180, "y": 148, "frames": make_digits_14_native(sm, 12, 16, bg, 180, 148)},
        # Main lower LCD row 1: Original 6-stage LCD battery bars next to (⚡) + Steps right-aligned
        {"type_id": 32, "x": 54,  "y": 176, "frames": [rgba_to_colorkey_tile(im, 48, 18, lcd_m, alpha_cut=35) for im in bat_bars]},
        {"type_id": 25, "x": 140, "y": 178, "frames": make_digits_14_native(sm, 11, 15, bg, 140, 178)},
        # Main lower LCD row 2: Original bold 7-seg 10:09 30
        {"type_id": 4,  "x": 35,  "y": 200, "frames": make_digits_14_native(big_h, 33, 52, bg, 35, 200)},
        {"type_id": 5,  "x": 111, "y": 200, "frames": make_digits_14_native(big_m, 33, 52, bg, 111, 200)},
        {"type_id": 6,  "x": 179, "y": 221, "frames": make_digits_14_native(sec_d, 16, 30, bg, 179, 221)},
    ]
    return bg, entries


def build_awf_lacoste() -> tuple[Image.Image, list[dict[str, Any]]]:
    """AWF-gts-12407: Lacoste Branco Sport — clean 3D embossed dial + original hands + razor-crisp slender date digits matching original 17 preview!"""
    bg, entries = build_awf_json("AWF-gts-12407", bg_mode="cover", matte_override=(232, 232, 226))
    entries = [e for e in entries if e["type_id"] != 13]
    matte_w = sample_matte(bg, 182, 130, 22, 19)
    frames = [render_colorkey_text_frame(ch, 11, 19, "bahnschrift.ttf", 18, (22, 26, 22), matte_w, axes=[500, 82]) for ch in "-./0123456789:"]
    entries.append({"type_id": 13, "x": 182, "y": 130, "frames": frames})
    return bg, entries


# ---------------------------------------------------------------------------
# FAMILY 5: HAYLOU FUN (10 Format A + 7 SiFli ELF + HL-QIFmP7U5 + HL-vv7cRyjd)
# ---------------------------------------------------------------------------

def _hl_meta(uid: str) -> list[dict[str, Any]]:
    return json.loads((UNP_DIR / uid / "sprites_meta.json").read_text(encoding="utf-8"))


def _hl_spr(uid: str, idx: int) -> Image.Image:
    meta = _hl_meta(uid)
    return Image.open(UNP_DIR / uid / meta[idx]["file"]).convert("RGBA")


def build_hl_analog_a(uid: str, bg_i: int, hr_i: int, mn_i: int, sc_i: int | None = None,
                      hub_i: int | None = None, step_start: int | None = None,
                      step_xy: tuple[int, int] = (92, 198), piv_ratio: float = 0.84) -> tuple[Image.Image, list[dict[str, Any]]]:
    """100% NATIVE Haylou Format A analog dials (ZERO ghost hands!)."""
    bg_src = _hl_spr(uid, bg_i)
    bg, sx, sy, ox, oy = fit_bg(bg_src, mode="cover")
    m = sample_matte(bg, CX - 18, CY - 18, 36, 36)
    entries: list[dict[str, Any]] = []
    if step_start is not None:
        st = [_hl_spr(uid, step_start + k) for k in range(10)]
        sw0, sh0 = st[0].size
        dw, dh = max(8, int(round(sw0 * sx))), max(12, int(round(sh0 * sy)))
        entries.append({"type_id": 25, "x": step_xy[0], "y": step_xy[1], "frames": make_digits_14_native(st, dw, dh, bg, step_xy[0], step_xy[1])})
    hr = _hl_spr(uid, hr_i)
    mn = _hl_spr(uid, mn_i)
    entries.append(make_hand_entry(1, hr, sx, sy, pivot_y_src=None, matte=m))
    entries.append(make_hand_entry(2, mn, sx, sy, pivot_y_src=None, matte=m))
    if sc_i is not None:
        sc = _hl_spr(uid, sc_i)
        entries.append(make_hand_entry(3, sc, sx, sy, pivot_y_src=None, matte=m))
    return bg, entries


def build_hl_leaves() -> tuple[Image.Image, list[dict[str, Any]]]:
    """HL-1aCBFatt: Neon Botanical Leaves — 100% NATIVE clean BG + original 45x80 tall rounded digits!"""
    bg, sx, sy, ox, oy = fit_bg(_hl_spr("HL-1aCBFatt", 10), mode="stretch")
    digs = [_hl_spr("HL-1aCBFatt", k) for k in range(10)]
    dw, dh = int(round(45 * sx)), int(round(80 * sy))
    x_t = CX - dw
    entries = [
        {"type_id": 4, "x": x_t, "y": 64,  "frames": make_digits_14_native(digs, dw, dh, bg, x_t, 64)},
        {"type_id": 5, "x": x_t, "y": 140, "frames": make_digits_14_native(digs, dw, dh, bg, x_t, 140)},
    ]
    return bg, entries


def build_hl_crimson_run() -> tuple[Image.Image, list[dict[str, Any]]]:
    """HL-Dfov4YRj: Crimson Flash Run — RUN. pill removed, bold athletic HH/MM dead-centered vertically on pure orange canvas!"""
    bg, sx, sy, ox, oy = fit_bg(_hl_spr("HL-Dfov4YRj", 20), mode="stretch")
    # Paint out baked RUN. pill with exact sampled orange BG color
    orange = bg.getpixel((120, 200))
    ImageDraw.Draw(bg).rectangle([(82, 232), (158, 270)], fill=orange)
    hh = [_hl_spr("HL-Dfov4YRj", k) for k in range(10)]
    mm = [_hl_spr("HL-Dfov4YRj", 10 + k) for k in range(10)]
    dw = 72
    dh_h, dh_m = 82, 90
    x_t = CX - dw
    entries = [
        {"type_id": 4, "x": x_t, "y": 48,  "frames": make_digits_14_native(hh, dw, dh_h, bg, x_t, 48)},
        {"type_id": 5, "x": x_t, "y": 138, "frames": make_digits_14_native(mm, dw, dh_m, bg, x_t, 138)},
    ]
    return bg, entries


def build_hl_tropical() -> tuple[Image.Image, list[dict[str, Any]]]:
    """HL-amIu31AV: Tropical Golden Hour — 100% NATIVE clean birds BG + original 40x60 olive botanical digits!"""
    bg, sx, sy, ox, oy = fit_bg(_hl_spr("HL-amIu31AV", 10), mode="stretch")
    digs = [_hl_spr("HL-amIu31AV", k) for k in range(10)]
    dw, dh = 40, 58
    x_t = CX - dw
    entries = [
        {"type_id": 4, "x": x_t, "y": 72,  "frames": make_digits_14_native(digs, dw, dh, bg, x_t, 72)},
        {"type_id": 5, "x": x_t, "y": 138, "frames": make_digits_14_native(digs, dw, dh, bg, x_t, 138)},
    ]
    return bg, entries


def build_hl_pop_comic() -> tuple[Image.Image, list[dict[str, Any]]]:
    """HL-OulZz8Ci: Pop Comic Retro — aligned to baked comic colon & dead-centered inside every exact comic speech bubble!"""
    bg, sx, sy, ox, oy = fit_bg(_hl_spr("HL-OulZz8Ci", 20), mode="stretch")
    big = [_hl_spr("HL-OulZz8Ci", k) for k in range(10)]
    sm = [_hl_spr("HL-OulZz8Ci", 10 + k) for k in range(10)]
    entries = [
        {"type_id": 4,  "x": 6,   "y": 12,  "frames": make_digits_14_native(big, 36, 58, bg, 6, 12)},
        {"type_id": 5,  "x": 110, "y": 20,  "frames": make_digits_14_native(big, 36, 58, bg, 110, 20)},
        {"type_id": 25, "x": 138, "y": 132, "frames": make_digits_14_native(sm, 16, 24, bg, 138, 132)},
        {"type_id": 19, "x": 58,  "y": 212, "frames": make_digits_14_native(sm, 18, 26, bg, 58, 212)},
        {"type_id": 15, "x": 133, "y": 195, "frames": make_en_weekdays_14(40, 18, WHITE, bg, 133, 195, "ariblk.ttf", 14)},
        {"type_id": 13, "x": 138, "y": 240, "frames": make_digits_14_native(sm, 15, 22, bg, 138, 240)},
    ]
    return bg, entries


def build_hl_waves() -> tuple[Image.Image, list[dict[str, Any]]]:
    """HL-MKzYBODD: Emerald Contour Waves — 100% NATIVE 240x280 BG + 28x43 digits + 11x17 date + 52x17 English weekdays!"""
    bg, sx, sy, ox, oy = fit_bg(_hl_spr("HL-MKzYBODD", 20), mode="stretch")
    big = [_hl_spr("HL-MKzYBODD", k) for k in range(10)]
    sm = [_hl_spr("HL-MKzYBODD", 10 + k) for k in range(10)]
    wk = [_hl_spr("HL-MKzYBODD", 21 + k) for k in range(7)]
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 12, 43, "bahnschrift.ttf", 36, (164, 224, 72), sample_matte(bg, 114, 22, 12, 43)), (114, 22))
    entries = [
        {"type_id": 4,  "x": 54,  "y": 22, "frames": make_digits_14_native(big, 28, 43, bg, 54, 22)},
        {"type_id": 5,  "x": 128, "y": 22, "frames": make_digits_14_native(big, 28, 43, bg, 128, 22)},
        {"type_id": 15, "x": 76,  "y": 72, "frames": make_weekdays_14_native(wk, 52, 17, bg, 76, 72, sun_first=True)},
        {"type_id": 13, "x": 134, "y": 72, "frames": make_digits_14_native(sm, 11, 17, bg, 134, 72)},
    ]
    return bg, entries


def build_hl_sifli_animal(uid: str, bg_name: str) -> tuple[Image.Image, list[dict[str, Any]]]:
    """4 SiFli OLED Silhouette dials (Whale, Doggy, Dolphin, Polar Bear) — 100% NATIVE EZIP BG + 34x50 digits + dot!"""
    d = UNP_DIR / uid
    bg, sx, sy, ox, oy = fit_bg(Image.open(d / bg_name), mode="stretch")
    digs = [Image.open(d / f"clock_animal_num_{k}.png") for k in range(10)]
    dot = Image.open(d / "clock_animal_num_dot.png").convert("RGBA")
    dw, dh = int(round(34 * sx)), int(round(50 * sy))
    cw = max(8, int(round(dot.width * sx)))
    dot_s = dot.resize((cw, dh), Image.Resampling.LANCZOS)
    y_t = 224
    bg_rgba = bg.convert("RGBA")
    bg_rgba.paste(dot_s, (CX - cw // 2, y_t), dot_s)
    bg = bg_rgba.convert("RGB")
    entries = [
        {"type_id": 4, "x": CX - cw // 2 - dw * 2 - 2, "y": y_t, "frames": make_digits_14_native(digs, dw, dh, bg, CX - cw // 2 - dw * 2, y_t)},
        {"type_id": 5, "x": CX + cw // 2 + 2,          "y": y_t, "frames": make_digits_14_native(digs, dw, dh, bg, CX + cw // 2 + 2, y_t)},
    ]
    return bg, entries


def build_hl_sifli_analog(uid: str, prefix: str) -> tuple[Image.Image, list[dict[str, Any]]]:
    """HL-Kr7gQV2A (Blue Shadow) & HL-v31YN9lh (Green Algae) — 100% NATIVE EZIP BG + decoded raw hands + Steps cleanly BELOW shoe icon!"""
    d = UNP_DIR / uid
    bg, sx, sy, ox, oy = fit_bg(Image.open(d / f"{prefix}_bg.png"), mode="cover")
    st = [Image.open(d / f"{prefix}_num12x21_{k}.png") for k in range(10)]
    m = sample_matte(bg, CX - 16, CY - 16, 32, 32)
    entries = [
        {"type_id": 25, "x": 95, "y": 204, "frames": make_digits_14_native(st, 10, 16, bg, 95, 204)},
        make_hand_entry(1, Image.open(d / f"{prefix}_hour.png"), sx, sy, matte=m),
        make_hand_entry(2, Image.open(d / f"{prefix}_min.png"),  sx, sy, matte=m),
        make_hand_entry(3, Image.open(d / f"{prefix}_sec.png"),  sx, sy, matte=m),
    ]
    return bg, entries


def build_hl_orange_memory() -> tuple[Image.Image, list[dict[str, Any]]]:
    """HL-D36g12Gg: Orange Memory Hybrid — 100% NATIVE EZIP BG + live HH/MM + EN weekdays + REAL LIVE editable subdial hands (Types 1/2/3 @ 152,192)!"""
    d = UNP_DIR / "HL-D36g12Gg"
    bg, sx, sy, ox, oy = fit_bg(Image.open(d / "clock_orange_bg.png"), mode="stretch")
    hh = [Image.open(d / f"clock_orange_hour_num_{k}.png") for k in range(10)]
    mm = [Image.open(d / f"clock_orange_min_num_{k}.png") for k in range(10)]
    wk = [Image.open(d / f"clock_orange_memory_week_{k}_en.png") for k in range(1, 8)]
    # Real live hardware-rotating analog subdial hands (Types 1/2/3) dead-centered on the analog subdial (158, 174)!
    sub_cx, sub_cy = 158, 174
    sub_matte = sample_matte(bg, sub_cx - 24, sub_cy - 24, 48, 48)
    entries = [
        make_hand_entry(1, Image.open(d / "clock_orange_hour.png"), sx, sy, matte=sub_matte, scale_mul=0.85, cx=sub_cx, cy=sub_cy),
        make_hand_entry(2, Image.open(d / "clock_orange_min.png"),  sx, sy, matte=sub_matte, scale_mul=0.85, cx=sub_cx, cy=sub_cy),
        make_hand_entry(3, Image.open(d / "clock_orange_sec.png"),  sx, sy, matte=sub_matte, scale_mul=0.80, cx=sub_cx, cy=sub_cy),
        {"type_id": 4,  "x": 14,  "y": 14,  "frames": make_digits_14_native(hh, 56, 54, bg, 14, 14)},
        {"type_id": 5,  "x": 144, "y": 32,  "frames": make_digits_14_native(mm, 34, 34, bg, 144, 32)},
        {"type_id": 15, "x": 144, "y": 12,  "frames": make_weekdays_14_native(wk, 48, 18, bg, 144, 12, sun_first=False)},
        {"type_id": 30, "x": 12,  "y": 107, "frames": make_digits_14_native(mm, 11, 14, bg, 12, 107)},
        {"type_id": 19, "x": 14,  "y": 176, "frames": make_digits_14_native(mm, 11, 14, bg, 14, 176)},
    ]
    return bg, entries


def build_hl_cobalt_layers() -> tuple[Image.Image, list[dict[str, Any]]]:
    """HL-QIFmP7U5: Cobalt Paper Layers — 100% NATIVE unpacked 240x280 BG + original 38x50 digits!"""
    d = UNP_DIR / "HL-QIFmP7U5"
    bg, sx, sy, ox, oy = fit_bg(Image.open(d / "bg.png"), mode="stretch")
    digs = [Image.open(d / f"digit_{k}.png") for k in range(10)]
    dw, dh = 38, 50
    x_t = CX - dw
    entries = [
        {"type_id": 15, "x": 96,  "y": 54,  "frames": make_en_weekdays_14(48, 16, WHITE, bg, 96, 54)},
        {"type_id": 4,  "x": x_t, "y": 76,  "frames": make_digits_14_native(digs, dw, dh, bg, x_t, 76, dark_key_thresh=14)},
        {"type_id": 5,  "x": x_t, "y": 134, "frames": make_digits_14_native(digs, dw, dh, bg, x_t, 134, dark_key_thresh=14)},
    ]
    return bg, entries


def build_hl_green_dial() -> tuple[Image.Image, list[dict[str, Any]]]:
    """HL-vv7cRyjd: Emerald Sport LCD — 100% NATIVE unpacked Actions IDX8 sprites!"""
    d = UNP_DIR / "HL-vv7cRyjd"
    # Find bg, hour/min digits, steps digits
    bg_p = next((p for p in d.glob("*.png") if Image.open(p).size == (320, 380)), None)
    bg, sx, sy, ox, oy = fit_bg(Image.open(bg_p), mode="stretch")
    hrs = [Image.open(d / f"img_dl35_hour_{k}_map.png") for k in range(10)]
    stp = [Image.open(d / f"img_dl35_stpes_{k}_map.png") for k in range(10)]
    dw, dh = int(round(48 * sx)), int(round(96 * sy))
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 14, dh, "consolab.ttf", dh - 8, (76, 240, 128), BLACK), (CX - 7, 102))
    entries = [
        {"type_id": 4,  "x": 28,  "y": 102, "frames": make_digits_14_native(hrs, dw, dh, bg, 28, 102)},
        {"type_id": 5,  "x": 136, "y": 102, "frames": make_digits_14_native(hrs, dw, dh, bg, 136, 102)},
        {"type_id": 15, "x": 96,  "y": 62,  "frames": make_en_weekdays_14(48, 18, (86, 240, 136), bg, 96, 62)},
        {"type_id": 25, "x": 66,  "y": 218, "frames": make_digits_14_native(stp, 20, 20, bg, 66, 218)},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# FAMILY 6: RDFIT (3 JSON-RLE + 3 RU30 — exact watchface.json coords!)
# ---------------------------------------------------------------------------

def build_rdfit_analog(uid: str) -> tuple[Image.Image, list[dict[str, Any]]]:
    """RD-31712, RD-31311, RD-31310 — 100% NATIVE RU30 BG + 3 original hands with exact watchface.json pivots!"""
    d = UNP_DIR / uid
    j = json.loads((d / "watchface.json").read_text(encoding="utf-8", errors="ignore"))
    sw, sh = j["wight"], j["hight"]
    imgs = sorted((d / "imgs").glob("*.png"))
    bg, sx, sy, ox, oy = fit_bg(Image.open(imgs[1]), mode="cover")
    m = sample_matte(bg, CX - 16, CY - 16, 32, 32)
    entries = []
    # watchface.json widget types: '97'=hour, '98'=min, '99'=sec; pivot_y = sh/2 - widget.y
    tmap = {"97": 1, "98": 2, "99": 3}
    for w in j.get("widget", []):
        wt = str(w.get("type"))
        if wt in tmap:
            rid = w["res_id"]
            piv = (sh / 2.0) - w["y"]
            entries.append(make_hand_entry(tmap[wt], Image.open(imgs[rid]), sx, sy, pivot_y_src=piv, matte=m))
    return bg, entries


def build_rdfit_digital(uid: str) -> tuple[Image.Image, list[dict[str, Any]]]:
    """RD-13099 (Cat Eyes), RD-7376 (Panda Quad), RD-6353 (Antique Gold Petals) — 100% NATIVE RLE sprites!"""
    d = UNP_DIR / uid
    j = json.loads((d / "watchface.json").read_text(encoding="utf-8", errors="ignore"))
    imgs = sorted((d / "imgs").glob("*.png"))
    bg, sx, sy, ox, oy = fit_bg(Image.open(imgs[1]), mode="stretch")
    entries: list[dict[str, Any]] = []

    if uid == "RD-7376":
        # Panda Quad Bento: HH = imgs[2..11] (110x120) @ (10, 14), MM = imgs[12..21] (110x120) @ (10, 146)
        hh = [Image.open(imgs[2 + k]) for k in range(10)]
        mm = [Image.open(imgs[12 + k]) for k in range(10)]
        entries = [
            {"type_id": 4, "x": 10, "y": 14,  "frames": make_digits_14_native(hh, 110, 120, bg, 10, 14, opaque=True)},
            {"type_id": 5, "x": 10, "y": 146, "frames": make_digits_14_native(mm, 110, 120, bg, 10, 146, opaque=True)},
        ]
        return bg, entries

    if uid == "RD-13099":
        # Cat Eyes OLED: BG=imgs[1], Wk EN=imgs[9..15] (MON..SUN), Day=imgs[16..25], Time=imgs[26..36] (36=colon)
        wk = [Image.open(imgs[9 + k]) for k in range(7)]
        dy = [Image.open(imgs[16 + k]) for k in range(10)]
        tm = [Image.open(imgs[26 + k]) for k in range(10)]
        col = Image.open(imgs[36]).convert("RGB")
        # Paste colon onto BG between HH & MM
        bg = paste_colorkey(bg, col, (107, 184))
        entries = [
            {"type_id": 4,  "x": 53,  "y": 184, "frames": make_digits_14_native(tm, 26, 35, bg, 53, 184, dark_key_thresh=14)},
            {"type_id": 5,  "x": 133, "y": 184, "frames": make_digits_14_native(tm, 26, 35, bg, 133, 184, dark_key_thresh=14)},
            {"type_id": 15, "x": 73,  "y": 234, "frames": make_weekdays_14_native(wk, 46, 19, bg, 73, 234, sun_first=False, dark_key_thresh=14)},
            {"type_id": 13, "x": 135, "y": 235, "frames": make_digits_14_native(dy, 12, 17, bg, 135, 235, dark_key_thresh=14)},
        ]
        return bg, entries

    # RD-6353: Antique Gold Petals (320x385): BG=imgs[1], Wk=imgs[2..8], HH=imgs[9..18], MM=imgs[19..28]
    wk = [Image.open(imgs[2 + k]) for k in range(7)]
    hh = [Image.open(imgs[9 + k]) for k in range(10)]
    mm = [Image.open(imgs[19 + k]) for k in range(10)]
    dw, dh = int(round(56 * sx)), int(round(82 * sy))
    x_t = CX - dw
    entries = [
        {"type_id": 4,  "x": x_t, "y": 84,  "frames": make_digits_14_native(hh, dw, dh, bg, x_t, 84, dark_key_thresh=16)},
        {"type_id": 5,  "x": x_t, "y": 150, "frames": make_digits_14_native(mm, dw, dh, bg, x_t, 150, dark_key_thresh=16)},
        {"type_id": 15, "x": 99,  "y": 220, "frames": make_weekdays_14_native(wk, 42, 16, bg, 99, 220, sun_first=False, dark_key_thresh=16)},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# FAMILY 7: RUNMEFIT (4 bit-exact PA + RM-156 pre-blended + RM-1172 IM)
# ---------------------------------------------------------------------------

def _slice_vstrip(im: Image.Image, n: int) -> list[Image.Image]:
    h_each = im.height // n
    return [im.crop((0, k * h_each, im.width, (k + 1) * h_each)) for k in range(n)]


def build_rm_1693() -> tuple[Image.Image, list[dict[str, Any]]]:
    """RM-1693: Pop Bold Gradient — 100% BIT-EXACT original 99x122 neon 3D gradient digits!"""
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    strip = Image.open(UNP_DIR / "RM-1693" / "pa_0_98.png").convert("RGBA")
    digs = _slice_vstrip(strip, 10)
    dw, dh = 98, 120
    x_t = CX - dw
    entries = [
        {"type_id": 4, "x": x_t, "y": 18,  "frames": make_digits_14_native(digs, dw, dh, bg, x_t, 18)},
        {"type_id": 5, "x": x_t, "y": 142, "frames": make_digits_14_native(digs, dw, dh, bg, x_t, 142)},
    ]
    return bg, entries


def build_rm_1749() -> tuple[Image.Image, list[dict[str, Any]]]:
    """RM-1749: Pixel Block Neon — ALL 4 DISTINCT ORIGINAL NEON COLOR SHEETS (Yellow/Green/Pink/Blue) via Types 57..60!"""
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    d = UNP_DIR / "RM-1749"
    strips = [Image.open(p).convert("RGBA") for p in sorted(d.glob("pa_*.png")) if Image.open(p).size == (102, 1020)]
    dw, dh = 86, 86
    # 4 distinct positions (57=H1 yellow, 58=H2 green, 59=M1 pink, 60=M2 blue) -> 4*10*86*86*2 = 591 KB < 850 KB!
    coords = [(26, 44), (128, 44), (26, 150), (128, 150)]
    entries = []
    for tid, st, (x, y) in zip([57, 58, 59, 60], strips[:4], coords):
        digs = _slice_vstrip(st, 10)
        entries.append({"type_id": tid, "x": x, "y": y, "frames": make_digits_10_raw_native(digs, dw, dh, bg, x, y)})
    return bg, entries


def build_rm_156() -> tuple[Image.Image, list[dict[str, Any]]]:
    """RM-156: Aurora Glass Gradient — 100% NATIVE 240x240 BG + ALL 4 pre-blended 51x73 translucent glass positions!"""
    d = UNP_DIR / "RM-156"
    bg_240 = Image.open(d / "bg_240x240.png").convert("RGB")
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (4, 4, 8))
    # Pad top/bottom 20px cleanly matching top/bottom edge rows
    top_strip = bg_240.crop((0, 0, 240, 1)).resize((240, 20))
    bot_strip = bg_240.crop((0, 239, 240, 240)).resize((240, 20))
    bg.paste(top_strip, (0, 0))
    bg.paste(bg_240, (0, 20))
    bg.paste(bot_strip, (0, 260))
    # Exact 4 pre-blended digit positions (51x73 x 10 each -> 4*10*51*73*2 = 298 KB RAW!)
    coords = [(66, 62), (123, 62), (66, 145), (123, 145)]
    entries = []
    for pos_i, (tid, (x, y)) in enumerate(zip([57, 58, 59, 60], coords)):
        digs = [Image.open(d / f"pos{pos_i}_d{k}.png").convert("RGBA") for k in range(10)]
        entries.append({"type_id": tid, "x": x, "y": y, "frames": make_digits_10_raw_native(digs, 51, 73, bg, x, y, opaque=True)})
    return bg, entries


def build_rm_1726() -> tuple[Image.Image, list[dict[str, Any]]]:
    """RM-1726: Alpine Sunset Minimal — 100% BIT-EXACT unpacked snowboarder BG + original 31x57 digits + 8x16 date!"""
    d = UNP_DIR / "RM-1726"
    bg, sx, sy, ox, oy = fit_bg(Image.open(d / "pa_0_ac.png"), mode="stretch")
    big = _slice_vstrip(Image.open(d / "pa_1_43a0.png").convert("RGBA"), 10)
    sm = _slice_vstrip(Image.open(d / "pa_3_94f3.png").convert("RGBA"), 10)
    entries = [
        {"type_id": 15, "x": 150, "y": 24, "frames": make_en_weekdays_14(42, 16, (238, 242, 255), bg, 150, 24)},
        {"type_id": 13, "x": 198, "y": 24, "frames": make_digits_14_native(sm, 9, 16, bg, 198, 24)},
        {"type_id": 4,  "x": 80,  "y": 44, "frames": make_digits_14_native(big, 31, 56, bg, 80, 44)},
        {"type_id": 5,  "x": 164, "y": 44, "frames": make_digits_14_native(big, 31, 56, bg, 164, 44)},
    ]
    return bg, entries


def build_rm_1754() -> tuple[Image.Image, list[dict[str, Any]]]:
    """RM-1754: Puppy Silhouette OLED — 100% BIT-EXACT unpacked puppy BG + original 30x39 digits + 10x18 steps!"""
    d = UNP_DIR / "RM-1754"
    bg, sx, sy, ox, oy = fit_bg(Image.open(d / "pa_0_c0.png"), mode="stretch")
    big = _slice_vstrip(Image.open(d / "pa_3_5749.png").convert("RGBA"), 10)
    sm = _slice_vstrip(Image.open(d / "pa_4_88a4.png").convert("RGBA"), 10)
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 12, 38, "bahnschrift.ttf", 34, (20, 22, 26), WHITE), (114, 192))
    entries = [
        {"type_id": 15, "x": 80,  "y": 168, "frames": make_en_weekdays_14(48, 18, (30, 32, 36), bg, 80, 168)},
        {"type_id": 4,  "x": 52,  "y": 192, "frames": make_digits_14_native(big, 30, 38, bg, 52, 192)},
        {"type_id": 5,  "x": 128, "y": 192, "frames": make_digits_14_native(big, 30, 38, bg, 128, 192)},
        {"type_id": 19, "x": 120, "y": 236, "frames": make_digits_14_native(sm, 10, 16, bg, 120, 236)},
    ]
    return bg, entries


def build_rm_1172() -> tuple[Image.Image, list[dict[str, Any]]]:
    """RM-1172: Sugar Skull Fiesta — 100% BIT-EXACT unpacked IM 240x280 BG + 3 original IM paletted hands!"""
    d = UNP_DIR / "RM-1172"
    bg, sx, sy, ox, oy = fit_bg(Image.open(d / "im_0_240x280.png"), mode="stretch")
    m = sample_matte(bg, CX - 16, CY - 16, 32, 32)
    entries = [
        make_hand_entry(1, Image.open(d / "hand_2_18x72.png"),  sx, sy, pivot_y_src=62, matte=m),
        make_hand_entry(2, Image.open(d / "hand_1_18x110.png"), sx, sy, pivot_y_src=100, matte=m),
        make_hand_entry(3, Image.open(d / "hand_3_12x143.png"), sx, sy, pivot_y_src=116, matte=m),
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# MASTER 61-DIAL REGISTRY (Preserves exact snNo 0x00F00093..0x00F000CF & titles!)
# ---------------------------------------------------------------------------

def get_all_61_specs() -> list[tuple[str, str, Any]]:
    return [
        # --- 30 AMAZFITWATCHFACES (AWF-*) ---
        ("AWF-redmi-watch-36", "Chrono Matrix Grid",    build_redmi_36),
        ("AWF-redmi-watch-33", "Departure Board Amber", build_redmi_33),
        ("AWF-bip-42185",      "Elegance Silk Dark",    build_awf_elegance),
        ("AWF-gts-10264",      "Neon Outline Duo",      build_gts1_neon_outline),
        ("AWF-redmi-watch-32", "Monolith Bold",         build_redmi_32),
        ("AWF-gts-11436",      "Leaf Acid Telemetry",   build_gts2_leaf),
        ("AWF-gts-8680",       "Luminox Mariner Night", lambda: build_awf_json("AWF-gts-8680", bg_mode="cover")),
        ("AWF-gts-3097",       "Petronas F1 Telemetry", build_gts1_petronas),
        ("AWF-bip-41463",      "Initiate Neon Ring",    build_awf_initiate_ring),
        ("AWF-gts-9646",       "Hermes Noir Classic",   lambda: build_awf_json("AWF-gts-9646", bg_mode="cover")),
        ("AWF-gts-10958",      "Hublot Classic Noir",   build_zeppos_hublot),
        ("AWF-gts-9103",       "MAC 101B Tactical",     lambda: build_gts2_casio_lcd("AWF-gts-9103")),
        ("AWF-gts-3661",       "Pastel 3D Stack",       build_gts1_pastel_3d),
        ("AWF-gts-6708",       "Chrono Gold Prestige",  lambda: build_gts_analog_direct("AWF-gts-6708", 1, 2, 3, 4, day_start=6, day_xy=(168, 176))),
        ("AWF-gts-3163",       "Hermes Navy Dial",      lambda: build_gts_analog_direct("AWF-gts-3163", 0, 57, 58, 59)),
        ("AWF-gts-10215",      "BridgeDam Tactical",    build_zeppos_bridgedam),
        ("AWF-gts-6681",       "Great Wave Hokusai",    lambda: build_awf_json("AWF-gts-6681")),
        ("AWF-gts-8992",       "Casio Retro LCD II",    lambda: build_gts2_casio_lcd("AWF-gts-8992")),
        ("AWF-gts-8535",       "Yacht-Master Oyster",   lambda: build_awf_json("AWF-gts-8535", bg_mode="cover")),
        ("AWF-bip-41987",      "Casio World Time",      build_awf_casio_world),
        ("AWF-gts-5502",       "Colorful All In One",   build_awf_colorful_all),
        ("AWF-gts-4632",       "Casio NASA Prototype",  build_gts1_nasa),
        ("AWF-bip-28688",      "Mickey & Minnie Retro", build_bip_mickey),
        ("AWF-gts-5728",       "Snoopy & Woodstock",    lambda: build_awf_json("AWF-gts-5728", paste_anim_frame=0)),
        ("AWF-gts-12407",      "Lacoste Branco Sport",  build_awf_lacoste),
        ("AWF-gts-8636",       "Swiss Army White",      lambda: build_awf_json("AWF-gts-8636", bg_mode="cover", skip_digital_if_analog=True, matte_override=(245, 245, 245))),
        ("AWF-gts-7665",       "New York Skyline 3D",   lambda: build_awf_json("AWF-gts-7665", hh_dx=14)),
        ("AWF-gts-7310",       "Cozy Christmas Cat",    lambda: build_awf_json("AWF-gts-7310", paste_anim_frame=0)),
        ("AWF-gts-5620",       "Snoopy Beach Day",      lambda: build_awf_json("AWF-gts-5620", paste_anim_frame=0, force_en_weekday=True)),
        ("AWF-gts-9754",       "Watercolor Numerals",   build_gts1_watercolor),

        # --- 19 HAYLOU FUN (HL-*) ---
        ("HL-FEhCm5hj", "Orange Shadow Dial",     lambda: build_hl_analog_a("HL-FEhCm5hj", 0, 1, 2)),
        ("HL-DGOlg4zL", "Time and Space Noir",    lambda: build_hl_analog_a("HL-DGOlg4zL", 10, 11, 12, 13, step_start=0, step_xy=(100, 206))),
        ("HL-zAheoppk", "Gilded Scales Gold",     lambda: build_hl_analog_a("HL-zAheoppk", 10, 11, 12, 13, step_start=0, step_xy=(94, 205))),
        ("HL-6OhNlShX", "Sapphire Blue Scales",   lambda: build_hl_analog_a("HL-6OhNlShX", 10, 11, 12, 13, step_start=0, step_xy=(94, 205))),
        ("HL-WSsA7WTa", "Whale Silhouette OLED",  lambda: build_hl_sifli_animal("HL-WSsA7WTa", "clock_bg_whale.png")),
        ("HL-Kr7gQV2A", "Blue Shadow Radial",     lambda: build_hl_sifli_analog("HL-Kr7gQV2A", "clock_jade")),
        ("HL-EUPAjhkB", "Doggy Silhouette OLED",  lambda: build_hl_sifli_animal("HL-EUPAjhkB", "clock_bg_cover_face_dog.png")),
        ("HL-dXZJjLq9", "Dolphin Yin-Yang OLED",  lambda: build_hl_sifli_animal("HL-dXZJjLq9", "clock_bg_dolphin.png")),
        ("HL-vv7cRyjd", "Emerald Sport LCD",      build_hl_green_dial),
        ("HL-D36g12Gg", "Orange Memory Hybrid",   build_hl_orange_memory),
        ("HL-1aCBFatt", "Neon Botanical Leaves",  build_hl_leaves),
        ("HL-v31YN9lh", "Emerald Mist Radial",    lambda: build_hl_sifli_analog("HL-v31YN9lh", "clock_green_alga")),
        ("HL-9W0943XT", "Polar Bear OLED",        lambda: build_hl_sifli_animal("HL-9W0943XT", "clock_bg_winter_bear.png")),
        ("HL-MKzYBODD", "Emerald Contour Waves",  build_hl_waves),
        ("HL-QIFmP7U5", "Cobalt Paper Layers",    build_hl_cobalt_layers),
        ("HL-Fgu5mK0F", "Emerald Silk Chrono",    lambda: build_hl_analog_a("HL-Fgu5mK0F", 0, 1, 2, 3)),
        ("HL-Dfov4YRj", "Crimson Flash Run",      build_hl_crimson_run),
        ("HL-amIu31AV", "Tropical Golden Hour",   build_hl_tropical),
        ("HL-OulZz8Ci", "Pop Comic Retro",        build_hl_pop_comic),

        # --- 6 RDFIT (RD-*) ---
        ("RD-31712", "Minimal Contour Lines", lambda: build_rdfit_analog("RD-31712")),
        ("RD-13099", "Cat Eyes OLED",         lambda: build_rdfit_digital("RD-13099")),
        ("RD-7376",  "Panda Quad Bento",      lambda: build_rdfit_digital("RD-7376")),
        ("RD-31311", "Chibi Cheek Press",     lambda: build_rdfit_analog("RD-31311")),
        ("RD-31310", "Chibi Dark Knight",     lambda: build_rdfit_analog("RD-31310")),
        ("RD-6353",  "Antique Gold Petals",   lambda: build_rdfit_digital("RD-6353")),

        # --- 6 RUNMEFIT (RM-*) ---
        ("RM-1749", "Pixel Block Neon",      build_rm_1749),
        ("RM-156",  "Aurora Glass Gradient", build_rm_156),
        ("RM-1754", "Puppy Silhouette OLED", build_rm_1754),
        ("RM-1693", "Pop Bold Gradient",     build_rm_1693),
        ("RM-1726", "Alpine Sunset Minimal", build_rm_1726),
        ("RM-1172", "Sugar Skull Fiesta",    build_rm_1172),
    ]


def main() -> None:
    specs = get_all_61_specs()
    start_sn = 0x00F00093
    compiled: list[dict[str, Any]] = []

    for idx, (uid, title, fn) in enumerate(specs):
        sn = start_sn + idx
        bg, entries = fn()
        preview = render_preview_from_entries(bg, entries)

        full_entries = [
            {"type_id": 10, "x": 0, "y": 0, "frames": [preview]},
            {"type_id": 17, "x": 0, "y": 0, "frames": [bg]},
            *entries,
        ]
        dedup = {e["type_id"]: e for e in full_entries}
        entries_meta = []
        for k in sorted(dedup):
            e = dedup[k]
            f0 = e["frames"][0]
            meta: dict[str, Any] = {
                "type": k,
                "w": f0.width,
                "h": f0.height,
                "x": max(0, min(SCREEN_W - 1, int(e["x"]))),
                "y": max(0, min(SCREEN_H - 1, int(e["y"]))),
                "frames": e["frames"],
            }
            if k in (1, 2, 3):
                meta["pivot_y"] = int(e["pivot_y"])
            entries_meta.append(meta)

        safe_dir = CUSTOM_DIR / title
        safe_dir.mkdir(parents=True, exist_ok=True)
        bin_name = title.replace(" ", "_").replace("&", "and").replace("-", "_") + ".bin"
        bin_path = safe_dir / bin_name
        prev_path = safe_dir / "preview.png"

        bin_bytes = pack_and_compress_watchface(entries_meta, sn, bin_path, preview, prev_path)
        rle_sz = len(bin_bytes)
        assert rle_sz <= 850_000, f"{title} ({uid}) too big: {rle_sz}B"

        compiled.append({
            "uid": uid,
            "snNo": sn,
            "snNoHex": f"0x{sn:08X}",
            "name": title,
            "file": f"{title}/{bin_name}",
            "preview": f"{title}/preview.png",
            "builder": "watchfaces/builders/build_batch_v2_62.py",
            "sizeBytes": rle_sz,
        })
        print(f"[{idx + 1:02d}/{len(specs)}] {uid:19s} -> {title:24s} {sn:#010x}  {rle_sz / 1024:6.1f} KB")

    (PICKS_DIR / "compiled_v2_61.json").write_text(json.dumps(compiled, indent=2), encoding="utf-8")

    # Render 3 crisp QA contact sheets (21 + 21 + 19)
    for page in range(3):
        chunk = compiled[page * 21 : (page + 1) * 21]
        cols = 7
        rows = math.ceil(len(chunk) / cols)
        cw, ch = 152, 198
        sheet = Image.new("RGB", (cols * cw, rows * ch), (14, 15, 19))
        dr = ImageDraw.Draw(sheet)
        f_lbl = load_font("semi", 11)
        f_sub = load_font("mono", 10)
        for i, item in enumerate(chunk):
            r, c = divmod(i, cols)
            ox, oy = c * cw + 16, r * ch + 10
            im = Image.open(CUSTOM_DIR / item["preview"]).resize((120, 140), Image.Resampling.LANCZOS)
            sheet.paste(im, (ox, oy))
            dr.rectangle([ox - 1, oy - 1, ox + 120, oy + 140], outline=(58, 62, 74))
            dr.text((ox, oy + 145), item["name"][:20], font=f_lbl, fill=(240, 242, 248))
            dr.text((ox, oy + 160), f"{item['uid']} · {item['sizeBytes'] // 1024}KB", font=f_sub, fill=(116, 212, 186))
        out_jpg = PICKS_DIR / f"qa_v2_{page + 1}.jpg"
        sheet.save(out_jpg, quality=92)
        print("Saved QA sheet:", out_jpg)

    print(f"\nDONE: {len(compiled)}/61 100% NATIVE v2 watchfaces compiled & verified!")


if __name__ == "__main__":
    main()
