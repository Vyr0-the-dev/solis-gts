#!/usr/bin/env python3
"""
Batch QCY Watch GTS (WA22GTSA / 240x280 RGB565-BE RLE) Compiler for 14 Lewear Pro Picks:
  - 0x00F0002A: Gunmetal Auto       (000B5028)
  - 0x00F0002B: Solar Rays Gold     (000B500A)
  - 0x00F0002C: Cream Meridian      (000B501D)
  - 0x00F0002D: Hermes Noir         (000B5382)
  - 0x00F0002E: Neon Aura Glass     (000B537B — 8-frame animated glow + giant glass HH/MM)
  - 0x00F0002F: Steel Chrono Sport  (000B5032)
  - 0x00F00030: Nike Globe          (800B5004 — clean vector globe + bold italic HH/MM)
  - 0x00F00031: Pebble Relief       (000B502B)
  - 0x00F00032: Sand Classic        (000B5023)
  - 0x00F00033: Swiss Carbon Chrono (000B5027)
  - 0x00F00034: Cobalt Tactical     (000B5029)
  - 0x00F00035: Leather Copper      (000B5033)
  - 0x00F00036: Fishy Cat           (000B50FE)
  - 0x00F00037: Orange Goose        (000B50E7)
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

BUILDERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUILDERS_DIR.parents[1]
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom"
LEWEAR_DIR = REPO_ROOT / "research" / "lewear_pro"
UNPACKED_DIR = LEWEAR_DIR / "unpacked"

sys.path.insert(0, str(BUILDERS_DIR))
sys.path.insert(0, str(REPO_ROOT / "tools" / "re"))

from build_cartier_santos import composite_rotated_hand
from build_jl_picks import clamp_nonzero_rgb
from build_pool_relax import rgba_matted_colorkey, rgba_to_colorkey_hand
from lunar_common import (
    SCREEN_H,
    SCREEN_W,
    load_font,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

CX, CY = SCREEN_W // 2, SCREEN_H // 2
BLACK = (0, 0, 0)
SRC_W, SRC_H = 410, 502


class LewearPack:
    def __init__(self, uid: str) -> None:
        self.uid = uid
        self.root = UNPACKED_DIR / uid
        self.data = json.loads((self.root / "layers.json").read_text(encoding="utf-8"))
        self.refs = {r["id"]: r for r in self.data.get("refs", [])}
        self.layers = self.data.get("layers", [])

    def img(self, ref_id: int) -> Image.Image:
        fd = self.refs[ref_id]["file_decoded"]
        return Image.open(self.root / fd).convert("RGBA")

    def layer_refs(self, lid: int) -> list[dict]:
        return [a for a in (self.layers[lid].get("imgArr") or []) if isinstance(a, dict) and "ref" in a]

    def layer_imgs(self, lid: int) -> list[Image.Image]:
        return [self.img(a["ref"]) for a in self.layer_refs(lid)]


def fit_bg(
    src: Image.Image,
    mode: str = "cover",
    fill: tuple[int, int, int] = BLACK,
) -> tuple[Image.Image, float, float, float, float]:
    """
    Map 410x502 -> 240x280.
    Returns (rgb_240x280, sx, sy, ox, oy) where target_x = src_x*sx + ox, target_y = src_y*sy + oy.
    - 'cover': uniform scale=240/410, symmetric vertical crop (~7px top/bot), keeps circles 100% round.
    - 'contain': uniform scale=280/502, symmetric horizontal pad (~6px left/right), keeps full top/bot bezel & circles 100% round.
    - 'stretch': exact 240/410 and 280/502 (fills bezel edge-to-edge).
    """
    sw, sh = src.size
    rgba = src.convert("RGBA")
    bg_flat = Image.new("RGB", (sw, sh), fill)
    bg_flat.paste(rgba, (0, 0), rgba)
    if mode == "cover":
        s = SCREEN_W / sw
        nh = int(round(sh * s))
        resized = bg_flat.resize((SCREEN_W, nh), Image.Resampling.LANCZOS)
        crop_y = (nh - SCREEN_H) // 2
        out = resized.crop((0, crop_y, SCREEN_W, crop_y + SCREEN_H))
        return out, s, s, 0.0, -float(crop_y)
    if mode == "contain":
        s = SCREEN_H / sh
        nw = int(round(sw * s))
        resized = bg_flat.resize((nw, SCREEN_H), Image.Resampling.LANCZOS)
        pad_x = (SCREEN_W - nw) // 2
        out = Image.new("RGB", (SCREEN_W, SCREEN_H), fill)
        out.paste(resized, (pad_x, 0))
        return out, s, s, float(pad_x), 0.0
    # stretch
    sx, sy = SCREEN_W / sw, SCREEN_H / sh
    return bg_flat.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS), sx, sy, 0.0, 0.0


def make_hand(
    pack: LewearPack,
    lid: int,
    scale: float,
    alpha_cut: int = 84,
) -> tuple[Image.Image, int, int, int]:
    """Extract a drawType=15 hand, center horizontally on pivot_x, scale uniformly, clamp dark ink != 0x0000."""
    entry = pack.layer_refs(lid)[0]
    src = pack.img(entry["ref"])
    piv_x, piv_y = entry["params"]
    half_w = max(piv_x, src.width - piv_x)
    centered = Image.new("RGBA", (half_w * 2, src.height), (0, 0, 0, 0))
    centered.alpha_composite(src, (half_w - piv_x, 0))
    tw = max(4, (int(round(centered.width * scale)) // 2) * 2)
    th = max(8, int(round(centered.height * scale)))
    t_piv_y = max(2, min(th - 2, int(round(piv_y * scale))))
    # Enforce u8 limit (<= 254) for QCY Watch GTS Types 1-3
    if th > 250 or tw > 250:
        shrink = min(250 / th, 250 / tw)
        tw = max(4, (int(round(tw * shrink)) // 2) * 2)
        th = max(8, int(round(th * shrink)))
        t_piv_y = max(2, min(th - 2, int(round(t_piv_y * shrink))))
    hand_rgb = rgba_to_colorkey_hand(centered, tw, th, alpha_cut=alpha_cut)
    return hand_rgb, tw, th, t_piv_y


def bake_subdial_hand(
    bg_rgba: Image.Image,
    pack: LewearPack,
    lid: int,
    angle_deg: float,
) -> None:
    """Bake a decorative subdial hand onto 410x502 RGBA background before scaling (QCY GTS shares 1 pivot)."""
    L = pack.layers[lid]
    entry = pack.layer_refs(lid)[0]
    src = pack.img(entry["ref"])
    piv_x, piv_y = entry["params"]
    cx = L["x"] + piv_x
    cy = L["y"] + piv_y
    r = max(piv_x, piv_y, src.width - piv_x, src.height - piv_y) + 4
    sq = Image.new("RGBA", (r * 2, r * 2), (0, 0, 0, 0))
    sq.alpha_composite(src, (r - piv_x, r - piv_y))
    rot = sq.rotate(-angle_deg, resample=Image.Resampling.BICUBIC, expand=False)
    bg_rgba.alpha_composite(rot, (int(round(cx - r)), int(round(cy - r))))


def sample_bg_matte(bg: Image.Image, x: int, y: int, w: int, h: int) -> tuple[int, int, int]:
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(bg.width, x + max(1, w)), min(bg.height, y + max(1, h))
    crop = bg.crop((x0, y0, x1, y1)).convert("RGB")
    px = list(crop.getdata())
    if not px:
        return (12, 12, 12)
    r = sum(p[0] for p in px) // len(px)
    g = sum(p[1] for p in px) // len(px)
    b = sum(p[2] for p in px) // len(px)
    return (r, g, b)


def digits_14_rgba(
    imgs_0_9: list[Image.Image],
    tw: int,
    th: int,
    matte: tuple[int, int, int],
    fg: tuple[int, int, int] = (240, 240, 240),
    alpha_cut: int = 44,
    colon_src: Image.Image | None = None,
    dash_src: Image.Image | None = None,
) -> list[Image.Image]:
    fs = max(9, int(th * 0.78))
    dash = (
        rgba_matted_colorkey(dash_src, tw, th, matte, alpha_cut=alpha_cut)
        if dash_src is not None
        else render_colorkey_text_frame("-", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    )
    dot = render_colorkey_text_frame(".", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    slash = render_colorkey_text_frame("/", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    colon = (
        rgba_matted_colorkey(colon_src, tw, th, matte, alpha_cut=alpha_cut)
        if colon_src is not None
        else render_colorkey_text_frame(":", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    )
    conv = [rgba_matted_colorkey(im, tw, th, matte, alpha_cut=alpha_cut) for im in imgs_0_9[:10]]
    return [dash, dot, slash, *conv, colon]


def weekday_14_en(imgs_14: list[Image.Image], tw: int, th: int, matte: tuple[int, int, int], alpha_cut: int = 44) -> list[Image.Image]:
    """Lewear dataType=23 has 0..6 = EN SUN..SAT. Duplicate x2 so QCY GTS Type 15 renders EN in both locales."""
    en7 = [rgba_matted_colorkey(imgs_14[i], tw, th, matte, alpha_cut=alpha_cut) for i in range(7)]
    return en7 * 2


def month_24_en(imgs_12: list[Image.Image], tw: int, th: int, matte: tuple[int, int, int], alpha_cut: int = 44) -> list[Image.Image]:
    """Lewear dataType=21 has 0..11 = JAN..DEC. Duplicate x2 for QCY GTS Type 12."""
    m12 = [rgba_matted_colorkey(imgs_12[i], tw, th, matte, alpha_cut=alpha_cut) for i in range(12)]
    return m12 * 2


def pack_face(entries_meta: list[dict], sn_no: int, folder: str, bin_name: str, prev: Image.Image) -> tuple[Path, Image.Image]:
    entries_sorted = sorted(entries_meta, key=lambda e: e["type"])
    out_dir = CUSTOM_DIR / folder
    out_bin = out_dir / bin_name
    pack_and_compress_watchface(entries_sorted, sn_no, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


# ==============================================================================
# 1. GUNMETAL AUTO (000B5028 -> 0x00F0002A)
# ==============================================================================
def build_gunmetal_auto() -> tuple[Path, Image.Image]:
    p = LewearPack("000B5028")
    bg, sx, sy, ox, oy = fit_bg(p.img(0), "contain")
    h_img, hw, hh, hpiv = make_hand(p, 5, sy, alpha_cut=80)
    m_img, mw, mh, mpiv = make_hand(p, 6, sy, alpha_cut=80)
    s_img, sw, sh, spiv = make_hand(p, 7, sy, alpha_cut=76)

    # Right date box: Weekday (T15) + Day (T13) with clean 6px gap inside the metallic pill
    dw, dh = 9, 13
    wkw, wkh = 24, 13
    x_wk, y_date = 162, 134
    x_day = 192
    matte_d = sample_bg_matte(bg, x_wk, y_date, 45, dh)
    day_f = digits_14_rgba(p.layer_imgs(1), dw, dh, matte_d, fg=(225, 225, 225))
    wk_f = weekday_14_en(p.layer_imgs(3), wkw, wkh, matte_d)

    # Top center Battery % (T33 + T34) + battery bar (T31, 5 levels from L04 11 frames)
    bw, bh = 8, 14
    x_batt, y_batt = 104, 78
    matte_b = sample_bg_matte(bg, x_batt, y_batt, 32, bh)
    b_imgs = p.layer_imgs(2)
    batt_f = digits_14_rgba(b_imgs[:10], bw, bh, matte_b, fg=(210, 80, 80))
    pct_f = rgba_matted_colorkey(b_imgs[10], 10, bh, matte_b)
    x_pct = x_batt + bw * 3 + 1

    # 5-level battery bar (Type 31)
    bar_imgs = p.layer_imgs(4)
    bar_w, bar_h = 62, 5
    x_bar, y_bar = CX - bar_w // 2, 97
    matte_bar = sample_bg_matte(bg, x_bar, y_bar, bar_w, bar_h)
    bar_5 = [rgba_matted_colorkey(bar_imgs[i], bar_w, bar_h, matte_bar) for i in (0, 2, 5, 8, 10)]

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[8], (x_wk, y_date))
    prev = paste_colorkey(prev, day_f[5], (x_day, y_date))
    prev = paste_colorkey(prev, day_f[11], (x_day + dw, y_date))
    for k, idx in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, batt_f[idx], (x_batt + k * bw, y_batt))
    prev = paste_colorkey(prev, pct_f, (x_pct, y_batt))
    prev = paste_colorkey(prev, bar_5[4], (x_bar, y_bar))
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 200.0)

    entries = [
        {"type": 1,  "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw, "h": mh, "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw, "h": sh, "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": dw, "h": dh, "x": x_day, "y": y_date, "anim_time": 0, "frames": day_f},
        {"type": 15, "w": wkw, "h": wkh, "x": x_wk, "y": y_date, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 31, "w": bar_w, "h": bar_h, "x": x_bar, "y": y_bar, "anim_time": 0, "frames": bar_5},
        {"type": 33, "w": bw, "h": bh, "x": x_batt, "y": y_batt, "anim_time": 0, "frames": batt_f},
        {"type": 34, "w": 10, "h": bh, "x": x_pct, "y": y_batt, "anim_time": 0, "frames": [pct_f]},
    ]
    return pack_face(entries, 0x00F0002A, "Gunmetal Auto", "Gunmetal_Auto.bin", prev)


# ==============================================================================
# 2. SOLAR RAYS GOLD (000B500A -> 0x00F0002B)
# ==============================================================================
def build_solar_rays_gold() -> tuple[Path, Image.Image]:
    p = LewearPack("000B500A")
    bg, sx, sy, ox, oy = fit_bg(p.img(86), "contain")
    h_img, hw, hh, hpiv = make_hand(p, 0, sy, alpha_cut=76)
    m_img, mw, mh, mpiv = make_hand(p, 1, sy, alpha_cut=76)
    s_img, sw, sh, spiv = make_hand(p, 2, sy, alpha_cut=70)

    # Clean live battery % in top-right corner & day in bottom-right corner on pure black
    dw, dh = 10, 15
    gold_fg = (232, 198, 158)
    batt_f = [render_colorkey_text_frame(ch, dw, dh, "bahnschrift.ttf", 14, gold_fg, BLACK, axes=[600, 100]) for ch in ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]]
    pct_f = render_colorkey_text_frame("%", 11, dh, "bahnschrift.ttf", 13, gold_fg, BLACK, axes=[600, 100])
    x_batt, y_batt = 188, 12
    x_pct = x_batt + dw * 3

    prev = bg.copy()
    for k, idx in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, batt_f[idx], (x_batt + k * dw, y_batt))
    prev = paste_colorkey(prev, pct_f, (x_pct, y_batt))
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 205.0)

    entries = [
        {"type": 1,  "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw, "h": mh, "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw, "h": sh, "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 33, "w": dw, "h": dh, "x": x_batt, "y": y_batt, "anim_time": 0, "frames": batt_f},
        {"type": 34, "w": 11, "h": dh, "x": x_pct, "y": y_batt, "anim_time": 0, "frames": [pct_f]},
    ]
    return pack_face(entries, 0x00F0002B, "Solar Rays Gold", "Solar_Rays_Gold.bin", prev)


# ==============================================================================
# 3. CREAM MERIDIAN (000B501D -> 0x00F0002C)
# ==============================================================================
def build_cream_meridian() -> tuple[Path, Image.Image]:
    p = LewearPack("000B501D")
    bg, sx, sy, ox, oy = fit_bg(p.img(0), "contain")
    h_img, hw, hh, hpiv = make_hand(p, 9, sy, alpha_cut=84)
    m_img, mw, mh, mpiv = make_hand(p, 10, sy, alpha_cut=84)
    s_img, sw, sh, spiv = make_hand(p, 11, sy, alpha_cut=76)

    # Center-lower orange Day (L01 pos=(191,298))
    dw, dh = 9, 13
    x_day = CX - dw
    y_day = int(round(298 * sy))
    day_f = digits_14_rgba(p.layer_imgs(1), dw, dh, BLACK, fg=(238, 128, 48))

    # Top-right live Battery % on pure black
    bw, bh = 10, 15
    cream_fg = (242, 214, 198)
    batt_f = [render_colorkey_text_frame(ch, bw, bh, "bahnschrift.ttf", 14, cream_fg, BLACK, axes=[600, 100]) for ch in ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]]
    pct_f = render_colorkey_text_frame("%", 11, bh, "bahnschrift.ttf", 13, cream_fg, BLACK, axes=[600, 100])
    x_batt, y_batt = 188, 12
    x_pct = x_batt + bw * 3

    prev = bg.copy()
    prev = paste_colorkey(prev, day_f[6], (x_day, y_day))
    prev = paste_colorkey(prev, day_f[3], (x_day + dw, y_day))
    for k, idx in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, batt_f[idx], (x_batt + k * bw, y_batt))
    prev = paste_colorkey(prev, pct_f, (x_pct, y_batt))
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 195.0)

    entries = [
        {"type": 1,  "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw, "h": mh, "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw, "h": sh, "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": dw, "h": dh, "x": x_day, "y": y_day, "anim_time": 0, "frames": day_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 33, "w": bw, "h": bh, "x": x_batt, "y": y_batt, "anim_time": 0, "frames": batt_f},
        {"type": 34, "w": 11, "h": bh, "x": x_pct, "y": y_batt, "anim_time": 0, "frames": [pct_f]},
    ]
    return pack_face(entries, 0x00F0002C, "Cream Meridian", "Cream_Meridian.bin", prev)


# ==============================================================================
# 4. HERMES NOIR (000B5382 -> 0x00F0002D)
# ==============================================================================
def build_hermes_noir() -> tuple[Path, Image.Image]:
    p = LewearPack("000B5382")
    bg, sx, sy, ox, oy = fit_bg(p.img(0), "contain")
    h_img, hw, hh, hpiv = make_hand(p, 6, sy, alpha_cut=76)
    m_img, mw, mh, mpiv = make_hand(p, 7, sy, alpha_cut=76)

    # Subtle matching orange-coral thin second hand (keeps GTS live motion crisp)
    sw, sh, spiv = 6, 118, 98
    s_rgba = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sdr = ImageDraw.Draw(s_rgba)
    sdr.line([(sw // 2, 4), (sw // 2, sh - 4)], fill=(236, 116, 78, 255), width=2)
    sdr.ellipse([0, spiv - 3, sw - 1, spiv + 3], fill=(236, 116, 78, 255))
    s_img = rgba_to_colorkey_hand(s_rgba, sw, sh, alpha_cut=64)

    # Right orange box Day (T13): box is around x=204..221, y=134..152 on 240x280
    dw, dh = 8, 13
    x_day, y_day = 204, 141
    day_f = digits_14_rgba(p.layer_imgs(4), dw, dh, BLACK, fg=(245, 245, 245))

    # Center-bottom white arc -> live Battery % (T33, centered in arc)
    bw, bh = 10, 14
    x_batt, y_batt = CX - (bw * 3) // 2, 188
    batt_f = digits_14_rgba(p.layer_imgs(1)[:10], bw, bh, BLACK, fg=(245, 245, 245))

    prev = bg.copy()
    prev = paste_colorkey(prev, day_f[5], (x_day, y_day))
    prev = paste_colorkey(prev, day_f[7], (x_day + dw, y_day))
    for k, idx in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, batt_f[idx], (x_batt + k * bw, y_batt))
    prev = composite_rotated_hand(prev, h_img, hpiv, 232.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 138.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 15.0)

    entries = [
        {"type": 1,  "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw, "h": mh, "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw, "h": sh, "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": dw, "h": dh, "x": x_day, "y": y_day, "anim_time": 0, "frames": day_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 33, "w": bw, "h": bh, "x": x_batt, "y": y_batt, "anim_time": 0, "frames": batt_f},
    ]
    return pack_face(entries, 0x00F0002D, "Hermes Noir", "Hermes_Noir.bin", prev)


# ==============================================================================
# 5. NEON AURA GLASS (000B537B -> 0x00F0002E)
# ==============================================================================
def _clean_dark_for_rle(im: Image.Image, cut: int = 14) -> Image.Image:
    rgb = im.convert("RGB")
    raw = bytearray(rgb.tobytes())
    for i in range(0, len(raw), 3):
        if raw[i] < cut and raw[i + 1] < cut and raw[i + 2] < cut:
            raw[i] = raw[i + 1] = raw[i + 2] = 0
    return Image.frombytes("RGB", rgb.size, bytes(raw))


def build_neon_aura_glass() -> tuple[Path, Image.Image]:
    p = LewearPack("000B537B")
    # 3 smooth pink/magenta pulsing animation frames (Type 17) + Type 4 (HH) & Type 5 (MM) to stay < 900 KiB
    frame_ids = [32, 58, 78]
    bg_frames = [_clean_dark_for_rle(fit_bg(p.img(fid), "cover")[0], cut=20) for fid in frame_ids]
    bg_main = bg_frames[2]

    # Giant glass digits from L05 (full 0..9 glass set) shared across Type 4 (HH) and Type 5 (MM)
    dw, dh = 94, 106
    x_time = (SCREEN_W - dw * 2) // 2
    y_hh, y_mm = 26, 146

    def glass_14_from_layer(lid: int) -> list[Image.Image]:
        raw10 = p.layer_imgs(lid)
        blank = Image.new("RGB", (dw, dh), BLACK)
        conv = []
        for i in range(10):
            sm = raw10[i].convert("RGBA").resize((dw, dh), Image.Resampling.LANCZOS)
            rb = sm.tobytes()
            out = bytearray(dw * dh * 3)
            for k in range(0, len(rb), 4):
                r, g, b, a = rb[k], rb[k + 1], rb[k + 2], rb[k + 3]
                if a < 42:
                    continue
                # Boost dim glass contour rim so digits stay razor-legible over pure #000000 AMOLED half
                lum = (r + g + b) / 3.0
                af = min(1.0, a / 200.0)
                if lum < 175:
                    nr = int(min(255, r * 0.45 + 228 * af))
                    ng = int(min(255, g * 0.45 + 234 * af))
                    nb = int(min(255, b * 0.45 + 250 * af))
                else:
                    nr, ng, nb = r, g, b
                o = (k // 4) * 3
                out[o], out[o + 1], out[o + 2] = max(16, nr), max(16, ng), max(20, nb)
            conv.append(Image.frombytes("RGB", (dw, dh), bytes(out)))
        return [blank, blank, blank, *conv, blank]

    hh_f = glass_14_from_layer(5)
    mm_f = glass_14_from_layer(7)

    prev = bg_main.copy()
    prev = paste_colorkey(prev, hh_f[4], (x_time, y_hh))        # 1
    prev = paste_colorkey(prev, hh_f[3], (x_time + dw, y_hh))   # 0
    prev = paste_colorkey(prev, mm_f[3], (x_time, y_mm))        # 0
    prev = paste_colorkey(prev, mm_f[12], (x_time + dw, y_mm))  # 9

    entries = [
        {"type": 4,  "w": dw, "h": dh, "x": x_time, "y": y_hh, "anim_time": 0, "frames": hh_f},
        {"type": 5,  "w": dw, "h": dh, "x": x_time, "y": y_mm, "anim_time": 0, "frames": mm_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 500, "frames": bg_frames},
    ]
    return pack_face(entries, 0x00F0002E, "Neon Aura Glass", "Neon_Aura_Glass.bin", prev)


# ==============================================================================
# 6. STEEL CHRONO SPORT (000B5032 -> 0x00F0002F)
# ==============================================================================
def build_steel_chrono_sport() -> tuple[Path, Image.Image]:
    p = LewearPack("000B5032")
    bg_raw = p.img(0)
    # Bake 2 side subdial decorative hands cleanly
    bake_subdial_hand(bg_raw, p, 8, 300.0)
    bake_subdial_hand(bg_raw, p, 9, 45.0)
    bg, sx, sy, ox, oy = fit_bg(bg_raw, "contain")

    h_img, hw, hh, hpiv = make_hand(p, 5, sy, alpha_cut=84)
    m_img, mw, mh, mpiv = make_hand(p, 6, sy, alpha_cut=84)
    s_img, sw, sh, spiv = make_hand(p, 7, sy, alpha_cut=78)

    # Top Month (T12, L02)
    mw_m, mh_m = 34, 14
    x_mon, y_mon = CX - mw_m // 2, 62
    mon_f = month_24_en(p.layer_imgs(2), mw_m, mh_m, sample_bg_matte(bg, x_mon, y_mon, mw_m, mh_m))

    # Top Digital HH:MM (T4/T5 + static colon on BG)
    tw, th = 16, 24
    y_dig = 82
    x_hh = CX - tw * 2 - 4
    x_mm = CX + 4
    t_imgs = p.layer_imgs(1)
    matte_t = sample_bg_matte(bg, x_hh, y_dig, tw * 4 + 8, th)
    dig_f = digits_14_rgba(t_imgs[:10], tw, th, matte_t, fg=(240, 244, 248))
    colon_im = rgba_matted_colorkey(t_imgs[10], 8, th, matte_t)
    bg = paste_colorkey(bg, colon_im, (CX - 4, y_dig))

    # Bottom-left Battery % (T33 + T34, L03) & Bottom-right HR (T19, L04)
    # Source L03 & L04 store digits in 1..9, 0 order -> rotate [9, 0..8] to 0..9!
    sw_d, sh_d = 9, 11
    x_batt, y_bot = 49, 223
    b_imgs = p.layer_imgs(3)
    b_0_9 = [b_imgs[9], *b_imgs[:9]]
    matte_bl = sample_bg_matte(bg, x_batt, y_bot, 38, sh_d)
    batt_f = digits_14_rgba(b_0_9, sw_d, sh_d, matte_bl, fg=(240, 244, 248))
    pct_f = rgba_matted_colorkey(b_imgs[10], 10, sh_d, matte_bl)
    x_pct = x_batt + sw_d * 3 + 1

    x_hr = 158
    hr_imgs = p.layer_imgs(4)
    hr_0_9 = [hr_imgs[9], *hr_imgs[:9]]
    matte_br = sample_bg_matte(bg, x_hr, y_bot, 32, sh_d)
    hr_f = digits_14_rgba(hr_0_9, sw_d, sh_d, matte_br, fg=(240, 244, 248), dash_src=hr_imgs[10])

    prev = bg.copy()
    prev = paste_colorkey(prev, mon_f[8], (x_mon, y_mon))
    prev = paste_colorkey(prev, dig_f[4], (x_hh, y_dig))
    prev = paste_colorkey(prev, dig_f[3], (x_hh + tw, y_dig))
    prev = paste_colorkey(prev, dig_f[3], (x_mm, y_dig))
    prev = paste_colorkey(prev, dig_f[12], (x_mm + tw, y_dig))
    for k, idx in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, batt_f[idx], (x_batt + k * sw_d, y_bot))
    prev = paste_colorkey(prev, pct_f, (x_pct, y_bot))
    for k, idx in enumerate([4, 5, 5]):
        prev = paste_colorkey(prev, hr_f[idx], (x_hr + k * sw_d, y_bot))
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 195.0)

    entries = [
        {"type": 1,  "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw, "h": mh, "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw, "h": sh, "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_dig, "anim_time": 0, "frames": dig_f},
        {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_dig, "anim_time": 0, "frames": dig_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 12, "w": mw_m, "h": mh_m, "x": x_mon, "y": y_mon, "anim_time": 0, "frames": mon_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 19, "w": sw_d, "h": sh_d, "x": x_hr, "y": y_bot, "anim_time": 0, "frames": hr_f},
        {"type": 33, "w": sw_d, "h": sh_d, "x": x_batt, "y": y_bot, "anim_time": 0, "frames": batt_f},
        {"type": 34, "w": 10, "h": sh_d, "x": x_pct, "y": y_bot, "anim_time": 0, "frames": [pct_f]},
    ]
    return pack_face(entries, 0x00F0002F, "Steel Chrono Sport", "Steel_Chrono_Sport.bin", prev)


# ==============================================================================
# 7. NIKE GLOBE (800B5004 -> 0x00F00030 — clean wireframe globe + italic HH/MM)
# ==============================================================================
def build_nike_globe() -> tuple[Path, Image.Image]:
    # Reconstruct crisp 4x supersampled slate-blue wireframe globe faithful to 800B5004
    S = 4
    W, H = SCREEN_W * S, SCREEN_H * S
    cx, cy = W // 2, H // 2
    R = int(94 * S)
    SLATE = (70, 102, 134)
    GRID = (138, 166, 192)
    CORAL = (232, 102, 68)

    canvas = Image.new("RGB", (W, H), SLATE)
    dr = ImageDraw.Draw(canvas)

    # Outer subtle corner arcs (coral accent matching 800B5004)
    arc_r = int(106 * S)
    bbox_arc = [cx - arc_r, cy - arc_r, cx + arc_r, cy + arc_r]
    dr.arc(bbox_arc, 224, 260, fill=CORAL, width=4 * S)
    dr.arc(bbox_arc, 286, 326, fill=CORAL, width=4 * S)

    # 3D tilted wireframe globe (latitude & longitude circles projected orthogonally with tilt)
    tilt = math.radians(20.0)
    rot_y = math.radians(-16.0)
    ct, st = math.cos(tilt), math.sin(tilt)
    cr, sr = math.cos(rot_y), math.sin(rot_y)

    def proj(x: float, y: float, z: float) -> tuple[float, float, float]:
        # rotate around Y then tilt around X
        x1 = x * cr + z * sr
        z1 = -x * sr + z * cr
        y2 = y * ct - z1 * st
        z2 = y * st + z1 * ct
        return cx + x1 * R, cy + y2 * R, z2

    # Longitude meridians
    for deg in range(0, 180, 15):
        lam = math.radians(deg)
        pts = []
        for k in range(73):
            phi = math.radians(k * 5 - 90)
            x = math.cos(phi) * math.cos(lam)
            y = math.sin(phi)
            z = math.cos(phi) * math.sin(lam)
            px, py, pz = proj(x, y, z)
            if pz >= -0.02:
                pts.append((px, py))
            else:
                if len(pts) > 1:
                    dr.line(pts, fill=GRID, width=max(2, S))
                pts = []
        if len(pts) > 1:
            dr.line(pts, fill=GRID, width=max(2, S))

    # Latitude parallels
    for deg in range(-75, 90, 15):
        phi = math.radians(deg)
        pts = []
        for k in range(73):
            lam = math.radians(k * 5)
            x = math.cos(phi) * math.cos(lam)
            y = math.sin(phi)
            z = math.cos(phi) * math.sin(lam)
            px, py, pz = proj(x, y, z)
            if pz >= -0.02:
                pts.append((px, py))
            else:
                if len(pts) > 1:
                    dr.line(pts, fill=GRID, width=max(2, S))
                pts = []
        if len(pts) > 1:
            dr.line(pts, fill=GRID, width=max(2, S))

    # Outer globe rim
    dr.ellipse([cx - R, cy - R, cx + R, cy + R], outline=GRID, width=max(3, int(1.3 * S)))

    # Subtle coral swoosh badge at lower globe
    sw_pts = [
        (cx - 16 * S, cy + 68 * S),
        (cx - 20 * S, cy + 76 * S),
        (cx - 8 * S,  cy + 78 * S),
        (cx + 22 * S, cy + 66 * S),
        (cx - 8 * S,  cy + 72 * S),
        (cx - 14 * S, cy + 71 * S),
    ]
    dr.polygon(sw_pts, fill=CORAL)

    bg = canvas.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # Bold heavy italic white HH / MM digits (matching Nike Globe bold slant sport typography)
    dw, dh = 46, 56
    def italic_digit(ch: str) -> Image.Image:
        cw, ch0 = dw * 3, dh * 3
        tmp = Image.new("RGBA", (cw, ch0), (0, 0, 0, 0))
        tdr = ImageDraw.Draw(tmp)
        fnt = load_font("ariblk.ttf", int(dh * 2.55))
        bbox = tdr.textbbox((0, 0), ch, font=fnt)
        tw0, th0 = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tdr.text(((cw - tw0) // 2 - bbox[0], (ch0 - th0) // 2 - bbox[1]), ch, font=fnt, fill=(252, 252, 255, 255))
        shear = 0.24
        tmp = tmp.transform(tmp.size, Image.Transform.AFFINE, (1, shear, -shear * ch0 * 0.5, 0, 1, 0), resample=Image.Resampling.BICUBIC)
        return rgba_matted_colorkey(tmp, dw, dh, SLATE, alpha_cut=54)

    blank = Image.new("RGB", (dw, dh), BLACK)
    dig_f = [blank, blank, blank, *[italic_digit(str(d)) for d in range(10)], blank]

    x_hh, y_hh = CX - dw + 4, 80
    x_mm, y_mm = CX - dw - 6, 138

    # Top-right Battery % + Top-left Day — inset safely from QCY GTS 38px rounded corners
    sw_s, sh_s = 10, 15
    small_f = [render_colorkey_text_frame(ch, sw_s, sh_s, "bahnschrift.ttf", 14, (245, 248, 252), SLATE, axes=[700, 100]) for ch in ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]]
    pct_f = render_colorkey_text_frame("%", 11, sh_s, "bahnschrift.ttf", 13, (245, 248, 252), SLATE, axes=[700, 100])
    x_batt, y_batt = 175, 18
    x_pct = x_batt + sw_s * 3
    x_day, y_day = 26, 18

    prev = bg.copy()
    prev = paste_colorkey(prev, dig_f[3], (x_hh, y_hh))
    prev = paste_colorkey(prev, dig_f[5], (x_hh + dw, y_hh))
    prev = paste_colorkey(prev, dig_f[6], (x_mm, y_mm))
    prev = paste_colorkey(prev, dig_f[7], (x_mm + dw, y_mm))
    prev = paste_colorkey(prev, small_f[3], (x_day, y_day))
    prev = paste_colorkey(prev, small_f[9], (x_day + sw_s, y_day))
    for k, idx in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, small_f[idx], (x_batt + k * sw_s, y_batt))
    prev = paste_colorkey(prev, pct_f, (x_pct, y_batt))

    entries = [
        {"type": 4,  "w": dw, "h": dh, "x": x_hh, "y": y_hh, "anim_time": 0, "frames": dig_f},
        {"type": 5,  "w": dw, "h": dh, "x": x_mm, "y": y_mm, "anim_time": 0, "frames": dig_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": sw_s, "h": sh_s, "x": x_day, "y": y_day, "anim_time": 0, "frames": small_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 33, "w": sw_s, "h": sh_s, "x": x_batt, "y": y_batt, "anim_time": 0, "frames": small_f},
        {"type": 34, "w": 11, "h": sh_s, "x": x_pct, "y": y_batt, "anim_time": 0, "frames": [pct_f]},
    ]
    return pack_face(entries, 0x00F00030, "Nike Globe", "Nike_Globe.bin", prev)


# ==============================================================================
# 8. PEBBLE RELIEF (000B502B -> 0x00F00031)
# ==============================================================================
def build_pebble_relief() -> tuple[Path, Image.Image]:
    p = LewearPack("000B502B")
    bg, sx, sy, ox, oy = fit_bg(p.img(0), "cover", fill=(242, 243, 245))
    h_img, hw, hh, hpiv = make_hand(p, 4, sx, alpha_cut=84)
    m_img, mw, mh, mpiv = make_hand(p, 5, sx, alpha_cut=84)
    s_img, sw, sh, spiv = make_hand(p, 6, sx, alpha_cut=76)

    # Top Month (T12, L03) & Weekday (T15, L02)
    mw_m, mh_m = 58, 26
    x_mon, y_mon = CX - mw_m // 2, 46
    mon_f = month_24_en(p.layer_imgs(3), mw_m, mh_m, (240, 241, 244))

    wkw, wkh = 74, 16
    x_wk, y_wk = CX - wkw // 2, 72
    wk_f = weekday_14_en(p.layer_imgs(2), wkw, wkh, (240, 241, 244))

    # Right date window Day (T13, L01)
    dw, dh = 10, 19
    x_day, y_day = 202, 131
    day_f = digits_14_rgba(p.layer_imgs(1), dw, dh, (238, 240, 244), fg=(70, 74, 82))

    prev = bg.copy()
    prev = paste_colorkey(prev, mon_f[3], (x_mon, y_mon))
    prev = paste_colorkey(prev, wk_f[9], (x_wk, y_wk))
    prev = paste_colorkey(prev, day_f[5], (x_day, y_day))
    prev = paste_colorkey(prev, day_f[7], (x_day + dw, y_day))
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 205.0)

    entries = [
        {"type": 1,  "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw, "h": mh, "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw, "h": sh, "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 12, "w": mw_m, "h": mh_m, "x": x_mon, "y": y_mon, "anim_time": 0, "frames": mon_f},
        {"type": 13, "w": dw, "h": dh, "x": x_day, "y": y_day, "anim_time": 0, "frames": day_f},
        {"type": 15, "w": wkw, "h": wkh, "x": x_wk, "y": y_wk, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    return pack_face(entries, 0x00F00031, "Pebble Relief", "Pebble_Relief.bin", prev)


# ==============================================================================
# 9. SAND CLASSIC (000B5023 -> 0x00F00032)
# ==============================================================================
def build_sand_classic() -> tuple[Path, Image.Image]:
    p = LewearPack("000B5023")
    sand = (182, 160, 134)
    bg, sx, sy, ox, oy = fit_bg(p.img(0), "contain", fill=sand)
    h_img, hw, hh, hpiv = make_hand(p, 9, sy, alpha_cut=82)
    m_img, mw, mh, mpiv = make_hand(p, 10, sy, alpha_cut=82)
    s_img, sw, sh, spiv = make_hand(p, 11, sy, alpha_cut=76)

    # Top-right live Battery % on sand bezel
    bw, bh = 10, 15
    ink = (42, 34, 26)
    batt_f = [render_colorkey_text_frame(ch, bw, bh, "bahnschrift.ttf", 14, ink, sand, axes=[600, 100]) for ch in ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]]
    pct_f = render_colorkey_text_frame("%", 11, bh, "bahnschrift.ttf", 13, ink, sand, axes=[600, 100])
    x_batt, y_batt = 190, 11
    x_pct = x_batt + bw * 3

    prev = bg.copy()
    for k, idx in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, batt_f[idx], (x_batt + k * bw, y_batt))
    prev = paste_colorkey(prev, pct_f, (x_pct, y_batt))
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 180.0)

    entries = [
        {"type": 1,  "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw, "h": mh, "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw, "h": sh, "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 33, "w": bw, "h": bh, "x": x_batt, "y": y_batt, "anim_time": 0, "frames": batt_f},
        {"type": 34, "w": 11, "h": bh, "x": x_pct, "y": y_batt, "anim_time": 0, "frames": [pct_f]},
    ]
    return pack_face(entries, 0x00F00032, "Sand Classic", "Sand_Classic.bin", prev)


# ==============================================================================
# 10. SWISS CARBON CHRONO (000B5027 -> 0x00F00033)
# ==============================================================================
def build_swiss_carbon_chrono() -> tuple[Path, Image.Image]:
    p = LewearPack("000B5027")
    bg_raw = p.img(0)
    # Bake 3 decorative subdial hands (L03, L04, L05)
    bake_subdial_hand(bg_raw, p, 3, 25.0)
    bake_subdial_hand(bg_raw, p, 4, 315.0)
    bake_subdial_hand(bg_raw, p, 5, 60.0)
    bg, sx, sy, ox, oy = fit_bg(bg_raw, "contain")

    h_img, hw, hh, hpiv = make_hand(p, 6, sy, alpha_cut=84)
    m_img, mw, mh, mpiv = make_hand(p, 7, sy, alpha_cut=84)
    s_img, sw, sh, spiv = make_hand(p, 8, sy, alpha_cut=76)

    # Top Weekday (T15, L02)
    wkw, wkh = 34, 18
    x_wk, y_wk = CX - wkw // 2, 66
    wk_f = weekday_14_en(p.layer_imgs(2), wkw, wkh, sample_bg_matte(bg, x_wk, y_wk, wkw, wkh))

    # Bottom yellow-framed Day (T13, L01)
    dw, dh = 9, 23
    x_day, y_day = CX - dw, 227
    day_f = digits_14_rgba(p.layer_imgs(1), dw, dh, sample_bg_matte(bg, x_day, y_day, dw * 2, dh), fg=(240, 240, 240))

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[8], (x_wk, y_wk))
    prev = paste_colorkey(prev, day_f[6], (x_day, y_day))
    prev = paste_colorkey(prev, day_f[3], (x_day + dw, y_day))
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 195.0)

    entries = [
        {"type": 1,  "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw, "h": mh, "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw, "h": sh, "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": dw, "h": dh, "x": x_day, "y": y_day, "anim_time": 0, "frames": day_f},
        {"type": 15, "w": wkw, "h": wkh, "x": x_wk, "y": y_wk, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    return pack_face(entries, 0x00F00033, "Swiss Carbon Chrono", "Swiss_Carbon_Chrono.bin", prev)


# ==============================================================================
# 11. COBALT TACTICAL (000B5029 -> 0x00F00034)
# ==============================================================================
def build_cobalt_tactical() -> tuple[Path, Image.Image]:
    p = LewearPack("000B5029")
    bg_raw = p.img(0)
    # Bake 3 small blue subdial hands (L02, L04, L07)
    bake_subdial_hand(bg_raw, p, 2, 320.0)
    bake_subdial_hand(bg_raw, p, 4, 210.0)
    bake_subdial_hand(bg_raw, p, 7, 50.0)
    bg, sx, sy, ox, oy = fit_bg(bg_raw, "contain")

    h_img, hw, hh, hpiv = make_hand(p, 3, sy, alpha_cut=84)
    m_img, mw, mh, mpiv = make_hand(p, 5, sy, alpha_cut=84)
    s_img, sw, sh, spiv = make_hand(p, 6, sy, alpha_cut=78)

    # Top blue date box Day (T13, L01 pos=(229,113))
    dw, dh = 12, 26
    x_day, y_day = CX - dw, 63
    day_f = digits_14_rgba(p.layer_imgs(1), dw, dh, sample_bg_matte(bg, x_day, y_day, dw * 2, dh), fg=(18, 22, 28))

    prev = bg.copy()
    prev = paste_colorkey(prev, day_f[5], (x_day, y_day))
    prev = paste_colorkey(prev, day_f[12], (x_day + dw, y_day))
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 200.0)

    entries = [
        {"type": 1,  "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw, "h": mh, "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw, "h": sh, "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": dw, "h": dh, "x": x_day, "y": y_day, "anim_time": 0, "frames": day_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    return pack_face(entries, 0x00F00034, "Cobalt Tactical", "Cobalt_Tactical.bin", prev)


# ==============================================================================
# 12. LEATHER COPPER (000B5033 -> 0x00F00035)
# ==============================================================================
def build_leather_copper() -> tuple[Path, Image.Image]:
    p = LewearPack("000B5033")
    bg_raw = p.img(0)
    # Bake 2 side subdial hands (L05, L06)
    bake_subdial_hand(bg_raw, p, 5, 270.0)
    bake_subdial_hand(bg_raw, p, 6, 90.0)
    bg, sx, sy, ox, oy = fit_bg(bg_raw, "contain")

    h_img, hw, hh, hpiv = make_hand(p, 2, sy, alpha_cut=84)
    m_img, mw, mh, mpiv = make_hand(p, 3, sy, alpha_cut=84)
    s_img, sw, sh, spiv = make_hand(p, 4, sy, alpha_cut=78)

    # Top dark pill Weekday (T15, L01)
    wkw, wkh = 32, 16
    x_wk, y_wk = CX - wkw // 2, 78
    wk_f = weekday_14_en(p.layer_imgs(1), wkw, wkh, sample_bg_matte(bg, x_wk, y_wk, wkw, wkh))

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[8], (x_wk, y_wk))
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 195.0)

    entries = [
        {"type": 1,  "w": hw, "h": hh, "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw, "h": mh, "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw, "h": sh, "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 15, "w": wkw, "h": wkh, "x": x_wk, "y": y_wk, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    return pack_face(entries, 0x00F00035, "Leather Copper", "Leather_Copper.bin", prev)


# ==============================================================================
# 13. FISHY CAT (000B50FE -> 0x00F00036)
# ==============================================================================
def build_fishy_cat() -> tuple[Path, Image.Image]:
    p = LewearPack("000B50FE")
    bg, sx, sy, ox, oy = fit_bg(p.img(0), "cover")

    # Top date row: EN Weekday (T15, L02) + Month (T11) / Day (T13) using L01 digits
    wkw, wkh = 36, 18
    dw, dh = 9, 15
    y_top = 34
    x_wk = 68
    x_mon = 112
    x_slash = x_mon + dw * 2
    x_day = x_slash + 7
    matte_top = sample_bg_matte(bg, x_wk, y_top, 110, wkh)
    wk_f = weekday_14_en(p.layer_imgs(2), wkw, wkh, matte_top)
    d_imgs = p.layer_imgs(1)
    date_f = digits_14_rgba(d_imgs[:10], dw, dh, matte_top, fg=(245, 240, 232))
    slash_im = rgba_matted_colorkey(d_imgs[10], 7, dh, matte_top)
    bg = paste_colorkey(bg, slash_im, (x_slash, y_top + 1))

    # Big white HH:MM (T4/T5 + colon on BG, L03)
    tw, th = 30, 48
    cw = 16
    y_time = 62
    x_hh = CX - tw * 2 - cw // 2
    x_mm = CX + cw // 2
    t_imgs = p.layer_imgs(3)
    matte_t = sample_bg_matte(bg, x_hh, y_time, tw * 4 + cw, th)
    time_f = digits_14_rgba(t_imgs[:10], tw, th, matte_t, fg=(252, 250, 246))
    colon_im = rgba_matted_colorkey(t_imgs[10], cw, th, matte_t)
    bg = paste_colorkey(bg, colon_im, (CX - cw // 2, y_time))

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[11], (x_wk, y_top))
    prev = paste_colorkey(prev, date_f[3], (x_mon, y_top + 1))
    prev = paste_colorkey(prev, date_f[8], (x_mon + dw, y_top + 1))
    prev = paste_colorkey(prev, date_f[3], (x_day, y_top + 1))
    prev = paste_colorkey(prev, date_f[11], (x_day + dw, y_top + 1))
    prev = paste_colorkey(prev, time_f[4], (x_hh, y_time))
    prev = paste_colorkey(prev, time_f[3], (x_hh + tw, y_time))
    prev = paste_colorkey(prev, time_f[4], (x_mm, y_time))
    prev = paste_colorkey(prev, time_f[9], (x_mm + tw, y_time))

    entries = [
        {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_time, "anim_time": 0, "frames": time_f},
        {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_time, "anim_time": 0, "frames": time_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 11, "w": dw, "h": dh, "x": x_mon, "y": y_top + 1, "anim_time": 0, "frames": date_f},
        {"type": 13, "w": dw, "h": dh, "x": x_day, "y": y_top + 1, "anim_time": 0, "frames": date_f},
        {"type": 15, "w": wkw, "h": wkh, "x": x_wk, "y": y_top, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    return pack_face(entries, 0x00F00036, "Fishy Cat", "Fishy_Cat.bin", prev)


# ==============================================================================
# 14. ORANGE GOOSE (000B50E7 -> 0x00F00037)
# ==============================================================================
def build_orange_goose() -> tuple[Path, Image.Image]:
    p = LewearPack("000B50E7")
    orange = (242, 166, 52)
    bg, sx, sy, ox, oy = fit_bg(p.img(0), "cover", fill=orange)

    # Big tall white HH:MM (T4/T5 + colon on BG, L01)
    tw, th = 26, 56
    cw = 16
    y_time = 18
    x_hh = CX - tw * 2 - cw // 2
    x_mm = CX + cw // 2
    t_imgs = p.layer_imgs(1)
    matte_t = sample_bg_matte(bg, x_hh, y_time, tw * 4 + cw, th)
    time_f = digits_14_rgba(t_imgs[:10], tw, th, matte_t, fg=(255, 255, 255))
    colon_im = rgba_matted_colorkey(t_imgs[10], cw, th, matte_t)
    bg = paste_colorkey(bg, colon_im, (CX - cw // 2, y_time))

    # Bottom battery icon (T31, 5 levels) + live Batt % (T33 + T34) in dark espresso ink over white goose neck
    bw, bh = 9, 15
    ico_w, ico_h = 16, 9
    y_bot = 257
    x_ico = 96
    x_batt = 115
    x_pct = x_batt + bw * 3 + 1
    neck_matte = (244, 236, 224)
    ink_dark = (42, 30, 22)

    def _tint_dark_ck(im: Image.Image, tw: int, th: int) -> Image.Image:
        sm = im.convert("RGBA").resize((tw, th), Image.Resampling.LANCZOS)
        rb = sm.tobytes()
        out = bytearray(tw * th * 3)
        for k in range(0, len(rb), 4):
            a = rb[k + 3]
            if a < 56:
                continue
            af = a / 255.0
            r = int(ink_dark[0] * af + neck_matte[0] * (1.0 - af))
            g = int(ink_dark[1] * af + neck_matte[1] * (1.0 - af))
            b = int(ink_dark[2] * af + neck_matte[2] * (1.0 - af))
            o = (k // 4) * 3
            out[o], out[o + 1], out[o + 2] = max(16, r), max(16, g), max(16, b)
        return Image.frombytes("RGB", (tw, th), bytes(out))

    ico_imgs = p.layer_imgs(2)
    ico_5 = [_tint_dark_ck(ico_imgs[i], ico_w, ico_h) for i in (0, 2, 5, 8, 10)]
    b_imgs = p.layer_imgs(3)
    blank_b = Image.new("RGB", (bw, bh), BLACK)
    batt_f = [blank_b, blank_b, blank_b, *[_tint_dark_ck(b_imgs[i], bw, bh) for i in range(10)], blank_b]
    pct_f = _tint_dark_ck(b_imgs[10], 11, bh)

    prev = bg.copy()
    prev = paste_colorkey(prev, time_f[4], (x_hh, y_time))
    prev = paste_colorkey(prev, time_f[3], (x_hh + tw, y_time))
    prev = paste_colorkey(prev, time_f[3], (x_mm, y_time))
    prev = paste_colorkey(prev, time_f[12], (x_mm + tw, y_time))
    prev = paste_colorkey(prev, ico_5[4], (x_ico, y_bot + 3))
    for k, idx in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, batt_f[idx], (x_batt + k * bw, y_bot))
    prev = paste_colorkey(prev, pct_f, (x_pct, y_bot))

    entries = [
        {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_time, "anim_time": 0, "frames": time_f},
        {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_time, "anim_time": 0, "frames": time_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 31, "w": ico_w, "h": ico_h, "x": x_ico, "y": y_bot + 3, "anim_time": 0, "frames": ico_5},
        {"type": 33, "w": bw, "h": bh, "x": x_batt, "y": y_bot, "anim_time": 0, "frames": batt_f},
        {"type": 34, "w": 11, "h": bh, "x": x_pct, "y": y_bot, "anim_time": 0, "frames": [pct_f]},
    ]
    return pack_face(entries, 0x00F00037, "Orange Goose", "Orange_Goose.bin", prev)


def main() -> None:
    builders = [
        ("0x00F0002A", "Gunmetal Auto",       "Gunmetal Auto/Gunmetal_Auto.bin",             "Gunmetal Auto/preview.png",       build_gunmetal_auto),
        ("0x00F0002B", "Solar Rays Gold",     "Solar Rays Gold/Solar_Rays_Gold.bin",         "Solar Rays Gold/preview.png",     build_solar_rays_gold),
        ("0x00F0002C", "Cream Meridian",      "Cream Meridian/Cream_Meridian.bin",           "Cream Meridian/preview.png",      build_cream_meridian),
        ("0x00F0002D", "Hermes Noir",         "Hermes Noir/Hermes_Noir.bin",                 "Hermes Noir/preview.png",         build_hermes_noir),
        ("0x00F0002E", "Neon Aura Glass",     "Neon Aura Glass/Neon_Aura_Glass.bin",         "Neon Aura Glass/preview.png",     build_neon_aura_glass),
        ("0x00F0002F", "Steel Chrono Sport",  "Steel Chrono Sport/Steel_Chrono_Sport.bin",   "Steel Chrono Sport/preview.png",  build_steel_chrono_sport),
        ("0x00F00030", "Nike Globe",          "Nike Globe/Nike_Globe.bin",                   "Nike Globe/preview.png",          build_nike_globe),
        ("0x00F00031", "Pebble Relief",       "Pebble Relief/Pebble_Relief.bin",             "Pebble Relief/preview.png",       build_pebble_relief),
        ("0x00F00032", "Sand Classic",        "Sand Classic/Sand_Classic.bin",               "Sand Classic/preview.png",        build_sand_classic),
        ("0x00F00033", "Swiss Carbon Chrono", "Swiss Carbon Chrono/Swiss_Carbon_Chrono.bin", "Swiss Carbon Chrono/preview.png", build_swiss_carbon_chrono),
        ("0x00F00034", "Cobalt Tactical",     "Cobalt Tactical/Cobalt_Tactical.bin",         "Cobalt Tactical/preview.png",     build_cobalt_tactical),
        ("0x00F00035", "Leather Copper",      "Leather Copper/Leather_Copper.bin",           "Leather Copper/preview.png",      build_leather_copper),
        ("0x00F00036", "Fishy Cat",           "Fishy Cat/Fishy_Cat.bin",                     "Fishy Cat/preview.png",           build_fishy_cat),
        ("0x00F00037", "Orange Goose",        "Orange Goose/Orange_Goose.bin",               "Orange Goose/preview.png",        build_orange_goose),
    ]

    results = []
    for sn_hex, name, rel_bin, rel_prev, fn in builders:
        out_bin, prev = fn()
        sz_kb = out_bin.stat().st_size / 1024.0
        status = "OK" if sz_kb < 900.0 else "WARN>900KB"
        print(f"[{status:10}] {sn_hex} {name:20} -> {sz_kb:6.1f} KiB ({out_bin.name})")
        results.append((sn_hex, name, rel_bin, rel_prev, prev, sz_kb))

    # Build 7x2 visual QA sheet of all 14 compiled QCY Watch GTS previews
    cols, pad, lh = 7, 12, 24
    rows = math.ceil(len(results) / cols)
    qa = Image.new("RGB", (cols * (SCREEN_W + pad) + pad, rows * (SCREEN_H + lh + pad) + pad), (14, 15, 18))
    dr = ImageDraw.Draw(qa)
    for idx, (sn_hex, name, _, _, prev, sz_kb) in enumerate(results):
        r, c = divmod(idx, cols)
        x, y = pad + c * (SCREEN_W + pad), pad + r * (SCREEN_H + lh + pad)
        qa.paste(prev, (x, y))
        dr.text((x + 2, y + SCREEN_H + 5), f"{sn_hex[-4:]} {name[:16]} {sz_kb:.0f}K", fill=(235, 232, 224))
    qa_path = LEWEAR_DIR / "compiled_14_qa.jpg"
    qa.save(qa_path, quality=94)
    print(f"Saved visual QA sheet: {qa_path} ({qa.size})")

    # Update watchfaces/custom/catalog.json cleanly (idempotent)
    cat_path = CUSTOM_DIR / "catalog.json"
    cat = json.loads(cat_path.read_text(encoding="utf-8"))
    by_hex = {w["snNoHex"]: w for w in cat["watchfaces"]}
    for sn_hex, name, rel_bin, rel_prev, _, _ in results:
        entry = {
            "snNo": int(sn_hex, 16),
            "snNoHex": sn_hex,
            "name": name,
            "file": rel_bin,
            "preview": rel_prev,
            "builder": "watchfaces/builders/build_lewear_picks.py",
        }
        if sn_hex in by_hex:
            by_hex[sn_hex].update(entry)
        else:
            cat["watchfaces"].append(entry)
            by_hex[sn_hex] = entry
    cat["watchfaces"].sort(key=lambda w: w["snNo"])
    cat_path.write_text(json.dumps(cat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Updated catalog.json -> total {len(cat['watchfaces'])} watchfaces")


if __name__ == "__main__":
    main()
