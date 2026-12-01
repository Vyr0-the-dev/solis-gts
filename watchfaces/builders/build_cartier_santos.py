#!/usr/bin/env python3
"""
Cartier Santos Custom Watchface Compiler (sn_no=0x00F0000B):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Square-native haute horlogerie rectangular dial utilizing the full 240x280 AMOLED canvas:
  - Brushed satin-steel rectangular bezel with 8 exposed recessed Cartier screws.
  - Silvered warm-ivory radial sunray rectangular dial + inner Chemin de fer railroad minute track.
  - Edge-hugging Roman numerals (XII, I..V, VII..XI) filling all four corners.
  - Native rotating heat-blued steel faceted sword Hour/Minute hands (Types 1/2, raw RGB565) and
    slender sweep Second hand with integrated central pinion cap (Type 3, raw RGB565).
  - Chamfered 6-o'clock framed Day window (Type 13), dynamic SUN · NOV (Types 15/12), and
    sapphire-blue Battery % readout (Types 33/34, zero 100% overlap).
- Strict ascending entries: 1 < 2 < 3 < 10 < 12 < 13 < 15 < 17 < 33 < 34.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lunar_common import (
    REPO_ROOT,
    SCREEN_H,
    SCREEN_W,
    load_font,
    make_digit_14_table,
    make_month_24_table,
    make_weekday_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

SN_NO = 0x00F0000B
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom" / "Cartier Santos"

CENTER_X = SCREEN_W // 2
CENTER_Y = SCREEN_H // 2

MATTE_IVORY_TOP = (239, 236, 229)
MATTE_IVORY_BOT = (238, 235, 228)
MATTE_DATE_BOX = (252, 251, 248)

COLOR_DATE_INK = (16, 18, 22)
COLOR_SUB_INK = (86, 88, 96)
COLOR_SAPPHIRE = (30, 58, 128)


def rect_edge_point(cx: float, cy: float, half_w: float, half_h: float, angle_deg: float) -> tuple[float, float]:
    rad = math.radians(angle_deg - 90.0)
    dx, dy = math.cos(rad), math.sin(rad)
    tx = (half_w / abs(dx)) if abs(dx) > 1e-6 else 1e9
    ty = (half_h / abs(dy)) if abs(dy) > 1e-6 else 1e9
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def draw_screw(
    d: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r: float,
    slot_deg: float,
) -> None:
    d.ellipse([(cx - r * 1.28, cy - r * 1.28), (cx + r * 1.28, cy + r * 1.28)], fill=(82, 86, 92, 255))
    d.ellipse([(cx - r * 1.08, cy - r * 1.08), (cx + r * 1.08, cy + r * 1.08)], fill=(152, 156, 164, 255))
    d.ellipse([(cx - r * 0.96, cy - r * 0.96), (cx + r * 0.88, cy + r * 0.88)], fill=(232, 234, 238, 255))
    rad = math.radians(slot_deg)
    dx, dy = math.cos(rad) * r * 0.88, math.sin(rad) * r * 0.88
    d.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=(62, 66, 72, 255), width=max(2, int(r * 0.30)))


def build_background() -> Image.Image:
    """Render 4x supersampled brushed-steel Cartier Santos rectangular dial."""
    s = 4
    sw, sh = SCREEN_W * s, SCREEN_H * s
    im = Image.new("RGBA", (sw, sh), (200, 202, 206, 255))
    d = ImageDraw.Draw(im)

    # Vertical satin-brushed steel bezel sheen
    for y in range(sh):
        t = y / sh
        v = int(206 - 24 * math.sin(t * math.pi) + 12 * math.cos(t * math.pi * 2.0))
        d.line([(0, y), (sw, y)], fill=(v, v + 1, v + 4, 255))

    rng = random.Random(11)
    px = im.load()
    col_off = [rng.randint(-4, 4) for _ in range(sw)]
    for y in range(sh):
        rn = rng.randint(-1, 1)
        for x in range(sw):
            r, g, b, _ = px[x, y]
            delta = col_off[x] + rn
            px[x, y] = (
                max(0, min(255, r + delta)),
                max(0, min(255, g + delta)),
                max(0, min(255, b + delta)),
                255,
            )

    d = ImageDraw.Draw(im)
    d.rounded_rectangle([(2 * s, 2 * s), (sw - 2 * s, sh - 2 * s)], radius=18 * s, outline=(95, 98, 104, 255), width=2 * s)
    d.rounded_rectangle([(4 * s, 4 * s), (sw - 4 * s, sh - 4 * s)], radius=16 * s, outline=(244, 245, 248, 255), width=s)

    dial_x0, dial_y0, dial_x1, dial_y1 = 18 * s, 18 * s, sw - 18 * s, sh - 18 * s
    d.rounded_rectangle([(dial_x0 - 3 * s, dial_y0 - 3 * s), (dial_x1 + 3 * s, dial_y1 + 3 * s)], radius=12 * s, fill=(78, 82, 88, 255))
    d.rounded_rectangle([(dial_x0 - s, dial_y0 - s), (dial_x1 + s, dial_y1 + s)], radius=10 * s, fill=(238, 236, 230, 255))

    # 8 iconic Cartier bezel screws hugging all 4 sides
    for sx, sy, sdeg in [
        (56 * s, 9 * s, 35), (sw - 56 * s, 9 * s, -25),
        (56 * s, sh - 9 * s, -40), (sw - 56 * s, sh - 9 * s, 20),
        (9 * s, 64 * s, 15), (9 * s, sh - 64 * s, -55),
        (sw - 9 * s, 64 * s, -15), (sw - 9 * s, sh - 64 * s, 50),
    ]:
        draw_screw(d, sx, sy, 3.3 * s, sdeg)

    # Radial silvered-ivory sunray dial
    dial = Image.new("RGB", (sw, sh), (240, 237, 230))
    dpx = dial.load()
    cx, cy = sw / 2.0, sh / 2.0
    for y in range(dial_y0, dial_y1):
        for x in range(dial_x0, dial_x1):
            ang = math.atan2(y - cy, x - cx)
            dist = math.hypot((x - cx) / sw, (y - cy) / sh)
            ray = math.sin(ang * 2.0 + 0.7) * 9.0 + math.cos(ang * 4.0 - 0.5) * 3.5
            vig = -16.0 * (dist ** 1.6)
            dpx[x, y] = (
                max(0, min(255, int(243 + ray + vig))),
                max(0, min(255, int(240 + ray + vig))),
                max(0, min(255, int(233 + ray * 0.9 + vig))),
            )

    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([(dial_x0, dial_y0), (dial_x1, dial_y1)], radius=9 * s, fill=255)
    im.paste(dial, (0, 0), mask)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([(dial_x0, dial_y0), (dial_x1, dial_y1)], radius=9 * s, outline=(188, 184, 176, 255), width=s)

    # Rectangular Chemin de fer (railroad) minute track
    rx_o, ry_o = 59 * s, 81 * s
    rx_i, ry_i = 52 * s, 74 * s
    ink = (20, 22, 26, 255)
    d.rectangle([(cx - rx_o, cy - ry_o), (cx + rx_o, cy + ry_o)], outline=ink, width=int(1.2 * s))
    d.rectangle([(cx - rx_i, cy - ry_i), (cx + rx_i, cy + ry_i)], outline=ink, width=int(1.0 * s))
    for m in range(60):
        ang = m * 6.0
        x1, y1 = rect_edge_point(cx, cy, rx_o, ry_o, ang)
        x2, y2 = rect_edge_point(cx, cy, rx_i, ry_i, ang)
        d.line([(x1, y1), (x2, y2)], fill=ink, width=int(2.1 * s) if m % 5 == 0 else int(1.0 * s))

    # Edge-hugging Roman numerals filling all 4 corners
    f_big = load_font("timesbd.ttf", int(24 * s))
    f_side = load_font("timesbd.ttf", int(20 * s))
    f_viii = load_font("timesbd.ttf", int(17.5 * s))
    for txt, idx, (nx, ny) in [
        ("XII",  0,  (cx,              dial_y0 + 18 * s)),
        ("I",    1,  (cx + 46 * s,     dial_y0 + 18 * s)),
        ("II",   2,  (dial_x1 - 21 * s, cy - 58 * s)),
        ("III",  3,  (dial_x1 - 21 * s, cy)),
        ("IV",   4,  (dial_x1 - 21 * s, cy + 58 * s)),
        ("V",    5,  (cx + 46 * s,     dial_y1 - 18 * s)),
        ("VII",  7,  (cx - 46 * s,     dial_y1 - 18 * s)),
        ("VIII", 8,  (dial_x0 + 21 * s, cy + 58 * s)),
        ("IX",   9,  (dial_x0 + 21 * s, cy)),
        ("X",   10,  (dial_x0 + 21 * s, cy - 58 * s)),
        ("XI",  11,  (cx - 46 * s,     dial_y0 + 18 * s)),
    ]:
        fnt = f_viii if idx == 8 else (f_big if idx in (0, 3, 9) else f_side)
        d.text((nx, ny), txt, font=fnt, fill=(18, 20, 24, 255), anchor="mm")

    # Dial micro-signatures + subtle center dot between SUN and NOV
    d.text((cx, cy - 49 * s), "SANTOS", font=load_font("georgiab.ttf", int(12.5 * s)), fill=(22, 24, 28, 255), anchor="mm")
    d.ellipse([(cx - 1.2 * s, 105 * s - 1.2 * s), (cx + 1.2 * s, 105 * s + 1.2 * s)], fill=COLOR_SUB_INK + (255,))
    d.text((cx, cy + 46 * s), "AUTOMATIC", font=load_font("bahnschrift.ttf", int(7.5 * s), [500, 115]), fill=(102, 104, 110, 255), anchor="mm")

    # Chamfered 6-o'clock rectangular date window (28x22 logical -> 106..134, 233..255)
    dw, dh = 28 * s, 22 * s
    dx0, dy0 = cx - dw / 2, dial_y1 - 18 * s - dh / 2
    d.rectangle([(dx0 - 2 * s, dy0 - 2 * s), (dx0 + dw + 2 * s, dy0 + dh + 2 * s)], fill=(156, 154, 148, 255))
    d.rectangle([(dx0, dy0), (dx0 + dw, dy0 + dh)], fill=MATTE_DATE_BOX + (255,), outline=(66, 68, 72, 255), width=s)
    d.line([(dx0 + s, dy0 + s), (dx0 + dw - s, dy0 + s)], fill=(195, 192, 186, 255), width=2 * s)

    return im.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)


def render_hand_sprite(
    w: int,
    h: int,
    pivot_y: int,
    left_poly: list[tuple[float, float]],
    right_poly: list[tuple[float, float]],
    col_light: tuple[int, int, int],
    col_dark: tuple[int, int, int],
    with_pinion: bool = False,
) -> Image.Image:
    """Render a vertical 12-o'clock-pointing faceted sword hand sprite on 0x0000 colorkey.

    Uses 4x supersampling with crisp alpha cutoff so rotating edges stay razor-sharp over
    both the ivory dial and dark railroad track without black or pale colorkey halos.
    """
    s = 4
    sw, sh = w * s, h * s
    cx, cy = (w / 2.0) * s, pivot_y * s

    rgba = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(rgba)

    lp = [(cx + x * s, cy + y * s) for x, y in left_poly]
    rp = [(cx + x * s, cy + y * s) for x, y in right_poly]
    d.polygon(lp, fill=col_light + (255,))
    d.polygon(rp, fill=col_dark + (255,))

    if with_pinion:
        d.ellipse([(cx - 4.8 * s, cy - 4.8 * s), (cx + 4.8 * s, cy + 4.8 * s)], fill=(20, 44, 112, 255))
        d.ellipse([(cx - 2.6 * s, cy - 2.6 * s), (cx + 2.6 * s, cy + 2.6 * s)], fill=(214, 218, 226, 255))
        d.ellipse([(cx - 1.2 * s, cy - 1.2 * s), (cx + 1.2 * s, cy + 1.2 * s)], fill=(116, 122, 134, 255))

    down = rgba.resize((w, h), Image.Resampling.LANCZOS)
    out = Image.new("RGB", (w, h), (0, 0, 0))
    dpx = down.load()
    opx = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = dpx[x, y]
            if a >= 132:
                # Un-premultiply subtly and clamp away from 0x0000 colorkey
                scale = 255.0 / max(a, 1)
                rr = min(255, int(r * scale))
                gg = min(255, int(g * scale))
                bb = min(255, int(b * scale))
                if (rr >> 3) == 0 and (gg >> 2) == 0 and (bb >> 3) == 0:
                    bb = 16
                opx[x, y] = (rr, gg, bb)
    return out


def composite_rotated_hand(
    dst: Image.Image,
    hand_rgb: Image.Image,
    pivot_y: int,
    angle_cw_deg: float,
) -> Image.Image:
    """Composite a 12-o'clock colorkey hand sprite onto preview at (CENTER_X, CENTER_Y)."""
    w, h = hand_rgb.size
    # Convert colorkey 0x0000 -> transparent RGBA
    rgba = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    spx = hand_rgb.load()
    rpx = rgba.load()
    for y in range(h):
        for x in range(w):
            r, g, b = spx[x, y]
            if r > 0 or g > 0 or b > 0:
                rpx[x, y] = (r, g, b, 255)

    # Embed inside centered square canvas around pivot so PIL rotate spins around exact pivot!
    rad_max = max(w, h) + 8
    canvas_sz = rad_max * 2
    layer = Image.new("RGBA", (canvas_sz, canvas_sz), (0, 0, 0, 0))
    px = rad_max - w // 2
    py = rad_max - pivot_y
    layer.paste(rgba, (px, py))
    rot = layer.rotate(-angle_cw_deg, resample=Image.Resampling.BICUBIC, expand=False)

    # Drop shadow for crisp Type 10 preview realism
    sh = Image.new("RGBA", (canvas_sz, canvas_sz), (0, 0, 0, 0))
    sh_alpha = rot.split()[3].point(lambda p: int(p * 0.28))
    sh.paste((0, 0, 0, 255), (2, 3), sh_alpha)
    sh = sh.filter(ImageFilter.GaussianBlur(radius=1.5))

    base = dst.convert("RGBA")
    ox = CENTER_X - rad_max
    oy = CENTER_Y - rad_max
    base.alpha_composite(sh, (ox, oy))
    base.alpha_composite(rot, (ox, oy))
    return base.convert("RGB")


def build_cartier_santos() -> Path:
    print("Building Cartier Santos Watchface (Square-Native Ivory Sunray + Blued-Steel Sword Hands)...")
    bg = build_background()

    # 1. Native hardware analog hands (Types 1/2/3 — kept RAW RGB565 per firmware 0x04BF0A)
    h_w, h_h, h_pivot = 16, 70, 56
    hour_hand = render_hand_sprite(
        h_w, h_h, h_pivot,
        left_poly=[(0, 12), (-5.0, 3), (-5.8, -35), (0, -54)],
        right_poly=[(0, 12), (5.0, 3), (5.8, -35), (0, -54)],
        col_light=(54, 112, 214),
        col_dark=(16, 40, 108),
    )

    m_w, m_h, m_pivot = 14, 96, 80
    min_hand = render_hand_sprite(
        m_w, m_h, m_pivot,
        left_poly=[(0, 14), (-3.8, 3), (-4.2, -58), (0, -78)],
        right_poly=[(0, 14), (3.8, 3), (4.2, -58), (0, -78)],
        col_light=(64, 126, 226),
        col_dark=(18, 46, 118),
    )

    s_w, s_h, s_pivot = 12, 110, 88
    sec_hand = render_hand_sprite(
        s_w, s_h, s_pivot,
        left_poly=[(0, 20), (-1.2, 20), (-0.8, -82), (0, -86)],
        right_poly=[(0, 20), (1.2, 20), (0.8, -82), (0, -86)],
        col_light=(78, 140, 238),
        col_dark=(22, 54, 132),
        with_pinion=True,
    )

    # 2. Dynamic date & battery glyph tables (edges matted cleanly to local ivory / white date window)
    SUB_H = 16
    week_frames = make_weekday_14_table(30, SUB_H, "bahnschrift.ttf", 10, COLOR_SUB_INK, MATTE_IVORY_TOP, axes=[600, 100])
    month_frames = make_month_24_table(30, SUB_H, "bahnschrift.ttf", 10, COLOR_SUB_INK, MATTE_IVORY_TOP, axes=[600, 100])

    # Chamfered 6-o'clock date window (28x22 box at x=106..134, y=233..255) -> 2 digits x 10px = 20px centered at x=110..130!
    DAY_W, DAY_H = 10, 18
    day_frames = make_digit_14_table(DAY_W, DAY_H, "georgiab.ttf", 14, COLOR_DATE_INK, MATTE_DATE_BOX)

    # Sapphire battery readout beneath AUTOMATIC (x=103..127 3-digit centered box + '%' 127..136 -> zero overlap at 100%!)
    BATT_W, BATT_H = 8, 15
    batt_frames = make_digit_14_table(BATT_W, BATT_H, "bahnschrift.ttf", 11, COLOR_SAPPHIRE, MATTE_IVORY_BOT, axes=[600, 100])
    pct_frame = render_colorkey_text_frame("%", 9, BATT_H, "bahnschrift.ttf", 11, COLOR_SAPPHIRE, MATTE_IVORY_BOT, axes=[600, 100])

    X_WEEK, X_MONTH, Y_SUB = 86, 124, 97
    X_DAY, Y_DAY = 110, 235
    X_BATT, X_PCT, Y_BATT = 103, 127, 193

    # 3. Exact hardware-faithful Type 10 preview (classic 10:10:24 showcase pose!)
    prev = bg.copy()
    prev = paste_colorkey(prev, week_frames[7], (X_WEEK, Y_SUB))            # SUN
    prev = paste_colorkey(prev, month_frames[22], (X_MONTH, Y_SUB))         # NOV
    prev = paste_colorkey(prev, day_frames[5], (X_DAY, Y_DAY))              # 2
    prev = paste_colorkey(prev, day_frames[5], (X_DAY + DAY_W, Y_DAY))      # 2
    prev = paste_colorkey(prev, batt_frames[11], (X_BATT + 4, Y_BATT))      # 8 (centered in 3-digit box)
    prev = paste_colorkey(prev, batt_frames[9], (X_BATT + 4 + BATT_W, Y_BATT))  # 6
    prev = paste_colorkey(prev, pct_frame, (X_PCT, Y_BATT))                 # %

    prev = composite_rotated_hand(prev, hour_hand, h_pivot, 304.0)
    prev = composite_rotated_hand(prev, min_hand, m_pivot, 58.0)
    prev = composite_rotated_hand(prev, sec_hand, s_pivot, 144.0)

    # 4. Strictly ascending entry table: 1 < 2 < 3 < 10 < 12 < 13 < 15 < 17 < 33 < 34
    entries_meta = [
        {"type": 1,  "w": h_w,      "h": h_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": h_pivot, "frames": [hour_hand]},
        {"type": 2,  "w": m_w,      "h": m_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": m_pivot, "frames": [min_hand]},
        {"type": 3,  "w": s_w,      "h": s_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": s_pivot, "frames": [sec_hand]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,        "y": 0,        "anim_time": 0,     "frames": [prev]},
        {"type": 12, "w": 30,       "h": SUB_H,    "x": X_MONTH,  "y": Y_SUB,    "anim_time": 0,     "frames": month_frames},
        {"type": 13, "w": DAY_W,    "h": DAY_H,    "x": X_DAY,    "y": Y_DAY,    "anim_time": 0,     "frames": day_frames},
        {"type": 15, "w": 30,       "h": SUB_H,    "x": X_WEEK,   "y": Y_SUB,    "anim_time": 0,     "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,        "y": 0,        "anim_time": 0,     "frames": [bg]},
        {"type": 33, "w": BATT_W,   "h": BATT_H,   "x": X_BATT,   "y": Y_BATT,   "anim_time": 0,     "frames": batt_frames},
        {"type": 34, "w": 9,        "h": BATT_H,   "x": X_PCT,    "y": Y_BATT,   "anim_time": 0,     "frames": [pct_frame]},
    ]

    out_bin = CUSTOM_DIR / "Cartier_Santos.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, CUSTOM_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_cartier_santos()
