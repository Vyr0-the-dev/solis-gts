#!/usr/bin/env python3
"""
Spaceman Ported Watchface Compiler (sn_no=0x00F00017):
- Reverse-engineered from JieLi/HelloWatch `spaceman.di` (368x448, 15-frame animated astronaut)
  and ported faithfully to QCY Watch GTS (WA22GTSA / RH303LDV002985, 240x280 RGB565-BE RLE).
- Features preserved & upgraded with 100% live QCY watch telemetry:
  * Type 17 (240x280 RLE): Pure #000000 AMOLED background with crisp white Spaceman HUD grid,
    rocket, colon, slash, heart, shoe, moon/flame, and map-pin icons.
  * Type 8 (5-level Battery icon), Type 33+34 (live Battery %), Type 9 (2-frame BT connected link).
  * Types 4/5/6 (giant original 7-segment HH:MM + LIVE ticking SS!) & Type 16 (AM/PM in 12h mode).
  * Type 24 (15-frame original spinning Astronaut @ 100ms -> smooth 2.00 Hz loop + keeps Type 6 live!).
  * Types 15/13/11 (original 14-frame CN+EN Weekday reordered SUN..SAT + DD / MM date).
  * Types 19/25/30/47/48 (live Heart Rate BPM, Steps, Calories KCAL, Distance KM/MI — zero overlap).
- Strict ascending entries: 4 < 5 < 6 < 8 < 9 < 10 < 11 < 13 < 15 < 16 < 17 < 19 < 24 < 25 < 30 < 33 < 34 < 47 < 48.
"""

from __future__ import annotations

import sys
from pathlib import Path
from PIL import Image, ImageDraw

BUILDERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUILDERS_DIR.parents[1]
sys.path.insert(0, str(BUILDERS_DIR))
sys.path.insert(0, str(REPO_ROOT / "tools" / "re"))

from lunar_common import (
    SCREEN_H,
    SCREEN_W,
    load_font,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)
from unpack_jl_di import load_di

SN_NO = 0x00F00017
OUT_DIR = REPO_ROOT / "watchfaces" / "custom" / "Spaceman"

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)


def resolve_di_path() -> Path:
    candidates = [
        REPO_ROOT / "watchfaces" / "reference" / "dials" / "spaceman.di",
        Path(r"C:\Users\feaz\Downloads\spaceman.di"),
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError("spaceman.di not found in reference/dials or Downloads")


def scale_on_black(im: Image.Image, target_w: int, target_h: int, thresh: int = 24) -> Image.Image:
    """Resize high-contrast white-on-black sprite while preserving pure #000000 colorkey."""
    rgb = im.convert("RGB").resize((target_w, target_h), Image.Resampling.LANCZOS)
    out = Image.new("RGB", (target_w, target_h), BLACK)
    spx = rgb.load()
    opx = out.load()
    for y in range(target_h):
        for x in range(target_w):
            r, g, b = spx[x, y]
            if max(r, g, b) >= thresh:
                opx[x, y] = (r, g, b)
    return out


def build_digit_14_on_black(
    digits_0_to_9: list[Image.Image],
    target_w: int,
    target_h: int,
) -> list[Image.Image]:
    """Pack decoded white-on-black 0..9 digits into QCY 14-slot table (- . / 0..9 :)."""
    font_sz = max(9, int(target_h * 0.78))
    dash = render_colorkey_text_frame("-", target_w, target_h, "bahnschrift.ttf", font_sz, WHITE, BLACK, axes=[600, 100])
    dot = render_colorkey_text_frame(".", target_w, target_h, "bahnschrift.ttf", font_sz, WHITE, BLACK, axes=[600, 100])
    slash = render_colorkey_text_frame("/", target_w, target_h, "bahnschrift.ttf", font_sz, WHITE, BLACK, axes=[600, 100])
    colon = render_colorkey_text_frame(":", target_w, target_h, "bahnschrift.ttf", font_sz, WHITE, BLACK, axes=[600, 100])
    conv = [scale_on_black(im, target_w, target_h, thresh=22) for im in digits_0_to_9]
    return [dash, dot, slash, *conv, colon]


def build_background(bg_src: Image.Image) -> Image.Image:
    """Scale original Spaceman background to 240x280 and clean static H/M sleep placeholders."""
    bg = bg_src.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(bg)

    # Clean old static 'H' and 'M' sleep labels in Row 2 (leaving divider lines & moon/pin intact)
    # Row 2 inner box on 240x280 is roughly y=226..248, x=56..182
    d.rectangle([(56, 226), (182, 247)], fill=BLACK)

    # Re-sharpen the thin gray HUD separator lines cleanly at 1px so LANCZOS never leaves them dim
    line_col = (108, 112, 120)
    d.line([(0, 60), (239, 60)], fill=line_col, width=1)        # below top bar
    d.line([(97, 0), (97, 60)], fill=line_col, width=1)         # top vertical divider
    d.line([(0, 224), (239, 224)], fill=line_col, width=1)      # above bottom rows
    d.line([(45, 250), (186, 250)], fill=line_col, width=1)     # between row 2 & row 3
    d.line([(45, 250), (45, 279)], fill=line_col, width=1)      # bottom-left vertical step
    d.line([(186, 224), (186, 250)], fill=line_col, width=1)    # right pin divider

    # Draw crisp "KCAL" unit label inside Row 2 right side (x=130..176, y=232)
    kcal_font = load_font("bahnschrift.ttf", 11, axes=[600, 100])
    d.text((132, 232), "KCAL", font=kcal_font, fill=(190, 196, 206))

    # Draw subtle "BAT" micro-label centered above Battery % readout (x=116..158 -> cx=137)
    bat_font = load_font("bahnschrift.ttf", 9, axes=[600, 100])
    d.text((129, 13), "BAT", font=bat_font, fill=(156, 162, 174))

    return bg


def build_spaceman() -> Path:
    di_path = resolve_di_path()
    wf = load_di(di_path)
    print(f"Building Spaceman from {di_path.name} ({wf.canvas_w}x{wf.canvas_h}) -> 240x280 QCY GTS...")

    bg = build_background(wf.get_frames(wf.records[0])[0])

    # 1. Top bar: Battery 5-level icon (Type 8), Battery % (Types 33+34), BT link (Type 9)
    BAT_W, BAT_H = 29, 16
    bat_frames = [scale_on_black(im, BAT_W, BAT_H, thresh=26) for im in wf.get_frames(wf.find_record(102))]
    X_BAT_ICON, Y_BAT_ICON = 24, 38

    BT_W, BT_H = 28, 16
    bt_raw = wf.get_frames(wf.find_record(101))
    # Verified from official QCY dials: Type 9 frame 0 = CONNECTED, frame 1 = DISCONNECTED
    # spaceman.di rec3: f0 = disconnected (broken), f1 = connected (linked) -> swap [1, 0]!
    bt_frames = [scale_on_black(bt_raw[1], BT_W, BT_H, thresh=26), scale_on_black(bt_raw[0], BT_W, BT_H, thresh=26)]
    X_BT, Y_BT = 188, 25

    # Small digits from rec11 (17x22) for Battery %, Date, Kcal, Distance
    rec_small = wf.find_record(154)

    BPCT_W, BPCT_H = 10, 14
    bpct_frames = build_digit_14_on_black(wf.get_frames(rec_small), BPCT_W, BPCT_H)
    pct_sym = render_colorkey_text_frame("%", 11, BPCT_H, "bahnschrift.ttf", 12, WHITE, BLACK, axes=[600, 100])
    # Battery Type 33 reserves 3 digits (30px) at x=116..146, '%' at x=147..158 (zero overlap with BT@188!)
    X_BPCT, X_PCT_SYM, Y_BPCT = 116, 147, 27

    # 2. Hero Time Row: HH (Type 4), MM (Type 5), live SS (Type 6), AM/PM (Type 16)
    # Original HH/MM 48x85 pitch 60 -> QCY 32x53 (2 digits = 64px)
    BIG_W, BIG_H = 32, 53
    big_frames = build_digit_14_on_black(wf.get_frames(wf.find_record(50)), BIG_W, BIG_H)
    X_HH, X_MM, Y_TIME = 16, 105, 72

    SEC_W, SEC_H = 18, 29
    sec_frames = build_digit_14_on_black(wf.get_frames(wf.find_record(59)), SEC_W, SEC_H)
    X_SS, Y_SS = 186, 96

    AMPM_W, AMPM_H = 36, 15
    ampm_raw = wf.get_frames(wf.find_record(103))
    ampm_sc = [scale_on_black(ampm_raw[0], AMPM_W, AMPM_H, thresh=24), scale_on_black(ampm_raw[1], AMPM_W, AMPM_H, thresh=24)]
    # Type 16 requires 4 frames: 0=AM(CN), 1=PM(CN), 2=AM(EN), 3=PM(EN)
    ampm_frames = [ampm_sc[0], ampm_sc[1], ampm_sc[0], ampm_sc[1]]
    X_AMPM, Y_AMPM = 186, 68

    # 3. Middle Row: 15-Frame Animated Spinning Astronaut (Type 24 @ 100ms -> 2.00 Hz!) + Weekday + DD/MM
    ASTRO_W, ASTRO_H = 62, 61
    astro_frames = [scale_on_black(im, ASTRO_W, ASTRO_H, thresh=26) for im in wf.get_frames(wf.find_record(2))]
    X_ASTRO, Y_ASTRO = 44, 137

    WEEK_W, WEEK_H = 48, 19
    week_raw = wf.get_frames(wf.find_record(100))
    # spaceman.di rec8: f0..6 = CN MON..SUN, f7..13 = EN MON..SUN
    # QCY Type 15 contract: 0..6 = CN SUN..SAT, 7..13 = EN SUN..SAT
    week_reordered = [
        week_raw[6], week_raw[0], week_raw[1], week_raw[2], week_raw[3], week_raw[4], week_raw[5],
        week_raw[13], week_raw[7], week_raw[8], week_raw[9], week_raw[10], week_raw[11], week_raw[12],
    ]
    week_frames = [scale_on_black(im, WEEK_W, WEEK_H, thresh=24) for im in week_reordered]
    X_WEEK, Y_WEEK = 140, 140

    DATE_W, DATE_H = 11, 14
    date_frames = build_digit_14_on_black(wf.get_frames(rec_small), DATE_W, DATE_H)
    # BG '/' sits at x=156..165, y=165..181 -> Day at x=132..154, Month at x=167..189
    X_DAY, X_MONTH, Y_DATE = 132, 167, 166

    # 4. Telemetry Row 1: Heart Rate (Type 19, 3-digit centered) & Steps (Type 25, 5-digit centered)
    MED_W, MED_H = 11, 15
    med_frames = build_digit_14_on_black(wf.get_frames(wf.find_record(152)), MED_W, MED_H)
    # Heart icon sits at x=14..38 -> HR 3-digit box x=44..77
    # Shoe icon sits at x=148..172 -> Steps 5-digit box x=176..231
    X_HR, X_STEPS, Y_ROW1 = 44, 176, 205

    # 5. Bottom Row 2: Live Calories (Type 30, 4 digits) + static "KCAL"
    KCAL_W, KCAL_H = 11, 14
    kcal_frames = build_digit_14_on_black(wf.get_frames(rec_small), KCAL_W, KCAL_H)
    X_KCAL, Y_ROW2 = 82, 230

    # 6. Bottom Row 3: Live Distance (Type 47, 5 slots e.g. 12.34) + KM/MI unit (Type 48, 4 frames)
    DIST_W, DIST_H = 10, 14
    dist_frames = build_digit_14_on_black(wf.get_frames(rec_small), DIST_W, DIST_H)
    km_img = render_colorkey_text_frame("KM", 22, DIST_H, "bahnschrift.ttf", 11, (190, 196, 206), BLACK, axes=[600, 100])
    mi_img = render_colorkey_text_frame("MI", 22, DIST_H, "bahnschrift.ttf", 11, (190, 196, 206), BLACK, axes=[600, 100])
    dist_unit_frames = [km_img, mi_img, km_img, mi_img]
    X_DIST, X_DIST_UNIT, Y_ROW3 = 76, 130, 257

    # 7. Exact Hardware-Faithful Type 10 Preview
    prev = bg.copy()
    prev = paste_colorkey(prev, bat_frames[3], (X_BAT_ICON, Y_BAT_ICON))
    prev = paste_colorkey(prev, bpct_frames[11], (X_BPCT + 5, Y_BPCT))           # 8
    prev = paste_colorkey(prev, bpct_frames[9], (X_BPCT + 5 + BPCT_W, Y_BPCT))  # 6
    prev = paste_colorkey(prev, pct_sym, (X_PCT_SYM, Y_BPCT))                   # %
    prev = paste_colorkey(prev, bt_frames[0], (X_BT, Y_BT))                     # connected

    prev = paste_colorkey(prev, big_frames[4], (X_HH, Y_TIME))                  # 1
    prev = paste_colorkey(prev, big_frames[3], (X_HH + BIG_W, Y_TIME))          # 0
    prev = paste_colorkey(prev, big_frames[5], (X_MM, Y_TIME))                  # 2
    prev = paste_colorkey(prev, big_frames[8], (X_MM + BIG_W, Y_TIME))          # 5
    prev = paste_colorkey(prev, ampm_frames[2], (X_AMPM, Y_AMPM))               # AM
    prev = paste_colorkey(prev, sec_frames[6], (X_SS, Y_SS))                    # 3
    prev = paste_colorkey(prev, sec_frames[11], (X_SS + SEC_W, Y_SS))           # 8

    prev = paste_colorkey(prev, astro_frames[0], (X_ASTRO, Y_ASTRO))
    prev = paste_colorkey(prev, week_frames[8], (X_WEEK, Y_WEEK))               # MON
    prev = paste_colorkey(prev, date_frames[5], (X_DAY, Y_DATE))                # 2
    prev = paste_colorkey(prev, date_frames[8], (X_DAY + DATE_W, Y_DATE))       # 5
    prev = paste_colorkey(prev, date_frames[4], (X_MONTH, Y_DATE))              # 1
    prev = paste_colorkey(prev, date_frames[4], (X_MONTH + DATE_W, Y_DATE))     # 1

    # HR = 78 (centered in 3-digit box)
    prev = paste_colorkey(prev, med_frames[10], (X_HR + 5, Y_ROW1))
    prev = paste_colorkey(prev, med_frames[11], (X_HR + 5 + MED_W, Y_ROW1))
    # Steps = 6420 (centered in 5-digit box)
    for k, idx in enumerate([9, 7, 5, 3]):
        prev = paste_colorkey(prev, med_frames[idx], (X_STEPS + 5 + k * MED_W, Y_ROW1))
    # Kcal = 342
    for k, idx in enumerate([6, 7, 5]):
        prev = paste_colorkey(prev, kcal_frames[idx], (X_KCAL + 5 + k * KCAL_W, Y_ROW2))
    # Dist = 4.82 KM
    for k, idx in enumerate([7, 1, 11, 5]):
        prev = paste_colorkey(prev, dist_frames[idx], (X_DIST + k * DIST_W, Y_ROW3))
    prev = paste_colorkey(prev, dist_unit_frames[2], (X_DIST_UNIT, Y_ROW3))

    # 8. Strictly ascending entry table:
    # 4 < 5 < 6 < 8 < 9 < 10 < 11 < 13 < 15 < 16 < 17 < 19 < 24 < 25 < 30 < 33 < 34 < 47 < 48
    entries_meta = [
        {"type": 4,  "w": BIG_W,    "h": BIG_H,    "x": X_HH,        "y": Y_TIME,     "anim_time": 0,   "frames": big_frames},
        {"type": 5,  "w": BIG_W,    "h": BIG_H,    "x": X_MM,        "y": Y_TIME,     "anim_time": 0,   "frames": big_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": X_SS,        "y": Y_SS,       "anim_time": 0,   "frames": sec_frames},
        {"type": 8,  "w": BAT_W,    "h": BAT_H,    "x": X_BAT_ICON,  "y": Y_BAT_ICON, "anim_time": 0,   "frames": bat_frames},
        {"type": 9,  "w": BT_W,     "h": BT_H,     "x": X_BT,        "y": Y_BT,       "anim_time": 0,   "frames": bt_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,           "y": 0,          "anim_time": 0,   "frames": [prev]},
        {"type": 11, "w": DATE_W,   "h": DATE_H,   "x": X_MONTH,     "y": Y_DATE,     "anim_time": 0,   "frames": date_frames},
        {"type": 13, "w": DATE_W,   "h": DATE_H,   "x": X_DAY,       "y": Y_DATE,     "anim_time": 0,   "frames": date_frames},
        {"type": 15, "w": WEEK_W,   "h": WEEK_H,   "x": X_WEEK,      "y": Y_WEEK,     "anim_time": 0,   "frames": week_frames},
        {"type": 16, "w": AMPM_W,   "h": AMPM_H,   "x": X_AMPM,      "y": Y_AMPM,     "anim_time": 0,   "frames": ampm_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,           "y": 0,          "anim_time": 0,   "frames": [bg]},
        {"type": 19, "w": MED_W,    "h": MED_H,    "x": X_HR,        "y": Y_ROW1,     "anim_time": 0,   "frames": med_frames},
        {"type": 24, "w": ASTRO_W,  "h": ASTRO_H,  "x": X_ASTRO,     "y": Y_ASTRO,    "anim_time": 100, "frames": astro_frames},
        {"type": 25, "w": MED_W,    "h": MED_H,    "x": X_STEPS,     "y": Y_ROW1,     "anim_time": 0,   "frames": med_frames},
        {"type": 30, "w": KCAL_W,   "h": KCAL_H,   "x": X_KCAL,      "y": Y_ROW2,     "anim_time": 0,   "frames": kcal_frames},
        {"type": 33, "w": BPCT_W,   "h": BPCT_H,   "x": X_BPCT,      "y": Y_BPCT,     "anim_time": 0,   "frames": bpct_frames},
        {"type": 34, "w": 11,       "h": BPCT_H,   "x": X_PCT_SYM,   "y": Y_BPCT,     "anim_time": 0,   "frames": [pct_sym]},
        {"type": 47, "w": DIST_W,   "h": DIST_H,   "x": X_DIST,      "y": Y_ROW3,     "anim_time": 0,   "frames": dist_frames},
        {"type": 48, "w": 22,       "h": DIST_H,   "x": X_DIST_UNIT, "y": Y_ROW3,     "anim_time": 0,   "frames": dist_unit_frames},
    ]

    out_bin = OUT_DIR / "Spaceman.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, OUT_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_spaceman()
