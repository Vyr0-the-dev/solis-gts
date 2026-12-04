#!/usr/bin/env python3
"""
Batch QCY Watch GTS (WA22GTSA / 240x280 RGB565-BE RLE) Compiler for 5 JieLi / Colmi P71 User Picks:
  - 0x00F00024: Sage Copper   (05df4f676bd6fc63.di — Colmi P71 matte sage dial + copper indices & hands)
  - 0x00F00025: Layered Mint  (379691207ef416ce.di — paper-cut teal/mint analog + live Dist/HR/Day/Wk/Batt/Kcal/Steps)
  - 0x00F00026: Midnight Mist (93f42c5a71e62944.di — Colmi P71 dark smoke mist + white-bevel black & red hands)
  - 0x00F00027: Retro Palms   (a8878f67e50a6677.di — 70s striped sunset palms + live HH/MM/SS + Date/Month/Vertical Wk/Steps/Batt)
  - 0x00F00028: Blossom Type  (2431e7b8d46cf04f.di — pure AMOLED black + giant sculpted white flower-petal HH/MM typography)
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from PIL import Image, ImageDraw

BUILDERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUILDERS_DIR.parents[1]
REF_DIR = REPO_ROOT / "watchfaces" / "reference" / "dials"
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom"
DOWNLOADS_DIR = Path(r"C:\Users\feaz\Downloads")

sys.path.insert(0, str(BUILDERS_DIR))
sys.path.insert(0, str(REPO_ROOT / "tools" / "re"))

from build_cartier_santos import composite_rotated_hand
from build_pool_relax import rgba_matted_colorkey, rgba_to_colorkey_hand
from build_wfb_ports import make_hand_from_di
from lunar_common import (
    SCREEN_H,
    SCREEN_W,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)
from unpack_jl_di import load_di

CX, CY = SCREEN_W // 2, SCREEN_H // 2
BLACK = (0, 0, 0)


def resolve_di(filename: str) -> Path:
    ref_path = REF_DIR / filename
    if not ref_path.exists():
        dl_path = DOWNLOADS_DIR / filename
        if not dl_path.exists():
            raise FileNotFoundError(f"Missing source .di file: {ref_path} (and {dl_path})")
        REF_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dl_path, ref_path)
    return ref_path


def clamp_nonzero_rgb(img: Image.Image) -> Image.Image:
    """Prevent opaque dark/black pixels from quantizing to RGB565 0x0000 colorkey."""
    rgb = img.convert("RGB")
    raw = bytearray(rgb.tobytes())
    for i in range(0, len(raw), 3):
        if (raw[i] >> 3) == 0 and (raw[i + 1] >> 2) == 0 and (raw[i + 2] >> 3) == 0:
            raw[i] = 8
            raw[i + 1] = 8
            raw[i + 2] = 8
    return Image.frombytes("RGB", rgb.size, bytes(raw))


def opaque_tile(im: Image.Image, tw: int, th: int) -> Image.Image:
    """Resize opaque comp=2 tile cleanly and clamp dark ink away from 0x0000 colorkey."""
    res = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
    return clamp_nonzero_rgb(res)


def opaque_digit_14(
    digits_0_to_9: list[Image.Image],
    tw: int,
    th: int,
    dot_src: Image.Image | None = None,
    fg: tuple[int, int, int] = (240, 244, 248),
    matte: tuple[int, int, int] = (8, 8, 10),
) -> list[Image.Image]:
    """Build 14-frame QCY GTS digit table from opaque comp=2 glyphs."""
    fs = max(9, int(th * 0.78))
    dash = render_colorkey_text_frame("-", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    dot = (
        opaque_tile(dot_src, tw, th)
        if dot_src is not None
        else render_colorkey_text_frame(".", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    )
    slash = render_colorkey_text_frame("/", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    colon = render_colorkey_text_frame(":", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    conv = [opaque_tile(im, tw, th) for im in digits_0_to_9[:10]]
    return [dash, dot, slash, *conv, colon]


def colorkey_digit_14_on_black(
    digits_0_to_9: list[Image.Image],
    tw: int,
    th: int,
    pad_x: int = 0,
    pad_y: int = 0,
    black_cut: int = 14,
) -> list[Image.Image]:
    """Build 14-frame digit table from black-background glyphs (e.g. white text or flower petals)."""
    blank = Image.new("RGB", (tw, th), BLACK)
    inner_w = max(4, tw - pad_x * 2)
    inner_h = max(4, th - pad_y * 2)
    conv: list[Image.Image] = []
    for im in digits_0_to_9[:10]:
        scaled = im.convert("RGB").resize((inner_w, inner_h), Image.Resampling.LANCZOS)
        raw = bytearray(scaled.tobytes())
        for i in range(0, len(raw), 3):
            if raw[i] < black_cut and raw[i + 1] < black_cut and raw[i + 2] < black_cut:
                raw[i] = raw[i + 1] = raw[i + 2] = 0
        cleaned = Image.frombytes("RGB", (inner_w, inner_h), bytes(raw))
        frame = Image.new("RGB", (tw, th), BLACK)
        frame.paste(cleaned, (pad_x, pad_y))
        conv.append(frame)
    fs = max(9, int(th * 0.78))
    dot = render_colorkey_text_frame(".", tw, th, "bahnschrift.ttf", fs, (240, 240, 240), BLACK, axes=[600, 100])
    return [blank, dot, blank, *conv, blank]


def make_analog_p71_face(
    di_filename: str,
    sn_no: int,
    folder_name: str,
    bin_name: str,
    alpha_cut: int = 96,
) -> tuple[Path, Image.Image]:
    """Port a pure 3-hand Colmi P71 (240x284) analog watchface to QCY GTS (240x280)."""
    wf = load_di(resolve_di(di_filename))
    bg = wf.get_frames(wf.records[0])[0].convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    scale = SCREEN_H / wf.canvas_h

    h_img, hw, hh, hpiv = make_hand_from_di(wf, wf.find_record(54), scale, alpha_cut=alpha_cut)
    m_img, mw, mh, mpiv = make_hand_from_di(wf, wf.find_record(55), scale, alpha_cut=alpha_cut)
    s_img, sw, sh, spiv = make_hand_from_di(wf, wf.find_record(56), scale, alpha_cut=alpha_cut)

    prev = bg.copy()
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)  # 10:10
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 205.0)

    entries_meta = [
        {"type": 1,  "w": hw,       "h": hh,       "x": CX, "y": CY, "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw,       "h": mh,       "x": CX, "y": CY, "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw,       "h": sh,       "x": CX, "y": CY, "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,  "y": 0,  "anim_time": 0,  "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,  "y": 0,  "anim_time": 0,  "frames": [bg]},
    ]
    out_dir = CUSTOM_DIR / folder_name
    out_bin = out_dir / bin_name
    pack_and_compress_watchface(entries_meta, sn_no, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


def build_sage_copper() -> tuple[Path, Image.Image]:
    return make_analog_p71_face(
        "05df4f676bd6fc63.di",
        0x00F00024,
        "Sage Copper",
        "Sage_Copper.bin",
        alpha_cut=92,
    )


def build_midnight_mist() -> tuple[Path, Image.Image]:
    return make_analog_p71_face(
        "93f42c5a71e62944.di",
        0x00F00026,
        "Midnight Mist",
        "Midnight_Mist.bin",
        alpha_cut=84,
    )


def build_layered_mint() -> tuple[Path, Image.Image]:
    """0x00F00025: Layered Mint (from 379691207ef416ce.di — paper-cut teal/mint analog + 7 live metrics)."""
    wf = load_di(resolve_di("379691207ef416ce.di"))
    sy = SCREEN_H / wf.canvas_h
    bg = wf.get_frames(wf.records[0])[0].convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    h_img, hw, hh, hpiv = make_hand_from_di(wf, wf.find_record(54), sy, alpha_cut=88)
    m_img, mw, mh, mpiv = make_hand_from_di(wf, wf.find_record(55), sy, alpha_cut=88)
    s_img, sw, sh, spiv = make_hand_from_di(wf, wf.find_record(57), sy, alpha_cut=88)

    # All telemetry digit sets keep their exact matching paper-cut mint/lime tile background (zero colorkey halo!)
    DW, DH = 10, 12
    TEAL_INK = (16, 76, 102)
    LIME_BG = (198, 240, 152)
    MINT_BG = (156, 224, 176)
    MID_BG = (120, 206, 166)

    day_frames = opaque_digit_14(wf.get_frames(wf.find_record(53)), DW, DH, fg=TEAL_INK, matte=LIME_BG)
    batt_frames = opaque_digit_14(wf.get_frames(wf.find_record(104)), DW, DH, fg=TEAL_INK, matte=LIME_BG)
    step_frames = opaque_digit_14(wf.get_frames(wf.find_record(150)), DW, DH, fg=TEAL_INK, matte=MID_BG)
    kcal_frames = opaque_digit_14(wf.get_frames(wf.find_record(151)), DW, DH, fg=TEAL_INK, matte=MINT_BG)
    hr_frames = opaque_digit_14(wf.get_frames(wf.find_record(152)), DW, DH, fg=TEAL_INK, matte=MINT_BG)
    dist_src = wf.get_frames(wf.find_record(153))
    dist_frames = opaque_digit_14(dist_src[:10], DW, DH, dot_src=dist_src[10], fg=TEAL_INK, matte=MID_BG)

    # English weekday row in rec[2] is indices 7..13 (MON..SUN); QCY GTS Type 15 expects SUN..SAT x2 (14 frames)
    wk_all = wf.get_frames(wf.find_record(100))
    wk_en_sun_sat = [opaque_tile(wk_all[idx], 37, 16) for idx in [13, 7, 8, 9, 10, 11, 12]]
    wk_frames = wk_en_sun_sat * 2

    # Coordinates mapped cleanly to 240x280 icons (center-aligned firmware widgets Types 19, 25, 33 adjusted to icon right)
    X_DAY, Y_DAY = 166, int(round(137 * sy))          # 135
    X_WK, Y_WK = 195, int(round(135 * sy))            # 133
    X_DIST, Y_DIST = 98, int(round(40 * sy))          # 39
    X_HR, Y_HR = 98, int(round(58 * sy))              # 57
    X_BATT, Y_BATT = 105, int(round(166 * sy))        # 164 (3-digit centered above baked %)
    X_KCAL, Y_KCAL = 103, int(round(213 * sy))        # 210
    X_STEPS, Y_STEPS = 96, int(round(232 * sy))       # 229

    prev = bg.copy()
    # Distance: 24.58
    for k, idx in enumerate([5, 7, 1, 8, 11]):
        prev = paste_colorkey(prev, dist_frames[idx], (X_DIST + k * DW, Y_DIST))
    # HR: 68 (centered in 3-digit box -> offset 5px)
    for k, idx in enumerate([9, 11]):
        prev = paste_colorkey(prev, hr_frames[idx], (X_HR + 5 + k * DW, Y_HR))
    # Day: 09 + MON
    prev = paste_colorkey(prev, day_frames[3], (X_DAY, Y_DAY))
    prev = paste_colorkey(prev, day_frames[12], (X_DAY + DW, Y_DAY))
    prev = paste_colorkey(prev, wk_frames[8], (X_WK, Y_WK))
    # Batt: 100
    for k, idx in enumerate([4, 3, 3]):
        prev = paste_colorkey(prev, batt_frames[idx], (X_BATT + k * DW, Y_BATT))
    # Kcal: 819
    for k, idx in enumerate([11, 4, 12]):
        prev = paste_colorkey(prev, kcal_frames[idx], (X_KCAL + k * DW, Y_KCAL))
    # Steps: 32768
    for k, idx in enumerate([6, 5, 10, 9, 11]):
        prev = paste_colorkey(prev, step_frames[idx], (X_STEPS + k * DW, Y_STEPS))
    # Analog hands on top (10:10:26 — keeps 100% battery center readout unobstructed in preview)
    prev = composite_rotated_hand(prev, h_img, hpiv, 305.0)
    prev = composite_rotated_hand(prev, m_img, mpiv, 60.0)
    prev = composite_rotated_hand(prev, s_img, spiv, 152.0)

    # Strictly ascending: 1 < 2 < 3 < 10 < 13 < 15 < 17 < 19 < 25 < 30 < 33 < 47
    entries_meta = [
        {"type": 1,  "w": hw,       "h": hh,       "x": CX,      "y": CY,      "pivot_y": hpiv, "anim_time": 0, "frames": [h_img]},
        {"type": 2,  "w": mw,       "h": mh,       "x": CX,      "y": CY,      "pivot_y": mpiv, "anim_time": 0, "frames": [m_img]},
        {"type": 3,  "w": sw,       "h": sh,       "x": CX,      "y": CY,      "pivot_y": spiv, "anim_time": 0, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,       "anim_time": 0,  "frames": [prev]},
        {"type": 13, "w": DW,       "h": DH,       "x": X_DAY,   "y": Y_DAY,   "anim_time": 0,  "frames": day_frames},
        {"type": 15, "w": 37,       "h": 16,       "x": X_WK,    "y": Y_WK,    "anim_time": 0,  "frames": wk_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,       "anim_time": 0,  "frames": [bg]},
        {"type": 19, "w": DW,       "h": DH,       "x": X_HR,    "y": Y_HR,    "anim_time": 0,  "frames": hr_frames},
        {"type": 25, "w": DW,       "h": DH,       "x": X_STEPS, "y": Y_STEPS, "anim_time": 0,  "frames": step_frames},
        {"type": 30, "w": DW,       "h": DH,       "x": X_KCAL,  "y": Y_KCAL,  "anim_time": 0,  "frames": kcal_frames},
        {"type": 33, "w": DW,       "h": DH,       "x": X_BATT,  "y": Y_BATT,  "anim_time": 0,  "frames": batt_frames},
        {"type": 47, "w": DW,       "h": DH,       "x": X_DIST,  "y": Y_DIST,  "anim_time": 0,  "frames": dist_frames},
    ]
    out_dir = CUSTOM_DIR / "Layered Mint"
    out_bin = out_dir / "Layered_Mint.bin"
    pack_and_compress_watchface(entries_meta, 0x00F00025, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


def build_retro_palms() -> tuple[Path, Image.Image]:
    """0x00F00027: Retro Palms (from a8878f67e50a6677.di — 70s sunset stripes + split HH/MM + live SS + vertical weekday)."""
    wf = load_di(resolve_di("a8878f67e50a6677.di"))
    sy = SCREEN_H / wf.canvas_h
    bg = wf.get_frames(wf.records[0])[0].convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # Top bar: Day (T13) + Month (T12, reordered from alphabetical source [JAN,JAN,OCT,NOV,DEC,FEB..SEP] -> JAN..DEC x2!)
    SW_D, SH_D = 12, 20
    day_frames = colorkey_digit_14_on_black(wf.get_frames(wf.find_record(53)), SW_D, SH_D)
    m_src = wf.get_frames(wf.find_record(52))
    month_order = [1, 5, 6, 7, 8, 9, 10, 11, 12, 2, 3, 4]  # JAN..DEC verified visually
    MW, MH = 42, 20
    month_12 = [m_src[idx].convert("RGB").resize((MW, MH), Image.Resampling.LANCZOS) for idx in month_order]
    month_frames = month_12 * 2

    # Live Seconds (T6) in the far-left orange stripe + tiny 2x2 Type 29 keep-alive trigger
    sec_frames = opaque_digit_14(wf.get_frames(wf.find_record(59)), SW_D, SH_D, fg=(255, 255, 255), matte=(222, 86, 40))
    trig_f0 = Image.new("RGB", (2, 2), (8, 8, 8))
    trig_f1 = Image.new("RGB", (2, 2), (16, 12, 8))

    # Split giant HH / MM digits (Types 57, 58, 59, 60) matching each retro color stripe!
    BW, BH = 25, 45
    h1_frames = opaque_digit_14(wf.get_frames(wf.find_record(62)), BW, BH, fg=(8, 8, 8), matte=(222, 86, 40))
    h2_frames = opaque_digit_14(wf.get_frames(wf.find_record(63)), BW, BH, fg=(8, 8, 8), matte=(234, 212, 168))
    m1_frames = opaque_digit_14(wf.get_frames(wf.find_record(64)), BW, BH, fg=(8, 8, 8), matte=(106, 174, 158))
    m2_frames = opaque_digit_14(wf.get_frames(wf.find_record(65)), BW, BH, fg=(8, 8, 8), matte=(228, 192, 92))

    # Vertical weekday (Type 15): source 0..6 = MON..SUN -> reorder [6, 0..5] (SUN..SAT) x2!
    wk_src = wf.get_frames(wf.find_record(100))
    WKW, WKH = 18, 85
    wk_7 = [opaque_tile(wk_src[idx], WKW, WKH) for idx in [6, 0, 1, 2, 3, 4, 5]]
    wk_frames = wk_7 * 2

    # Bottom black telemetry bar: clear baked static '%' on bg so live T33 + T34 never double-draw
    bg_draw = ImageDraw.Draw(bg)
    bg_draw.rectangle([170, 234, 236, 266], fill=BLACK)

    step_frames = colorkey_digit_14_on_black(wf.get_frames(wf.find_record(150)), SW_D, SH_D)
    batt_frames = colorkey_digit_14_on_black(wf.get_frames(wf.find_record(104)), SW_D, SH_D)
    pct_sym = render_colorkey_text_frame("%", 11, SH_D, "bahnschrift.ttf", 17, (255, 255, 255), BLACK, axes=[700, 100])

    Y_TOP = int(round(7 * sy))      # 7
    Y_MID = int(round(44 * sy))     # 42
    Y_BOT = int(round(253 * sy))    # 239
    X_DAY, X_MON = 90, 132
    X_SS = 9
    X_H1, X_H2, X_WK, X_M1, X_M2 = 46, 85, 121, 169, 207
    X_STEPS = 48
    X_BATT = 172
    X_PCT = X_BATT + SW_D * 3 + 1

    prev = bg.copy()
    prev = paste_colorkey(prev, day_frames[3], (X_DAY, Y_TOP))
    prev = paste_colorkey(prev, day_frames[12], (X_DAY + SW_D, Y_TOP))
    prev = paste_colorkey(prev, month_frames[8], (X_MON, Y_TOP))          # SEP.
    prev = paste_colorkey(prev, sec_frames[6], (X_SS, Y_MID))             # 3
    prev = paste_colorkey(prev, sec_frames[7], (X_SS + SW_D, Y_MID))      # 4
    prev = paste_colorkey(prev, h1_frames[4], (X_H1, Y_MID))              # 1
    prev = paste_colorkey(prev, h2_frames[3], (X_H2, Y_MID))              # 0
    prev = paste_colorkey(prev, wk_frames[8], (X_WK, Y_MID))              # MONDAY
    prev = paste_colorkey(prev, m1_frames[3], (X_M1, Y_MID))              # 0
    prev = paste_colorkey(prev, m2_frames[11], (X_M2, Y_MID))             # 8
    for k, idx in enumerate([6, 5, 10, 9, 11]):                           # 32768
        prev = paste_colorkey(prev, step_frames[idx], (X_STEPS + k * SW_D, Y_BOT))
    for k, idx in enumerate([4, 3, 3]):                                   # 100
        prev = paste_colorkey(prev, batt_frames[idx], (X_BATT + k * SW_D, Y_BOT))
    prev = paste_colorkey(prev, pct_sym, (X_PCT, Y_BOT))

    # Strictly ascending: 6 < 10 < 12 < 13 < 15 < 17 < 25 < 29 < 33 < 34 < 57 < 58 < 59 < 60
    entries_meta = [
        {"type": 6,  "w": SW_D,     "h": SH_D,     "x": X_SS,    "y": Y_MID, "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,     "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": MW,       "h": MH,       "x": X_MON,   "y": Y_TOP, "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": SW_D,     "h": SH_D,     "x": X_DAY,   "y": Y_TOP, "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": WKW,      "h": WKH,      "x": X_WK,    "y": Y_MID, "anim_time": 0,   "frames": wk_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,     "anim_time": 0,   "frames": [bg]},
        {"type": 25, "w": SW_D,     "h": SH_D,     "x": X_STEPS, "y": Y_BOT, "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": 2,        "h": 2,        "x": 0,       "y": 0,     "anim_time": 100, "frames": [trig_f0, trig_f1]},
        {"type": 33, "w": SW_D,     "h": SH_D,     "x": X_BATT,  "y": Y_BOT, "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 11,       "h": SH_D,     "x": X_PCT,   "y": Y_BOT, "anim_time": 0,   "frames": [pct_sym]},
        {"type": 57, "w": BW,       "h": BH,       "x": X_H1,    "y": Y_MID, "anim_time": 0,   "frames": h1_frames},
        {"type": 58, "w": BW,       "h": BH,       "x": X_H2,    "y": Y_MID, "anim_time": 0,   "frames": h2_frames},
        {"type": 59, "w": BW,       "h": BH,       "x": X_M1,    "y": Y_MID, "anim_time": 0,   "frames": m1_frames},
        {"type": 60, "w": BW,       "h": BH,       "x": X_M2,    "y": Y_MID, "anim_time": 0,   "frames": m2_frames},
    ]
    out_dir = CUSTOM_DIR / "Retro Palms"
    out_bin = out_dir / "Retro_Palms.bin"
    pack_and_compress_watchface(entries_meta, 0x00F00027, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


def build_blossom_type() -> tuple[Path, Image.Image]:
    """0x00F00028: Blossom Type (from 2431e7b8d46cf04f.di — pure AMOLED black + giant white flower-petal HH/MM)."""
    wf = load_di(resolve_di("2431e7b8d46cf04f.di"))
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)

    # Original digits are 145x187 on 320x376 -> scale ~0.70 into 108x134 cells (with 3px inner horizontal margin)
    DW, DH = 108, 134
    digits_14 = colorkey_digit_14_on_black(wf.get_frames(wf.records[0]), DW, DH, pad_x=3, pad_y=2, black_cut=10)
    X_TIME = (SCREEN_W - DW * 2) // 2  # 12
    Y_HH, Y_MM = 6, 140

    prev = bg.copy()
    prev = paste_colorkey(prev, digits_14[4], (X_TIME, Y_HH))          # 1
    prev = paste_colorkey(prev, digits_14[3], (X_TIME + DW, Y_HH))     # 0
    prev = paste_colorkey(prev, digits_14[3], (X_TIME, Y_MM))          # 0
    prev = paste_colorkey(prev, digits_14[11], (X_TIME + DW, Y_MM))    # 8

    # Strictly ascending: 4 < 5 < 10 < 17
    entries_meta = [
        {"type": 4,  "w": DW,       "h": DH,       "x": X_TIME, "y": Y_HH, "anim_time": 0, "frames": digits_14},
        {"type": 5,  "w": DW,       "h": DH,       "x": X_TIME, "y": Y_MM, "anim_time": 0, "frames": digits_14},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,      "y": 0,    "anim_time": 0, "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,      "y": 0,    "anim_time": 0, "frames": [bg]},
    ]
    out_dir = CUSTOM_DIR / "Blossom Type"
    out_bin = out_dir / "Blossom_Type.bin"
    pack_and_compress_watchface(entries_meta, 0x00F00028, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


def build_misty_pines() -> tuple[Path, Image.Image]:
    """0x00F00029: Misty Pines (from 22ed0f7b37119c3b.di — true 3-plane pine forest parallax depth via Type 49)."""
    wf = load_di(resolve_di("22ed0f7b37119c3b.di"))
    sx = SCREEN_W / wf.canvas_w
    sy = SCREEN_H / wf.canvas_h

    bg_base = wf.get_frames(wf.records[0])[0].convert("RGBA").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    mid_src = wf.get_frames(wf.records[2])[0]
    fg_src = wf.get_frames(wf.records[6])[0]

    mid_x, mid_y = int(round(wf.records[2].x * sx)), int(round(wf.records[2].y * sy))
    mid_w, mid_h = SCREEN_W - mid_x, SCREEN_H - mid_y
    mid_layer = mid_src.resize((mid_w, mid_h), Image.Resampling.LANCZOS)

    fg_x, fg_y = int(round(wf.records[6].x * sx)), int(round(wf.records[6].y * sy))
    fg_w, fg_h = SCREEN_W - fg_x, SCREEN_H - fg_y
    fg_layer = fg_src.resize((fg_w, fg_h), Image.Resampling.LANCZOS)

    # Bake full middle pines into BG so MM (Type 5) sits cleanly IN FRONT OF middle pines
    bg_rgba = bg_base.copy()
    bg_rgba.alpha_composite(mid_layer, (mid_x, mid_y))
    bg = bg_rgba.convert("RGB")

    # Digits HH (Type 4) & MM (Type 5) — keep safe 18px left margin so '1' never clips on bezel corner
    DW, DH = 68, 72
    X_HH, Y_HH = 18, int(round(wf.records[1].y * sy))    # (18, 82) -> 18..154
    X_MM, Y_MM = 56, int(round(wf.records[3].y * sy))    # (56, 170) -> 56..192
    d_src = wf.get_frames(wf.records[1])
    blank_d = Image.new("RGB", (DW, DH), BLACK)
    hh_digits = [rgba_matted_colorkey(im, DW, DH, (112, 128, 114), alpha_cut=56) for im in d_src]
    mm_digits = [rgba_matted_colorkey(im, DW, DH, (44, 58, 38), alpha_cut=56) for im in d_src]
    hh_frames = [blank_d, blank_d, blank_d, *hh_digits, blank_d]
    mm_frames = [blank_d, blank_d, blank_d, *mm_digits, blank_d]

    # Top date: Weekday (Type 15, MON..SUN -> SUN..SAT x2) + Day (Type 13)
    SKY_MATTE = (234, 238, 234)
    WKW, WKH = 76, 20
    X_WK, Y_DATE = int(round(wf.records[5].x * sx)), int(round(wf.records[5].y * sy))  # (56, 37)
    wk_src = wf.get_frames(wf.records[5])
    wk_7 = [rgba_matted_colorkey(wk_src[i], WKW, WKH, SKY_MATTE, alpha_cut=48) for i in [6, 0, 1, 2, 3, 4, 5]]
    wk_frames = wk_7 * 2

    DAY_W, DAY_H = 20, 20
    X_DAY = int(round(wf.records[4].x * sx))  # 143
    day_src = wf.get_frames(wf.records[4])
    blank_day = Image.new("RGB", (DAY_W, DAY_H), BLACK)
    day_digits = [rgba_matted_colorkey(im, DAY_W, DAY_H, SKY_MATTE, alpha_cut=48) for im in day_src]
    day_frames = [blank_day, blank_day, blank_day, *day_digits, blank_day]

    # Type 49 combined 3-plane parallax foreground mask (draws AFTER Type 4 & Type 5):
    #   - y in [mid_y .. Y_MM-4]: middle pine tips overlapping HH (10)
    #   - y in [Y_MM-3 .. fg_y-1]: transparent so MM (08) stays ABOVE middle pines!
    #   - y in [fg_y .. SCREEN_H-1]: foreground pine canopy overlapping MM (08)
    # Strip semi-transparent pure-black shadow fringes (pal[0]=(0,0,0)) so only real green pine needles occlude digits!
    depth_rgba = Image.new("RGBA", (SCREEN_W, SCREEN_H - mid_y), (0, 0, 0, 0))
    mid_top_h = max(1, (Y_MM - 4) - mid_y)
    depth_rgba.alpha_composite(mid_layer.crop((0, 0, mid_w, mid_top_h)), (mid_x, 0))
    depth_rgba.alpha_composite(fg_layer, (fg_x, fg_y - mid_y))
    d_w, d_h = depth_rgba.size
    d_raw = depth_rgba.tobytes()
    d_out = bytearray(d_w * d_h * 3)
    for i in range(0, len(d_raw), 4):
        r, g, b, a = d_raw[i], d_raw[i + 1], d_raw[i + 2], d_raw[i + 3]
        if a < 148 or (r + g + b) < 28:
            continue
        if (r >> 3) == 0 and (g >> 2) == 0 and (b >> 3) == 0:
            r, g, b = 12, 16, 10
        o = (i // 4) * 3
        d_out[o], d_out[o + 1], d_out[o + 2] = r, g, b
    depth_rgb = Image.frombytes("RGB", (d_w, d_h), bytes(d_out))

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_frames[8], (X_WK, Y_DATE))          # MON
    prev = paste_colorkey(prev, day_frames[3], (X_DAY, Y_DATE))        # 0
    prev = paste_colorkey(prev, day_frames[12], (X_DAY + DAY_W, Y_DATE))  # 9
    prev = paste_colorkey(prev, hh_frames[4], (X_HH, Y_HH))            # 1
    prev = paste_colorkey(prev, hh_frames[3], (X_HH + DW, Y_HH))       # 0
    prev = paste_colorkey(prev, mm_frames[3], (X_MM, Y_MM))            # 0
    prev = paste_colorkey(prev, mm_frames[11], (X_MM + DW, Y_MM))      # 8
    prev = paste_colorkey(prev, depth_rgb, (0, mid_y))

    # Strictly ascending: 4 < 5 < 10 < 13 < 15 < 17 < 49
    entries_meta = [
        {"type": 4,  "w": DW,       "h": DH,               "x": X_HH,  "y": Y_HH,   "anim_time": 0, "frames": hh_frames},
        {"type": 5,  "w": DW,       "h": DH,               "x": X_MM,  "y": Y_MM,   "anim_time": 0, "frames": mm_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H,         "x": 0,     "y": 0,      "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": DAY_W,    "h": DAY_H,            "x": X_DAY, "y": Y_DATE, "anim_time": 0, "frames": day_frames},
        {"type": 15, "w": WKW,      "h": WKH,              "x": X_WK,  "y": Y_DATE, "anim_time": 0, "frames": wk_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H,         "x": 0,     "y": 0,      "anim_time": 0, "frames": [bg]},
        {"type": 49, "w": SCREEN_W, "h": SCREEN_H - mid_y, "x": 0,     "y": mid_y,  "anim_time": 0, "frames": [depth_rgb]},
    ]
    out_dir = CUSTOM_DIR / "Misty Pines"
    out_bin = out_dir / "Misty_Pines.bin"
    pack_and_compress_watchface(entries_meta, 0x00F00029, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


def build_all() -> list[tuple[str, Path, Image.Image]]:
    results = [
        ("Sage Copper", *build_sage_copper()),
        ("Layered Mint", *build_layered_mint()),
        ("Midnight Mist", *build_midnight_mist()),
        ("Retro Palms", *build_retro_palms()),
        ("Blossom Type", *build_blossom_type()),
        ("Misty Pines", *build_misty_pines()),
    ]
    # Save a side-by-side contact sheet for visual QA
    sheet = Image.new("RGB", (SCREEN_W * len(results) + 16 * (len(results) + 1), SCREEN_H + 54), (16, 18, 22))
    dr = ImageDraw.Draw(sheet)
    for idx, (name, _, prev) in enumerate(results):
        x = 16 + idx * (SCREEN_W + 16)
        sheet.paste(prev, (x, 38))
        dr.text((x + 4, 12), f"{idx + 1}. {name}", fill=(235, 240, 246))
    qa_path = Path(r"C:\Users\feaz\.gemini\antigravity\brain\fd75253b-743b-4823-aa53-3efee121ff30\scratch\new_5_di\built_5_previews.png")
    qa_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(qa_path)
    print(f"Saved {len(results)}-face visual QA sheet -> {qa_path}")
    return results


if __name__ == "__main__":
    build_all()
