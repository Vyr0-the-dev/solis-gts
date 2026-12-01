#!/usr/bin/env python3
"""
Nocturne Editorial Custom Watchface Compiler (sn_no=0x00F00008):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Luxury editorial layout preserving the central crescent moon completely unobstructed.
- Palatino Bold lining serif digital time (Type 4/49/5) + champagne-gold live seconds (Type 6
  driven by invisible 2x2 Type 29 tick trigger @ 500ms).
- Bottom obsidian mountain canvas: dynamic Weekday/Day/Month (Types 15/13/12), Heart Rate (Type 19),
  Steps (Type 25), and Battery (Types 33/34) with zero worst-case collisions.
- Strict ascending entries: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 19 < 25 < 29 < 33 < 34 < 49.
"""

from __future__ import annotations

import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lunar_common import (
    PAINTING_PATH,
    REPO_ROOT,
    SCREEN_H,
    SCREEN_W,
    apply_vertical_vignette,
    crop_to_aspect,
    load_font,
    make_digit_14_table,
    make_month_24_table,
    make_weekday_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

SN_NO = 0x00F00008
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom" / "Nocturne Editorial"

COLOR_TIME = (242, 247, 255)
COLOR_GOLD = (242, 232, 206)
COLOR_SILVER = (226, 238, 255)
COLOR_MUTED = (146, 178, 224)
COLOR_HEART = (238, 128, 146)

MATTE_TOP = (20, 34, 68)
MATTE_MOUNTAIN = (8, 13, 26)


def build_nocturne_editorial() -> Path:
    print("Building Nocturne Editorial Watchface (Hardware RLE + Palatino Serif + Live Seconds + Full Telemetry)...")
    src = Image.open(PAINTING_PATH).convert("RGB")

    # 1. Background (Type 17): untouched central crescent moon, dark top/bottom vignettes
    bg = crop_to_aspect(src, SCREEN_W, SCREEN_H, shift_x_frac=0.0, shift_y_frac=0.0, zoom=1.0)
    bg = apply_vertical_vignette(bg, top_alpha=185, top_end=0.38, bot_alpha=210, bot_start=0.66)

    d_bg = ImageDraw.Draw(bg)
    # Luxury diamond ornament below time, above untouched crescent moon
    d_bg.line([(36, 82), (104, 82)], fill=(120, 148, 194), width=1)
    d_bg.polygon([(120, 78), (124, 82), (120, 86), (116, 82)], fill=COLOR_GOLD)
    d_bg.line([(136, 82), (204, 82)], fill=(120, 148, 194), width=1)

    # Subtle separator dot between Weekday and Day + divider line above bottom telemetry
    d_bg.ellipse([(106, 217), (108, 219)], fill=COLOR_GOLD)
    d_bg.line([(44, 234), (196, 234)], fill=(65, 92, 140), width=1)

    # Crisp static telemetry icons & STEPS sublabel baked on dark mountain base
    # Heart icon (left)
    d_bg.polygon([(22, 251), (24, 248), (27, 251), (30, 248), (32, 251), (27, 257)], fill=COLOR_HEART)
    # STEPS label (center)
    f_lbl = load_font("bahnschrift.ttf", 9, [450, 100])
    d_bg.text((120, 266), "STEPS", font=f_lbl, fill=COLOR_MUTED, anchor="mm")
    # Battery icon (right)
    d_bg.rectangle([(166, 248), (178, 256)], outline=COLOR_GOLD, width=1)
    d_bg.rectangle([(178, 250), (180, 254)], fill=COLOR_GOLD)
    d_bg.rectangle([(168, 250), (175, 254)], fill=COLOR_GOLD)

    # 2. Dynamic glyph tables
    TIME_W, TIME_H = 30, 52
    hour_frames = make_digit_14_table(TIME_W, TIME_H, "palab.ttf", 50, COLOR_TIME, MATTE_TOP)
    min_frames = make_digit_14_table(TIME_W, TIME_H, "palab.ttf", 50, COLOR_TIME, MATTE_TOP)
    colon_frame = render_colorkey_text_frame(":", 14, TIME_H, "palab.ttf", 48, COLOR_TIME, MATTE_TOP, baseline_ref="0")

    SEC_W, SEC_H = 13, 24
    sec_frames = make_digit_14_table(SEC_W, SEC_H, "pala.ttf", 22, COLOR_GOLD, MATTE_TOP)

    DATE_H = 18
    week_frames = make_weekday_14_table(34, DATE_H, "bahnschrift.ttf", 13, COLOR_GOLD, MATTE_MOUNTAIN, axes=[450, 100])
    day_frames = make_digit_14_table(10, DATE_H, "bahnschrift.ttf", 13, COLOR_GOLD, MATTE_MOUNTAIN, axes=[450, 100])
    month_frames = make_month_24_table(34, DATE_H, "bahnschrift.ttf", 13, COLOR_GOLD, MATTE_MOUNTAIN, axes=[450, 100])

    MET_W, MET_H = 9, 16
    hr_frames = make_digit_14_table(MET_W, MET_H, "bahnschrift.ttf", 13, COLOR_SILVER, MATTE_MOUNTAIN, axes=[500, 95])
    step_frames = make_digit_14_table(MET_W, MET_H, "bahnschrift.ttf", 13, COLOR_SILVER, MATTE_MOUNTAIN, axes=[500, 95])
    batt_frames = make_digit_14_table(MET_W, MET_H, "bahnschrift.ttf", 13, COLOR_SILVER, MATTE_MOUNTAIN, axes=[500, 95])
    pct_frame = render_colorkey_text_frame("%", 10, MET_H, "bahnschrift.ttf", 13, COLOR_SILVER, MATTE_MOUNTAIN, axes=[500, 95])

    # Invisible 2x2 Type 29 tick trigger (anim_time=500ms) drives live Type 6 seconds
    tick_trigger_frames = [Image.new("RGB", (2, 2), (0, 0, 0)), Image.new("RGB", (2, 2), (0, 0, 0))]

    # Widget coordinates (verified zero worst-case collisions)
    X_HOUR, X_COLON, X_MIN, Y_TIME = 34, 94, 108, 18
    X_SEC, Y_SEC = 176, 39
    X_WEEK, X_DAY, X_MONTH, Y_DATE = 64, 118, 144, 209
    Y_MET = 244
    X_HR = 36       # 3-digit centered box 36..63 (right of heart icon at 22..32)
    X_STEPS = 98    # 5-digit centered box 98..143 (center=120.5 directly above "STEPS" at 120)
    X_BATT = 183    # 3-digit centered box 183..210
    X_PCT = 211     # "%" at 211..221 (zero overlap at 100%)

    # 3. Exact hardware-faithful Type 10 preview
    prev = bg.copy()
    prev = paste_colorkey(prev, hour_frames[5], (X_HOUR, Y_TIME))              # '2'
    prev = paste_colorkey(prev, hour_frames[3], (X_HOUR + TIME_W, Y_TIME))     # '0'
    prev = paste_colorkey(prev, colon_frame, (X_COLON, Y_TIME))                # ':'
    prev = paste_colorkey(prev, min_frames[7], (X_MIN, Y_TIME))                # '4'
    prev = paste_colorkey(prev, min_frames[8], (X_MIN + TIME_W, Y_TIME))       # '5'
    prev = paste_colorkey(prev, sec_frames[6], (X_SEC, Y_SEC))                 # '3'
    prev = paste_colorkey(prev, sec_frames[5], (X_SEC + SEC_W, Y_SEC))         # '2'

    prev = paste_colorkey(prev, week_frames[7], (X_WEEK, Y_DATE))              # 'SUN'
    prev = paste_colorkey(prev, day_frames[5], (X_DAY, Y_DATE))                # '2'
    prev = paste_colorkey(prev, day_frames[5], (X_DAY + 10, Y_DATE))           # '2'
    prev = paste_colorkey(prev, month_frames[22], (X_MONTH, Y_DATE))           # 'NOV'

    # HR '78' centered in 3-digit box (+4px)
    prev = paste_colorkey(prev, hr_frames[10], (X_HR + 4, Y_MET))
    prev = paste_colorkey(prev, hr_frames[11], (X_HR + 4 + MET_W, Y_MET))
    # Steps '3457' centered in 5-digit box (+4px)
    for idx, frame_i in enumerate([6, 7, 8, 10]):
        prev = paste_colorkey(prev, step_frames[frame_i], (X_STEPS + 4 + idx * MET_W, Y_MET))
    # Battery '86%' centered in 3-digit box (+4px)
    prev = paste_colorkey(prev, batt_frames[11], (X_BATT + 4, Y_MET))
    prev = paste_colorkey(prev, batt_frames[9], (X_BATT + 4 + MET_W, Y_MET))
    prev = paste_colorkey(prev, pct_frame, (X_PCT, Y_MET))

    # 4. Strictly ascending entry table: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 19 < 25 < 29 < 33 < 34 < 49
    entries_meta = [
        {"type": 4,  "w": TIME_W,   "h": TIME_H,   "x": X_HOUR,  "y": Y_TIME, "anim_time": 0,   "frames": hour_frames},
        {"type": 5,  "w": TIME_W,   "h": TIME_H,   "x": X_MIN,   "y": Y_TIME, "anim_time": 0,   "frames": min_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": X_SEC,   "y": Y_SEC,  "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,      "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 34,       "h": DATE_H,   "x": X_MONTH, "y": Y_DATE, "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": 10,       "h": DATE_H,   "x": X_DAY,   "y": Y_DATE, "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 34,       "h": DATE_H,   "x": X_WEEK,  "y": Y_DATE, "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,      "anim_time": 0,   "frames": [bg]},
        {"type": 19, "w": MET_W,    "h": MET_H,    "x": X_HR,    "y": Y_MET,  "anim_time": 0,   "frames": hr_frames},
        {"type": 25, "w": MET_W,    "h": MET_H,    "x": X_STEPS, "y": Y_MET,  "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": 2,        "h": 2,        "x": 0,       "y": 0,      "anim_time": 500, "frames": tick_trigger_frames},
        {"type": 33, "w": MET_W,    "h": MET_H,    "x": X_BATT,  "y": Y_MET,  "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 10,       "h": MET_H,    "x": X_PCT,   "y": Y_MET,  "anim_time": 0,   "frames": [pct_frame]},
        {"type": 49, "w": 14,       "h": TIME_H,   "x": X_COLON, "y": Y_TIME, "anim_time": 0,   "frames": [colon_frame]},
    ]

    out_bin = CUSTOM_DIR / "Nocturne_Editorial.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, CUSTOM_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_nocturne_editorial()
