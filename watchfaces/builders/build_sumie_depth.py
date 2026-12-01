#!/usr/bin/env python3
"""
Sumi-e Depth Custom Watchface Compiler (sn_no=0x00F0000A):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Square-native Japanese ink-wash landscape filling the entire 240x280 canvas:
  - Warm textured washi rice-paper sky + far misty grey ridge.
  - Giant Palatino Bold ink-charcoal numerals (Type 4 HH, Type 5 MM) sitting BEHIND the
    vermilion-crimson rising sun + middle ink mountain ridge (real Type 49 depth overlay!).
  - Dynamic top date: Weekday (Type 15) + Day (Type 13) + 24-frame Month (Type 12).
  - Deep obsidian foreground ink base with Steps (Type 25), crimson live Seconds (Type 6 driven
    by invisible 2x2 Type 29 tick trigger @ 500ms), and Battery (Types 33/34, zero 100% overlap).
- Strict ascending entries: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 25 < 29 < 33 < 34 < 49.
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

SN_NO = 0x00F0000A
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom" / "Sumi-e Depth"

COLOR_INK = (22, 26, 34)
COLOR_DATE_INK = (44, 48, 56)
COLOR_CREAM = (234, 230, 218)
COLOR_CRIMSON = (224, 68, 58)
COLOR_MUTED = (142, 150, 164)

MATTE_PAPER_TOP = (228, 224, 214)
MATTE_PAPER_MID = (206, 204, 196)
MATTE_INK_BASE = (14, 17, 24)


def ridge_y(x: int, base_y: float, freqs: list[tuple[float, float, float]]) -> float:
    val = base_y
    for amp, freq, phase in freqs:
        val += amp * math.sin(x * freq + phase)
    return val


def build_background_and_depth_overlay() -> tuple[Image.Image, Image.Image, int, int]:
    """Generate textured washi sky + far ridge BG and tight Type 49 crimson-sun + mountain depth overlay."""
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (226, 222, 212))
    px = bg.load()
    rng = random.Random(108)
    for y in range(SCREEN_H):
        t = y / SCREEN_H
        r0 = int(234 - 58 * (t ** 1.25))
        g0 = int(229 - 52 * (t ** 1.25))
        b0 = int(218 - 38 * (t ** 1.25))
        for x in range(SCREEN_W):
            grain = rng.randint(-4, 4)
            px[x, y] = (
                max(0, min(255, r0 + grain)),
                max(0, min(255, g0 + grain)),
                max(0, min(255, b0 + grain)),
            )

    # Far misty mountain ridge + soft atmospheric watercolor clouds
    d_bg = ImageDraw.Draw(bg)
    far_pts = [(0, SCREEN_H)] + [
        (x, ridge_y(x, 142, [(18, 0.025, 0.8), (9, 0.065, 2.1), (4, 0.13, 0.3)]))
        for x in range(SCREEN_W)
    ] + [(SCREEN_W, SCREEN_H)]
    d_bg.polygon(far_pts, fill=(142, 152, 164))

    mist = Image.new("RGBA", (SCREEN_W, SCREEN_H), (0, 0, 0, 0))
    md = ImageDraw.Draw(mist)
    md.ellipse([(-40, 120), (180, 210)], fill=(242, 238, 230, 145))
    md.ellipse([(90, 140), (280, 225)], fill=(240, 236, 228, 130))
    mist = mist.filter(ImageFilter.GaussianBlur(radius=16))
    bg = Image.alpha_composite(bg.convert("RGBA"), mist).convert("RGB")

    # Build foreground landscape (crimson sun + middle ridge + mist band + foreground ink peak)
    # First stamp the entire bottom landscape onto bg (below y=148 where digits end) so BG is complete,
    # AND extract the exact upper sun+ridge crest intersecting y=92..165 as a compact Type 49 depth overlay!
    fg_rgba = Image.new("RGBA", (SCREEN_W, SCREEN_H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg_rgba)
    # Vermilion-crimson rising sun
    fd.ellipse([(78, 92), (162, 176)], fill=(198, 46, 42, 255))
    # Middle sumi-e slate mountain ridge
    mid_pts = [(0, SCREEN_H)] + [
        (x, ridge_y(x, 162, [(-24, 0.022, 0.3), (14, 0.055, 1.5), (6, 0.11, 4.0)]))
        for x in range(SCREEN_W)
    ] + [(SCREEN_W, SCREEN_H)]
    fd.polygon(mid_pts, fill=(46, 56, 70, 255))

    # Full composite for the bottom portion (mist veil + foreground pitch-ink peak)
    full_comp = Image.alpha_composite(bg.convert("RGBA"), fg_rgba)
    # Luminous pale washi mist bank separating middle slate ridge from foreground obsidian peak
    veil = Image.new("RGBA", (SCREEN_W, SCREEN_H), (0, 0, 0, 0))
    ImageDraw.Draw(veil).ellipse([(-50, 178), (290, 258)], fill=(214, 212, 206, 232))
    veil = veil.filter(ImageFilter.GaussianBlur(radius=2))
    full_comp = Image.alpha_composite(full_comp, veil).convert("RGB")

    d_full = ImageDraw.Draw(full_comp)
    near_pts = [(0, SCREEN_H)] + [
        (x, ridge_y(x, 198, [(26, 0.026, 2.2), (-14, 0.06, 0.5), (5, 0.14, 1.2)]))
        for x in range(SCREEN_W)
    ] + [(SCREEN_W, SCREEN_H)]
    d_full.polygon(near_pts, fill=MATTE_INK_BASE)

    # Static telemetry divider, labels, and subtle top date dot on final BG
    d_full.ellipse([(106, 21), (108, 23)], fill=COLOR_DATE_INK)
    d_full.line([(28, 232), (212, 232)], fill=(48, 56, 70), width=1)
    f_lbl = load_font("bahnschrift.ttf", 9, [500, 100])
    d_full.text((50, 243), "STEPS", font=f_lbl, fill=COLOR_MUTED, anchor="mm")
    d_full.text((120, 243), "SEC", font=f_lbl, fill=COLOR_MUTED, anchor="mm")
    d_full.text((191, 243), "BATT", font=f_lbl, fill=COLOR_MUTED, anchor="mm")

    # Tight Type 49 depth overlay: ONLY y=92..148 where giant digits (y=66..144) intersect the sun + mid ridge!
    # Stops cleanly above y=156 so the sharp foreground obsidian mountain peak is NEVER clipped.
    ov_y0, ov_y1 = 92, 148
    ov_full = Image.new("RGB", (SCREEN_W, ov_y1 - ov_y0), (0, 0, 0))
    fg_crop = fg_rgba.crop((0, ov_y0, SCREEN_W, ov_y1))
    ov_px = ov_full.load()
    fg_px = fg_crop.load()
    for y in range(ov_y1 - ov_y0):
        for x in range(SCREEN_W):
            r, g, b, a = fg_px[x, y]
            if a >= 128:
                # Guarantee non-zero RGB565
                if (r >> 3) == 0 and (g >> 2) == 0 and (b >> 3) == 0:
                    b = 8
                ov_px[x, y] = (r, g, b)

    bbox = ov_full.getbbox()
    assert bbox is not None
    bx0, by0, bx1, by1 = bbox
    overlay_img = ov_full.crop((bx0, by0, bx1, by1))
    return full_comp, overlay_img, bx0, ov_y0 + by0


def build_sumie_depth() -> Path:
    print("Building Sumi-e Depth Watchface (Japanese Ink-Wash + Type 49 Sun/Mountain Depth + Live Seconds)...")
    bg, overlay_img, ov_x, ov_y = build_background_and_depth_overlay()
    ov_w, ov_h = overlay_img.size

    # 1. Dynamic glyph tables (edges matted cleanly to local washi paper / ink base)
    TIME_W, TIME_H = 44, 78
    hour_frames = make_digit_14_table(TIME_W, TIME_H, "palab.ttf", 80, COLOR_INK, MATTE_PAPER_MID)
    min_frames = make_digit_14_table(TIME_W, TIME_H, "palab.ttf", 80, COLOR_INK, MATTE_PAPER_MID)

    SEC_W, SEC_H = 11, 20
    sec_frames = make_digit_14_table(SEC_W, SEC_H, "palab.ttf", 18, COLOR_CRIMSON, MATTE_INK_BASE)

    DATE_H = 18
    DAY_W = 8
    week_frames = make_weekday_14_table(34, DATE_H, "bahnschrift.ttf", 12, COLOR_DATE_INK, MATTE_PAPER_TOP, axes=[600, 105])
    day_frames = make_digit_14_table(DAY_W, DATE_H, "bahnschrift.ttf", 12, COLOR_DATE_INK, MATTE_PAPER_TOP, axes=[600, 105])
    month_frames = make_month_24_table(34, DATE_H, "bahnschrift.ttf", 12, COLOR_DATE_INK, MATTE_PAPER_TOP, axes=[600, 105])

    MET_W, MET_H = 8, 16
    step_frames = make_digit_14_table(MET_W, MET_H, "bahnschrift.ttf", 14, COLOR_CREAM, MATTE_INK_BASE, axes=[600, 95])
    batt_frames = make_digit_14_table(MET_W, MET_H, "bahnschrift.ttf", 14, COLOR_CREAM, MATTE_INK_BASE, axes=[600, 95])
    pct_frame = render_colorkey_text_frame("%", 10, MET_H, "bahnschrift.ttf", 14, COLOR_CREAM, MATTE_INK_BASE, axes=[600, 95])

    tick_trigger_frames = [Image.new("RGB", (2, 2), (0, 0, 0)), Image.new("RGB", (2, 2), (0, 0, 0))]

    # Widget coordinates (verified zero worst-case collisions)
    X_HOUR, X_MIN, Y_TIME = 18, 134, 66      # 18..106 and 134..222 -> crimson sun (78..162) overlaps lower inner arc!
    X_WEEK, X_DAY, X_MONTH, Y_DATE = 66, 116, 138, 13
    X_STEPS, Y_MET = 30, 252                 # 5-digit centered box 30..70 (center=50 under "STEPS" at 50)
    X_SEC, Y_SEC = 109, 250                  # 2 digits 109..131 (centered at 120 under "SEC")
    X_BATT, X_PCT = 174, 199                 # 3-digit box 174..198 + "%" 199..209 (zero overlap at 100%)

    # 2. Exact hardware-faithful Type 10 preview
    prev = bg.copy()
    prev = paste_colorkey(prev, hour_frames[5], (X_HOUR, Y_TIME))            # 2
    prev = paste_colorkey(prev, hour_frames[3], (X_HOUR + TIME_W, Y_TIME))   # 0
    prev = paste_colorkey(prev, min_frames[7], (X_MIN, Y_TIME))              # 4
    prev = paste_colorkey(prev, min_frames[8], (X_MIN + TIME_W, Y_TIME))     # 5
    prev = paste_colorkey(prev, overlay_img, (ov_x, ov_y))                   # Crimson sun + mountain ridge IN FRONT!

    prev = paste_colorkey(prev, week_frames[7], (X_WEEK, Y_DATE))            # SUN
    prev = paste_colorkey(prev, day_frames[5], (X_DAY, Y_DATE))              # 2
    prev = paste_colorkey(prev, day_frames[5], (X_DAY + DAY_W, Y_DATE))      # 2
    prev = paste_colorkey(prev, month_frames[22], (X_MONTH, Y_DATE))         # NOV

    for i, fi in enumerate([6, 7, 8, 10]):
        prev = paste_colorkey(prev, step_frames[fi], (X_STEPS + 4 + i * MET_W, Y_MET))
    prev = paste_colorkey(prev, sec_frames[6], (X_SEC, Y_SEC))
    prev = paste_colorkey(prev, sec_frames[5], (X_SEC + SEC_W, Y_SEC))
    prev = paste_colorkey(prev, batt_frames[11], (X_BATT + 4, Y_MET))
    prev = paste_colorkey(prev, batt_frames[9], (X_BATT + 4 + MET_W, Y_MET))
    prev = paste_colorkey(prev, pct_frame, (X_PCT, Y_MET))

    # 3. Strictly ascending entry table: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 25 < 29 < 33 < 34 < 49
    entries_meta = [
        {"type": 4,  "w": TIME_W,   "h": TIME_H,   "x": X_HOUR,  "y": Y_TIME, "anim_time": 0,   "frames": hour_frames},
        {"type": 5,  "w": TIME_W,   "h": TIME_H,   "x": X_MIN,   "y": Y_TIME, "anim_time": 0,   "frames": min_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": X_SEC,   "y": Y_SEC,  "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,      "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 34,       "h": DATE_H,   "x": X_MONTH, "y": Y_DATE, "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": DAY_W,    "h": DATE_H,   "x": X_DAY,   "y": Y_DATE, "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 34,       "h": DATE_H,   "x": X_WEEK,  "y": Y_DATE, "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,      "anim_time": 0,   "frames": [bg]},
        {"type": 25, "w": MET_W,    "h": MET_H,    "x": X_STEPS, "y": Y_MET,  "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": 2,        "h": 2,        "x": 0,       "y": 0,      "anim_time": 500, "frames": tick_trigger_frames},
        {"type": 33, "w": MET_W,    "h": MET_H,    "x": X_BATT,  "y": Y_MET,  "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 10,       "h": MET_H,    "x": X_PCT,   "y": Y_MET,  "anim_time": 0,   "frames": [pct_frame]},
        {"type": 49, "w": ov_w,     "h": ov_h,     "x": ov_x,    "y": ov_y,   "anim_time": 0,   "frames": [overlay_img]},
    ]

    out_bin = CUSTOM_DIR / "Sumi-e_Depth.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, CUSTOM_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_sumie_depth()
