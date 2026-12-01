#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Digital Sport (Retro Casio F-91W / Vintage LCD) Custom Watchface Compiler:
- Target: QCY Watch GTS (WA22GTSA), 240x280 RGB565 display.
- Design: Iconic Casio Digital Sport aesthetic adapted to 240x280 rectangular AMOLED screen.
- Background (Type 17): Pristine Casio bezel (DIGITAL SPORT, blue stripes, gold labels, red markers,
  chamfered blue WR badge, and olive-green transflective LCD glass with faint ghost segments).
- Dynamic Hour (Type 4): 14 frames, 36x76 at (26, 102), authentic 7-segment dark LCD font.
- Dynamic Minute (Type 5): 14 frames, 36x76 at (112, 102), authentic 7-segment dark LCD font.
- Dynamic Colon (Type 49): 1 frame, 10x76 at (100, 102), dual square LCD colon dots.
- Dynamic Day of Month (Type 13): 14 frames, 16x24 at (158, 56), 7-segment dark LCD font.
- Dynamic Weekday (Type 15): 14 frames, 46x24 at (104, 56), 14-segment dark LCD font (SUN..SAT).
- Dynamic Steps (Type 25): 14 frames, 10x16 at (26, 216), crisp white digits.
- Dynamic Heart Rate (Type 19): 14 frames, 10x16 at (170, 216), crisp white digits.
- Gallery Preview (Type 10): 240x280 composite preview showing 22:44:02, SAT 23, 17732 steps, 86 BPM.
- Strict ascending entries: 4 < 5 < 10 < 13 < 15 < 17 < 19 < 25 < 49.
- Digital header tail: '00ffffffff'.
"""

import struct
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rle_codec import compress_watchface_bin

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_DIR = ROOT_DIR / "watchfaces" / "projects" / "DigitalSport"
ASSETS_DIR = PROJECT_DIR / "assets"
CUSTOM_DIR = ROOT_DIR / "watchfaces" / "custom" / "Digital Sport"
SN_NO = 0x00F00002

SCREEN_W = 240
SCREEN_H = 280

# Color Palette
C_BLACK = (11, 12, 14)          # Bezel deep black
C_WHITE = (255, 255, 255)       # Bezel white text
C_GOLD = (212, 175, 55)         # Casio gold text
C_BLUE = (25, 118, 210)         # Casio royal blue accent
C_RED = (229, 37, 33)           # Sport red
C_LCD_BG = (210, 216, 207)      # Vintage transflective LCD greenish-gray
C_LCD_GHOST = (191, 198, 188)   # Inactive ghost segments
C_LCD_ACTIVE = (17, 20, 18)     # Active dark LCD charcoal segments
C_KEY_TRANSPARENT = (0, 0, 0)   # RGB565 0x0000 transparent colorkey

# Layout Coordinates
# LCD Window
LCD_X1, LCD_Y1 = 12, 46
LCD_X2, LCD_Y2 = 228, 206

# Main Time Row (Hour, Colon, Minute)
POS_Y_TIME = 102
POS_X_HOUR = 26        # 2 digits: 26..97 (width 72: 26..61, 62..97)
POS_X_COLON = 100      # 100..109 (width 10)
POS_X_MIN = 112        # 2 digits: 112..183 (width 72: 112..147, 148..183)
DIGIT_TIME_W = 36
DIGIT_TIME_H = 76

# Date Row (Weekday, Day of Month)
POS_Y_DATE = 56
POS_X_WEEK = 104       # 3-letter day (width 46: 104..149)
POS_X_DAY = 158        # 2 digits: 158..189 (width 32: 158..173, 174..189)
DIGIT_DAY_W = 16
DIGIT_DAY_H = 24
WEEK_W = 46
WEEK_H = 24

# Bottom Metrics Row
POS_Y_METRICS = 216
POS_X_STEPS = 26       # 5 digits: 26..75 (width 50)
POS_X_HEART = 170      # 3 digits: 170..199 (width 30)
DIGIT_METRIC_W = 10
DIGIT_METRIC_H = 16

def rgb888_to_rgb565_be(img):
    w, h = img.size
    res = bytearray()
    for y in range(h):
        for x in range(w):
            r, g, b = img.getpixel((x, y))[:3]
            val = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            res.append(val >> 8)
            res.append(val & 0xFF)
    return bytes(res)

def paste_colorkey(dst, src, pos):
    """Pastes src onto dst treating (0, 0, 0) as transparent."""
    r, g, b = src.convert("RGB").split()
    mask_r = r.point(lambda p: 255 if p > 0 else 0)
    mask_g = g.point(lambda p: 255 if p > 0 else 0)
    mask_b = b.point(lambda p: 255 if p > 0 else 0)
    mask = ImageChops.lighter(ImageChops.lighter(mask_r, mask_g), mask_b)
    dst.paste(src, pos, mask)
    return dst

def draw_7seg_digit(draw, ch, x, y, w, h, thickness=6, color=C_LCD_ACTIVE, ghost_color=C_LCD_GHOST, slant=3):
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

    # Slant geometry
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
        'g': [pt(t + g, half_h - t//2), pt(w - t - g, half_h - t//2), pt(w - t, half_h),
              pt(w - t - g, half_h + t//2), pt(t + g, half_h + t//2), pt(t, half_h)]
    }

    if ghost_color is not None:
        for p in segments.values():
            draw.polygon(p, fill=ghost_color)

    for s in active:
        if s in segments:
            draw.polygon(segments[s], fill=color)

def generate_7seg_table(w, h, thickness, color, slant=3):
    """
    Standard 14-frame UTE character table:
    0:'-', 1:'.', 2:'/', 3:'0', 4:'1', 5:'2', 6:'3', 7:'4', 8:'5', 9:'6', 10:'7', 11:'8', 12:'9', 13:':'
    """
    chars = ['-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':']
    frames = []

    for ch in chars:
        img = Image.new("RGB", (w, h), C_KEY_TRANSPARENT)
        d = ImageDraw.Draw(img)

        if ch in '0123456789-':
            # Center digit within width
            draw_7seg_digit(d, ch, (w - int(w * 0.94)) // 2, 0, int(w * 0.94), h, thickness=thickness, color=color, ghost_color=None, slant=slant)
        elif ch == '.':
            d.rectangle((w - thickness - 2, h - thickness, w - 2, h), fill=color)
        elif ch == ':':
            cx = w // 2
            d.rectangle((cx - thickness//2, h//3 - thickness//2, cx + thickness//2, h//3 + thickness//2), fill=color)
            d.rectangle((cx - thickness//2, 2*h//3 - thickness//2, cx + thickness//2, 2*h//3 + thickness//2), fill=color)
        elif ch == '/':
            d.line((2, h - 2, w - 2, 2), fill=color, width=thickness)

        frames.append(img)

    return frames

def generate_colon_frame(w=10, h=76):
    """Colon separator (Type 49): 2 square LCD dots at h//3 and 2*h//3."""
    img = Image.new("RGB", (w, h), C_KEY_TRANSPARENT)
    d = ImageDraw.Draw(img)
    cx = w // 2
    d.rectangle((cx - 3, 24, cx + 2, 29), fill=C_LCD_ACTIVE)
    d.rectangle((cx - 3, 52, cx + 2, 57), fill=C_LCD_ACTIVE)
    return img

def generate_weekday_frames(w=WEEK_W, h=WEEK_H):
    """
    14 frames for Weekday (Type 15):
    0..6: SUN..SAT
    7..13: SUN..SAT
    """
    days = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT",
            "SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
    frames = []
    fnt_week = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 20)

    for day in days:
        img = Image.new("RGB", (w, h), C_KEY_TRANSPARENT)
        d = ImageDraw.Draw(img)
        bbox = fnt_week.getbbox(day)
        bw = bbox[2] - bbox[0]
        bh = bbox[3] - bbox[1]
        x_off = (w - bw) // 2 - bbox[0]
        y_off = (h - bh) // 2 - bbox[1]
        d.text((x_off, y_off), day, font=fnt_week, fill=C_LCD_ACTIVE)
        frames.append(img)

    return frames

def generate_metric_digit_table(w=DIGIT_METRIC_W, h=DIGIT_METRIC_H, color=C_WHITE):
    """14 frames for Step count (Type 25) and Heart rate (Type 21)."""
    fnt_metric = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 16)
    chars = ['-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':']
    frames = []
    for ch in chars:
        img = Image.new("RGB", (w, h), C_KEY_TRANSPARENT)
        d = ImageDraw.Draw(img)
        bbox = fnt_metric.getbbox(ch)
        bw = bbox[2] - bbox[0]
        bh = bbox[3] - bbox[1]
        x_off = (w - bw) // 2 - bbox[0]
        y_off = (h - bh) // 2 - bbox[1]
        d.text((x_off, y_off), ch, font=fnt_metric, fill=color)
        frames.append(img)
    return frames

def build_background():
    """Builds the authentic Casio Sport 240x280 single-frame background."""
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), C_BLACK)
    d = ImageDraw.Draw(bg)

    fnt_digital = ImageFont.truetype("C:/Windows/Fonts/ariblk.ttf", 16)
    fnt_sport = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 13)
    fnt_gold = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 11)
    fnt_wr = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 24)
    fnt_small = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 10)

    # 1. Top Bezel
    d.text((42, 5), "DIGITAL", font=fnt_digital, fill=C_WHITE)
    d.text((154, 7), "SPORT", font=fnt_sport, fill=C_GOLD)

    # Blue stripe
    d.line((14, 25, 226, 25), fill=C_BLUE, width=3)

    # Calories & Date labels
    d.text((30, 31), "CALORIES", font=fnt_gold, fill=C_GOLD)
    d.text((105, 31), "DATE", font=fnt_gold, fill=C_GOLD)
    # Red triangle pointing right
    d.polygon([(194, 34), (204, 38), (194, 42)], fill=C_RED)

    # 2. LCD Window
    # Outer silver outline
    d.rounded_rectangle((LCD_X1, LCD_Y1, LCD_X2, LCD_Y2), radius=16, outline=(210, 215, 210), width=2)
    # Inner black bezel
    d.rounded_rectangle((LCD_X1 + 2, LCD_Y1 + 2, LCD_X2 - 2, LCD_Y2 - 2), radius=14, fill=(4, 5, 6), outline=(0, 0, 0), width=2)
    # LCD Glass
    d.rounded_rectangle((LCD_X1 + 6, LCD_Y1 + 6, LCD_X2 - 6, LCD_Y2 - 6), radius=10, fill=C_LCD_BG)

    # Ghost segments on LCD glass:
    # Ghost date '88'
    draw_7seg_digit(d, '8', POS_X_DAY, POS_Y_DATE, DIGIT_DAY_W, DIGIT_DAY_H, thickness=3, color=C_LCD_GHOST, ghost_color=C_LCD_GHOST, slant=1)
    draw_7seg_digit(d, '8', POS_X_DAY + DIGIT_DAY_W, POS_Y_DATE, DIGIT_DAY_W, DIGIT_DAY_H, thickness=3, color=C_LCD_GHOST, ghost_color=C_LCD_GHOST, slant=1)

    # Ghost time '88:88'
    draw_7seg_digit(d, '8', POS_X_HOUR, POS_Y_TIME, DIGIT_TIME_W, DIGIT_TIME_H, thickness=6, color=C_LCD_GHOST, ghost_color=C_LCD_GHOST, slant=4)
    draw_7seg_digit(d, '8', POS_X_HOUR + DIGIT_TIME_W, POS_Y_TIME, DIGIT_TIME_W, DIGIT_TIME_H, thickness=6, color=C_LCD_GHOST, ghost_color=C_LCD_GHOST, slant=4)
    draw_7seg_digit(d, '8', POS_X_MIN, POS_Y_TIME, DIGIT_TIME_W, DIGIT_TIME_H, thickness=6, color=C_LCD_GHOST, ghost_color=C_LCD_GHOST, slant=4)
    draw_7seg_digit(d, '8', POS_X_MIN + DIGIT_TIME_W, POS_Y_TIME, DIGIT_TIME_W, DIGIT_TIME_H, thickness=6, color=C_LCD_GHOST, ghost_color=C_LCD_GHOST, slant=4)

    # Ghost colon dots
    d.rectangle((POS_X_COLON + 2, POS_Y_TIME + 24, POS_X_COLON + 7, POS_Y_TIME + 29), fill=C_LCD_GHOST)
    d.rectangle((POS_X_COLON + 2, POS_Y_TIME + 52, POS_X_COLON + 7, POS_Y_TIME + 57), fill=C_LCD_GHOST)

    # Ghost small seconds '88' at (188, 142) and (202, 142) behind live Type 6 seconds
    draw_7seg_digit(d, '8', 188, 142, 14, 36, thickness=3, color=C_LCD_GHOST, ghost_color=C_LCD_GHOST, slant=2)
    draw_7seg_digit(d, '8', 202, 142, 14, 36, thickness=3, color=C_LCD_GHOST, ghost_color=C_LCD_GHOST, slant=2)

    # Battery icon outline at (26, 60): w=24, h=12
    d.rounded_rectangle((26, 60, 48, 72), radius=2, outline=C_LCD_ACTIVE, width=1)
    d.rectangle((48, 63, 50, 69), fill=C_LCD_ACTIVE) # terminal nib
    # Battery level bars inside (2 full, 1 empty)
    d.rectangle((28, 62, 33, 70), fill=C_LCD_ACTIVE)
    d.rectangle((35, 62, 40, 70), fill=C_LCD_ACTIVE)
    d.rectangle((42, 62, 47, 70), outline=C_LCD_GHOST)

    # Alarm Bell icon at (56, 58)
    d.polygon([(62, 58), (66, 58), (70, 68), (58, 68)], outline=C_LCD_ACTIVE)
    d.line((57, 68, 71, 68), fill=C_LCD_ACTIVE, width=1)
    d.ellipse((63, 68, 65, 70), fill=C_LCD_ACTIVE)

    # PM / 24H indicator
    d.text((26, 75), "PM", font=fnt_small, fill=C_LCD_ACTIVE)

    # 3. Bottom Bezel
    # Red triangle pointing left (STEPS)
    d.polygon([(20, 222), (12, 225), (20, 228)], fill=C_RED)
    d.text((34, 238), "STEPS", font=fnt_small, fill=C_WHITE)

    # Red triangle pointing right (HEART)
    d.polygon([(206, 222), (214, 225), (206, 228)], fill=C_RED)
    d.text((170, 238), "HEART", font=fnt_small, fill=C_WHITE)

    # Blue stripe bottom
    d.line((14, 250, 92, 250), fill=C_BLUE, width=3)
    d.line((148, 250, 226, 250), fill=C_BLUE, width=3)

    # WR Badge in center
    wr_box = [(96, 235), (144, 235), (148, 239), (148, 261), (144, 265), (96, 265), (92, 261), (92, 239)]
    d.polygon(wr_box, fill=(4, 5, 6), outline=C_BLUE, width=2)
    d.text((102, 237), "WR", font=fnt_wr, fill=C_RED)

    return bg

def build_retro_digital():
    print("Building Digital Sport (Casio Retro LCD) Custom Watchface...")
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    CUSTOM_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Background (Type 17)
    clean_bg = build_background()
    clean_bg.save(ASSETS_DIR / "bg.png")

    # 2. Dynamic Hour (Type 4): 14 frames, 36x76
    hour_frames = generate_7seg_table(DIGIT_TIME_W, DIGIT_TIME_H, thickness=6, color=C_LCD_ACTIVE, slant=4)

    # 3. Dynamic Minute (Type 5): 14 frames, 36x76
    minute_frames = generate_7seg_table(DIGIT_TIME_W, DIGIT_TIME_H, thickness=6, color=C_LCD_ACTIVE, slant=4)

    # 3b. Dynamic Live Seconds (Type 6): 14 frames, 14x36 at (188, 142) + invisible Type 29 tick trigger
    sec_frames = generate_7seg_table(14, 36, thickness=3, color=C_LCD_ACTIVE, slant=2)
    tick_trigger_frames = [Image.new("RGB", (2, 2), (0, 0, 0)), Image.new("RGB", (2, 2), (0, 0, 0))]

    # 4. Colon (Type 49): 1 frame, 10x76
    colon_frame = generate_colon_frame(w=10, h=76)

    # 5. Dynamic Day of Month (Type 13): 14 frames, 16x24
    day_frames = generate_7seg_table(DIGIT_DAY_W, DIGIT_DAY_H, thickness=3, color=C_LCD_ACTIVE, slant=1)

    # 6. Dynamic Weekday (Type 15): 14 frames, 46x24
    week_frames = generate_weekday_frames(w=WEEK_W, h=WEEK_H)

    # 7. Dynamic Heart Rate (Type 19): 14 frames, 10x16, white
    heart_frames = generate_metric_digit_table(DIGIT_METRIC_W, DIGIT_METRIC_H, color=C_WHITE)

    # 8. Dynamic Steps (Type 25): 14 frames, 10x16, white
    step_frames = generate_metric_digit_table(DIGIT_METRIC_W, DIGIT_METRIC_H, color=C_WHITE)

    # 9. Composite Preview (Type 10): 240x280 showing 22:44:02, SAT 23, 17732 steps, 86 BPM
    prev = clean_bg.copy()
    # Paste Weekday 'SAT' (frame index 6)
    prev = paste_colorkey(prev, week_frames[6], (POS_X_WEEK, POS_Y_DATE))
    # Paste Day '23' (2 = idx 5, 3 = idx 6)
    prev = paste_colorkey(prev, day_frames[5], (POS_X_DAY, POS_Y_DATE))
    prev = paste_colorkey(prev, day_frames[6], (POS_X_DAY + DIGIT_DAY_W, POS_Y_DATE))

    # Paste Hour '22' (2 = idx 5)
    prev = paste_colorkey(prev, hour_frames[5], (POS_X_HOUR, POS_Y_TIME))
    prev = paste_colorkey(prev, hour_frames[5], (POS_X_HOUR + DIGIT_TIME_W, POS_Y_TIME))
    # Paste Colon
    prev = paste_colorkey(prev, colon_frame, (POS_X_COLON, POS_Y_TIME))
    # Paste Minute '44' (4 = idx 7) and Seconds '02' (0 = idx 3, 2 = idx 5)
    prev = paste_colorkey(prev, minute_frames[7], (POS_X_MIN, POS_Y_TIME))
    prev = paste_colorkey(prev, minute_frames[7], (POS_X_MIN + DIGIT_TIME_W, POS_Y_TIME))
    prev = paste_colorkey(prev, sec_frames[3], (188, 142))
    prev = paste_colorkey(prev, sec_frames[5], (202, 142))

    # Paste Steps '17732' (1=4, 7=10, 7=10, 3=6, 2=5)
    prev = paste_colorkey(prev, step_frames[4], (POS_X_STEPS, POS_Y_METRICS))
    prev = paste_colorkey(prev, step_frames[10], (POS_X_STEPS + DIGIT_METRIC_W, POS_Y_METRICS))
    prev = paste_colorkey(prev, step_frames[10], (POS_X_STEPS + 2*DIGIT_METRIC_W, POS_Y_METRICS))
    prev = paste_colorkey(prev, step_frames[6], (POS_X_STEPS + 3*DIGIT_METRIC_W, POS_Y_METRICS))
    prev = paste_colorkey(prev, step_frames[5], (POS_X_STEPS + 4*DIGIT_METRIC_W, POS_Y_METRICS))

    # Paste Heart '86' (8=11, 6=9)
    prev = paste_colorkey(prev, heart_frames[11], (POS_X_HEART, POS_Y_METRICS))
    prev = paste_colorkey(prev, heart_frames[9], (POS_X_HEART + DIGIT_METRIC_W, POS_Y_METRICS))

    prev.save(ASSETS_DIR / "preview.png")

    # Entries in strict ascending order:
    # 4 < 5 < 6 < 10 < 13 < 15 < 17 < 19 < 25 < 29 < 49
    entries_meta = [
        {"type": 4,  "w": DIGIT_TIME_W,   "h": DIGIT_TIME_H,   "x": POS_X_HOUR,  "y": POS_Y_TIME,    "anim_time": 0,   "frames": hour_frames},
        {"type": 5,  "w": DIGIT_TIME_W,   "h": DIGIT_TIME_H,   "x": POS_X_MIN,   "y": POS_Y_TIME,    "anim_time": 0,   "frames": minute_frames},
        {"type": 6,  "w": 14,             "h": 36,             "x": 188,         "y": 142,           "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W,       "h": SCREEN_H,       "x": 0,           "y": 0,             "anim_time": 0,   "frames": [prev]},
        {"type": 13, "w": DIGIT_DAY_W,    "h": DIGIT_DAY_H,    "x": POS_X_DAY,   "y": POS_Y_DATE,    "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": WEEK_W,         "h": WEEK_H,         "x": POS_X_WEEK,  "y": POS_Y_DATE,    "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W,       "h": SCREEN_H,       "x": 0,           "y": 0,             "anim_time": 0,   "frames": [clean_bg]},
        {"type": 19, "w": DIGIT_METRIC_W, "h": DIGIT_METRIC_H, "x": POS_X_HEART, "y": POS_Y_METRICS, "anim_time": 0,   "frames": heart_frames},
        {"type": 25, "w": DIGIT_METRIC_W, "h": DIGIT_METRIC_H, "x": POS_X_STEPS, "y": POS_Y_METRICS, "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": 2,              "h": 2,              "x": 0,           "y": 0,             "anim_time": 500, "frames": tick_trigger_frames},
        {"type": 49, "w": 10,             "h": DIGIT_TIME_H,   "x": POS_X_COLON, "y": POS_Y_TIME,    "anim_time": 0,   "frames": [colon_frame]},
    ]

    header_len = 24
    entry_len = 24
    sep_len = 2
    current_addr = header_len + len(entries_meta) * entry_len + sep_len

    entry_records = []
    pixel_bytes = bytearray()

    for e in entries_meta:
        type_id = e["type"]
        w = e["w"]
        h = e["h"]
        x = e["x"]
        y = e["y"]
        anim_time = e["anim_time"]
        frames = e["frames"]

        frames_pix = bytearray()
        for f in frames:
            frames_pix.extend(rgb888_to_rgb565_be(f))

        rec = struct.pack('<HHIHHHHB7s',
            type_id, w, current_addr, h, x, y, anim_time, len(frames),
            b'\x00'*7
        )
        assert len(rec) == 24, f"Entry record must be 24 bytes, got {len(rec)}"

        entry_records.append(rec)
        pixel_bytes.extend(frames_pix)
        current_addr += len(frames_pix)

    body = b"".join(entry_records) + b"\x00\x00" + bytes(pixel_bytes)
    payload_size = len(body)
    crc = zlib.crc32(body) & 0xFFFFFFFF

    header = struct.pack('<IIIHHBBB5s',
        SN_NO, payload_size, crc, SCREEN_W, SCREEN_H, 1, 1, 255, bytes.fromhex('00ffffffff')
    )
    assert len(header) == 24

    raw_bin = header + body
    rle_bin = compress_watchface_bin(raw_bin, compression_mode=2, sn_no_override=SN_NO)
    rle_crc = struct.unpack_from('<I', rle_bin, 8)[0]

    custom_dest = CUSTOM_DIR / "Digital_Sport.bin"
    custom_dest.write_bytes(rle_bin)
    prev.save(CUSTOM_DIR / "preview.png")
    saving = (1.0 - len(rle_bin) / len(raw_bin)) * 100.0
    print(f"Digital Sport compiled: {custom_dest} ({len(raw_bin):,} B -> {len(rle_bin):,} B RLE, {saving:.1f}% smaller, sn_no=0x{SN_NO:08X}, CRC=0x{rle_crc:08x})")

if __name__ == "__main__":
    build_retro_digital()
