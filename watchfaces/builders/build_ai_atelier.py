#!/usr/bin/env python3
"""SOLIS AI Atelier — 8 Original High-Taste Creative Watchfaces for QCY Watch GTS (240x280 RLE).

Builds 8 bespoke AI-artwork + precision-engineered live QCY GTS widget watchfaces (0x00F0008B..0x00F00092):
  1. Nixie Tube Studio     (glowing incandescent Nixie filaments inside 2x2 vacuum tubes)
  2. Kintsugi Obsidian     (24K gold dauphine analog hands + crimson sweep + date on kintsugi ceramic)
  3. Abyssal Jellyfish     (bioluminescent cyan-white minimal digital over deep-sea glow)
  4. Orbital Horizon       (aerospace telemetry HH:MM:SS + Steps/HR/Batt above orbital Earth sunrise)
  5. Skeleton Tourbillon   (luminous Swiss skeleton sword hands + crimson second needle over tourbillon)
  6. Isometric Cyber Desk  (late-night CRT-mint & amber terminal clock + blinking cursor over 3D diorama)
  7. Origami Crane Eclipse (Japanese editorial asymmetric stacked typography + eclipse & vermilion crane)
  8. Braun Cassette Deck   (Dieter Rams / Walkman smoked-glass VFD HH:MM:SS + emerald battery & coral accents)
"""
from __future__ import annotations

import json
import math
import struct
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(r"C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS")
BUILDERS = ROOT / "watchfaces" / "builders"
sys.path.insert(0, str(BUILDERS))

from build_cartier_santos import composite_rotated_hand
from build_pool_relax import rgba_to_colorkey_hand
from lunar_common import (
    SCREEN_W,
    SCREEN_H,
    load_font,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

ART_DIR = ROOT / "research" / "ai_atelier"
CUSTOM_DIR = ROOT / "watchfaces" / "custom"

CX, CY = 120, 140
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
DIGITS_14 = ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]
DAYS_7 = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]


def fit_cover_shifted(raw_path: Path, dx: int = 0, dy: int = 0) -> Image.Image:
    rgb = Image.open(raw_path).convert("RGB")
    sw, sh = rgb.size
    sc = max(SCREEN_W / sw, SCREEN_H / sh)
    nw, nh = int(round(sw * sc)), int(round(sh * sc))
    r = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
    ox = max(0, min(nw - SCREEN_W, (nw - SCREEN_W) // 2 - dx))
    oy = max(0, min(nh - SCREEN_H, (nh - SCREEN_H) // 2 - dy))
    return r.crop((ox, oy, ox + SCREEN_W, oy + SCREEN_H))


def sample_matte(bg: Image.Image, x: int, y: int, w: int, h: int) -> tuple[int, int, int]:
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(SCREEN_W, x + max(1, w)), min(SCREEN_H, y + max(1, h))
    return bg.crop((x0, y0, x1, y1)).resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))


def safe_rgb(r: int, g: int, b: int) -> tuple[int, int, int]:
    if (r >> 3) == 0 and (g >> 2) == 0 and (b >> 3) == 0:
        return (16, 16, 20)
    return (r, g, b)


def render_glow_digit(
    ch: str,
    tw: int,
    th: int,
    font_name: str,
    fsz: int,
    core_rgb: tuple[int, int, int],
    glow_rgb: tuple[int, int, int],
    matte_rgb: tuple[int, int, int],
    glow_r: float = 4.0,
    axes: list[int] | None = None,
) -> Image.Image:
    """Render an incandescent / luminous colorkey sprite with warm bloom halo (zero RGB565 black holes)."""
    S = 2
    cw, ch0 = tw * S, th * S
    fnt = load_font(font_name, fsz * S, axes=axes) if axes else load_font(font_name, fsz * S)
    # 1. Soft bloom layer
    glow_layer = Image.new("RGBA", (cw, ch0), (0, 0, 0, 0))
    dg = ImageDraw.Draw(glow_layer)
    bb = dg.textbbox((0, 0), ch, font=fnt)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    tx, ty = (cw - bw) // 2 - bb[0], (ch0 - bh) // 2 - bb[1]
    dg.text((tx, ty), ch, font=fnt, fill=glow_rgb + (235,), stroke_width=3, stroke_fill=glow_rgb + (200,))
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=glow_r * S))
    # 2. Bright filament core on top
    core_layer = Image.new("RGBA", (cw, ch0), (0, 0, 0, 0))
    dc = ImageDraw.Draw(core_layer)
    dc.text((tx, ty), ch, font=fnt, fill=core_rgb + (255,), stroke_width=1, stroke_fill=glow_rgb + (255,))
    comp = Image.alpha_composite(glow_layer, core_layer).resize((tw, th), Image.Resampling.LANCZOS)

    raw = comp.tobytes()
    out = bytearray(tw * th * 3)
    mr, mg, mb = matte_rgb
    for i in range(0, len(raw), 4):
        a = raw[i + 3]
        if a >= 42:
            af = a / 255.0
            r = int(raw[i] * af + mr * (1.0 - af))
            g = int(raw[i + 1] * af + mg * (1.0 - af))
            b = int(raw[i + 2] * af + mb * (1.0 - af))
            r, g, b = safe_rgb(r, g, b)
            o = (i // 4) * 3
            out[o], out[o + 1], out[o + 2] = r, g, b
    return Image.frombytes("RGB", (tw, th), bytes(out))


def make_digits_14(
    tw: int,
    th: int,
    font_name: str,
    fsz: int,
    fg: tuple[int, int, int],
    matte: tuple[int, int, int],
    axes: list[int] | None = None,
) -> list[Image.Image]:
    return [render_colorkey_text_frame(c, tw, th, font_name, fsz, fg, matte, axes=axes) for c in DIGITS_14]


def make_weekdays_14(
    tw: int,
    th: int,
    font_name: str,
    fsz: int,
    fg: tuple[int, int, int],
    matte: tuple[int, int, int],
    axes: list[int] | None = None,
) -> list[Image.Image]:
    out = [render_colorkey_text_frame(d, tw, th, font_name, fsz, fg, matte, axes=axes) for d in DAYS_7]
    return out * 2


def draw_dauphine_hand(
    length_up: int,
    tail_down: int,
    half_w: int,
    left_rgb: tuple[int, int, int],
    right_rgb: tuple[int, int, int],
    outline_rgb: tuple[int, int, int],
    lume_rgb: tuple[int, int, int] | None = None,
) -> tuple[Image.Image, int, int, int]:
    """Render razor-sharp faceted Dauphine or Sword analog hand at 4x SSAA -> QCY GTS colorkey sprite."""
    S = 4
    w = max(8, (half_w + 3) * 2)
    h = length_up + tail_down + 6
    piv_y = length_up + 3
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    cx = (w * S) // 2
    py = piv_y * S
    tip_y = 3 * S
    bot_y = (piv_y + tail_down) * S
    hw = half_w * S
    mid_y = py - int((length_up * S) * 0.14)

    # Full silhouette outline
    poly_full = [(cx, tip_y), (cx + hw, mid_y), (cx + max(2, hw // 2), bot_y), (cx - max(2, hw // 2), bot_y), (cx - hw, mid_y)]
    dr.polygon(poly_full, fill=outline_rgb + (255,))

    # Left bevel facet & right bevel facet (luxury 3D light split)
    in_hw = max(2, hw - 2 * S)
    poly_l = [(cx, tip_y + 2 * S), (cx, bot_y - S), (cx - max(2, in_hw // 2), bot_y - S), (cx - in_hw, mid_y)]
    poly_r = [(cx, tip_y + 2 * S), (cx + in_hw, mid_y), (cx + max(2, in_hw // 2), bot_y - S), (cx, bot_y - S)]
    dr.polygon(poly_l, fill=left_rgb + (255,))
    dr.polygon(poly_r, fill=right_rgb + (255,))

    if lume_rgb is not None:
        lw = max(2, int(hw * 0.34))
        dr.polygon(
            [(cx, tip_y + int(length_up * S * 0.18)), (cx + lw, mid_y - 3 * S), (cx, mid_y - 2 * S), (cx - lw, mid_y - 3 * S)],
            fill=lume_rgb + (255,),
        )

    # Center hub cap
    r_hub = max(4, half_w - 1) * S
    dr.ellipse([(cx - r_hub, py - r_hub), (cx + r_hub, py + r_hub)], fill=outline_rgb + (255,))
    r_in = max(2, r_hub - 2 * S)
    dr.ellipse([(cx - r_in, py - r_in), (cx + r_in, py + r_in)], fill=left_rgb + (255,))

    hand_rgb = rgba_to_colorkey_hand(im, w, h, alpha_cut=85)
    return hand_rgb, w, h, piv_y


def draw_needle_second_hand(
    length_up: int,
    tail_down: int,
    needle_rgb: tuple[int, int, int],
    cap_rgb: tuple[int, int, int],
) -> tuple[Image.Image, int, int, int]:
    S = 4
    w = 12
    h = length_up + tail_down + 6
    piv_y = length_up + 3
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    cx = (w * S) // 2
    py = piv_y * S
    dr.rectangle([(cx - 4, 3 * S), (cx + 4, (piv_y + tail_down) * S)], fill=needle_rgb + (255,))
    # Counterweight teardrop at tail
    dr.ellipse([(cx - 9, (piv_y + tail_down - 6) * S), (cx + 9, (piv_y + tail_down) * S)], fill=needle_rgb + (255,))
    # Center pinion cap
    dr.ellipse([(cx - 14, py - 14), (cx + 14, py + 14)], fill=needle_rgb + (255,))
    dr.ellipse([(cx - 7, py - 7), (cx + 7, py + 7)], fill=cap_rgb + (255,))
    hand_rgb = rgba_to_colorkey_hand(im, w, h, alpha_cut=80)
    return hand_rgb, w, h, piv_y


def pack_save(entries_meta: list[dict], sn_no: int, name: str, prev: Image.Image) -> dict:
    out_dir = CUSTOM_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)
    bin_name = name.replace(" ", "_") + ".bin"
    out_bin = out_dir / bin_name
    out_prev = out_dir / "preview.png"
    entries_sorted = sorted(entries_meta, key=lambda e: e["type"])
    pack_and_compress_watchface(entries_sorted, sn_no, out_bin, prev, out_prev)
    # Full binary integrity check right after save
    data = out_bin.read_bytes()
    sn_h, pay_sz, crc_h, w, h, st, has_bg, is_val, cm = struct.unpack_from("<IIIHHBBBB", data, 0)
    assert sn_h == sn_no and pay_sz == len(data) - 24 and crc_h == (zlib.crc32(data[24:]) & 0xFFFFFFFF)
    assert (w, h) == (240, 280) and cm == 2 and len(data) <= 850 * 1024
    return {
        "snNo": sn_no,
        "snNoHex": f"0x{sn_no:08X}",
        "name": name,
        "file": f"{name}/{bin_name}",
        "preview": f"{name}/preview.png",
        "builder": "watchfaces/builders/build_ai_atelier.py",
        "size_kb": round(len(data) / 1024, 1),
    }


# ==============================================================================
# 1. NIXIE TUBE STUDIO (0x00F0008B)
# ==============================================================================
def build_01_nixie(sn_no: int) -> dict:
    bg = Image.open(ART_DIR / "01_nixie_tube_240x280.png").convert("RGB")
    # Measured glass centers: left tube cx=84, right tube cx=156 -> delta=72px!
    # Placing Type 4 / Type 5 at x=48 with dw=72 puts digit 0 centered at 48+36=84 and digit 1 at 120+36=156!
    dw, dh = 72, 62
    x_t, y_hh, y_mm = 48, 49, 165
    nixie_matte = (24, 14, 10)
    nixie_f = [
        render_glow_digit(
            c, dw, dh, "bahnschrift.ttf", 52,
            core_rgb=(255, 224, 138), glow_rgb=(255, 96, 18), matte_rgb=nixie_matte,
            glow_r=3.6, axes=[350, 88],
        )
        for c in DIGITS_14
    ]
    # Tiny warm amber weekday + day badge centered cleanly on the bottom aluminum plinth (y=254)
    wk_f = make_weekdays_14(34, 14, "bahnschrift.ttf", 12, (240, 152, 68), (18, 18, 22), axes=[600, 95])
    dm_f = make_digits_14(9, 14, "bahnschrift.ttf", 12, (240, 152, 68), (18, 18, 22), axes=[600, 95])
    sl = render_colorkey_text_frame("/", 7, 14, "bahnschrift.ttf", 12, (195, 118, 52), (18, 18, 22), axes=[600, 95])
    bg = paste_colorkey(bg, sl, (130, 255))

    prev = bg.copy()
    prev = paste_colorkey(prev, nixie_f[4], (x_t, y_hh))        # 1
    prev = paste_colorkey(prev, nixie_f[3], (x_t + dw, y_hh))   # 0
    prev = paste_colorkey(prev, nixie_f[3], (x_t, y_mm))        # 0
    prev = paste_colorkey(prev, nixie_f[12], (x_t + dw, y_mm))  # 9
    prev = paste_colorkey(prev, wk_f[11], (70, 255))
    prev = paste_colorkey(prev, dm_f[3], (110, 255))
    prev = paste_colorkey(prev, dm_f[8], (119, 255))
    prev = paste_colorkey(prev, dm_f[3], (138, 255))
    prev = paste_colorkey(prev, dm_f[11], (147, 255))

    entries = [
        {"type": 4,  "w": dw, "h": dh, "x": x_t, "y": y_hh, "anim_time": 0, "frames": nixie_f},
        {"type": 5,  "w": dw, "h": dh, "x": x_t, "y": y_mm, "anim_time": 0, "frames": nixie_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 11, "w": 9, "h": 14, "x": 110, "y": 255, "anim_time": 0, "frames": dm_f},
        {"type": 13, "w": 9, "h": 14, "x": 138, "y": 255, "anim_time": 0, "frames": dm_f},
        {"type": 15, "w": 34, "h": 14, "x": 70, "y": 255, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    return pack_save(entries, sn_no, "Nixie Tube Studio", prev)


# ==============================================================================
# 2. KINTSUGI OBSIDIAN (0x00F0008C)
# ==============================================================================
def build_02_kintsugi(sn_no: int) -> dict:
    # Shift +3 right, +8 down so the golden pinion lands dead-center at (120, 140)!
    bg = fit_cover_shifted(ART_DIR / "02_kintsugi_obsidian_raw.png", dx=3, dy=8)
    # Minimal recessed date box at 6 o'clock (y=194)
    dr = ImageDraw.Draw(bg)
    dr.rounded_rectangle([(96, 192), (144, 212)], radius=4, fill=(14, 14, 16), outline=(182, 142, 68), width=1)
    wk_f = make_weekdays_14(24, 14, "bahnschrift.ttf", 10, (232, 194, 112), (14, 14, 16), axes=[650, 90])
    dd_f = make_digits_14(8, 14, "bahnschrift.ttf", 11, (246, 224, 162), (14, 14, 16), axes=[700, 95])

    hr_h, hr_w, hr_hh, hr_piv = draw_dauphine_hand(62, 14, 6, (252, 226, 154), (176, 130, 52), (24, 20, 14))
    mn_h, mn_w, mn_hh, mn_piv = draw_dauphine_hand(88, 18, 5, (255, 234, 170), (186, 140, 60), (24, 20, 14))
    sc_h, sc_w, sc_hh, sc_piv = draw_needle_second_hand(96, 22, (214, 52, 42), (244, 204, 112))

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[11], (99, 195))
    prev = paste_colorkey(prev, dd_f[3], (125, 195))
    prev = paste_colorkey(prev, dd_f[11], (133, 195))
    prev = composite_rotated_hand(prev, hr_h, hr_piv, 305.0)
    prev = composite_rotated_hand(prev, mn_h, mn_piv, 58.0)
    prev = composite_rotated_hand(prev, sc_h, sc_piv, 198.0)

    entries = [
        {"type": 1,  "w": hr_w, "h": hr_hh, "x": CX, "y": CY, "pivot_y": hr_piv, "anim_time": 0, "frames": [hr_h]},
        {"type": 2,  "w": mn_w, "h": mn_hh, "x": CX, "y": CY, "pivot_y": mn_piv, "anim_time": 0, "frames": [mn_h]},
        {"type": 3,  "w": sc_w, "h": sc_hh, "x": CX, "y": CY, "pivot_y": sc_piv, "anim_time": 0, "frames": [sc_h]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": 8, "h": 14, "x": 125, "y": 195, "anim_time": 0, "frames": dd_f},
        {"type": 15, "w": 24, "h": 14, "x": 99, "y": 195, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    return pack_save(entries, sn_no, "Kintsugi Obsidian", prev)


# ==============================================================================
# 3. ABYSSAL JELLYFISH (0x00F0008D)
# ==============================================================================
def build_03_abyssal(sn_no: int) -> dict:
    bg = Image.open(ART_DIR / "03_abyssal_jelly_240x280.png").convert("RGB")
    tw, th, cw = 38, 60, 14
    x_hh = CX - tw * 2 - cw // 2
    x_mm = CX + cw // 2
    y_t = 44
    mt = sample_matte(bg, x_hh, y_t, tw * 4 + cw, th)
    time_f = [
        render_glow_digit(
            c, tw, th, "bahnschrift.ttf", 56,
            core_rgb=(235, 252, 255), glow_rgb=(36, 212, 248), matte_rgb=mt,
            glow_r=2.8, axes=[350, 92],
        )
        for c in DIGITS_14
    ]
    col_im = render_glow_digit(":", cw, th, "bahnschrift.ttf", 48, (140, 238, 255), (28, 180, 235), mt, glow_r=2.5, axes=[400, 92])
    bg = paste_colorkey(bg, col_im, (CX - cw // 2, y_t))

    y_dt = 22
    mt_dt = sample_matte(bg, 68, y_dt, 104, 16)
    wk_f = make_weekdays_14(34, 16, "bahnschrift.ttf", 13, (128, 224, 246), mt_dt, axes=[600, 95])
    dm_f = make_digits_14(9, 16, "bahnschrift.ttf", 13, (186, 242, 255), mt_dt, axes=[600, 95])
    sl = render_colorkey_text_frame("/", 8, 16, "bahnschrift.ttf", 13, (90, 180, 210), mt_dt, axes=[600, 95])
    bg = paste_colorkey(bg, sl, (128, y_dt))

    # Subtle bottom-right/top-center bioluminescent battery bar at y=112
    bf_f = make_digits_14(8, 14, "bahnschrift.ttf", 12, (122, 214, 236), sample_matte(bg, 102, 112, 40, 14), axes=[600, 95])
    pct = render_colorkey_text_frame("%", 10, 14, "bahnschrift.ttf", 11, (122, 214, 236), sample_matte(bg, 128, 112, 12, 14), axes=[600, 95])

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[11], (68, y_dt))
    prev = paste_colorkey(prev, dm_f[3], (108, y_dt))
    prev = paste_colorkey(prev, dm_f[8], (117, y_dt))
    prev = paste_colorkey(prev, dm_f[3], (136, y_dt))
    prev = paste_colorkey(prev, dm_f[11], (145, y_dt))
    prev = paste_colorkey(prev, time_f[4], (x_hh, y_t))
    prev = paste_colorkey(prev, time_f[3], (x_hh + tw, y_t))
    prev = paste_colorkey(prev, time_f[3], (x_mm, y_t))
    prev = paste_colorkey(prev, time_f[12], (x_mm + tw, y_t))
    for k, di in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, bf_f[di], (102 + k * 8, 112))
    prev = paste_colorkey(prev, pct, (127, 112))

    entries = [
        {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_t, "anim_time": 0, "frames": time_f},
        {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_t, "anim_time": 0, "frames": time_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 11, "w": 9, "h": 16, "x": 108, "y": y_dt, "anim_time": 0, "frames": dm_f},
        {"type": 13, "w": 9, "h": 16, "x": 136, "y": y_dt, "anim_time": 0, "frames": dm_f},
        {"type": 15, "w": 34, "h": 16, "x": 68, "y": y_dt, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 33, "w": 8, "h": 14, "x": 102, "y": 112, "anim_time": 0, "frames": bf_f},
        {"type": 34, "w": 10, "h": 14, "x": 127, "y": 112, "anim_time": 0, "frames": [pct]},
    ]
    return pack_save(entries, sn_no, "Abyssal Jellyfish", prev)


# ==============================================================================
# 4. ORBITAL HORIZON (0x00F0008E)
# ==============================================================================
def build_04_orbital(sn_no: int) -> dict:
    bg = Image.open(ART_DIR / "04_orbital_horizon_240x280.png").convert("RGB")
    dr = ImageDraw.Draw(bg)
    # Sleek ultra-thin mission telemetry divider line in black space
    dr.line([(26, 114), (214, 114)], fill=(48, 72, 108), width=1)
    lbl_fnt = load_font("bahnschrift.ttf", 9, axes=[600, 95])
    dr.text((54, 122), "STEPS", font=lbl_fnt, fill=(102, 154, 214), anchor="mt")
    dr.text((124, 122), "BPM", font=lbl_fnt, fill=(244, 134, 92), anchor="mt")
    dr.text((186, 122), "PWR", font=lbl_fnt, fill=(120, 210, 175), anchor="mt")

    # Main HH:MM + live ticking SS in warm sunrise-amber!
    tw, th, cw = 34, 54, 12
    x_hh = 24
    x_mm = x_hh + tw * 2 + cw
    y_t = 48
    t_f = make_digits_14(tw, th, "bahnschrift.ttf", 52, (246, 250, 255), BLACK, axes=[700, 92])
    s_f = make_digits_14(16, 26, "bahnschrift.ttf", 24, (255, 178, 74), BLACK, axes=[650, 95])
    col_im = render_colorkey_text_frame(":", cw, th, "bahnschrift.ttf", 44, (120, 176, 236), BLACK, axes=[700, 92])
    bg = paste_colorkey(bg, col_im, (x_hh + tw * 2, y_t - 2))

    # Top date strip: THU · 05/08
    wk_f = make_weekdays_14(34, 15, "bahnschrift.ttf", 13, (144, 192, 246), BLACK, axes=[650, 95])
    dm_f = make_digits_14(9, 15, "bahnschrift.ttf", 13, (232, 240, 250), BLACK, axes=[650, 95])
    sl = render_colorkey_text_frame("/", 7, 15, "bahnschrift.ttf", 13, (108, 148, 198), BLACK, axes=[650, 95])
    bg = paste_colorkey(bg, sl, (86, 24))

    # Telemetry row (y=135)
    st_f = make_digits_14(9, 15, "bahnschrift.ttf", 13, (236, 244, 252), BLACK, axes=[650, 95])
    hr_f = make_digits_14(9, 15, "bahnschrift.ttf", 13, (255, 196, 168), BLACK, axes=[650, 95])
    bt_f = make_digits_14(8, 15, "bahnschrift.ttf", 13, (176, 242, 212), BLACK, axes=[650, 95])
    pct = render_colorkey_text_frame("%", 10, 15, "bahnschrift.ttf", 11, (176, 242, 212), BLACK, axes=[650, 95])
    trig = [Image.new("RGB", (2, 2), BLACK), Image.new("RGB", (2, 2), BLACK)]

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[11], (26, 24))
    prev = paste_colorkey(prev, dm_f[3], (66, 24))
    prev = paste_colorkey(prev, dm_f[8], (75, 24))
    prev = paste_colorkey(prev, dm_f[3], (94, 24))
    prev = paste_colorkey(prev, dm_f[11], (103, 24))
    prev = paste_colorkey(prev, t_f[4], (x_hh, y_t))
    prev = paste_colorkey(prev, t_f[3], (x_hh + tw, y_t))
    prev = paste_colorkey(prev, t_f[3], (x_mm, y_t))
    prev = paste_colorkey(prev, t_f[12], (x_mm + tw, y_t))
    prev = paste_colorkey(prev, s_f[6], (182, 72))
    prev = paste_colorkey(prev, s_f[9], (198, 72))
    for k, di in enumerate([4, 3, 7, 8, 5]):
        prev = paste_colorkey(prev, st_f[di], (32 + k * 9, 135))
    for k, di in enumerate([10, 5]):
        prev = paste_colorkey(prev, hr_f[di], (115 + k * 9, 135))
    for k, di in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, bt_f[di], (168 + k * 8, 135))
    prev = paste_colorkey(prev, pct, (193, 135))

    entries = [
        {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_t, "anim_time": 0, "frames": t_f},
        {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_t, "anim_time": 0, "frames": t_f},
        {"type": 6,  "w": 16, "h": 26, "x": 182, "y": 72, "anim_time": 0, "frames": s_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 11, "w": 9, "h": 15, "x": 66, "y": 24, "anim_time": 0, "frames": dm_f},
        {"type": 13, "w": 9, "h": 15, "x": 94, "y": 24, "anim_time": 0, "frames": dm_f},
        {"type": 15, "w": 34, "h": 15, "x": 26, "y": 24, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 19, "w": 9, "h": 15, "x": 111, "y": 135, "anim_time": 0, "frames": hr_f},
        {"type": 25, "w": 9, "h": 15, "x": 32, "y": 135, "anim_time": 0, "frames": st_f},
        {"type": 29, "w": 2, "h": 2, "x": 0, "y": 0, "anim_time": 500, "frames": trig},
        {"type": 33, "w": 8, "h": 15, "x": 168, "y": 135, "anim_time": 0, "frames": bt_f},
        {"type": 34, "w": 10, "h": 15, "x": 193, "y": 135, "anim_time": 0, "frames": [pct]},
    ]
    return pack_save(entries, sn_no, "Orbital Horizon", prev)


# ==============================================================================
# 5. SKELETON TOURBILLON (0x00F0008F)
# ==============================================================================
def build_05_tourbillon(sn_no: int) -> dict:
    bg = Image.open(ART_DIR / "05_skeleton_tourbillon_240x280.png").convert("RGB")
    # High-contrast platinum sword hands with glowing mint-white Super-LumiNova cores + dark outline!
    hr_h, hr_w, hr_hh, hr_piv = draw_dauphine_hand(60, 14, 7, (238, 242, 248), (156, 166, 180), (14, 16, 20), lume_rgb=(210, 255, 232))
    mn_h, mn_w, mn_hh, mn_piv = draw_dauphine_hand(88, 18, 6, (244, 248, 252), (168, 176, 190), (14, 16, 20), lume_rgb=(210, 255, 232))
    sc_h, sc_w, sc_hh, sc_piv = draw_needle_second_hand(96, 24, (238, 48, 42), (242, 244, 248))

    prev = bg.copy()
    prev = composite_rotated_hand(prev, hr_h, hr_piv, 304.0)
    prev = composite_rotated_hand(prev, mn_h, mn_piv, 62.0)
    prev = composite_rotated_hand(prev, sc_h, sc_piv, 202.0)

    entries = [
        {"type": 1,  "w": hr_w, "h": hr_hh, "x": CX, "y": CY, "pivot_y": hr_piv, "anim_time": 0, "frames": [hr_h]},
        {"type": 2,  "w": mn_w, "h": mn_hh, "x": CX, "y": CY, "pivot_y": mn_piv, "anim_time": 0, "frames": [mn_h]},
        {"type": 3,  "w": sc_w, "h": sc_hh, "x": CX, "y": CY, "pivot_y": sc_piv, "anim_time": 0, "frames": [sc_h]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    return pack_save(entries, sn_no, "Skeleton Tourbillon", prev)


# ==============================================================================
# 6. ISOMETRIC CYBER DESK (0x00F00090)
# ==============================================================================
def build_06_isodesk(sn_no: int) -> dict:
    bg = Image.open(ART_DIR / "06_isometric_desk_240x280.png").convert("RGB")
    dr = ImageDraw.Draw(bg)
    # Cozy terminal prompt prefix ">" in CRT mint
    pf = load_font("consolab.ttf", 14)
    dr.text((40, 26), ">", font=pf, fill=(116, 246, 178))

    tw, th, cw = 34, 52, 12
    x_hh = CX - tw * 2 - cw // 2 - 4
    x_mm = x_hh + tw * 2 + cw
    y_t = 48
    t_f = make_digits_14(tw, th, "consolab.ttf", 52, (255, 224, 162), BLACK)
    col_im = render_colorkey_text_frame(":", cw, th, "consolab.ttf", 46, (116, 246, 178), BLACK)
    bg = paste_colorkey(bg, col_im, (x_hh + tw * 2, y_t - 2))

    # Blinking CRT mint underscore cursor right after MM (Type 29!)
    cur_on = Image.new("RGB", (10, 14), BLACK)
    ImageDraw.Draw(cur_on).rectangle([(1, 10), (8, 13)], fill=(116, 246, 178))
    cur_off = Image.new("RGB", (10, 14), BLACK)

    wk_f = make_weekdays_14(32, 15, "consolab.ttf", 13, (116, 246, 178), BLACK)
    dm_f = make_digits_14(9, 15, "consolab.ttf", 13, (226, 232, 228), BLACK)
    dash = render_colorkey_text_frame("-", 7, 15, "consolab.ttf", 13, (116, 246, 178), BLACK)
    bg = paste_colorkey(bg, dash, (116, 26))

    # Bottom-of-sky micro status strip: PWR % + STEPS
    st_f = make_digits_14(8, 13, "consolab.ttf", 12, (162, 238, 196), BLACK)
    bt_f = make_digits_14(8, 13, "consolab.ttf", 12, (248, 186, 102), BLACK)
    pct = render_colorkey_text_frame("%", 9, 13, "consolab.ttf", 11, (248, 186, 102), BLACK)
    sf = load_font("consolab.ttf", 11)
    dr2 = ImageDraw.Draw(bg)
    dr2.text((38, 112), "STP:", font=sf, fill=(96, 186, 140))
    dr2.text((138, 112), "BAT:", font=sf, fill=(214, 150, 74))

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[11], (56, 26))
    prev = paste_colorkey(prev, dm_f[3], (96, 26))
    prev = paste_colorkey(prev, dm_f[8], (105, 26))
    prev = paste_colorkey(prev, dm_f[3], (125, 26))
    prev = paste_colorkey(prev, dm_f[11], (134, 26))
    prev = paste_colorkey(prev, t_f[4], (x_hh, y_t))
    prev = paste_colorkey(prev, t_f[3], (x_hh + tw, y_t))
    prev = paste_colorkey(prev, t_f[3], (x_mm, y_t))
    prev = paste_colorkey(prev, t_f[12], (x_mm + tw, y_t))
    prev = paste_colorkey(prev, cur_on, (x_mm + tw * 2 + 2, y_t + 34))
    for k, di in enumerate([4, 3, 7, 8, 5]):
        prev = paste_colorkey(prev, st_f[di], (68 + k * 8, 111))
    for k, di in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, bt_f[di], (166 + k * 8, 111))
    prev = paste_colorkey(prev, pct, (191, 111))

    entries = [
        {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_t, "anim_time": 0, "frames": t_f},
        {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_t, "anim_time": 0, "frames": t_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 11, "w": 9, "h": 15, "x": 96, "y": 26, "anim_time": 0, "frames": dm_f},
        {"type": 13, "w": 9, "h": 15, "x": 125, "y": 26, "anim_time": 0, "frames": dm_f},
        {"type": 15, "w": 32, "h": 15, "x": 56, "y": 26, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 25, "w": 8, "h": 13, "x": 68, "y": 111, "anim_time": 0, "frames": st_f},
        {"type": 29, "w": 10, "h": 14, "x": x_mm + tw * 2 + 2, "y": y_t + 34, "anim_time": 500, "frames": [cur_on, cur_off]},
        {"type": 33, "w": 8, "h": 13, "x": 166, "y": 111, "anim_time": 0, "frames": bt_f},
        {"type": 34, "w": 9, "h": 13, "x": 191, "y": 111, "anim_time": 0, "frames": [pct]},
    ]
    return pack_save(entries, sn_no, "Isometric Cyber Desk", prev)


# ==============================================================================
# 7. ORIGAMI CRANE ECLIPSE (0x00F00091)
# ==============================================================================
def build_07_origami(sn_no: int) -> dict:
    bg = Image.open(ART_DIR / "07_origami_eclipse_240x280.png").convert("RGB")
    # Editorial asymmetric stacked serif/grotesk HH + vermilion MM on the pure black upper-left canvas!
    dw, dh = 42, 56
    x_t = 22
    y_hh, y_mm = 26, 84
    hh_f = make_digits_14(dw, dh, "georgiab.ttf", 52, (248, 244, 236), BLACK)
    mm_f = make_digits_14(dw, dh, "georgiab.ttf", 52, (224, 72, 48), BLACK)

    # Subtle vertical editorial hairline + THU 08 below MM
    dr = ImageDraw.Draw(bg)
    dr.line([(26, 146), (102, 146)], fill=(180, 62, 44), width=1)
    wk_f = make_weekdays_14(34, 15, "bahnschrift.ttf", 12, (218, 212, 202), BLACK, axes=[600, 95])
    dd_f = make_digits_14(9, 15, "bahnschrift.ttf", 12, (246, 240, 230), BLACK, axes=[650, 95])

    prev = bg.copy()
    prev = paste_colorkey(prev, hh_f[4], (x_t, y_hh))
    prev = paste_colorkey(prev, hh_f[3], (x_t + dw, y_hh))
    prev = paste_colorkey(prev, mm_f[3], (x_t, y_mm))
    prev = paste_colorkey(prev, mm_f[12], (x_t + dw, y_mm))
    prev = paste_colorkey(prev, wk_f[11], (26, 152))
    prev = paste_colorkey(prev, dd_f[3], (66, 152))
    prev = paste_colorkey(prev, dd_f[11], (75, 152))

    entries = [
        {"type": 4,  "w": dw, "h": dh, "x": x_t, "y": y_hh, "anim_time": 0, "frames": hh_f},
        {"type": 5,  "w": dw, "h": dh, "x": x_t, "y": y_mm, "anim_time": 0, "frames": mm_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": 9, "h": 15, "x": 66, "y": 152, "anim_time": 0, "frames": dd_f},
        {"type": 15, "w": 34, "h": 15, "x": 26, "y": 152, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    return pack_save(entries, sn_no, "Origami Crane Eclipse", prev)


# ==============================================================================
# 8. BRAUN CASSETTE DECK (0x00F00092)
# ==============================================================================
def build_08_braun(sn_no: int) -> dict:
    bg = Image.open(ART_DIR / "08_braun_cassette_240x280.png").convert("RGB")
    # Smoked glass bay is cleanly x=24..214, y=14..104!
    glass_mt = sample_matte(bg, 60, 40, 120, 50)
    dr = ImageDraw.Draw(bg)
    # Subtle Dieter Rams micro-hairline inside smoked glass
    dr.line([(32, 41), (208, 41)], fill=(42, 46, 52), width=1)
    # Tiny glowing coral REC dot + emerald PWR dot matching physical switches!
    dr.ellipse([(32, 25), (37, 30)], fill=(255, 92, 44))

    # Top bar inside smoked glass (y=20): THU 05-08 + emerald 100%
    wk_f = make_weekdays_14(32, 15, "bahnschrift.ttf", 12, (230, 234, 240), glass_mt, axes=[650, 95])
    dm_f = make_digits_14(8, 15, "bahnschrift.ttf", 12, (200, 206, 214), glass_mt, axes=[650, 95])
    dash = render_colorkey_text_frame("-", 6, 15, "bahnschrift.ttf", 12, (130, 138, 148), glass_mt, axes=[650, 95])
    bg = paste_colorkey(bg, dash, (96, 20))

    bt_f = make_digits_14(8, 15, "bahnschrift.ttf", 12, (74, 224, 146), glass_mt, axes=[650, 95])
    pct = render_colorkey_text_frame("%", 9, 15, "bahnschrift.ttf", 11, (74, 224, 146), glass_mt, axes=[650, 95])

    # Main VFD glowing coral-orange HH:MM + frosted-white ticking SS inside smoked glass (y=48..96)
    tw, th, cw = 30, 48, 10
    x_hh = 32
    x_mm = x_hh + tw * 2 + cw
    y_t = 48
    t_f = [
        render_glow_digit(
            c, tw, th, "bahnschrift.ttf", 46,
            core_rgb=(255, 198, 148), glow_rgb=(255, 86, 36), matte_rgb=glass_mt,
            glow_r=2.0, axes=[700, 92],
        )
        for c in DIGITS_14
    ]
    col_im = render_glow_digit(":", cw, th, "bahnschrift.ttf", 40, (255, 176, 120), (255, 86, 36), glass_mt, glow_r=1.8, axes=[700, 92])
    bg = paste_colorkey(bg, col_im, (x_hh + tw * 2, y_t - 2))
    s_f = make_digits_14(15, 24, "bahnschrift.ttf", 22, (238, 242, 246), glass_mt, axes=[650, 95])
    trig = [Image.new("RGB", (2, 2), BLACK), Image.new("RGB", (2, 2), BLACK)]

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[11], (42, 20))
    prev = paste_colorkey(prev, dm_f[3], (78, 20))
    prev = paste_colorkey(prev, dm_f[8], (86, 20))
    prev = paste_colorkey(prev, dm_f[3], (104, 20))
    prev = paste_colorkey(prev, dm_f[11], (112, 20))
    for k, di in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, bt_f[di], (173 + k * 8, 20))
    prev = paste_colorkey(prev, pct, (198, 20))
    prev = paste_colorkey(prev, t_f[4], (x_hh, y_t))
    prev = paste_colorkey(prev, t_f[3], (x_hh + tw, y_t))
    prev = paste_colorkey(prev, t_f[3], (x_mm, y_t))
    prev = paste_colorkey(prev, t_f[12], (x_mm + tw, y_t))
    prev = paste_colorkey(prev, s_f[6], (174, 68))
    prev = paste_colorkey(prev, s_f[9], (189, 68))

    entries = [
        {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_t, "anim_time": 0, "frames": t_f},
        {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_t, "anim_time": 0, "frames": t_f},
        {"type": 6,  "w": 15, "h": 24, "x": 174, "y": 68, "anim_time": 0, "frames": s_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 11, "w": 8, "h": 15, "x": 78, "y": 20, "anim_time": 0, "frames": dm_f},
        {"type": 13, "w": 8, "h": 15, "x": 104, "y": 20, "anim_time": 0, "frames": dm_f},
        {"type": 15, "w": 32, "h": 15, "x": 42, "y": 20, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 29, "w": 2, "h": 2, "x": 0, "y": 0, "anim_time": 500, "frames": trig},
        {"type": 33, "w": 8, "h": 15, "x": 173, "y": 20, "anim_time": 0, "frames": bt_f},
        {"type": 34, "w": 9, "h": 15, "x": 198, "y": 20, "anim_time": 0, "frames": [pct]},
    ]
    return pack_save(entries, sn_no, "Braun Cassette Deck", prev)


def main():
    builders = [
        build_01_nixie,
        build_02_kintsugi,
        build_03_abyssal,
        build_04_orbital,
        build_05_tourbillon,
        build_06_isodesk,
        build_07_origami,
        build_08_braun,
    ]
    sn = 0x00F0008B
    results = []
    for fn in builders:
        r = fn(sn)
        results.append(r)
        print(f"  OK {r['snNoHex']} {r['name']:24s} ({r['size_kb']:5.1f} KB)", flush=True)
        sn += 1

    (ART_DIR / "compiled_ai_8.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    # Render crisp 4x2 QA presentation sheet!
    cols, cw, ch = 4, 260, 316
    sh = Image.new("RGB", (cols * cw + 16, 2 * ch + 16), (11, 12, 16))
    dr = ImageDraw.Draw(sh)
    f_name = load_font("bahnschrift.ttf", 14, axes=[650, 95])
    f_meta = load_font("consola.ttf", 11)
    for idx, r in enumerate(results):
        rr, cc = divmod(idx, cols)
        x0, y0 = 8 + cc * cw, 8 + rr * ch
        dr.rounded_rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + ch - 2], radius=12, fill=(20, 22, 29), outline=(56, 62, 78))
        im = Image.open(CUSTOM_DIR / r["preview"]).convert("RGB")
        # Rounded watch screen mask for gallery-grade preview
        mask = Image.new("L", (240, 280), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, 239, 279], radius=34, fill=255)
        sh.paste(im, (x0 + 10, y0 + 6), mask)
        dr.text((x0 + 12, y0 + 290), f"{idx+1}. {r['name']}", font=f_name, fill=(242, 240, 235))
        dr.text((x0 + 184, y0 + 293), f"{r['size_kb']:.0f} KB", font=f_meta, fill=(116, 232, 174))

    qa_path = ART_DIR / "ai_atelier_8_qa.jpg"
    sh.save(qa_path, "JPEG", quality=94)
    print(f"\nCompiled all {len(results)} AI Atelier watchfaces! Saved QA sheet -> {qa_path}", flush=True)


if __name__ == "__main__":
    main()
