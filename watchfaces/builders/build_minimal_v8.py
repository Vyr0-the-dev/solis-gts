#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minimal Watchface (Pure OLED Original Concept — Refined Hands & Geometry, sn_no=0x00F00005):
- Preserves the iconic ultra-minimalist concept 100%:
  - Pure pitch-black #000000 AMOLED background (zero rings, zero ticks, zero clutter).
  - Clean centered top date: Weekday (Type 15) + Day (Type 13) in crisp refined typography.
  - Wide-orbit floating white dot Second hand (Type 3, R=102px, 4x supersampled smooth circle).
  - Refined 4x supersampled Hour (Type 1) & Minute (Type 2) minimal pill hands:
    - Rounded base caps centered EXACTLY at the rotation pivot (zero awkward tail protrusion,
      zero center gap at any angle!).
    - Clear visual hierarchy: Hour hand slightly thicker (8.4px, L=49px, crisp platinum-silver)
      and Minute hand sleeker & longer (6.0px, L=74px, pure bright white) with subtle bevel shading
      and a tiny precision center pin so hands read effortlessly even when overlapping.
- Hardware RLE (header[19]=2) for Type 10/13/15/17; RAW RGB565 for rotating Types 1/2/3.
- Strict ascending entry order: 1 < 2 < 3 < 10 < 13 < 15 < 17.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lunar_common import (
    REPO_ROOT,
    SCREEN_H,
    SCREEN_W,
    make_digit_14_table,
    make_weekday_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
)

SN_NO = 0x00F00005
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom" / "Minimal Watchface"
MOBILE_ASSETS_DIR = REPO_ROOT / "mobile" / "assets" / "watchfaces"

CENTER_X = 120
CENTER_Y = 142

PURE_WHITE = (255, 255, 255)
SOFT_SILVER = (212, 217, 226)
DATE_WEEK = (176, 182, 194)
DATE_DAY = (248, 250, 255)


def _finalize_colorkey_sprite(rgba_4x: Image.Image, w: int, h: int, alpha_cutoff: int = 108) -> Image.Image:
    """Downsample 4x RGBA sprite onto pure 0x0000 colorkey with smooth anti-aliased falloff
    tuned specifically for a pure #000000 OLED background (zero blocky stair-stepping)."""
    down = rgba_4x.resize((w, h), Image.Resampling.LANCZOS)
    out = Image.new("RGB", (w, h), (0, 0, 0))
    dpx = down.load()
    opx = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = dpx[x, y]
            if a >= alpha_cutoff:
                # Premultiply gently against pitch-black background so edges look velvety smooth on OLED
                f = a / 255.0
                rr = min(255, int(r * f))
                gg = min(255, int(g * f))
                bb = min(255, int(b * f))
                if (rr >> 3) == 0 and (gg >> 2) == 0 and (bb >> 3) == 0:
                    continue
                opx[x, y] = (rr, gg, bb)
    return out


def render_minimal_pill_hand(
    w: int,
    h: int,
    pivot_y: int,
    length: float,
    half_width_base: float,
    half_width_tip: float,
    color_main: tuple[int, int, int],
    color_edge: tuple[int, int, int],
    with_center_pin: bool = False,
) -> Image.Image:
    """Render a sleek minimal tapered pill hand whose circular base is centered EXACTLY on (cx, pivot_y)."""
    s = 4
    sw, sh = w * s, h * s
    cx, cy = (w / 2.0) * s, pivot_y * s

    rgba = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(rgba)

    tip_y = cy - length * s
    r_base = half_width_base * s
    r_tip = half_width_tip * s

    # Outer subtle edge body + main tapered pill shaft
    poly = [
        (cx - r_base, cy),
        (cx - r_tip, tip_y),
        (cx + r_tip, tip_y),
        (cx + r_base, cy),
    ]
    d.polygon(poly, fill=color_edge + (255,))
    # Exact rounded base centered at pivot (zero overhang, seamless elbow join at any angle!)
    d.ellipse([(cx - r_base, cy - r_base), (cx + r_base, cy + r_base)], fill=color_edge + (255,))
    # Smooth rounded tip
    d.ellipse([(cx - r_tip, tip_y - r_tip), (cx + r_tip, tip_y + r_tip)], fill=color_edge + (255,))

    # Subtle bright core highlight along center spine for sculpted hardware depth
    inset = 0.85 * s
    if r_tip > inset:
        core_poly = [
            (cx - (r_base - inset), cy),
            (cx - (r_tip - inset), tip_y),
            (cx + (r_tip - inset), tip_y),
            (cx + (r_base - inset), cy),
        ]
        d.polygon(core_poly, fill=color_main + (255,))
        d.ellipse(
            [(cx - (r_base - inset), cy - (r_base - inset)), (cx + (r_base - inset), cy + (r_base - inset))],
            fill=color_main + (255,),
        )
        d.ellipse(
            [(cx - (r_tip - inset), tip_y - (r_tip - inset)), (cx + (r_tip - inset), tip_y + (r_tip - inset))],
            fill=color_main + (255,),
        )

    if with_center_pin:
        # Subtle recessed precision pin at the exact rotation axis (dark graphite, non-zero RGB565 so opaque!)
        pin_outer = 2.0 * s
        pin_inner = 1.15 * s
        d.ellipse(
            [(cx - pin_outer, cy - pin_outer), (cx + pin_outer, cy + pin_outer)],
            fill=(42, 46, 56, 255),
        )
        d.ellipse(
            [(cx - pin_inner, cy - pin_inner), (cx + pin_inner, cy + pin_inner)],
            fill=(18, 20, 26, 255),
        )

    return _finalize_colorkey_sprite(rgba, w, h, alpha_cutoff=72)


def render_second_dot_hand(w: int, h: int, pivot_y: int, orbit_r: float, dot_radius: float) -> Image.Image:
    """Render the iconic wide-orbit floating white dot Second hand (Type 3) at 4x supersampling."""
    s = 4
    sw, sh = w * s, h * s
    cx, cy = (w / 2.0) * s, pivot_y * s
    # Place dot at 12-o'clock distance = orbit_r above pivot so firmware rotation sweeps full circle
    dot_cy = cy - orbit_r * s
    dr = dot_radius * s

    rgba = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(rgba)
    d.ellipse([(cx - dr, dot_cy - dr), (cx + dr, dot_cy + dr)], fill=PURE_WHITE + (255,))
    return _finalize_colorkey_sprite(rgba, w, h, alpha_cutoff=64)


def composite_rotated_hand(
    dst: Image.Image,
    hand_rgb: Image.Image,
    pivot_y: int,
    angle_cw_deg: float,
) -> Image.Image:
    """Composite a 12-o'clock colorkey hand sprite onto preview at (CENTER_X, CENTER_Y)."""
    w, h = hand_rgb.size
    rgba = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    spx = hand_rgb.load()
    rpx = rgba.load()
    for y in range(h):
        for x in range(w):
            r, g, b = spx[x, y]
            if r > 0 or g > 0 or b > 0:
                rpx[x, y] = (r, g, b, 255)

    rad_max = max(w, h) + 8
    canvas_sz = rad_max * 2
    layer = Image.new("RGBA", (canvas_sz, canvas_sz), (0, 0, 0, 0))
    layer.paste(rgba, (rad_max - w // 2, rad_max - pivot_y))
    rot = layer.rotate(-angle_cw_deg, resample=Image.Resampling.BICUBIC, expand=False)

    base = dst.convert("RGBA")
    base.alpha_composite(rot, (CENTER_X - rad_max, CENTER_Y - rad_max))
    return base.convert("RGB")


def build_minimal() -> Path:
    print("Building Minimal Watchface (Pure OLED + Floating Dot Seconds + Refined Seamless Hands)...")

    # 1. Pure pitch-black AMOLED Background (Type 17)
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (0, 0, 0))

    # 2. Refined Hour Hand (Type 1 — RAW RGB565):
    # Slightly thicker sleek baton (base r=4.1px -> tip r=3.3px, L=49px), seamless pivot cap
    h_w, h_h, h_pivot = 14, 62, 55
    hour_hand = render_minimal_pill_hand(
        w=h_w,
        h=h_h,
        pivot_y=h_pivot,
        length=49.0,
        half_width_base=4.1,
        half_width_tip=3.3,
        color_main=(236, 240, 246),
        color_edge=(196, 202, 214),
        with_center_pin=False,
    )

    # 3. Refined Minute Hand (Type 2 — RAW RGB565):
    # Sleeker, longer pure-white needle-pill (base r=3.2px -> tip r=2.2px, L=75px) + subtle center pin
    m_w, m_h, m_pivot = 14, 86, 80
    minute_hand = render_minimal_pill_hand(
        w=m_w,
        h=m_h,
        pivot_y=m_pivot,
        length=75.0,
        half_width_base=3.2,
        half_width_tip=2.2,
        color_main=PURE_WHITE,
        color_edge=(234, 238, 246),
        with_center_pin=True,
    )

    # 4. Iconic Wide-Orbit Floating White Dot Second Hand (Type 3 — RAW RGB565):
    # Clean 11px diameter smooth sphere orbiting at R=102px (stays cleanly below date & inside 240px width!)
    s_w, s_h, s_pivot = 16, 114, 110
    second_hand = render_second_dot_hand(
        w=s_w,
        h=s_h,
        pivot_y=s_pivot,
        orbit_r=102.0,
        dot_radius=5.4,
    )

    # 5. Clean Top Date — Weekday (Type 15) + Day (Type 13), neatly centered at x=120
    matte_black = (0, 0, 0)
    week_w, week_h = 44, 20
    day_w, day_h = 11, 20
    week_frames = make_weekday_14_table(week_w, week_h, "bahnschrift.ttf", 16, DATE_WEEK, matte_black, axes=[500, 100])
    day_frames = make_digit_14_table(day_w, day_h, "bahnschrift.ttf", 16, DATE_DAY, matte_black, axes=[700, 100])

    # Layout centered around x=120: week at x=82..126, day (2 digits = 22px) at x=132..154 -> visual span 86..154, center=120!
    week_x, date_y = 82, 11
    day_x = 132

    # 6. Exact Composite Preview (Type 10) at 10:09:28 using the real hand sprites
    # DIGIT_CHARS index: '1'=4, '4'=7
    prev = bg.copy()
    prev = paste_colorkey(prev, week_frames[4], (week_x, date_y))   # THU
    prev = paste_colorkey(prev, day_frames[4], (day_x, date_y))     # 1
    prev = paste_colorkey(prev, day_frames[7], (day_x + day_w, date_y))  # 4
    prev = composite_rotated_hand(prev, hour_hand, h_pivot, 304.5)
    prev = composite_rotated_hand(prev, minute_hand, m_pivot, 55.0)
    prev = composite_rotated_hand(prev, second_hand, s_pivot, 168.0)

    # 7. Strictly ascending entries: 1 < 2 < 3 < 10 < 13 < 15 < 17
    entries_meta = [
        {"type": 1, "w": h_w, "h": h_h, "x": CENTER_X, "y": CENTER_Y, "pivot_y": h_pivot, "frames": [hour_hand]},
        {"type": 2, "w": m_w, "h": m_h, "x": CENTER_X, "y": CENTER_Y, "pivot_y": m_pivot, "frames": [minute_hand]},
        {"type": 3, "w": s_w, "h": s_h, "x": CENTER_X, "y": CENTER_Y, "pivot_y": s_pivot, "frames": [second_hand]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "pivot_y": 0, "frames": [prev]},
        {"type": 13, "w": day_w, "h": day_h, "x": day_x, "y": date_y, "pivot_y": 0, "frames": day_frames},
        {"type": 15, "w": week_w, "h": week_h, "x": week_x, "y": date_y, "pivot_y": 0, "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "pivot_y": 0, "frames": [bg]},
    ]

    CUSTOM_DIR.mkdir(parents=True, exist_ok=True)
    bin_path = CUSTOM_DIR / "Minimal_Watchface.bin"
    prev_path = CUSTOM_DIR / "Minimal_Watchface_preview.png"

    pack_and_compress_watchface(
        entries_meta=entries_meta,
        sn_no=SN_NO,
        out_bin=bin_path,
        preview=prev,
        out_preview=prev_path,
    )

    if MOBILE_ASSETS_DIR.exists():
        shutil.copy2(bin_path, MOBILE_ASSETS_DIR / "wf_05_minimal_watchface.bin")
        shutil.copy2(prev_path, MOBILE_ASSETS_DIR / "wf_05_minimal_watchface.png")
        print(f"Synced to mobile assets ({bin_path.stat().st_size:,} B)")

    return bin_path


if __name__ == "__main__":
    build_minimal()
