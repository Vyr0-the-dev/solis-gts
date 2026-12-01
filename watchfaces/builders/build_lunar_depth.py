#!/usr/bin/env python3
"""
Lunar Depth Custom Watchface Compiler (sn_no=0x00F00007):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Apple Watch Portrait Depth-Effect: Giant condensed Bahnschrift numerals (Type 4/5) sit BEHIND
  the luminous crescent moon + colon foreground overlay (Type 49, hardware 0x0000 colorkey).
- Live ticking seconds (Type 6) driven by invisible 2x2 Type 29 tick trigger (anim_time=500ms).
- Dynamic top date: Weekday (Type 15) + Day (Type 13) + 24-frame Month (Type 12).
- Bottom obsidian mountain telemetry: Steps (Type 25), Live Seconds (Type 6), Battery (Type 33 + 34).
- Strict ascending entries: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 25 < 29 < 33 < 34 < 49.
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
    extract_moon_mask,
    load_font,
    make_digit_14_table,
    make_month_24_table,
    make_weekday_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

SN_NO = 0x00F00007
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom" / "Lunar Depth"

# Palette matched to the painting
COLOR_TIME = (232, 242, 255)
COLOR_COLON = (176, 208, 252)
COLOR_DATE = (220, 236, 255)
COLOR_SEC = (166, 208, 255)
COLOR_METRIC = (224, 238, 255)
COLOR_LABEL = (132, 164, 214)

MATTE_TOP = (24, 42, 82)
MATTE_SKY = (42, 68, 122)
MATTE_MOUNTAIN = (8, 13, 28)


def build_depth_overlay(moon_src: Image.Image, moon_mask: Image.Image) -> tuple[Image.Image, int, int]:
    """Build tight Type 49 foreground frame combining colon dots + luminous crescent moon."""
    # Combine moon mask with colon dots on full 240x280 canvas first, then crop to exact bounding box
    full_ov = Image.new("RGB", (SCREEN_W, SCREEN_H), (0, 0, 0))
    full_ov.paste(moon_src, (0, 0), moon_mask)

    d = ImageDraw.Draw(full_ov)
    # Two clean circular colon dots centered at x=120 between HH (18..102) and MM (138..222)
    d.ellipse([(117, 88), (123, 94)], fill=COLOR_COLON)
    d.ellipse([(117, 116), (123, 122)], fill=COLOR_COLON)

    bbox = full_ov.getbbox()
    assert bbox is not None, "Depth overlay bounding box is empty"
    x0, y0, x1, y1 = bbox
    cropped = full_ov.crop((x0, y0, x1, y1))
    return cropped, x0, y0


def build_lunar_depth() -> Path:
    print("Building Lunar Depth Watchface (Hardware RLE + Type 49 Moon Depth + Live Type 6 Seconds)...")
    src = Image.open(PAINTING_PATH).convert("RGB")

    # 1. Background (Type 17) + un-vignetted moon source for Type 49 depth overlay
    cropped_painting = crop_to_aspect(src, SCREEN_W, SCREEN_H, shift_x_frac=0.0, shift_y_frac=-0.015, zoom=1.02)
    moon_mask = extract_moon_mask(cropped_painting)
    bg = apply_vertical_vignette(cropped_painting, top_alpha=135, top_end=0.28, bot_alpha=195, bot_start=0.72)

    d_bg = ImageDraw.Draw(bg)
    d_bg.line([(28, 232), (212, 232)], fill=(70, 102, 155), width=1)
    f_lbl = load_font("bahnschrift.ttf", 10, [450, 95])
    d_bg.text((45, 243), "STEPS", font=f_lbl, fill=COLOR_LABEL, anchor="mm")
    d_bg.text((120, 243), "SEC", font=f_lbl, fill=COLOR_LABEL, anchor="mm")
    d_bg.text((195, 243), "BATT", font=f_lbl, fill=COLOR_LABEL, anchor="mm")

    # 2. Type 49 foreground overlay (crescent moon + colon dots)
    overlay_img, ov_x, ov_y = build_depth_overlay(cropped_painting, moon_mask)
    ov_w, ov_h = overlay_img.size

    # 3. Dynamic glyph tables (edges matted to local background to avoid dark 0x0000 colorkey halos)
    TIME_W, TIME_H = 42, 98
    hour_frames = make_digit_14_table(TIME_W, TIME_H, "bahnschrift.ttf", 112, COLOR_TIME, MATTE_SKY, axes=[650, 75])
    min_frames = make_digit_14_table(TIME_W, TIME_H, "bahnschrift.ttf", 112, COLOR_TIME, MATTE_SKY, axes=[650, 75])

    SEC_W, SEC_H = 11, 20
    sec_frames = make_digit_14_table(SEC_W, SEC_H, "bahnschrift.ttf", 18, COLOR_SEC, MATTE_MOUNTAIN, axes=[600, 90])

    DATE_H = 18
    week_frames = make_weekday_14_table(36, DATE_H, "bahnschrift.ttf", 14, COLOR_DATE, MATTE_TOP, axes=[500, 95])
    day_frames = make_digit_14_table(10, DATE_H, "bahnschrift.ttf", 14, COLOR_DATE, MATTE_TOP, axes=[500, 95])
    month_frames = make_month_24_table(36, DATE_H, "bahnschrift.ttf", 14, COLOR_DATE, MATTE_TOP, axes=[500, 95])

    MET_W, MET_H = 9, 16
    step_frames = make_digit_14_table(MET_W, MET_H, "bahnschrift.ttf", 14, COLOR_METRIC, MATTE_MOUNTAIN, axes=[450, 95])
    batt_frames = make_digit_14_table(MET_W, MET_H, "bahnschrift.ttf", 14, COLOR_METRIC, MATTE_MOUNTAIN, axes=[450, 95])
    pct_frame = render_colorkey_text_frame("%", 10, MET_H, "bahnschrift.ttf", 14, COLOR_METRIC, MATTE_MOUNTAIN, axes=[450, 95])

    # Invisible 2x2 transparent Type 29 tick trigger (anim_time=500ms) keeps Type 6 live every second
    tick_trigger_frames = [Image.new("RGB", (2, 2), (0, 0, 0)), Image.new("RGB", (2, 2), (0, 0, 0))]

    # Widget coordinates (verified zero worst-case overlap)
    X_HOUR, X_MIN, Y_TIME = 18, 138, 56
    X_WEEK, X_DAY, X_MONTH, Y_DATE = 68, 110, 136, 15
    X_STEPS, Y_MET = 22, 253       # 5-digit centered box 22..67 (center=44.5 under "STEPS" at 45)
    X_SEC, Y_SEC = 109, 251        # 2 digits 109..131 (centered at 120 under "SEC")
    X_BATT, X_PCT = 176, 204       # 3-digit box 176..203 + "%" 204..214 (zero overlap at 100%)

    # 4. Exact hardware-faithful Type 10 preview (composed strictly from compiled frames + 0x0000 colorkey)
    prev = bg.copy()
    prev = paste_colorkey(prev, hour_frames[5], (X_HOUR, Y_TIME))               # '2'
    prev = paste_colorkey(prev, hour_frames[3], (X_HOUR + TIME_W, Y_TIME))      # '0'
    prev = paste_colorkey(prev, min_frames[7], (X_MIN, Y_TIME))                 # '4'
    prev = paste_colorkey(prev, min_frames[8], (X_MIN + TIME_W, Y_TIME))        # '5'
    prev = paste_colorkey(prev, overlay_img, (ov_x, ov_y))                      # Crescent moon + colon IN FRONT!

    prev = paste_colorkey(prev, week_frames[7], (X_WEEK, Y_DATE))               # 'SUN'
    prev = paste_colorkey(prev, day_frames[5], (X_DAY, Y_DATE))                 # '2'
    prev = paste_colorkey(prev, day_frames[5], (X_DAY + 10, Y_DATE))            # '2'
    prev = paste_colorkey(prev, month_frames[22], (X_MONTH, Y_DATE))            # 'NOV'

    # Steps '3457' centered in 5-digit box (offset = (5-4)*9//2 = 4px)
    for idx, frame_i in enumerate([6, 7, 8, 10]):
        prev = paste_colorkey(prev, step_frames[frame_i], (X_STEPS + 4 + idx * MET_W, Y_MET))
    # Live seconds '32'
    prev = paste_colorkey(prev, sec_frames[6], (X_SEC, Y_SEC))
    prev = paste_colorkey(prev, sec_frames[5], (X_SEC + SEC_W, Y_SEC))
    # Battery '86%' centered in 3-digit box (offset = (3-2)*9//2 = 4px)
    prev = paste_colorkey(prev, batt_frames[11], (X_BATT + 4, Y_MET))
    prev = paste_colorkey(prev, batt_frames[9], (X_BATT + 4 + MET_W, Y_MET))
    prev = paste_colorkey(prev, pct_frame, (X_PCT, Y_MET))

    # 5. Strictly ascending entry table: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 25 < 29 < 33 < 34 < 49
    entries_meta = [
        {"type": 4,  "w": TIME_W,   "h": TIME_H,   "x": X_HOUR,  "y": Y_TIME, "anim_time": 0,   "frames": hour_frames},
        {"type": 5,  "w": TIME_W,   "h": TIME_H,   "x": X_MIN,   "y": Y_TIME, "anim_time": 0,   "frames": min_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": X_SEC,   "y": Y_SEC,  "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,      "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 36,       "h": DATE_H,   "x": X_MONTH, "y": Y_DATE, "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": 10,       "h": DATE_H,   "x": X_DAY,   "y": Y_DATE, "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 36,       "h": DATE_H,   "x": X_WEEK,  "y": Y_DATE, "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,      "anim_time": 0,   "frames": [bg]},
        {"type": 25, "w": MET_W,    "h": MET_H,    "x": X_STEPS, "y": Y_MET,  "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": 2,        "h": 2,        "x": 0,       "y": 0,      "anim_time": 500, "frames": tick_trigger_frames},
        {"type": 33, "w": MET_W,    "h": MET_H,    "x": X_BATT,  "y": Y_MET,  "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 10,       "h": MET_H,    "x": X_PCT,   "y": Y_MET,  "anim_time": 0,   "frames": [pct_frame]},
        {"type": 49, "w": ov_w,     "h": ov_h,     "x": ov_x,    "y": ov_y,   "anim_time": 0,   "frames": [overlay_img]},
    ]

    out_bin = CUSTOM_DIR / "Lunar_Depth.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, CUSTOM_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_lunar_depth()
