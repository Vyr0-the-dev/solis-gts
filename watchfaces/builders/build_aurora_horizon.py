#!/usr/bin/env python3
"""
Aurora Depth Animated Watchface Compiler (sn_no=0x00F00013):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- 4-Stage Cinema Parallax Depth Sandwich:
  1. Type 17 (240x280, 24 frames @ 100ms RLE): Full-screen Arctic night sky with flowing emerald,
     teal, and violet Aurora Borealis curtains (quantized into smooth bands for compact RLE & fast blit).
  2. Types 4 & 5 (Giant Editorial HH MM @ y=52..148): Crisp frost-white serif numerals nestled INSIDE
     the sky so aurora waves shimmer behind them while the mountain ridge occludes their base!
  3. Type 49 (240x82 @ 0,118 static RLE foreground cutout): Razor-sharp multi-ridge obsidian alpine
     peaks cutting IN FRONT OF both the aurora sky AND the lower edge of the giant HH MM numerals!
  4. Type 51 (200x44 @ 20,12, 17 frames @ 100ms RLE — coprime LCM(24, 17) = 408 ticks!): Twinkling
     polar stars & drifting ice-crystal glints hovering in the upper sky.
  5. Obsidian valley HUD (y=206..272, below Type 49): Live ticking Seconds (Type 6), Weekday/Day/Month
     (Types 15/13/12), Steps (Type 25), and Battery % (Types 33/34).
- Strict ascending entries: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 25 < 33 < 34 < 49 < 51.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lunar_common import (
    REPO_ROOT,
    SCREEN_H,
    SCREEN_W,
    make_digit_14_table,
    make_month_24_table,
    make_weekday_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

SN_NO = 0x00F00013
OUT_DIR = REPO_ROOT / "watchfaces" / "custom" / "Aurora Depth"

VALLEY_BG = (4, 7, 12)
PILL_BG = (10, 15, 24)
PILL_RIM = (30, 44, 64)
COL_FROST = (242, 247, 252)
COL_AURORA = (36, 242, 172)
COL_CYAN = (72, 206, 255)
COL_MUTED = (138, 154, 176)


def ridge_height(x: float) -> tuple[float, float]:
    """Return (front_ridge_y, mid_ridge_y) across x=0..240 for mountain parallax."""
    u = x / 240.0
    # Dramatic twin alpine peaks at x~68 (y~125) and x~178 (y~121) dipping at center x~122 (y~144)
    p1 = 36.0 * math.exp(-((x - 64.0) / 34.0) ** 2)
    p2 = 40.0 * math.exp(-((x - 180.0) / 36.0) ** 2)
    p3 = 16.0 * math.exp(-((x - 118.0) / 26.0) ** 2)
    jag = 2.6 * math.sin(u * 31.0) + 1.5 * math.cos(u * 53.0)
    front_y = 166.0 - (p1 + p2 + p3 * 0.35 + jag)
    mid_y = front_y - 10.0 - 6.0 * math.sin(u * 13.0 + 0.8)
    return front_y, mid_y


def make_aurora_sky_frames(num_frames: int = 24) -> list[Image.Image]:
    """
    Build 24 seamless 240x280 RLE-friendly Aurora Borealis frames.
    Horizontal sub-blocks (4px wide) + quantized 6-bit gradient levels yield silky visual curtains
    while shrinking 24 full-screen frames from 3.2 MB raw to ~220 KB RLE!
    """
    frames: list[Image.Image] = []
    sky_bottom = 198

    # Static valley base template (y=198..280) with subtle HUD capsules
    s = 2
    valley_hi = Image.new("RGB", (SCREEN_W * s, SCREEN_H * s), VALLEY_BG)
    vd = ImageDraw.Draw(valley_hi)
    # Date + Seconds pill (y=206..234) & Steps + Battery pill (y=240..268)
    vd.rounded_rectangle([(14 * s, 206 * s), (226 * s, 234 * s)], radius=10 * s, fill=PILL_BG, outline=PILL_RIM, width=s)
    vd.line([(162 * s, 211 * s), (162 * s, 229 * s)], fill=PILL_RIM, width=s)
    vd.rounded_rectangle([(14 * s, 240 * s), (226 * s, 268 * s)], radius=10 * s, fill=PILL_BG, outline=PILL_RIM, width=s)
    vd.line([(142 * s, 245 * s), (142 * s, 263 * s)], fill=PILL_RIM, width=s)
    valley_base = valley_hi.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    lbl_stp = render_colorkey_text_frame("STP", 28, 15, "bahnschrift.ttf", 10, COL_AURORA, PILL_BG, axes=[600, 100])
    valley_base = paste_colorkey(valley_base, lbl_stp, (24, 247))

    for f in range(num_frames):
        phase = (2.0 * math.pi * f) / num_frames
        im = valley_base.copy()
        px = im.load()

        # Precompute curtain centerline & Fold intensity per 3-pixel column group (80 bands across 240px -> RLE fast!)
        col_params = []
        for bx in range(0, SCREEN_W, 3):
            u = (bx + 1.5) / SCREEN_W
            curtain_y = (
                66.0
                + 18.0 * math.sin(2.0 * math.pi * 1.0 * u - phase)
                + 9.0 * math.cos(2.0 * math.pi * 2.0 * u + phase)
            )
            fold = 0.62 + 0.38 * math.sin(2.0 * math.pi * 3.0 * u - 2.0 * phase)
            curtain2_y = (
                42.0
                + 14.0 * math.cos(2.0 * math.pi * 1.0 * u + phase)
                + 7.0 * math.sin(2.0 * math.pi * 2.0 * u - phase)
            )
            col_params.append((curtain_y, fold, curtain2_y))

        for y in range(sky_bottom):
            yf = y / sky_bottom
            base_r = 4 + int(8 * yf)
            base_g = 9 + int(18 * yf)
            base_b = 20 + int(28 * yf)

            for bi, (cy1, fold, cy2) in enumerate(col_params):
                # Curtain 1: Asymmetric aurora glow (sharp bright bottom edge, tall vertical rays upward!)
                dy1 = y - cy1
                if dy1 < 0:
                    i1 = math.exp(-((dy1 / 38.0) ** 2)) * fold
                else:
                    i1 = math.exp(-((dy1 / 11.0) ** 2)) * fold

                # Curtain 2: High-altitude violet-cyan veil
                dy2 = y - cy2
                i2 = math.exp(-((dy2 / (26.0 if dy2 < 0 else 10.0)) ** 2)) * 0.52

                r = base_r + int(42 * i2 + 14 * i1)
                g = base_g + int(198 * i1 + 68 * i2)
                b = base_b + int(138 * i1 + 165 * i2)

                # Quantize slightly so neighboring scanline pixels form clean RLE runs without harsh banding
                rq = min(255, (r >> 2) << 2)
                gq = min(255, (g >> 2) << 2)
                bq = min(255, (b >> 2) << 2)
                c = (rq, gq, bq)
                x0 = bi * 3
                px[x0, y] = c
                px[x0 + 1, y] = c
                px[x0 + 2, y] = c

        frames.append(im)

    return frames


def make_mountain_depth_overlay() -> Image.Image:
    """
    Type 49 (240x82 @ 0,118): Foreground alpine mountain silhouette on 0x0000 colorkey.
    Occludes the lower edge of HH MM numerals (y=54..148) while stopping cleanly at y=200!
    """
    y_top = 118
    h = 82
    s = 4
    rgba = Image.new("RGBA", (SCREEN_W * s, h * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(rgba)

    # Distant misty blue-slate ridge
    mid_poly = [(0, h * s)]
    front_poly = [(0, h * s)]
    rim_pts = []
    for sx in range(SCREEN_W * s + 1):
        x = sx / s
        fy, my = ridge_height(x)
        mid_poly.append((sx, (my - y_top) * s))
        front_poly.append((sx, (fy - y_top) * s))
        rim_pts.append((sx, (fy - y_top) * s))
    mid_poly.append((SCREEN_W * s, h * s))
    front_poly.append((SCREEN_W * s, h * s))

    d.polygon(mid_poly, fill=(14, 28, 42, 255))
    d.polygon(front_poly, fill=VALLEY_BG + (255,))
    # Emerald aurora rim-light kissing the mountain crest!
    d.line(rim_pts, fill=(44, 198, 158, 255), width=int(1.6 * s))

    down = rgba.resize((SCREEN_W, h), Image.Resampling.LANCZOS)
    out = Image.new("RGB", (SCREEN_W, h), (0, 0, 0))
    dpx = down.load()
    opx = out.load()
    for y in range(h):
        for x in range(SCREEN_W):
            r, g, b, a = dpx[x, y]
            if a >= 128:
                # Ensure VALLEY_BG (4,7,12) doesn't quantize to 0x0000 colorkey (b=12 -> b>>3 = 1 != 0!)
                bb = max(10, b)
                opx[x, y] = (r, g, bb)
    return out


def make_starlight_frames(w: int = 200, h: int = 38, num_frames: int = 17) -> list[Image.Image]:
    """Type 51 (200x38 @ 20,10): 17-frame coprime twinkling polar stars on 0x0000 colorkey."""
    stars = [
        (18, 12, 0.0), (52, 26, 1.4), (88, 9, 2.9),
        (118, 22, 4.1), (154, 11, 0.8), (182, 28, 3.5),
    ]
    frames: list[Image.Image] = []
    for f in range(num_frames):
        phase = (2.0 * math.pi * f) / num_frames
        im = Image.new("RGB", (w, h), (0, 0, 0))
        d = ImageDraw.Draw(im)
        for sx, sy, p0 in stars:
            tw = 0.5 + 0.5 * math.sin(phase + p0)
            if tw > 0.72:
                # Crisp 4-point polar star glint
                d.line([(sx - 3, sy), (sx + 3, sy)], fill=COL_FROST, width=1)
                d.line([(sx, sy - 3), (sx, sy + 3)], fill=COL_FROST, width=1)
                d.point((sx, sy), fill=(255, 255, 255))
            elif tw > 0.35:
                c = (int(90 + 120 * tw), int(150 + 90 * tw), int(180 + 70 * tw))
                d.ellipse([(sx - 1, sy - 1), (sx + 1, sy + 1)], fill=c)
            else:
                d.point((sx, sy), fill=(36, 68, 96))
        frames.append(im)
    return frames


def build_aurora_horizon() -> Path:
    print("Building Aurora Depth (8f 2Hz-Tuned Aurora + Type 49 Alpine Cutout + 7f Stars, RLE)...")
    sky_frames = make_aurora_sky_frames(num_frames=8)
    mountain_fg = make_mountain_depth_overlay()
    star_frames = make_starlight_frames(200, 38, num_frames=7)

    # Giant Editorial HH & MM (Types 4, 5) nestled at y=66..162 so alpine peaks (y=121..155) slice cleanly across their base!
    DIG_W, DIG_H = 48, 96
    MATTE_SKY = (14, 56, 64)
    hh_mm_frames = make_digit_14_table(DIG_W, DIG_H, "georgiab.ttf", 76, COL_FROST, MATTE_SKY)
    X_HH, X_MM, Y_CLOCK = 16, 128, 66

    # Valley Row 1 (y=212): Weekday (x=24, w=34), Day (x=64, 2x9=18), Month (x=88, w=32) | Live Seconds (x=174, 2x16=32)
    ROW1_H = 16
    Y_R1 = 212
    week_frames = make_weekday_14_table(34, ROW1_H, "bahnschrift.ttf", 11, COL_FROST, PILL_BG, axes=[600, 100])
    day_frames = make_digit_14_table(9, ROW1_H, "bahnschrift.ttf", 12, COL_AURORA, PILL_BG, axes=[650, 100])
    month_frames = make_month_24_table(32, ROW1_H, "bahnschrift.ttf", 11, COL_MUTED, PILL_BG, axes=[600, 100])
    sec_frames = make_digit_14_table(16, 20, "bahnschrift.ttf", 18, COL_CYAN, PILL_BG, axes=[650, 95])

    # Valley Row 2 (y=246): Steps (Type 25: 5x11=55 @ x=62) | Battery % (Type 33: 3x10=30 @ x=156, '%' @ 188)
    step_frames = make_digit_14_table(11, 17, "bahnschrift.ttf", 14, COL_FROST, PILL_BG, axes=[650, 95])
    batt_frames = make_digit_14_table(10, 17, "bahnschrift.ttf", 14, COL_FROST, PILL_BG, axes=[650, 95])
    pct_frame = render_colorkey_text_frame("%", 11, 17, "bahnschrift.ttf", 12, COL_AURORA, PILL_BG, axes=[650, 95])

    # Hardware-faithful Type 10 preview (exact Z-order: Sky -> HH MM -> HUD -> Type 49 Mountain -> Type 51 Stars)
    prev = sky_frames[6].copy()
    prev = paste_colorkey(prev, hh_mm_frames[3], (X_HH, Y_CLOCK))           # 0
    prev = paste_colorkey(prev, hh_mm_frames[12], (X_HH + DIG_W, Y_CLOCK))  # 9
    prev = paste_colorkey(prev, hh_mm_frames[7], (X_MM, Y_CLOCK))           # 4
    prev = paste_colorkey(prev, hh_mm_frames[5], (X_MM + DIG_W, Y_CLOCK))   # 2
    prev = paste_colorkey(prev, week_frames[11], (24, Y_R1))
    prev = paste_colorkey(prev, day_frames[5], (64, Y_R1))
    prev = paste_colorkey(prev, day_frames[9], (73, Y_R1))
    prev = paste_colorkey(prev, month_frames[22], (88, Y_R1))
    prev = paste_colorkey(prev, sec_frames[8], (176, 210))
    prev = paste_colorkey(prev, sec_frames[4], (192, 210))
    for idx, d_idx in enumerate([10, 8, 6, 3]):
        prev = paste_colorkey(prev, step_frames[d_idx], (62 + 5 + idx * 11, 246))
    prev = paste_colorkey(prev, batt_frames[11], (156 + 5, 246))
    prev = paste_colorkey(prev, batt_frames[9], (156 + 15, 246))
    prev = paste_colorkey(prev, pct_frame, (188, 246))
    prev = paste_colorkey(prev, mountain_fg, (0, 118))
    prev = paste_colorkey(prev, star_frames[4], (20, 10))

    entries_meta = [
        {"type": 4,  "w": DIG_W,    "h": DIG_H,    "x": X_HH, "y": Y_CLOCK, "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 5,  "w": DIG_W,    "h": DIG_H,    "x": X_MM, "y": Y_CLOCK, "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 6,  "w": 16,       "h": 20,       "x": 176,  "y": 210,     "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,       "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 32,       "h": ROW1_H,   "x": 88,   "y": Y_R1,    "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": 9,        "h": ROW1_H,   "x": 64,   "y": Y_R1,    "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 34,       "h": ROW1_H,   "x": 24,   "y": Y_R1,    "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,       "anim_time": 100, "frames": sky_frames},
        {"type": 25, "w": 11,       "h": 17,       "x": 62,   "y": 246,     "anim_time": 0,   "frames": step_frames},
        {"type": 33, "w": 10,       "h": 17,       "x": 156,  "y": 246,     "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 11,       "h": 17,       "x": 188,  "y": 246,     "anim_time": 0,   "frames": [pct_frame]},
        {"type": 49, "w": SCREEN_W, "h": 82,       "x": 0,    "y": 118,     "anim_time": 0,   "frames": [mountain_fg]},
        {"type": 51, "w": 200,      "h": 38,       "x": 20,   "y": 10,      "anim_time": 100, "frames": star_frames},
    ]

    out_bin = OUT_DIR / "Aurora_Depth.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, OUT_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_aurora_horizon()
