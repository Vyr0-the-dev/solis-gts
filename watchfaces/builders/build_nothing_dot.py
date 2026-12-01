#!/usr/bin/env python3
"""
Nothing Dot Custom Watchface Compiler (sn_no=0x00F00009):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Square-native pure AMOLED black layout modeled directly on the approved v1 Nothing Dot design:
  - Top status pill: pulsing live red dot (Type 29, 2 frames @ 500ms) + dynamic SUN · 22 NOV (Types 15/13/12).
  - Left hero block: giant stacked 5x7 LED dot-matrix Hour (Type 4) over Minute (Type 5) with subtle
    unlit LED dot matrix baked into background.
  - Right vertical capsule: live ticking red 5x7 dot-matrix Seconds (Type 6, side-by-side matching
    firmware 0x04ABD4 layout) driven every second by the pulsing Type 29 red dot.
  - Bottom dual pills: Steps (Type 25) + red-outlined Battery % (Types 33/34, zero 100% overlap).
- Strict ascending entries: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 25 < 29 < 33 < 34.
"""

from __future__ import annotations

import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lunar_common import (
    DIGIT_CHARS,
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

SN_NO = 0x00F00009
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom" / "Nothing Dot"

COLOR_WHITE = (244, 246, 248)
COLOR_RED = (236, 32, 38)
COLOR_RED_DIM = (84, 16, 20)
COLOR_DOT_OFF = (26, 26, 31)
COLOR_RED_OFF = (38, 15, 18)
COLOR_PILL_BG = (14, 14, 18)
COLOR_PILL_RIM = (44, 46, 54)
COLOR_GREY = (134, 138, 148)

DOT_5X7 = {
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["01110", "10001", "00001", "00110", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
}


def make_dot_digit_table(
    cell_w: int,
    cell_h: int,
    pitch: int,
    radius: int,
    fg_color: tuple[int, int, int],
    off_color: tuple[int, int, int],
    bg_color: tuple[int, int, int],
) -> list[Image.Image]:
    """Render 14 crisp 5x7 LED dot-matrix frames (solid bg_color or 0x0000 colorkey)."""
    grid_w = 4 * pitch
    grid_h = 6 * pitch
    ox = (cell_w - grid_w) // 2
    oy = (cell_h - grid_h) // 2

    frames: list[Image.Image] = []
    for ch in DIGIT_CHARS:
        ss = 2
        im = Image.new("RGB", (cell_w * ss, cell_h * ss), bg_color)
        d = ImageDraw.Draw(im)
        grid = DOT_5X7[ch]
        for ry, row in enumerate(grid):
            for rx, bit in enumerate(row):
                cx = (ox + rx * pitch) * ss
                cy = (oy + ry * pitch) * ss
                r = radius * ss if bit == "1" else max(ss, int(radius * ss * 0.88))
                col = fg_color if bit == "1" else off_color
                d.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=col)
        frames.append(im.resize((cell_w, cell_h), Image.Resampling.LANCZOS))
    return frames


def make_pulse_led_frames(size: int = 12) -> list[Image.Image]:
    """2 frames for Type 29 pulsing red status dot in top pill: [bright red, dim dark red]."""
    frames: list[Image.Image] = []
    for col in (COLOR_RED, COLOR_RED_DIM):
        im = Image.new("RGB", (size, size), COLOR_PILL_BG)
        d = ImageDraw.Draw(im)
        d.ellipse([(1, 1), (size - 2, size - 2)], fill=col)
        frames.append(im)
    return frames


def build_nothing_dot() -> Path:
    print("Building Nothing Dot Watchface (Square AMOLED Dot-Matrix + Live Red Seconds + Pulsing LED)...")

    # 1. Background (Type 17): pure AMOLED black with signature Nothing capsules
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (0, 0, 0))
    d = ImageDraw.Draw(bg)

    # Top pill: SUN · 22 NOV (pulsing red LED sits at (28, 22))
    d.rounded_rectangle([(14, 13), (226, 43)], radius=15, fill=COLOR_PILL_BG, outline=COLOR_PILL_RIM, width=1)
    d.ellipse([(112, 27), (114, 29)], fill=COLOR_GREY)

    # Right vertical capsule for live red dot-matrix seconds (side-by-side 2 digits matching Type 6)
    d.rounded_rectangle([(152, 54), (226, 224)], radius=24, fill=COLOR_PILL_BG, outline=COLOR_PILL_RIM, width=1)
    # Minimal dot accent row above & below seconds inside capsule
    for dx in range(169, 211, 8):
        d.ellipse([(dx - 1, 78), (dx + 1, 80)], fill=(54, 20, 24))
        d.ellipse([(dx - 1, 188), (dx + 1, 190)], fill=(54, 20, 24))
    d.text((189, 206), "SEC", font=load_font("consolab.ttf", 11), fill=COLOR_GREY, anchor="mm")

    # Bottom dual pills: Steps (left) + red-outlined Battery (right)
    d.rounded_rectangle([(14, 236), (138, 266)], radius=15, fill=COLOR_PILL_BG, outline=COLOR_PILL_RIM, width=1)
    d.text((28, 251), "STP", font=load_font("consolab.ttf", 12), fill=COLOR_GREY, anchor="lm")

    d.rounded_rectangle([(146, 236), (226, 266)], radius=15, fill=COLOR_PILL_BG, outline=COLOR_RED, width=1)

    # 2. Dot-matrix & telemetry glyph tables
    # Hero stacked 20 / 45: each digit 62x78 (2 digits = 124px wide: x=18..142, 10px gap to right capsule!)
    TIME_W, TIME_H = 62, 78
    hour_frames = make_dot_digit_table(TIME_W, TIME_H, pitch=11, radius=4, fg_color=COLOR_WHITE, off_color=COLOR_DOT_OFF, bg_color=(0, 0, 0))
    min_frames = make_dot_digit_table(TIME_W, TIME_H, pitch=11, radius=4, fg_color=COLOR_WHITE, off_color=COLOR_DOT_OFF, bg_color=(0, 0, 0))

    # Red dot-matrix live seconds inside right capsule (x=152..226 = 74px wide -> 2 digits x 28px = 56px -> x=161..217!)
    SEC_W, SEC_H = 28, 44
    sec_frames = make_dot_digit_table(SEC_W, SEC_H, pitch=5, radius=2, fg_color=COLOR_RED, off_color=COLOR_RED_OFF, bg_color=COLOR_PILL_BG)

    DATE_H = 18
    DAY_W = 8
    week_frames = make_weekday_14_table(36, DATE_H, "consolab.ttf", 13, COLOR_WHITE, COLOR_PILL_BG)
    day_frames = make_digit_14_table(DAY_W, DATE_H, "consolab.ttf", 13, COLOR_WHITE, COLOR_PILL_BG)
    month_frames = make_month_24_table(36, DATE_H, "consolab.ttf", 13, COLOR_WHITE, COLOR_PILL_BG)

    MET_W, MET_H = 8, 18
    step_frames = make_digit_14_table(MET_W, MET_H, "consolab.ttf", 13, COLOR_WHITE, COLOR_PILL_BG)
    batt_frames = make_digit_14_table(MET_W, MET_H, "consolab.ttf", 13, COLOR_WHITE, COLOR_PILL_BG)
    pct_frame = render_colorkey_text_frame("%", 10, MET_H, "consolab.ttf", 13, COLOR_WHITE, COLOR_PILL_BG)

    led_frames = make_pulse_led_frames(12)

    # Widget coordinates (verified zero overlaps)
    X_TIME = 18
    Y_HOUR, Y_MIN = 56, 144
    X_SEC, Y_SEC = 161, 115      # 2 digits: 161..217 centered in capsule 152..226!
    X_LED, Y_LED = 26, 22        # Pulsing red dot inside top pill (14..226, 13..43)
    X_WEEK, X_DAY, X_MONTH, Y_DATE = 68, 121, 144, 19
    X_STEPS, Y_MET = 68, 242     # 5-digit centered box 68..108 (clean inside pill 14..138 after "STP")
    X_BATT, X_PCT = 167, 192     # 3-digit box 167..191 + "%" 192..202 (zero overlap at 100%, centered in 146..226!)

    # 3. Exact hardware-faithful Type 10 preview
    prev = bg.copy()
    prev = paste_colorkey(prev, led_frames[0], (X_LED, Y_LED))
    prev = paste_colorkey(prev, week_frames[7], (X_WEEK, Y_DATE))            # SUN
    prev = paste_colorkey(prev, day_frames[5], (X_DAY, Y_DATE))              # 2
    prev = paste_colorkey(prev, day_frames[5], (X_DAY + DAY_W, Y_DATE))      # 2
    prev = paste_colorkey(prev, month_frames[22], (X_MONTH, Y_DATE))         # NOV

    prev = paste_colorkey(prev, hour_frames[5], (X_TIME, Y_HOUR))            # 2
    prev = paste_colorkey(prev, hour_frames[3], (X_TIME + TIME_W, Y_HOUR))   # 0
    prev = paste_colorkey(prev, min_frames[7], (X_TIME, Y_MIN))              # 4
    prev = paste_colorkey(prev, min_frames[8], (X_TIME + TIME_W, Y_MIN))     # 5

    prev = paste_colorkey(prev, sec_frames[6], (X_SEC, Y_SEC))               # 3
    prev = paste_colorkey(prev, sec_frames[5], (X_SEC + SEC_W, Y_SEC))       # 2

    # Steps '3457' centered in 5-digit box (+4px)
    for i, fi in enumerate([6, 7, 8, 10]):
        prev = paste_colorkey(prev, step_frames[fi], (X_STEPS + 4 + i * MET_W, Y_MET))
    # Battery '86%' centered in 3-digit box (+4px)
    prev = paste_colorkey(prev, batt_frames[11], (X_BATT + 4, Y_MET))
    prev = paste_colorkey(prev, batt_frames[9], (X_BATT + 4 + MET_W, Y_MET))
    prev = paste_colorkey(prev, pct_frame, (X_PCT, Y_MET))

    # 4. Strictly ascending entry table: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 25 < 29 < 33 < 34
    entries_meta = [
        {"type": 4,  "w": TIME_W,   "h": TIME_H,   "x": X_TIME,  "y": Y_HOUR, "anim_time": 0,   "frames": hour_frames},
        {"type": 5,  "w": TIME_W,   "h": TIME_H,   "x": X_TIME,  "y": Y_MIN,  "anim_time": 0,   "frames": min_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": X_SEC,   "y": Y_SEC,  "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,      "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 36,       "h": DATE_H,   "x": X_MONTH, "y": Y_DATE, "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": DAY_W,    "h": DATE_H,   "x": X_DAY,   "y": Y_DATE, "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 36,       "h": DATE_H,   "x": X_WEEK,  "y": Y_DATE, "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,      "anim_time": 0,   "frames": [bg]},
        {"type": 25, "w": MET_W,    "h": MET_H,    "x": X_STEPS, "y": Y_MET,  "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": 12,       "h": 12,       "x": X_LED,   "y": Y_LED,  "anim_time": 500, "frames": led_frames},
        {"type": 33, "w": MET_W,    "h": MET_H,    "x": X_BATT,  "y": Y_MET,  "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 10,       "h": MET_H,    "x": X_PCT,   "y": Y_MET,  "anim_time": 0,   "frames": [pct_frame]},
    ]

    out_bin = CUSTOM_DIR / "Nothing_Dot.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, CUSTOM_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_nothing_dot()
