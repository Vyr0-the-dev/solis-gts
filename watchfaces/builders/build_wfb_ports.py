#!/usr/bin/env python3
"""
Batch QCY Watch GTS (WA22GTSA / 240x280 RGB565-BE RLE) Compiler for 6 WatchFacebook Ports:
  - 0x00F00018: Cartier Geneve   (from cartier_geneve.di — skeleton hands + rotating 5-level battery subdial + Date)
  - 0x00F00019: Cronografo AWU   (from Cronografo AWU.di — Apple Watch Ultra chrono hands + orange 3h Date + Batt%)
  - 0x00F0001A: Mickey Watch     (from Mickey_Watch.di — rotating Mickey arms + blinking eyes T24 + tapping foot T29 + HH:MM + telemetry)
  - 0x00F0001B: NTD Nexus        (from NTD Series 05 Nexus.di — Nothing pill + 5-level dot battery + weather + steps + orbiting dot second hand)
  - 0x00F0001C: VRL Tactical     (from VRL-WFB-015.di — glowing purple/yellow tactical skull analog + Date + Batt%)
  - 0x00F0001D: Mountain Sunset  (from VRL-WFB-1538.tbwf — sunset peaks + original Aaa/Bbb HH:MM:SS live seconds + telemetry)
"""

from __future__ import annotations

import json
import math
import sys
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw

BUILDERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUILDERS_DIR.parents[1]
REF_DIR = REPO_ROOT / "watchfaces" / "reference" / "dials"
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom"

sys.path.insert(0, str(BUILDERS_DIR))
sys.path.insert(0, str(REPO_ROOT / "tools" / "re"))

from build_cartier_santos import composite_rotated_hand
from build_pool_relax import rgba_matted_colorkey, rgba_to_colorkey_hand
from lunar_common import (
    SCREEN_H,
    SCREEN_W,
    load_font,
    make_digit_14_table,
    make_weekday_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)
from unpack_jl_di import DiRecord, DiWatchface, load_di

CX, CY = SCREEN_W // 2, SCREEN_H // 2
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)


def make_hand_from_di(
    wf: DiWatchface,
    rec: DiRecord,
    scale: float,
    alpha_cut: int = 96,
    cap_img: Image.Image | None = None,
) -> tuple[Image.Image, int, int, int]:
    """Extract & uniformly scale an analog hand centered horizontally on exact w//2."""
    src = wf.get_frames(rec)[0]
    piv_x = rec.param & 0xFFFF
    piv_y = (rec.param >> 16) & 0xFFFF
    half_w = max(piv_x, src.width - piv_x)
    centered = Image.new("RGBA", (half_w * 2, src.height), (0, 0, 0, 0))
    centered.alpha_composite(src, (half_w - piv_x, 0))
    if cap_img is not None:
        centered.alpha_composite(cap_img, (half_w - cap_img.width // 2, piv_y - cap_img.height // 2))
    tw = max(4, (int(round(centered.width * scale)) // 2) * 2)
    th = max(8, int(round(centered.height * scale)))
    t_piv_y = max(2, min(th - 2, int(round(piv_y * scale))))
    hand_rgb = rgba_to_colorkey_hand(centered, tw, th, alpha_cut=alpha_cut)
    return hand_rgb, tw, th, t_piv_y


def digit_14_from_rgba(
    digits_0_to_9: list[Image.Image],
    tw: int,
    th: int,
    matte: tuple[int, int, int],
    fg: tuple[int, int, int],
    alpha_cut: int = 44,
    dot_src: Image.Image | None = None,
) -> list[Image.Image]:
    fs = max(9, int(th * 0.76))
    dash = render_colorkey_text_frame("-", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    dot = (
        rgba_matted_colorkey(dot_src, tw, th, matte, alpha_cut=alpha_cut)
        if dot_src is not None
        else render_colorkey_text_frame(".", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    )
    slash = render_colorkey_text_frame("/", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    colon = render_colorkey_text_frame(":", tw, th, "bahnschrift.ttf", fs, fg, matte, axes=[600, 100])
    conv = [rgba_matted_colorkey(im, tw, th, matte, alpha_cut=alpha_cut) for im in digits_0_to_9[:10]]
    return [dash, dot, slash, *conv, colon]


def scale_rgba_to_black(im: Image.Image, tw: int, th: int, alpha_cut: int = 40) -> Image.Image:
    """Alpha-composite onto pure black and threshold dim edge noise cleanly."""
    bg = Image.new("RGBA", im.size, (0, 0, 0, 255))
    bg.alpha_composite(im)
    down = bg.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
    if alpha_cut <= 0:
        return down
    out = Image.new("RGB", (tw, th), BLACK)
    spx = down.load()
    opx = out.load()
    for y in range(th):
        for x in range(tw):
            r, g, b = spx[x, y]
            if max(r, g, b) >= alpha_cut:
                opx[x, y] = (r, g, b)
    return out


def make_weather_16_from_7(frames_7: list[Image.Image], tw: int, th: int, matte: tuple[int, int, int]) -> list[Image.Image]:
    """Map 7-frame JL weather icons into QCY's 16-slot Type 20 table."""
    conv = [rgba_matted_colorkey(im, tw, th, matte, alpha_cut=48) for im in frames_7]
    # QCY Type 20: 0=sun, 1=partly cloudy, 2=cloudy, 3=overcast, 4-8=rain, 9-12=snow, 13-15=fog/haze
    mapping = [0, 1, 2, 2, 3, 4, 4, 4, 4, 5, 5, 5, 5, 6, 6, 2]
    return [conv[i % len(conv)] for i in mapping]


# ==============================================================================
# 1. CARTIER GENEVE (0x00F00018)
# ==============================================================================
def build_cartier_geneve() -> tuple[Path, Image.Image]:
    wf = load_di(REF_DIR / "cartier_geneve.di")
    sx, sy = SCREEN_W / wf.canvas_w, SCREEN_H / wf.canvas_h
    bg = wf.get_frames(wf.records[0])[0].convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # 6-o'clock rotating battery gauge (rec1: 13 frames -> 5 QCY levels: 0, 3, 6, 9, 12)
    rec_bat = wf.records[1]
    bw, bh = int(round(rec_bat.w * sx)), int(round(rec_bat.h * sy))
    bx, by = int(round(rec_bat.x * sx)), int(round(rec_bat.y * sy))
    bat_src = wf.get_frames(rec_bat)
    bat_frames = [rgba_matted_colorkey(bat_src[i], bw, bh, (24, 26, 30), alpha_cut=56) for i in [0, 3, 6, 9, 12]]

    # 6-o'clock white date window (rec2: 18x40 @ 167,388)
    rec_day = wf.records[2]
    dw, dh = int(round(rec_day.w * sx)), int(round(rec_day.h * sy))
    dx, dy = int(round(rec_day.x * sx)), int(round(rec_day.y * sy))
    day_frames = digit_14_from_rgba(wf.get_frames(rec_day), dw, dh, (242, 242, 242), (24, 24, 28), alpha_cut=48)

    # Hands (Types 1/2/3 — uniform scale sy=0.625, integrate rec6 center cap into Type 3)
    h_img, h_w, h_h, h_piv = make_hand_from_di(wf, wf.records[3], sy)
    m_img, m_w, m_h, m_piv = make_hand_from_di(wf, wf.records[4], sy)
    cap = wf.get_frames(wf.records[6])[0]
    s_img, s_w, s_h, s_piv = make_hand_from_di(wf, wf.records[5], sy, cap_img=cap)

    prev = bg.copy()
    prev = paste_colorkey(prev, bat_frames[3], (bx, by))
    prev = paste_colorkey(prev, day_frames[5], (dx, dy))
    prev = paste_colorkey(prev, day_frames[8], (dx + dw, dy))
    prev = composite_rotated_hand(prev, h_img, h_piv, 305.0)
    prev = composite_rotated_hand(prev, m_img, m_piv, 58.0)
    prev = composite_rotated_hand(prev, s_img, s_piv, 145.0)

    entries = [
        {"type": 1,  "w": h_w, "h": h_h, "x": CX, "y": CY, "pivot_y": h_piv, "frames": [h_img]},
        {"type": 2,  "w": m_w, "h": m_h, "x": CX, "y": CY, "pivot_y": m_piv, "frames": [m_img]},
        {"type": 3,  "w": s_w, "h": s_h, "x": CX, "y": CY, "pivot_y": s_piv, "frames": [s_img]},
        {"type": 8,  "w": bw,  "h": bh,  "x": bx, "y": by, "anim_time": 0,   "frames": bat_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": dw,  "h": dh,  "x": dx, "y": dy, "anim_time": 0,   "frames": day_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    out_dir = CUSTOM_DIR / "Cartier Geneve"
    out_bin = out_dir / "Cartier_Geneve.bin"
    pack_and_compress_watchface(entries, 0x00F00018, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


# ==============================================================================
# 2. CRONOGRAFO AWU (0x00F00019)
# ==============================================================================
def build_cronografo_awu() -> tuple[Path, Image.Image]:
    wf = load_di(REF_DIR / "Cronografo AWU.di")
    sx, sy = SCREEN_W / wf.canvas_w, SCREEN_H / wf.canvas_h
    bg = wf.get_frames(wf.records[0])[0].convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # Bake static decorative subdial hands (rec2 @ 183,158 & rec3 @ 182,285) cleanly onto bg at 12h
    bg_rgba = bg.convert("RGBA")
    for srec in [wf.records[2], wf.records[3]]:
        sim = wf.get_frames(srec)[0]
        sw, sh = max(4, int(round(sim.width * sy))), max(8, int(round(sim.height * sy)))
        s_piv_x = int(round((srec.param & 0xFFFF) * sy))
        s_piv_y = int(round(((srec.param >> 16) & 0xFFFF) * sy))
        bg_rgba.alpha_composite(
            sim.resize((sw, sh), Image.Resampling.LANCZOS),
            (int(round(srec.x * sx)) - s_piv_x, int(round(srec.y * sy)) - s_piv_y),
        )
    bg = bg_rgba.convert("RGB")

    # 3-o'clock orange Day circle (rec1: 27x19 @ 246,215, pitch 14)
    rec_day = wf.records[1]
    dw, dh = 10, 12
    dx, dy = 160, 134
    # Crop tight around orange digits (original has whitespace on right)
    day_cropped = []
    for im in wf.get_frames(rec_day):
        bb = im.getbbox()
        c = im.crop((0, 0, 17, im.height)) if bb else im
        day_cropped.append(c)
    day_frames = digit_14_from_rgba(day_cropped, dw, dh, (24, 24, 26), (255, 118, 42), alpha_cut=44)

    # Bottom-left live Battery % cleanly in dark corner outside minute ticks
    B_W, B_H = 7, 11
    batt_frames = make_digit_14_table(B_W, B_H, "bahnschrift.ttf", 10, (220, 224, 232), BLACK, axes=[600, 100])
    pct_sym = render_colorkey_text_frame("%", 8, B_H, "bahnschrift.ttf", 10, (255, 118, 42), BLACK, axes=[600, 100])
    X_BATT, X_PCT, Y_BATT = 4, 25, 218

    # Main Apple Watch Ultra Chronograph hands (rec4, rec5, rec6)
    h_img, h_w, h_h, h_piv = make_hand_from_di(wf, wf.records[4], sy)
    m_img, m_w, m_h, m_piv = make_hand_from_di(wf, wf.records[5], sy)
    s_img, s_w, s_h, s_piv = make_hand_from_di(wf, wf.records[6], sy)

    prev = bg.copy()
    prev = paste_colorkey(prev, day_frames[5], (dx, dy))
    prev = paste_colorkey(prev, day_frames[8], (dx + dw, dy))
    prev = paste_colorkey(prev, batt_frames[11], (X_BATT + 4, Y_BATT))
    prev = paste_colorkey(prev, batt_frames[9], (X_BATT + 4 + B_W, Y_BATT))
    prev = paste_colorkey(prev, pct_sym, (X_PCT, Y_BATT))
    prev = composite_rotated_hand(prev, h_img, h_piv, 304.0)
    prev = composite_rotated_hand(prev, m_img, m_piv, 56.0)
    prev = composite_rotated_hand(prev, s_img, s_piv, 152.0)

    entries = [
        {"type": 1,  "w": h_w, "h": h_h, "x": CX, "y": CY, "pivot_y": h_piv, "frames": [h_img]},
        {"type": 2,  "w": m_w, "h": m_h, "x": CX, "y": CY, "pivot_y": m_piv, "frames": [m_img]},
        {"type": 3,  "w": s_w, "h": s_h, "x": CX, "y": CY, "pivot_y": s_piv, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": dw,  "h": dh,  "x": dx, "y": dy, "anim_time": 0,   "frames": day_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 33, "w": B_W, "h": B_H, "x": X_BATT, "y": Y_BATT, "anim_time": 0, "frames": batt_frames},
        {"type": 34, "w": 8,   "h": B_H, "x": X_PCT,  "y": Y_BATT, "anim_time": 0, "frames": [pct_sym]},
    ]
    out_dir = CUSTOM_DIR / "Cronografo AWU"
    out_bin = out_dir / "Cronografo_AWU.bin"
    pack_and_compress_watchface(entries, 0x00F00019, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


# ==============================================================================
# 3. MICKEY WATCH (0x00F0001A)
# ==============================================================================
def build_mickey_watch() -> tuple[Path, Image.Image]:
    wf = load_di(REF_DIR / "Mickey_Watch.di")
    sx, sy = SCREEN_W / wf.canvas_w, SCREEN_H / wf.canvas_h

    # Compose static background layers (dial + numbers + Mickey body + 3 red corner arcs + km/pct tags)
    canvas = Image.new("RGBA", (wf.canvas_w, wf.canvas_h), (0, 0, 0, 255))
    for idx in [1, 2, 4, 7, 14, 20]:
        r = wf.records[idx]
        canvas.alpha_composite(wf.get_frames(r)[0], (r.x, r.y))
    bg = canvas.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # Animated blinking Mickey eyes (Type 24, 6 frames @ 100ms) & tapping foot (Type 29, 10 frames @ 100ms)
    # Composite each animation frame over its exact BG crop so colorkey edges blend seamlessly!
    r_eye = wf.records[5]
    ew, eh = max(8, int(round(r_eye.w * sx))), max(8, int(round(r_eye.h * sy)))
    ex, ey = int(round(r_eye.x * sx)), int(round(r_eye.y * sy))
    bg_eye_patch = bg.crop((ex, ey, ex + ew, ey + eh)).convert("RGBA")
    eye_frames = []
    for f in wf.get_frames(r_eye):
        p = bg_eye_patch.copy()
        p.alpha_composite(f.resize((ew, eh), Image.Resampling.LANCZOS))
        eye_frames.append(p.convert("RGB"))

    r_foot = wf.records[6]
    fw, fh = max(16, int(round(r_foot.w * sx))), max(16, int(round(r_foot.h * sy)))
    fx, fy = int(round(r_foot.x * sx)), int(round(r_foot.y * sy))
    bg_foot_patch = bg.crop((fx, fy, fx + fw, fy + fh)).convert("RGBA")
    foot_frames = []
    for f in wf.get_frames(r_foot):
        p = bg_foot_patch.copy()
        p.alpha_composite(f.resize((fw, fh), Image.Resampling.LANCZOS))
        foot_frames.append(p.convert("RGB"))

    # Rotating Mickey Hour & Minute Arms (Types 1/2)
    h_img, h_w, h_h, h_piv = make_hand_from_di(wf, wf.records[3], sy, alpha_cut=108)
    m_img, m_w, m_h, m_piv = make_hand_from_di(wf, wf.records[8], sy, alpha_cut=108)

    # Bottom Digital Time HH:MM (Types 4, 49, 5)
    TW, TH, CW = 13, 22, 8
    time_frames = digit_14_from_rgba(wf.get_frames(wf.records[9]), TW, TH, (20, 20, 22), WHITE, alpha_cut=56)
    colon_f = rgba_matted_colorkey(wf.get_frames(wf.records[10])[0].crop((9, 0, 21, 36)), CW, TH, (20, 20, 22), alpha_cut=56)
    X_HH, X_COL, X_MM, Y_TM = 90, 116, 124, 231

    # Bottom Weekday (Type 15: g0 EN mon..sun -> SUN..SAT x2) & Day (Type 13)
    WW, WH = 26, 13
    wk_raw = wf.get_frames(wf.records[17])[:7]  # 0=mon..6=sun
    wk_reord = [wk_raw[6], wk_raw[0], wk_raw[1], wk_raw[2], wk_raw[3], wk_raw[4], wk_raw[5]] * 2
    week_frames = [rgba_matted_colorkey(im, WW, WH, (18, 18, 20), alpha_cut=56) for im in wk_reord]
    DW, DH = 9, 12
    day_frames = digit_14_from_rgba(wf.get_frames(wf.records[18]), DW, DH, (18, 18, 20), WHITE, alpha_cut=56)
    X_WK, X_DY, Y_DT = 97, 126, 255

    # Corner complications: Top-Left Steps (T25), Top-Right Battery % (T33+34), Bottom-Right Weather (T20+21)
    SW, SH = 8, 11
    sm_frames = digit_14_from_rgba(wf.get_frames(wf.records[21]), SW, SH, (16, 16, 18), WHITE, alpha_cut=52)
    pct_sym = render_colorkey_text_frame("%", 9, SH, "bahnschrift.ttf", 10, WHITE, (16, 16, 18), axes=[600, 100])
    X_STEPS, Y_STEPS = 12, 24      # 5 digits = 40px -> 12..52
    X_BATT, X_PCT, Y_BATT = 192, 216, 24  # 3 digits = 24px -> 192..216 + % 216..225

    W_W, W_H = 22, 19
    wth_frames = make_weather_16_from_7(wf.get_frames(wf.records[13]), W_W, W_H, (18, 18, 20))
    X_WTH, Y_WTH = 182, 246
    X_TMP, Y_TMP = 190, 232

    prev = bg.copy()
    prev = paste_colorkey(prev, eye_frames[0], (ex, ey))
    prev = paste_colorkey(prev, foot_frames[0], (fx, fy))
    prev = paste_colorkey(prev, time_frames[4], (X_HH, Y_TM))
    prev = paste_colorkey(prev, time_frames[3], (X_HH + TW, Y_TM))
    prev = paste_colorkey(prev, colon_f, (X_COL, Y_TM))
    prev = paste_colorkey(prev, time_frames[3], (X_MM, Y_TM))
    prev = paste_colorkey(prev, time_frames[11], (X_MM + TW, Y_TM))
    prev = paste_colorkey(prev, week_frames[8], (X_WK, Y_DT))
    prev = paste_colorkey(prev, day_frames[5], (X_DY, Y_DT))
    prev = paste_colorkey(prev, day_frames[8], (X_DY + DW, Y_DT))
    for k, idx in enumerate([9, 7, 5, 3]):
        prev = paste_colorkey(prev, sm_frames[idx], (X_STEPS + 4 + k * SW, Y_STEPS))
    prev = paste_colorkey(prev, sm_frames[11], (X_BATT + 4, Y_BATT))
    prev = paste_colorkey(prev, sm_frames[9], (X_BATT + 4 + SW, Y_BATT))
    prev = paste_colorkey(prev, pct_sym, (X_PCT, Y_BATT))
    prev = paste_colorkey(prev, wth_frames[1], (X_WTH, Y_WTH))
    prev = paste_colorkey(prev, sm_frames[5], (X_TMP, Y_TMP))
    prev = paste_colorkey(prev, sm_frames[5], (X_TMP + SW, Y_TMP))
    prev = composite_rotated_hand(prev, h_img, h_piv, 304.0)
    prev = composite_rotated_hand(prev, m_img, m_piv, 58.0)

    entries = [
        {"type": 1,  "w": h_w, "h": h_h, "x": CX, "y": CY, "pivot_y": h_piv, "frames": [h_img]},
        {"type": 2,  "w": m_w, "h": m_h, "x": CX, "y": CY, "pivot_y": m_piv, "frames": [m_img]},
        {"type": 4,  "w": TW,  "h": TH,  "x": X_HH, "y": Y_TM, "anim_time": 0, "frames": time_frames},
        {"type": 5,  "w": TW,  "h": TH,  "x": X_MM, "y": Y_TM, "anim_time": 0, "frames": time_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": DW,  "h": DH,  "x": X_DY, "y": Y_DT, "anim_time": 0, "frames": day_frames},
        {"type": 15, "w": WW,  "h": WH,  "x": X_WK, "y": Y_DT, "anim_time": 0, "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 20, "w": W_W, "h": W_H, "x": X_WTH, "y": Y_WTH, "anim_time": 0, "frames": wth_frames},
        {"type": 21, "w": SW,  "h": SH,  "x": X_TMP, "y": Y_TMP, "anim_time": 0, "frames": sm_frames},
        {"type": 24, "w": ew,  "h": eh,  "x": ex,    "y": ey,    "anim_time": 100, "frames": eye_frames},
        {"type": 25, "w": SW,  "h": SH,  "x": X_STEPS, "y": Y_STEPS, "anim_time": 0, "frames": sm_frames},
        {"type": 29, "w": fw,  "h": fh,  "x": fx,    "y": fy,    "anim_time": 100, "frames": foot_frames},
        {"type": 33, "w": SW,  "h": SH,  "x": X_BATT, "y": Y_BATT, "anim_time": 0, "frames": sm_frames},
        {"type": 34, "w": 9,   "h": SH,  "x": X_PCT,  "y": Y_BATT, "anim_time": 0, "frames": [pct_sym]},
        {"type": 49, "w": CW,  "h": TH,  "x": X_COL,  "y": Y_TM,   "anim_time": 0, "frames": [colon_f]},
    ]
    out_dir = CUSTOM_DIR / "Mickey Watch"
    out_bin = out_dir / "Mickey_Watch.bin"
    pack_and_compress_watchface(entries, 0x00F0001A, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


# ==============================================================================
# 4. NTD SERIES 05 NEXUS (0x00F0001B)
# ==============================================================================
def build_ntd_nexus() -> tuple[Path, Image.Image]:
    wf = load_di(REF_DIR / "NTD Series 05 Nexus.di")
    sx, sy = SCREEN_W / wf.canvas_w, SCREEN_H / wf.canvas_h

    canvas = Image.new("RGBA", (wf.canvas_w, wf.canvas_h), (0, 0, 0, 255))
    canvas.alpha_composite(wf.get_frames(wf.records[0])[0], (0, 0))
    # Lightning icon below left dot battery bar
    r_bolt = wf.records[1]
    canvas.alpha_composite(wf.get_frames(r_bolt)[0], (r_bolt.x, r_bolt.y))
    bg = canvas.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # Left vertical 10-dot Battery bar (rec9: 10 frames -> 5 QCY Type 8 levels)
    r_bat = wf.records[9]
    bw, bh = max(8, int(round(r_bat.w * sx))), int(round(r_bat.h * sy))
    bx, by = int(round(r_bat.x * sx)), int(round(r_bat.y * sy))
    bat_src = wf.get_frames(r_bat)
    bat_frames = [scale_rgba_to_black(bat_src[i], bw, bh, alpha_cut=20) for i in [0, 2, 5, 7, 9]]

    # Center pill top: orange dot-matrix Day (rec4 -> T13) & white dot-matrix Weekday (rec3 -> T15)
    r_day = wf.records[4]
    dw, dh = int(round(r_day.w * sx)), int(round(r_day.h * sy))
    dx, dy = CX - dw, int(round(r_day.y * sy))
    day_frames = digit_14_from_rgba(wf.get_frames(r_day), dw, dh, (24, 24, 26), (255, 86, 26), alpha_cut=40)

    r_wk = wf.records[3]
    ww, wh = int(round(r_wk.w * sx)), int(round(r_wk.h * sy))
    wx, wy = CX - ww // 2, int(round(r_wk.y * sy))
    wk_raw = wf.get_frames(r_wk)[:7]  # g0 EN MON..SUN
    wk_reord = [wk_raw[6], wk_raw[0], wk_raw[1], wk_raw[2], wk_raw[3], wk_raw[4], wk_raw[5]] * 2
    week_frames = [rgba_matted_colorkey(im, ww, wh, (24, 24, 26), alpha_cut=40) for im in wk_reord]

    # Bottom pill: Steps (rec5 -> T25, 5-digit centered box inside pill width ~68px -> w=12, h=22)
    STW, STH = 12, 22
    step_frames = digit_14_from_rgba(wf.get_frames(wf.records[5]), STW, STH, BLACK, WHITE, alpha_cut=40)
    X_STEP, Y_STEP = CX - (STW * 5) // 2, 218

    # Right dot-matrix Weather icon (rec6 -> T20) & Temp (rec7 -> T21)
    r_wth = wf.records[6]
    wtw, wth = int(round(r_wth.w * sx)), int(round(r_wth.h * sy))
    wtx, wty = int(round(r_wth.x * sx)), int(round(r_wth.y * sy))
    wth_frames = make_weather_16_from_7(wf.get_frames(r_wth), wtw, wth, BLACK)

    r_tmp = wf.records[7]
    tpw, tph = int(round(r_tmp.w * sx)), int(round(r_tmp.h * sy))
    tpx, tpy = wtx + wtw // 2 - tpw, int(round(r_tmp.y * sy))
    tmp_frames = digit_14_from_rgba(wf.get_frames(r_tmp), tpw, tph, BLACK, WHITE, alpha_cut=40)

    # Hands: Bold orange/white Hour (rec2 -> T1), Minute (rec10 -> T2), plus smooth orbiting orange dot Second hand (T3)!
    h_img, h_w, h_h, h_piv = make_hand_from_di(wf, wf.records[2], sy)
    m_img, m_w, m_h, m_piv = make_hand_from_di(wf, wf.records[10], sy)

    # Orbiting orange dot second hand (radius 131px clears top of pill & Day digit cleanly!)
    s_w, s_h, s_piv = 10, 136, 131
    s_rgba = Image.new("RGBA", (s_w * 4, s_h * 4), (0, 0, 0, 0))
    sd = ImageDraw.Draw(s_rgba)
    sd.ellipse([(1 * 4, 1 * 4), (9 * 4, 9 * 4)], fill=(255, 76, 22, 255))
    s_img = rgba_to_colorkey_hand(s_rgba, s_w, s_h, alpha_cut=110)

    prev = bg.copy()
    prev = paste_colorkey(prev, bat_frames[3], (bx, by))
    prev = paste_colorkey(prev, day_frames[5], (dx, dy))
    prev = paste_colorkey(prev, day_frames[8], (dx + dw, dy))
    prev = paste_colorkey(prev, week_frames[8], (wx, wy))
    for k, idx in enumerate([9, 7, 5, 3]):
        prev = paste_colorkey(prev, step_frames[idx], (X_STEP + 6 + k * STW, Y_STEP))
    prev = paste_colorkey(prev, wth_frames[1], (wtx, wty))
    prev = paste_colorkey(prev, tmp_frames[5], (tpx, tpy))
    prev = paste_colorkey(prev, tmp_frames[6], (tpx + tpw, tpy))
    prev = composite_rotated_hand(prev, h_img, h_piv, 305.0)
    prev = composite_rotated_hand(prev, m_img, m_piv, 56.0)
    prev = composite_rotated_hand(prev, s_img, s_piv, 0.0)

    entries = [
        {"type": 1,  "w": h_w, "h": h_h, "x": CX, "y": CY, "pivot_y": h_piv, "frames": [h_img]},
        {"type": 2,  "w": m_w, "h": m_h, "x": CX, "y": CY, "pivot_y": m_piv, "frames": [m_img]},
        {"type": 3,  "w": s_w, "h": s_h, "x": CX, "y": CY, "pivot_y": s_piv, "frames": [s_img]},
        {"type": 8,  "w": bw,  "h": bh,  "x": bx, "y": by, "anim_time": 0,   "frames": bat_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": dw,  "h": dh,  "x": dx, "y": dy, "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": ww,  "h": wh,  "x": wx, "y": wy, "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 20, "w": wtw, "h": wth, "x": wtx, "y": wty, "anim_time": 0, "frames": wth_frames},
        {"type": 21, "w": tpw, "h": tph, "x": tpx, "y": tpy, "anim_time": 0, "frames": tmp_frames},
        {"type": 25, "w": STW, "h": STH, "x": X_STEP, "y": Y_STEP, "anim_time": 0, "frames": step_frames},
    ]
    out_dir = CUSTOM_DIR / "NTD Nexus"
    out_bin = out_dir / "NTD_Nexus.bin"
    pack_and_compress_watchface(entries, 0x00F0001B, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


# ==============================================================================
# 5. VRL TACTICAL SKULL (0x00F0001C)
# ==============================================================================
def build_vrl_tactical() -> tuple[Path, Image.Image]:
    wf = load_di(REF_DIR / "VRL-WFB-015.di")
    sx, sy = SCREEN_W / wf.canvas_w, SCREEN_H / wf.canvas_h
    bg = wf.get_frames(wf.records[0])[0].convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # 3-o'clock Day box (rec4 @ 279,211, 21x24)
    r_day = wf.records[4]
    dw, dh = int(round(r_day.w * sx)), int(round(r_day.h * sy))
    dx, dy = int(round(r_day.x * sx)), int(round(r_day.y * sy))
    day_frames = digit_14_from_rgba(wf.get_frames(r_day), dw, dh, (28, 28, 36), WHITE, alpha_cut=44)

    # Hands (rec1, rec2, rec3 — purple/yellow luminous tactical hands)
    h_img, h_w, h_h, h_piv = make_hand_from_di(wf, wf.records[1], sy)
    m_img, m_w, m_h, m_piv = make_hand_from_di(wf, wf.records[2], sy)
    s_img, s_w, s_h, s_piv = make_hand_from_di(wf, wf.records[3], sy)

    prev = bg.copy()
    prev = paste_colorkey(prev, day_frames[5], (dx, dy))
    prev = paste_colorkey(prev, day_frames[8], (dx + dw, dy))
    prev = composite_rotated_hand(prev, h_img, h_piv, 304.0)
    prev = composite_rotated_hand(prev, m_img, m_piv, 56.0)
    prev = composite_rotated_hand(prev, s_img, s_piv, 148.0)

    entries = [
        {"type": 1,  "w": h_w, "h": h_h, "x": CX, "y": CY, "pivot_y": h_piv, "frames": [h_img]},
        {"type": 2,  "w": m_w, "h": m_h, "x": CX, "y": CY, "pivot_y": m_piv, "frames": [m_img]},
        {"type": 3,  "w": s_w, "h": s_h, "x": CX, "y": CY, "pivot_y": s_piv, "frames": [s_img]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": dw,  "h": dh,  "x": dx, "y": dy, "anim_time": 0,   "frames": day_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
    ]
    out_dir = CUSTOM_DIR / "VRL Tactical"
    out_bin = out_dir / "VRL_Tactical.bin"
    pack_and_compress_watchface(entries, 0x00F0001C, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


# ==============================================================================
# 6. MOUNTAIN SUNSET (0x00F0001D, from VRL-WFB-1538.tbwf)
# ==============================================================================
def build_mountain_sunset() -> tuple[Path, Image.Image]:
    tbwf_path = REF_DIR / "VRL-WFB-1538.tbwf"
    with zipfile.ZipFile(tbwf_path, "r") as zf:
        def load_zip_img(rel: str) -> Image.Image:
            for info in zf.infolist():
                if info.filename.lstrip("/\\") == rel:
                    from io import BytesIO
                    return Image.open(BytesIO(zf.read(info.filename))).convert("RGBA")
            raise FileNotFoundError(rel)

        dial = load_zip_img("resourceImage/dial.png")
        aaa_digits = [load_zip_img(f"resourceCharacter/Aaa/_{i}.png") for i in range(10)]
        aaa_colon = load_zip_img("resourceCharacter/Aaa/_colon.png")
        bbb_digits = [load_zip_img(f"resourceCharacter/Bbb/_{i}.png") for i in range(10)]

    # Fit the 466x466 round sunset artwork cleanly into the upper 240x240 of 240x280 pure black canvas
    bg_rgba = Image.new("RGBA", (SCREEN_W, SCREEN_H), (0, 0, 0, 255))
    dial_scaled = dial.resize((240, 240), Image.Resampling.LANCZOS)
    bg_rgba.alpha_composite(dial_scaled, (0, 14))
    bg = bg_rgba.convert("RGB")

    # Hero Digital Time HH:MM (Aaa crisp white) + live orange SS (Bbb) at y=162..208
    TW, TH, CW = 30, 44, 14
    hhmm_frames = digit_14_from_rgba(aaa_digits, TW, TH, BLACK, WHITE, alpha_cut=36)
    colon_f = rgba_matted_colorkey(aaa_colon, CW, TH, BLACK, alpha_cut=36)
    SW, SH = 20, 32
    sec_frames = digit_14_from_rgba(bbb_digits, SW, SH, BLACK, (255, 140, 34), alpha_cut=36)
    X_HH, X_COL, X_MM, X_SS = 22, 82, 96, 170
    Y_TM, Y_SS = 166, 178

    # Tiny invisible/subtle 2-frame breathing orange dot trigger (Type 29 @ 100ms) so Type 6 seconds tick LIVE!
    t29_f0 = Image.new("RGB", (4, 4), (255, 128, 24))
    t29_f1 = Image.new("RGB", (4, 4), (160, 72, 12))

    # Bottom Weekday + Day (Types 15 & 13)
    ORANGE = (255, 148, 42)
    WW, WH = 38, 16
    week_frames = make_weekday_14_table(WW, WH, "bahnschrift.ttf", 13, ORANGE, BLACK, axes=[600, 100])
    DW, DH = 11, 16
    day_frames = make_digit_14_table(DW, DH, "bahnschrift.ttf", 13, WHITE, BLACK, axes=[600, 100])
    X_WK, X_DY, Y_DT = 84, 128, 226

    # Top telemetry around the sunset rays (Steps T25, Battery T33+34, Kcal T30, HR T19)
    MW, MH = 9, 13
    met_frames = make_digit_14_table(MW, MH, "bahnschrift.ttf", 11, WHITE, BLACK, axes=[600, 100])
    pct_sym = render_colorkey_text_frame("%", 9, MH, "bahnschrift.ttf", 11, ORANGE, BLACK, axes=[600, 100])
    X_BATT, X_PCT, Y_BATT = 104, 131, 30       # top-center above sun
    X_STEP, Y_STEP = 18, 62                    # near shoe icon left (5x9=45px)
    X_KCAL, Y_KCAL = 178, 62                   # near flame icon right (4x9=36px)
    X_HR, Y_HR = 18, 118                       # below heart icon left (3x9=27px)

    prev = bg.copy()
    prev = paste_colorkey(prev, met_frames[11], (X_BATT + 4, Y_BATT))
    prev = paste_colorkey(prev, met_frames[9], (X_BATT + 4 + MW, Y_BATT))
    prev = paste_colorkey(prev, pct_sym, (X_PCT, Y_BATT))
    for k, idx in enumerate([9, 7, 5, 3]):
        prev = paste_colorkey(prev, met_frames[idx], (X_STEP + 4 + k * MW, Y_STEP))
    for k, idx in enumerate([6, 7, 5]):
        prev = paste_colorkey(prev, met_frames[idx], (X_KCAL + 4 + k * MW, Y_KCAL))
    prev = paste_colorkey(prev, met_frames[10], (X_HR + 4, Y_HR))
    prev = paste_colorkey(prev, met_frames[11], (X_HR + 4 + MW, Y_HR))

    prev = paste_colorkey(prev, hhmm_frames[4], (X_HH, Y_TM))
    prev = paste_colorkey(prev, hhmm_frames[3], (X_HH + TW, Y_TM))
    prev = paste_colorkey(prev, colon_f, (X_COL, Y_TM))
    prev = paste_colorkey(prev, hhmm_frames[5], (X_MM, Y_TM))
    prev = paste_colorkey(prev, hhmm_frames[8], (X_MM + TW, Y_TM))
    prev = paste_colorkey(prev, sec_frames[6], (X_SS, Y_SS))
    prev = paste_colorkey(prev, sec_frames[11], (X_SS + SW, Y_SS))
    prev = paste_colorkey(prev, t29_f0, (118, 254))
    prev = paste_colorkey(prev, week_frames[8], (X_WK, Y_DT))
    prev = paste_colorkey(prev, day_frames[5], (X_DY, Y_DT))
    prev = paste_colorkey(prev, day_frames[8], (X_DY + DW, Y_DT))

    entries = [
        {"type": 4,  "w": TW, "h": TH, "x": X_HH, "y": Y_TM, "anim_time": 0, "frames": hhmm_frames},
        {"type": 5,  "w": TW, "h": TH, "x": X_MM, "y": Y_TM, "anim_time": 0, "frames": hhmm_frames},
        {"type": 6,  "w": SW, "h": SH, "x": X_SS, "y": Y_SS, "anim_time": 0, "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 13, "w": DW, "h": DH, "x": X_DY, "y": Y_DT, "anim_time": 0, "frames": day_frames},
        {"type": 15, "w": WW, "h": WH, "x": X_WK, "y": Y_DT, "anim_time": 0, "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 19, "w": MW, "h": MH, "x": X_HR, "y": Y_HR, "anim_time": 0, "frames": met_frames},
        {"type": 25, "w": MW, "h": MH, "x": X_STEP, "y": Y_STEP, "anim_time": 0, "frames": met_frames},
        {"type": 29, "w": 4,  "h": 4,  "x": 118,  "y": 254,  "anim_time": 100, "frames": [t29_f0, t29_f1]},
        {"type": 30, "w": MW, "h": MH, "x": X_KCAL, "y": Y_KCAL, "anim_time": 0, "frames": met_frames},
        {"type": 33, "w": MW, "h": MH, "x": X_BATT, "y": Y_BATT, "anim_time": 0, "frames": met_frames},
        {"type": 34, "w": 9,  "h": MH, "x": X_PCT,  "y": Y_BATT, "anim_time": 0, "frames": [pct_sym]},
        {"type": 49, "w": CW, "h": TH, "x": X_COL,  "y": Y_TM,   "anim_time": 0, "frames": [colon_f]},
    ]
    out_dir = CUSTOM_DIR / "Mountain Sunset"
    out_bin = out_dir / "Mountain_Sunset.bin"
    pack_and_compress_watchface(entries, 0x00F0001D, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


def main() -> int:
    builders = [
        ("Cartier Geneve", build_cartier_geneve),
        ("Cronografo AWU", build_cronografo_awu),
        ("Mickey Watch", build_mickey_watch),
        ("NTD Nexus", build_ntd_nexus),
        ("VRL Tactical", build_vrl_tactical),
        ("Mountain Sunset", build_mountain_sunset),
    ]
    previews: list[tuple[str, Image.Image]] = []
    for name, fn in builders:
        _, prev = fn()
        previews.append((name, prev))

    # Render combined 3x2 QCY 240x280 gallery sheet
    cols, pad = 3, 14
    rows = 2
    gal = Image.new("RGB", (cols * (SCREEN_W + pad) + pad, rows * (SCREEN_H + 26 + pad) + pad), (14, 16, 20))
    d = ImageDraw.Draw(gal)
    for i, (name, im) in enumerate(previews):
        c, r = i % cols, i // cols
        x0 = pad + c * (SCREEN_W + pad)
        y0 = pad + r * (SCREEN_H + 26 + pad)
        d.text((x0, y0), f"{i + 1}. {name}", fill=(245, 220, 130))
        gal.paste(im, (x0, y0 + 18))
    gal_path = Path(r"C:\Users\feaz\.gemini\antigravity\brain\fd75253b-743b-4823-aa53-3efee121ff30\scratch\wfb\qcy_6_ports_gallery.png")
    gal.save(gal_path)
    print(f"Saved combined QCY 240x280 gallery -> {gal_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
