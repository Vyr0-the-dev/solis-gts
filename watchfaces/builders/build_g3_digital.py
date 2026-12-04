#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
G3 Digital - WATER RESIST Retro LCD Watchface Compiler for QCY Watch GTS (WA22GTSA)
- Target: 240x280 RGB565 display, RTL8763E Real-M300 SoC.
- Design: Authentic 1980s/90s sports digital watch (inspired by classic Casio / G-Shock aesthetic).
- Features:
  - Matte black bezel with ALARM, SETTINGS, G3 Digital emblem, and WATER RESIST badges.
  - Dual-window LCD layout:
    - Top Arched Pill: Weekday (Type 15), Month (Type 11), Day (Type 13).
    - Main Glass:
      - 7-segment digital time: Hour (Type 4), Colon (Type 49), Minute (Type 5) with ghost segments.
      - 3-row data table: STEPS (Type 25), HR (Type 19), BTR (Type 33 & 34).
      - Angled SEC panel with digital seconds.
- 7 selectable LCD color themes:
  1. classic: Classic Olive/Gray LCD
  2. cyan: Crisp Ice Blue LCD
  3. amber: Vintage Gold/Amber LCD
  4. green: Retro Mint Green LCD
  5. pink: Soft Rose LCD
  6. purple: Lilac Lavender LCD
  7. silver: Clean Neutral Silver LCD
"""

import sys
import struct
import argparse
import zlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rle_codec import compress_watchface_bin

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CUSTOM_ROOT = REPO_ROOT / "watchfaces" / "custom" / "G3 Digital"
SN_NO = 0x00F00004

FONT_BAHN = Path("C:/Windows/Fonts/bahnschrift.ttf")
FONT_ARIBLK = Path("C:/Windows/Fonts/ariblk.ttf")

SCREEN_W = 240
SCREEN_H = 280

# 7 LCD Color Styles
LCD_STYLES = {
    "classic": {
        "name": "Classic Gray / Olive LCD",
        "lcd_bg": (170, 182, 166),
        "lcd_ghost": (152, 164, 148),
        "lcd_active": (16, 20, 16),
        "lcd_border": (8, 9, 10),
        "lcd_divider": (35, 38, 34),
    },
    "cyan": {
        "name": "Ice Blue / Cyan LCD",
        "lcd_bg": (184, 213, 228),
        "lcd_ghost": (164, 192, 206),
        "lcd_active": (10, 26, 38),
        "lcd_border": (8, 12, 16),
        "lcd_divider": (30, 48, 60),
    },
    "amber": {
        "name": "Vintage Gold / Amber LCD",
        "lcd_bg": (226, 216, 168),
        "lcd_ghost": (204, 194, 148),
        "lcd_active": (32, 26, 12),
        "lcd_border": (14, 12, 8),
        "lcd_divider": (55, 48, 28),
    },
    "green": {
        "name": "Retro Mint Green LCD",
        "lcd_bg": (188, 226, 194),
        "lcd_ghost": (166, 204, 172),
        "lcd_active": (12, 36, 16),
        "lcd_border": (8, 14, 10),
        "lcd_divider": (30, 56, 34),
    },
    "pink": {
        "name": "Soft Rose LCD",
        "lcd_bg": (230, 196, 196),
        "lcd_ghost": (208, 176, 176),
        "lcd_active": (44, 18, 18),
        "lcd_border": (14, 8, 8),
        "lcd_divider": (60, 32, 32),
    },
    "purple": {
        "name": "Lilac Lavender LCD",
        "lcd_bg": (206, 200, 230),
        "lcd_ghost": (184, 178, 208),
        "lcd_active": (28, 20, 48),
        "lcd_border": (12, 10, 16),
        "lcd_divider": (48, 38, 65),
    },
    "silver": {
        "name": "Neutral Silver LCD",
        "lcd_bg": (224, 226, 228),
        "lcd_ghost": (200, 202, 204),
        "lcd_active": (20, 22, 24),
        "lcd_border": (10, 10, 12),
        "lcd_divider": (40, 42, 45),
    },
}

def rgb_to_rgb565(img: Image.Image) -> bytes:
    raw = img.convert("RGB").tobytes()
    buf = bytearray((len(raw) // 3) * 2)
    out = 0
    for i in range(0, len(raw), 3):
        val = ((raw[i] & 0xF8) << 8) | ((raw[i + 1] & 0xFC) << 3) | (raw[i + 2] >> 3)
        buf[out] = (val >> 8) & 0xFF
        buf[out + 1] = val & 0xFF
        out += 2
    return bytes(buf)

def paste_colorkey(dst: Image.Image, src: Image.Image, pos: tuple) -> Image.Image:
    src_rgb = src.convert("RGB")
    r, g, b = src_rgb.split()
    mask_r = r.point(lambda p: 255 if p > 5 else 0)
    mask_g = g.point(lambda p: 255 if p > 5 else 0)
    mask_b = b.point(lambda p: 255 if p > 5 else 0)
    mask = ImageChops.lighter(ImageChops.lighter(mask_r, mask_g), mask_b)
    dst.paste(src_rgb, pos, mask)
    return dst

def draw_7seg_digit(draw: ImageDraw.ImageDraw, ch: str, x: int, y: int, w: int, h: int,
                    thickness: int = 6, color: tuple = (12, 15, 12),
                    ghost_color: tuple = None, slant: int = 2):
    """Renders an authentic, diamond-beveled 7-segment digital digit."""
    seg_map = {
        '0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc',
        '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg',
        '-': 'g', ' ': ''
    }
    active = seg_map.get(ch, '')
    t = thickness
    g = 1.5
    half_h = h // 2

    def pt(px, py):
        sx = px + int((h - py) / h * slant)
        return (x + sx, y + py)

    segments = {
        'a': [pt(t, 0), pt(w - t, 0), pt(w - t - g, t), pt(t + g, t)],
        'b': [pt(w - t, g), pt(w, t + g), pt(w, half_h - g), pt(w - t, half_h - g - g)],
        'c': [pt(w - t, half_h + g), pt(w, half_h + g + g), pt(w, h - t - g), pt(w - t, h - g)],
        'd': [pt(t + g, h - t), pt(w - t - g, h - t), pt(w - t, h), pt(t, h)],
        'e': [pt(0, half_h + g + g), pt(t, half_h + g), pt(t, h - g), pt(0, h - t - g)],
        'f': [pt(0, t + g), pt(t, g), pt(t, half_h - g - g), pt(0, half_h - g)],
        'g': [pt(t + g, half_h - t // 2), pt(w - t - g, half_h - t // 2), pt(w - t, half_h),
              pt(w - t - g, half_h + t // 2), pt(t + g, half_h + t // 2), pt(t, half_h)]
    }

    if ghost_color is not None:
        for p in segments.values():
            draw.polygon(p, fill=ghost_color)

    for s in active:
        if s in segments:
            draw.polygon(segments[s], fill=color)

def generate_7seg_14_table(w: int, h: int, thickness: int, color: tuple, slant: int = 2) -> list:
    """14-slot character table for 7-segment digits: 0..13."""
    chars = ['-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':']
    frames = []

    for ch in chars:
        img = Image.new("RGB", (w, h), (0, 0, 0))
        d = ImageDraw.Draw(img)

        if ch in '0123456789-':
            dw = int(w * 0.82)
            dx = (w - dw) // 2
            draw_7seg_digit(d, ch, dx, 0, dw, h, thickness=thickness, color=color, ghost_color=None, slant=slant)
        elif ch == '.':
            d.rectangle([(w - thickness - 2, h - thickness), (w - 2, h)], fill=color)
        elif ch == ':':
            cx = w // 2
            d.rectangle([(cx - thickness // 2, h // 3 - thickness // 2),
                         (cx + thickness // 2, h // 3 + thickness // 2)], fill=color)
            d.rectangle([(cx - thickness // 2, 2 * h // 3 - thickness // 2),
                         (cx + thickness // 2, 2 * h // 3 + thickness // 2)], fill=color)
        elif ch == '/':
            d.line([(2, h - 2), (w - 2, 2)], fill=color, width=thickness)

        frames.append(img)
    return frames

def _rgba_to_safe_colorkey(canv: Image.Image, w: int, h: int, color: tuple) -> Image.Image:
    """Downsample 2x glyph with crisp alpha cutoff so dark LCD ink never drops into RGB565 0x0000 colorkey."""
    sm = canv.resize((w, h), Image.Resampling.LANCZOS)
    raw = sm.tobytes()
    safe = (max(16, color[0]), max(16, color[1]), max(16, color[2]))
    out = bytearray(w * h * 3)
    for i in range(0, len(raw), 4):
        if raw[i + 3] >= 84:
            o = (i // 4) * 3
            out[o], out[o + 1], out[o + 2] = safe
    return Image.frombytes("RGB", (w, h), bytes(out))


def generate_sub_14_table(w: int, h: int, color: tuple, font_size: int = 14) -> list:
    """14-slot character table in Bahnschrift."""
    fnt_2x = ImageFont.truetype(str(FONT_BAHN), font_size * 2)
    chars = ['-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':']
    frames = []
    W2, H2 = w * 2, h * 2

    for ch in chars:
        img = Image.new("RGB", (w, h), (0, 0, 0))
        if ch != ' ':
            canv = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
            d = ImageDraw.Draw(canv)
            bbox = fnt_2x.getbbox(ch)
            if bbox:
                bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
                tx = (W2 - bw) // 2 - bbox[0]
                ty = (H2 - bh) // 2 - bbox[1]
                d.text((tx, ty), ch, font=fnt_2x, fill=color + (255,))
            frames.append(_rgba_to_safe_colorkey(canv, w, h, color))
        else:
            frames.append(img)
    return frames

def generate_weekday_14_table(w: int, h: int, color: tuple, font_size: int = 15) -> list:
    """14-slot table for weekdays (SUN..SAT)."""
    week_names = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
    fnt_2x = ImageFont.truetype(str(FONT_BAHN), font_size * 2)
    frames = []
    W2, H2 = w * 2, h * 2

    for i in range(14):
        name = week_names[i % 7]
        canv = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        d = ImageDraw.Draw(canv)
        bbox = fnt_2x.getbbox(name)
        if bbox:
            bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
            tx = (W2 - bw) // 2 - bbox[0]
            ty = (H2 - bh) // 2 - bbox[1]
            d.text((tx, ty), name, font=fnt_2x, fill=color + (255,))
        frames.append(_rgba_to_safe_colorkey(canv, w, h, color))
    return frames

def generate_single_glyph_frame(ch: str, w: int, h: int, color: tuple, font_size: int) -> Image.Image:
    """Render a single centered glyph on 0x0000 colorkey canvas (2x supersampled)."""
    W2, H2 = w * 2, h * 2
    fnt_2x = ImageFont.truetype(str(FONT_BAHN), font_size * 2)
    canv = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    d = ImageDraw.Draw(canv)
    bbox = fnt_2x.getbbox(ch)
    if bbox:
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx = (W2 - bw) // 2 - bbox[0]
        ty = (H2 - bh) // 2 - bbox[1]
        d.text((tx, ty), ch, font=fnt_2x, fill=color + (255,))
    return _rgba_to_safe_colorkey(canv, w, h, color)


def generate_ampm_4_table(w: int, h: int, color: tuple, font_size: int) -> list:
    """4 frames for Type 16 AM/PM (firmware 0x04AEAA): 0=CN AM, 1=CN PM, 2=EN AM, 3=EN PM."""
    return [
        generate_single_glyph_frame(ch, w, h, color, font_size)
        for ch in ["A", "P", "A", "P"]
    ]


def generate_colon_frame(w: int, h: int, color: tuple, thickness: int = 6) -> Image.Image:
    """1 frame for Type 49 colon separator."""
    img = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = w // 2
    d.rectangle([(cx - thickness // 2, h // 3 - thickness // 2),
                 (cx + thickness // 2, h // 3 + thickness // 2)], fill=color)
    d.rectangle([(cx - thickness // 2, 2 * h // 3 - thickness // 2),
                 (cx + thickness // 2, 2 * h // 3 + thickness // 2)], fill=color)
    return img

def build_g3_watchface(style_key: str = "classic") -> Path:
    cfg = LCD_STYLES[style_key]
    out_dir = CUSTOM_ROOT
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n==================================================")
    print(f"Building: G3 Digital — WATER RESIST [{cfg['name']}]")
    print(f"Destination: {out_dir}")
    print(f"==================================================")

    # 1. Background (Type 17)
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (14, 15, 18))
    d_bg = ImageDraw.Draw(bg)

    # Bezel texture (fine concentric rings)
    for r in range(105, 138, 3):
        d_bg.ellipse([(120 - r, 140 - r * 280 // 240), (120 + r, 140 + r * 280 // 240)],
                     outline=(20, 22, 26), width=1)

    # Top Date Pill
    d_bg.rounded_rectangle([(34, 16), (206, 52)], radius=12, fill=cfg["lcd_border"])
    d_bg.rounded_rectangle([(37, 19), (203, 49)], radius=10, fill=cfg["lcd_bg"])

    # Main LCD Window (extended down to 268 to eliminate empty bottom gap)
    d_bg.rounded_rectangle([(12, 58), (228, 268)], radius=16, fill=cfg["lcd_border"])
    d_bg.rounded_rectangle([(15, 61), (225, 265)], radius=13, fill=cfg["lcd_bg"])

    # Divider lines inside main LCD
    d_bg.line([(15, 154), (225, 154)], fill=cfg["lcd_divider"], width=2)
    d_bg.line([(160, 155), (178, 265)], fill=cfg["lcd_divider"], width=2)
    d_bg.line([(15, 191), (166, 191)], fill=cfg["lcd_divider"], width=1)
    d_bg.line([(15, 228), (172, 228)], fill=cfg["lcd_divider"], width=1)

    # Inactive ghost 7-segment numbers behind main clock (matched to 0.82 inner width)
    TIME_W, TIME_H = 36, 66
    tw_in = int(TIME_W * 0.82)
    tx_off = (TIME_W - tw_in) // 2
    draw_7seg_digit(d_bg, '8', 36 + tx_off, 76, tw_in, TIME_H, thickness=6, color=cfg["lcd_ghost"], ghost_color=cfg["lcd_ghost"])
    draw_7seg_digit(d_bg, '8', 72 + tx_off, 76, tw_in, TIME_H, thickness=6, color=cfg["lcd_ghost"], ghost_color=cfg["lcd_ghost"])
    draw_7seg_digit(d_bg, '8', 124 + tx_off, 76, tw_in, TIME_H, thickness=6, color=cfg["lcd_ghost"], ghost_color=cfg["lcd_ghost"])
    draw_7seg_digit(d_bg, '8', 160 + tx_off, 76, tw_in, TIME_H, thickness=6, color=cfg["lcd_ghost"], ghost_color=cfg["lcd_ghost"])

    # Ghost seconds behind dynamic Type 6 seconds (aligned to firmware x=178 and x+SEC_W=194)
    sw_in = int(16 * 0.82)
    sx_off = (16 - sw_in) // 2
    draw_7seg_digit(d_bg, '8', 178 + sx_off, 202, sw_in, 32, thickness=3, color=cfg["lcd_ghost"], ghost_color=cfg["lcd_ghost"])
    draw_7seg_digit(d_bg, '8', 194 + sx_off, 202, sw_in, 32, thickness=3, color=cfg["lcd_ghost"], ghost_color=cfg["lcd_ghost"])

    # Note: AM/PM indicator ('A'/'P') is now dynamic via Type 16 at (19, 76) (hidden in 24h mode)

    # Static elements on Date Pill: comma and dash
    fnt_date_stat = ImageFont.truetype(str(FONT_BAHN), 14)
    d_bg.text((94, 34), ",", font=fnt_date_stat, fill=cfg["lcd_active"], anchor="mm")
    d_bg.text((144, 34), "-", font=fnt_date_stat, fill=cfg["lcd_active"], anchor="mm")

    # Data Table Static Labels (spaced nicely across expanded height)
    fnt_label = ImageFont.truetype(str(FONT_BAHN), 11)
    # Shoe icon + STEPS (Row 1)
    d_bg.polygon([(20, 174), (28, 174), (28, 170), (24, 170), (20, 174)], fill=cfg["lcd_active"])
    d_bg.text((32, 172), "STEPS", font=fnt_label, fill=cfg["lcd_active"], anchor="lm")

    # Heart icon + HR (Row 2)
    d_bg.polygon([(21, 210), (23, 207), (26, 210), (29, 207), (31, 210), (26, 216)], fill=cfg["lcd_active"])
    d_bg.text((34, 210), "HR", font=fnt_label, fill=cfg["lcd_active"], anchor="lm")

    # Battery icon + BTR (Row 3)
    d_bg.rectangle([(20, 243), (30, 252)], outline=cfg["lcd_active"], width=1)
    d_bg.rectangle([(30, 245), (32, 250)], fill=cfg["lcd_active"])
    d_bg.text((35, 247), "BTR", font=fnt_label, fill=cfg["lcd_active"], anchor="lm")

    # SEC label
    d_bg.text((195, 175), "SEC", font=fnt_label, fill=cfg["lcd_active"], anchor="mm")

    # Bezel: Clean matte black without labels per user request

    # 2. Dynamic Tables
    print("Generating 7-Segment Hour and Minute tables...")
    hour_frames = generate_7seg_14_table(TIME_W, TIME_H, thickness=6, color=cfg["lcd_active"], slant=2)
    min_frames = generate_7seg_14_table(TIME_W, TIME_H, thickness=6, color=cfg["lcd_active"], slant=2)
    colon_frame = generate_colon_frame(8, TIME_H, color=cfg["lcd_active"], thickness=6)

    print("Generating Live 7-Segment Seconds table (Type 6)...")
    SEC_W, SEC_H = 16, 32
    sec_frames = generate_7seg_14_table(SEC_W, SEC_H, thickness=3, color=cfg["lcd_active"], slant=2)

    print("Generating Date tables (Weekday, Month, Day)...")
    SUB_W, SUB_H = 12, 18
    week_frames = generate_weekday_14_table(38, SUB_H, color=cfg["lcd_active"], font_size=14)
    month_frames = generate_sub_14_table(SUB_W, SUB_H, color=cfg["lcd_active"], font_size=14)
    day_frames = generate_sub_14_table(SUB_W, SUB_H, color=cfg["lcd_active"], font_size=14)

    print("Generating Metric tables (Steps, HR, Battery, AM/PM, live tick trigger)...")
    MET_W, MET_H = 9, 15
    steps_frames = generate_sub_14_table(MET_W, MET_H, color=cfg["lcd_active"], font_size=12)
    hr_frames = generate_sub_14_table(MET_W, MET_H, color=cfg["lcd_active"], font_size=12)
    batt_frames = generate_sub_14_table(MET_W, MET_H, color=cfg["lcd_active"], font_size=12)
    pct_frame = generate_single_glyph_frame("%", MET_W, MET_H, color=cfg["lcd_active"], font_size=12)
    ampm_frames = generate_ampm_4_table(12, 16, color=cfg["lcd_active"], font_size=12)
    # Invisible 2x2 transparent Type 29 animation trigger (anim_time=500ms) keeps Type 6 seconds ticking live
    tick_trigger_frames = [Image.new("RGB", (2, 2), (0, 0, 0)), Image.new("RGB", (2, 2), (0, 0, 0))]

    # 3. Composite Preview (Type 10)
    print("Generating composite preview (01:49)...")
    prev = bg.copy()

    # Time: '01:49'
    prev = paste_colorkey(prev, hour_frames[3], (36, 76))   # '0'
    prev = paste_colorkey(prev, hour_frames[4], (72, 76))   # '1'
    prev = paste_colorkey(prev, colon_frame, (112, 76))     # ':'
    prev = paste_colorkey(prev, min_frames[7], (124, 76))   # '4'
    prev = paste_colorkey(prev, min_frames[12], (160, 76))  # '9'

    # Date: 'MON, 05-01'
    prev = paste_colorkey(prev, week_frames[1], (54, 25))    # 'MON'
    prev = paste_colorkey(prev, month_frames[3], (104, 25))  # '0'
    prev = paste_colorkey(prev, month_frames[8], (118, 25))  # '5'
    prev = paste_colorkey(prev, day_frames[3], (154, 25))    # '0'
    prev = paste_colorkey(prev, day_frames[4], (168, 25))    # '1'

    # Metrics preview: STEPS 4432, HR 86, BTR 100%, SEC 10
    fnt_val = ImageFont.truetype(str(FONT_BAHN), 12)
    d_prev = ImageDraw.Draw(prev)
    d_prev.text((155, 172), "4432", font=fnt_val, fill=cfg["lcd_active"], anchor="rm")
    d_prev.text((160, 209), "86", font=fnt_val, fill=cfg["lcd_active"], anchor="rm")
    d_prev.text((163, 246), "100%", font=fnt_val, fill=cfg["lcd_active"], anchor="rm")

    # Seconds digits: '10' rendered via actual Type 6 frames (exact hardware match)
    prev = paste_colorkey(prev, sec_frames[4], (178, 202))
    prev = paste_colorkey(prev, sec_frames[3], (194, 202))

    preview_path = out_dir / "preview.png"
    prev.save(preview_path)
    print(f"Saved preview: {preview_path}")

    # 4. Strict Ascending Entries
    # 4 < 5 < 6 < 10 < 11 < 13 < 15 < 16 < 17 < 19 < 25 < 29 < 33 < 34 < 49
    entries_meta = [
        {"type": 4,  "w": TIME_W,   "h": TIME_H,   "x": 36,  "y": 76,  "anim_time": 0,   "frames": hour_frames},
        {"type": 5,  "w": TIME_W,   "h": TIME_H,   "x": 124, "y": 76,  "anim_time": 0,   "frames": min_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": 178, "y": 202, "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,   "y": 0,   "anim_time": 0,   "frames": [prev]},
        {"type": 11, "w": SUB_W,    "h": SUB_H,    "x": 104, "y": 25,  "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": SUB_W,    "h": SUB_H,    "x": 154, "y": 25,  "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 38,       "h": SUB_H,    "x": 54,  "y": 25,  "anim_time": 0,   "frames": week_frames},
        {"type": 16, "w": 12,       "h": 16,       "x": 19,  "y": 76,  "anim_time": 0,   "frames": ampm_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,   "y": 0,   "anim_time": 0,   "frames": [bg]},
        {"type": 19, "w": MET_W,    "h": MET_H,    "x": 136, "y": 202, "anim_time": 0,   "frames": hr_frames},
        {"type": 25, "w": MET_W,    "h": MET_H,    "x": 110, "y": 165, "anim_time": 0,   "frames": steps_frames},
        {"type": 29, "w": 2,        "h": 2,        "x": 0,   "y": 0,   "anim_time": 500, "frames": tick_trigger_frames},
        {"type": 33, "w": MET_W,    "h": MET_H,    "x": 126, "y": 239, "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": MET_W,    "h": MET_H,    "x": 155, "y": 239, "anim_time": 0,   "frames": [pct_frame]},
        {"type": 49, "w": 8,        "h": TIME_H,   "x": 112, "y": 76,  "anim_time": 0,   "frames": [colon_frame]},
    ]

    # 5. Pack Binary + Apply Hardware RLE (header[19]=2)
    header_len = 24
    entry_len = 24
    sep_len = 2
    current_addr = header_len + len(entries_meta) * entry_len + sep_len

    entries_headers = bytearray()
    payload_data = bytearray()

    for entry in entries_meta:
        t_id = entry["type"]
        w = entry["w"]
        h = entry["h"]
        x = entry["x"]
        y = entry["y"]
        f_list = entry["frames"]
        anim_cnt = len(f_list)
        anim_time = entry["anim_time"]

        entry_raw = bytearray()
        for f in f_list:
            entry_raw.extend(rgb_to_rgb565(f))

        start_addr = current_addr
        current_addr += len(entry_raw)
        payload_data.extend(entry_raw)

        rec = struct.pack(
            "<HHIHHHHB7s",
            t_id, w, start_addr, h, x, y, anim_time, anim_cnt, b"\x00" * 7
        )
        entries_headers.extend(rec)

    body = bytes(entries_headers) + b"\x00\x00" + bytes(payload_data)
    payload_size = len(body)
    calculated_crc = zlib.crc32(body) & 0xFFFFFFFF

    file_header = struct.pack(
        "<IIIHHBBB5s",
        SN_NO,
        payload_size,
        calculated_crc,
        SCREEN_W,
        SCREEN_H,
        1,
        1,
        255,
        bytes.fromhex("00ffffffff"),
    )
    assert len(file_header) == 24

    raw_bin = file_header + body
    rle_bin = compress_watchface_bin(raw_bin, compression_mode=2, sn_no_override=SN_NO)
    rle_crc = struct.unpack_from("<I", rle_bin, 8)[0]

    bin_path = out_dir / "G3_Digital.bin"
    bin_path.write_bytes(rle_bin)
    saving = (1.0 - len(rle_bin) / len(raw_bin)) * 100.0
    print(f"Generated G3_Digital.bin: {len(raw_bin):,} B -> {len(rle_bin):,} B RLE ({saving:.1f}% smaller, sn_no=0x{SN_NO:08X}, CRC={rle_crc:#010x})")
    return bin_path

def main():
    parser = argparse.ArgumentParser(description="Build G3 Digital Watchface")
    parser.add_argument("--style", choices=list(LCD_STYLES.keys()), default="classic")
    args = parser.parse_args()

    build_g3_watchface(args.style)

if __name__ == "__main__":
    main()
