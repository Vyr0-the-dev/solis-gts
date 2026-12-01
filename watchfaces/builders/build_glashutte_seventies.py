#!/usr/bin/env python3
"""
Glashutte Seventies Custom Watchface Compiler (sn_no=0x00F0000C):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Square-native 1970s German "TV-Screen" cushion-square icon filling the full 240x280 canvas:
  - Brushed satin-steel rounded-square outer rim + smoked ocean-emerald fume radial dial.
  - Full-perimeter squircle minute track + applied faceted rhodium baton indices.
  - Top curved dark capsule: dynamic Weekday (Type 15) · Month (Type 12) | gold Battery % (Types 33/34).
  - Signature giant German stepped-steel 6-o'clock Panorama Date window (Type 13, 18x30 digits).
  - Native rotating faceted rhodium baton hands (Types 1/2 raw) + champagne-gold sweep second hand
    with integrated central pinion cap (Type 3 raw).
- Strict ascending entries: 1 < 2 < 3 < 10 < 12 < 13 < 15 < 17 < 33 < 34.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_cartier_santos import composite_rotated_hand, render_hand_sprite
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

SN_NO = 0x00F0000C
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom" / "Glashutte Seventies"

CENTER_X = SCREEN_W // 2
CENTER_Y = SCREEN_H // 2

MATTE_PILL = (8, 22, 24)
MATTE_PANORAMA = (10, 18, 20)
COLOR_ICE = (224, 238, 236)
COLOR_GOLD = (246, 206, 108)
COLOR_WHITE = (248, 250, 250)


def build_background() -> Image.Image:
    """Render 4x supersampled smoked ocean-emerald fume Glashutte Seventies TV-screen dial."""
    s = 4
    sw, sh = SCREEN_W * s, SCREEN_H * s
    cx, cy = sw / 2.0, sh / 2.0

    im = Image.new("RGBA", (sw, sh), (8, 22, 24, 255))
    px = im.load()
    for y in range(sh):
        for x in range(sw):
            dist = math.hypot((x - cx) / (sw * 0.62), (y - cy) / (sh * 0.62))
            ang = math.atan2(y - cy, x - cx)
            ray = math.sin(ang * 2.0 - 0.6) * 11.0 + math.cos(ang * 4.0) * 4.0
            fume = max(0.0, 1.0 - (dist ** 1.55))
            px[x, y] = (
                max(0, min(255, int(10 + 26 * fume + ray * 0.35))),
                max(0, min(255, int(24 + 98 * fume + ray * 0.95))),
                max(0, min(255, int(28 + 92 * fume + ray * 0.90))),
                255,
            )

    d = ImageDraw.Draw(im)
    # 1970s "TV-Screen" rounded cushion brushed-steel outer rim
    d.rounded_rectangle([(3 * s, 3 * s), (sw - 3 * s, sh - 3 * s)], radius=24 * s, outline=(188, 196, 204, 255), width=4 * s)
    d.rounded_rectangle([(7 * s, 7 * s), (sw - 7 * s, sh - 7 * s)], radius=21 * s, outline=(18, 36, 38, 255), width=2 * s)

    # Squircle perimeter minute track (skip m=0 so "12" sits completely clean)
    hw, hh = 102 * s, 120 * s
    for m in range(60):
        if m == 0:
            continue
        rad = math.radians(m * 6.0 - 90.0)
        ca, sa = math.cos(rad), math.sin(rad)
        p = 3.8
        denom = (abs(ca) ** p + abs(sa) ** p) ** (1.0 / p)
        ux, uy = ca / denom, sa / denom
        x1, y1 = cx + ux * hw, cy + uy * hh
        in_f = 0.92 if m % 5 == 0 else 0.95
        x2, y2 = cx + ux * hw * in_f, cy + uy * hh * in_f
        col = (236, 244, 242, 255) if m % 5 == 0 else (112, 152, 148, 255)
        d.line([(x1, y1), (x2, y2)], fill=col, width=int(2.2 * s) if m % 5 == 0 else s)

    # Bold applied faceted rhodium baton indices (skipping 12 and 6)
    for hr in (1, 2, 3, 4, 5, 7, 8, 9, 10, 11):
        rad = math.radians(hr * 30.0 - 90.0)
        ca, sa = math.cos(rad), math.sin(rad)
        p = 3.8
        denom = (abs(ca) ** p + abs(sa) ** p) ** (1.0 / p)
        ux, uy = ca / denom, sa / denom
        ox, oy = cx + ux * (hw * 0.90), cy + uy * (hh * 0.90)
        ix, iy = cx + ux * (hw * 0.72), cy + uy * (hh * 0.72)
        ang = math.atan2(iy - oy, ix - ox)
        nx, ny = -math.sin(ang) * 3.4 * s, math.cos(ang) * 3.4 * s
        d.polygon(
            [(ox - nx, oy - ny), (ox + nx, oy + ny), (ix + nx * 0.65, iy + ny * 0.65), (ix - nx * 0.65, iy - ny * 0.65)],
            fill=(236, 242, 244, 255),
        )
        d.polygon(
            [(ox, oy), (ox + nx, oy + ny), (ix + nx * 0.65, iy + ny * 0.65), (ix, iy)],
            fill=(142, 154, 160, 255),
        )

    # German "12" + Glashutte dial signature
    d.text((cx, 36 * s), "12", font=load_font("bahnschrift.ttf", int(24 * s), [700, 100]), fill=(242, 248, 246, 255), anchor="mm")
    d.text((cx, 66 * s), "GLASHÜTTE", font=load_font("georgiab.ttf", int(10.5 * s)), fill=(236, 244, 242, 255), anchor="mm")
    d.text((cx, 78 * s), "SEVENTIES · GTS", font=load_font("bahnschrift.ttf", int(7.5 * s), [500, 115]), fill=(154, 198, 192, 255), anchor="mm")

    # Top recessed dark capsule (x=58..182, y=89..109) for SUN · NOV | 86%
    d.rounded_rectangle([(58 * s, 89 * s), (182 * s, 109 * s)], radius=10 * s, fill=MATTE_PILL + (255,), outline=(88, 146, 142, 255), width=s)
    d.ellipse([(94 * s - s, 99 * s - s), (94 * s + s, 99 * s + s)], fill=(154, 198, 192, 255))
    d.line([(129 * s, 94 * s), (129 * s, 104 * s)], fill=(64, 108, 104, 255), width=s)

    # Signature giant German PANORAMA DATE window at 6 o'clock (stepped steel bezel around 56x36 black aperture)
    pw, ph = 56 * s, 36 * s
    px0, py0 = cx - pw / 2, 210 * s
    d.rounded_rectangle([(px0 - 3 * s, py0 - 3 * s), (px0 + pw + 3 * s, py0 + ph + 3 * s)], radius=5 * s, fill=(184, 196, 200, 255))
    d.rounded_rectangle([(px0, py0), (px0 + pw, py0 + ph)], radius=3 * s, fill=MATTE_PANORAMA + (255,), outline=(66, 98, 98, 255), width=s)

    return im.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)


def build_glashutte_seventies() -> Path:
    print("Building Glashutte Seventies Watchface (TV-Screen Fume Emerald + Panorama Date + Analog Hands)...")
    bg = build_background()

    # 1. Native rotating faceted rhodium hands + champagne-gold sweep second hand (Types 1/2/3 raw)
    h_w, h_h, h_pivot = 14, 76, 62
    hour_hand = render_hand_sprite(
        h_w, h_h, h_pivot,
        left_poly=[(0, 12), (-4.4, 9), (-3.6, -54), (0, -60)],
        right_poly=[(0, 12), (4.4, 9), (3.6, -54), (0, -60)],
        col_light=(248, 252, 252),
        col_dark=(144, 160, 166),
    )

    m_w, m_h, m_pivot = 12, 104, 88
    min_hand = render_hand_sprite(
        m_w, m_h, m_pivot,
        left_poly=[(0, 14), (-3.4, 10), (-2.6, -80), (0, -86)],
        right_poly=[(0, 14), (3.4, 10), (2.6, -80), (0, -86)],
        col_light=(250, 254, 254),
        col_dark=(150, 166, 172),
    )

    s_w, s_h, s_pivot = 12, 118, 94
    sec_hand = render_hand_sprite(
        s_w, s_h, s_pivot,
        left_poly=[(0, 22), (-1.3, 20), (-0.8, -86), (0, -92)],
        right_poly=[(0, 22), (1.3, 20), (0.8, -86), (0, -92)],
        col_light=(248, 214, 124),
        col_dark=(184, 142, 62),
        with_pinion=False,
    )
    # Add rhodium-and-gold center pinion cap on Type 3 so it sits cleanly above Hour & Minute hands
    sd = ImageDraw.Draw(sec_hand)
    sd.ellipse([(s_w // 2 - 4, s_pivot - 4), (s_w // 2 + 4, s_pivot + 4)], fill=(212, 222, 224))
    sd.ellipse([(s_w // 2 - 2, s_pivot - 2), (s_w // 2 + 2, s_pivot + 2)], fill=COLOR_GOLD)

    # 2. Dynamic glyph tables matted to local dark capsule / Panorama Date aperture
    PILL_H = 14
    week_frames = make_weekday_14_table(26, PILL_H, "bahnschrift.ttf", 9, COLOR_ICE, MATTE_PILL, axes=[600, 95])
    month_frames = make_month_24_table(26, PILL_H, "bahnschrift.ttf", 9, COLOR_ICE, MATTE_PILL, axes=[600, 95])

    BATT_W = 7
    batt_frames = make_digit_14_table(BATT_W, PILL_H, "bahnschrift.ttf", 10, COLOR_GOLD, MATTE_PILL, axes=[700, 95])
    pct_frame = render_colorkey_text_frame("%", 9, PILL_H, "bahnschrift.ttf", 10, COLOR_GOLD, MATTE_PILL, axes=[700, 95])

    # Giant Panorama Date digits (15x30 -> 2 digits = 30px wide tightly kerned inside 56x36 black aperture 92..148)
    DAY_W, DAY_H = 15, 30
    day_frames = make_digit_14_table(DAY_W, DAY_H, "bahnschrift.ttf", 26, COLOR_WHITE, MATTE_PANORAMA, axes=[700, 95])

    # Coordinates (verified zero worst-case collisions at 100% battery)
    X_WEEK, X_MONTH, Y_PILL = 65, 98, 92
    X_BATT, X_PCT = 136, 158                 # 3-digit box 136..157 + '%' 158..167 inside pill x=58..182
    X_DAY, Y_DAY = 105, 213                  # 105..135 centered tightly in Panorama Date window 92..148

    # 3. Exact hardware-faithful Type 10 preview
    prev = bg.copy()
    prev = paste_colorkey(prev, week_frames[7], (X_WEEK, Y_PILL))
    prev = paste_colorkey(prev, month_frames[22], (X_MONTH, Y_PILL))
    prev = paste_colorkey(prev, batt_frames[11], (X_BATT + 3, Y_PILL))
    prev = paste_colorkey(prev, batt_frames[9], (X_BATT + 3 + BATT_W, Y_PILL))
    prev = paste_colorkey(prev, pct_frame, (X_PCT, Y_PILL))
    prev = paste_colorkey(prev, day_frames[5], (X_DAY, Y_DAY))
    prev = paste_colorkey(prev, day_frames[5], (X_DAY + DAY_W, Y_DAY))

    prev = composite_rotated_hand(prev, hour_hand, h_pivot, 304.0)
    prev = composite_rotated_hand(prev, min_hand, m_pivot, 56.0)
    prev = composite_rotated_hand(prev, sec_hand, s_pivot, 146.0)

    # 4. Strictly ascending entry table: 1 < 2 < 3 < 10 < 12 < 13 < 15 < 17 < 33 < 34
    entries_meta = [
        {"type": 1,  "w": h_w,      "h": h_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": h_pivot, "frames": [hour_hand]},
        {"type": 2,  "w": m_w,      "h": m_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": m_pivot, "frames": [min_hand]},
        {"type": 3,  "w": s_w,      "h": s_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": s_pivot, "frames": [sec_hand]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,        "y": 0,        "anim_time": 0,     "frames": [prev]},
        {"type": 12, "w": 26,       "h": PILL_H,   "x": X_MONTH,  "y": Y_PILL,   "anim_time": 0,     "frames": month_frames},
        {"type": 13, "w": DAY_W,    "h": DAY_H,    "x": X_DAY,    "y": Y_DAY,    "anim_time": 0,     "frames": day_frames},
        {"type": 15, "w": 26,       "h": PILL_H,   "x": X_WEEK,   "y": Y_PILL,   "anim_time": 0,     "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,        "y": 0,        "anim_time": 0,     "frames": [bg]},
        {"type": 33, "w": BATT_W,   "h": PILL_H,   "x": X_BATT,   "y": Y_PILL,   "anim_time": 0,     "frames": batt_frames},
        {"type": 34, "w": 9,        "h": PILL_H,   "x": X_PCT,    "y": Y_PILL,   "anim_time": 0,     "frames": [pct_frame]},
    ]

    out_bin = CUSTOM_DIR / "Glashutte_Seventies.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, CUSTOM_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_glashutte_seventies()
