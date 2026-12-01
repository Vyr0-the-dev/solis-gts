import os

script_content = """# -*- coding: utf-8 -*-
\"\"\"
vyr0 Cyberpunk Premium Watchface Generator for QCY Watch GTS (240x280)
Generates a complete project folder structure with a valid watchface.json 
and pre-rendered high-quality asset PNGs for every layer type.
\"\"\"
import json
import os
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# Project Configuration
PROJECT_NAME = "vyr0_cyber_premium"
OUTPUT_DIR = Path(os.getcwd()) / PROJECT_NAME
ASSETS_DIR = OUTPUT_DIR / "assets"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

SCREEN_W = 240
SCREEN_H = 280

# Color Palette (Futuristic Cyberpunk Neon)
COLOR_BG = "#060A14"       # Deep tech void
COLOR_TIME = "#00F5FF"     # Cyber cyan
COLOR_DATE = "#F5C842"     # Tactical amber/gold
COLOR_STEPS = "#10B981"    # Bio emerald green
COLOR_HR = "#EF4444"       # Vital crimson red
COLOR_CAL = "#F97316"      # Energy orange
COLOR_MUTED = "#64748B"    # Slate gray for separators

def load_system_font(size):
    \"\"\"Attempts to load standard clear sans/mono fonts from system\"\"\"
    paths = [
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/consolab.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc"
    ]
    for p in paths:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def create_base_canvas(w, h, bg_color):
    img = Image.new("RGB", (w, h), bg_color)
    return img

def draw_text_centered(draw, text, font, color, w, h):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (w - tw) // 2
    y = (h - th) // 2 - 2
    draw.text((x, y), text, font=font, fill=color)

# 1. Generate Background (0x0011)
bg_img = create_base_canvas(SCREEN_W, SCREEN_H, COLOR_BG)
bg_draw = ImageDraw.Draw(bg_img)
# Draw futuristic accent frame lines
bg_draw.rectangle([4, 4, SCREEN_W-5, SCREEN_H-5], outline="#1E293B", width=2)
bg_draw.line([10, 110, SCREEN_W-10, 110], fill="#111827", width=1)
bg_draw.line([10, 155, SCREEN_W-10, 155], fill="#111827", width=1)
bg_img.save(ASSETS_DIR / "bg.png")

# 2. Generate Time Digits (0x0004 & 0x0005)
# Dimensions for hour/minute blocks: 70x55
font_time = load_system_font(48)
digit_paths = {}
for i in range(10):
    # Hour digits
    h_img = Image.new("RGB", (70, 55), COLOR_BG)
    h_draw = ImageDraw.Draw(h_img)
    draw_text_centered(h_draw, str(i), font_time, COLOR_TIME, 70, 55)
    h_path = ASSETS_DIR / f"hour_{i}.png"
    h_img.save(h_path)
    
    # Minute digits
    m_img = Image.new("RGB", (70, 55), COLOR_BG)
    m_draw = ImageDraw.Draw(m_img)
    draw_text_centered(m_draw, str(i), font_time, COLOR_TIME, 70, 55)
    m_path = ASSETS_DIR / f"min_{i}.png"
    m_img.save(m_path)
    
    digit_paths[i] = (str(h_path), str(m_path))

# 3. Generate Colon Separator (0x0031)
colon_img = Image.new("RGB", (16, 55), COLOR_BG)
colon_draw = ImageDraw.Draw(colon_img)
cx = 8
colon_draw.ellipse([cx-3, 18, cx+3, 24], fill=COLOR_TIME)
colon_draw.ellipse([cx-3, 34, cx+3, 40], fill=COLOR_TIME)
colon_path = ASSETS_DIR / "colon.png"
colon_img.save(colon_path)

# 4. Generate Date Digits (0x000B & 0x000D)
font_date = load_system_font(20)
date_paths = {}
for i in range(10):
    # Day digits
    d_img = Image.new("RGB", (22, 24), COLOR_BG)
    d_draw = ImageDraw.Draw(d_img)
    draw_text_centered(d_draw, str(i), font_date, COLOR_DATE, 22, 24)
    d_path = ASSETS_DIR / f"date_day_{i}.png"
    d_img.save(d_path)
    
    # Month digits
    mo_img = Image.new("RGB", (22, 24), COLOR_BG)
    mo_draw = ImageDraw.Draw(mo_img)
    draw_text_centered(mo_draw, str(i), font_date, COLOR_DATE, 22, 24)
    mo_path = ASSETS_DIR / f"date_month_{i}.png"
    mo_img.save(mo_path)
    
    date_paths[i] = (str(d_path), str(mo_path))

# 5. Generate Date Separator (0x000E)
sep_img = Image.new("RGB", (12, 24), COLOR_BG)
sep_draw = ImageDraw.Draw(sep_img)
draw_text_centered(sep_draw, "/", font_date, COLOR_MUTED, 12, 24)
sep_path = ASSETS_DIR / "date_sep.png"
sep_img.save(sep_path)

# 6. Generate Weekday Frames (0x000F)
days = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
font_day = load_system_font(18)
day_paths = []
for day in days:
    day_img = Image.new("RGB", (55, 24), COLOR_BG)
    day_draw = ImageDraw.Draw(day_img)
    draw_text_centered(day_draw, day, font_day, COLOR_MUTED, 55, 24)
    d_path = ASSETS_DIR / f"day_{day.lower()}.png"
    day_img.save(d_path)
    day_paths.append(str(d_path))

# 7. Generate Battery Indicator Frames (0x0008)
bat_paths = []
for idx in range(5):
    ratio = idx / 4.0
    b_img = Image.new("RGB", (36, 16), COLOR_BG)
    b_draw = ImageDraw.Draw(b_img)
    bar_col = COLOR_HR if ratio <= 0.25 else (COLOR_DATE if ratio <= 0.50 else COLOR_STEPS)
    b_draw.rectangle((0, 1, 30, 14), outline="#E5E7EB", width=1)
    b_draw.rectangle((31, 4, 33, 11), fill="#E5E7EB")
    fill_w = max(1, int(26 * ratio))
    if fill_w > 0:
        b_draw.rectangle((2, 3, 2 + fill_w, 12), fill=bar_col)
    b_path = ASSETS_DIR / f"battery_{idx}.png"
    b_img.save(b_path)
    bat_paths.append(str(b_path))

# 8. Generate Metric Digits (Steps 0x0013, HR 0x0019, Cal 0x001E)
font_metrics = load_system_font(18)
metric_paths = {}
for i in range(10):
    # Steps (Green)
    s_img = Image.new("RGB", (16, 22), COLOR_BG)
    s_draw = ImageDraw.Draw(s_img)
    draw_text_centered(s_draw, str(i), font_metrics, COLOR_STEPS, 16, 22)
    s_path = ASSETS_DIR / f"metric_step_{i}.png"
    s_img.save(s_path)
    
    # Heart Rate (Red)
    h_img = Image.new("RGB", (16, 22), COLOR_BG)
    h_draw = ImageDraw.Draw(h_img)
    draw_text_centered(h_draw, str(i), font_metrics, COLOR_RED, 16, 22) if 'COLOR_RED' in locals() else draw_text_centered(h_draw, str(i), font_metrics, COLOR_HR, 16, 22)
    h_path = ASSETS_DIR / f"metric_hr_{i}.png"
    h_img.save(h_path)
    
    # Calories (Orange)
    c_img = Image.new("RGB", (16, 22), COLOR_BG)
    c_draw = ImageDraw.Draw(c_img)
    draw_text_centered(c_draw, str(i), font_metrics, COLOR_CAL, 16, 22)
    c_path = ASSETS_DIR / f"metric_cal_{i}.png"
    c_img.save(c_path)
    
    metric_paths[i] = (str(s_path), str(h_path), str(c_path))

# 9. Composite a Gorgeous Gallery Preview (0x000A)
preview_img = bg_img.copy()
# Paste sample layout visually for representation
preview_img.paste(Image.open(digit_paths[1][0]), (35, 45))
preview_img.paste(Image.open(digit_paths[2][0]), (72, 45))
preview_img.paste(Image.open(colon_path), (112, 45))
preview_img.paste(Image.open(digit_paths[4][1]), (130, 45))
preview_img.paste(Image.open(digit_paths[5][1]), (167, 45))
preview_img.paste(Image.open(day_paths[1]), (30, 120))
preview_img.paste(Image.open(date_paths[3][0]), (95, 120))
preview_img.paste(Image.open(date_paths[1][0]), (112, 120))
preview_img.paste(Image.open(sep_path), (134, 120))
preview_img.paste(Image.open(date_paths[0][1]), (148, 120))
preview_img.paste(Image.open(date_paths[5][1]), (165, 120))
preview_img.save(ASSETS_DIR / "preview.png")

# Constructing JSON layout mapping entries
entries = [
    {
        "name": "Aktif Arka Plan",
        "type": 0x0011,
        "pos_x": 0, "pos_y": 0, "width": 240, "height": 280,
        "frames": [str(ASSETS_DIR / "bg.png")]
    },
    {
        "name": "Saat Hanesi",
        "type": 0x0004,
        "pos_x": 35, "pos_y": 45, "width": 70, "height": 55,
        "frames": [digit_paths[i][0] for i in range(10)]
    },
    {
        "name": "Zaman Ayraci",
        "type": 0x0031,
        "pos_x": 112, "pos_y": 45, "width": 16, "height": 55,
        "frames": [str(colon_path)]
    },
    {
        "name": "Dakika Hanesi",
        "type": 0x0005,
        "pos_x": 130, "pos_y": 45, "width": 70, "height": 55,
        "frames": [digit_paths[i][1] for i in range(10)]
    },
    {
        "name": "Haftanin Gunu",
        "type": 0x000F,
        "pos_x": 30, "pos_y": 120, "width": 55, "height": 24,
        "frames": day_paths
    },
    {
        "name": "Gun Rakami",
        "type": 0x000D,
        "pos_x": 95, "pos_y": 120, "width": 22, "height": 24,
        "frames": [date_paths[i][0] for i in range(10)]
    },
    {
        "name": "Tarih Ayraci",
        "type": 0x000E,
        "pos_x": 134, "pos_y": 120, "width": 12, "height": 24,
        "frames": [str(sep_path)]
    },
    {
        "name": "Ay Rakami",
        "type": 0x000B,
        "pos_x": 148, "pos_y": 120, "width": 22, "height": 24,
        "frames": [date_paths[i][1] for i in range(10)]
    },
    {
        "name": "Batarya Gostergesi",
        "type": 0x0008,
        "pos_x": 102, "pos_y": 12, "width": 36, "height": 16,
        "frames": bat_paths
    },
    {
        "name": "Adim Sayisi",
        "type": 0x0013,
        "pos_x": 35, "pos_y": 180, "width": 16, "height": 22,
        "frames": [metric_paths[i][0] for i in range(10)]
    },
    {
        "name": "Kalp Atisi",
        "type": 0x0019,
        "pos_x": 112, "pos_y": 180, "width": 16, "height": 22,
        "frames": [metric_paths[i][1] for i in range(10)]
    },
    {
        "name": "Kalori",
        "type": 0x001E,
        "pos_x": 185, "pos_y": 180, "width": 16, "height": 22,
        "frames": [metric_paths[i][2] for i in range(10)]
    },
    {
        "name": "Galeri Onizleme",
        "type": 0x000A,
        "pos_x": 0, "pos_y": 0, "width": 240, "height": 280,
        "frames": [str(ASSETS_DIR / "preview.png")]
    }
]

config = {
    "width": SCREEN_W,
    "height": SCREEN_H,
    "screen_type": 1,
    "has_bg": 1,
    "is_valid": 255,
    "sn_no": "00000000",
    "entries": entries
}

with open(OUTPUT_DIR / "watchface.json", "w", encoding="utf-8") as f:
    json.dump(config, f, indent=4, ensure_ascii=False)

print(f"Watchface project fully compiled into: {OUTPUT_DIR}")
"""

with open("generate_premium_watchface.py", "w", encoding="utf-8") as f:
    f.write(script_content)

print("Script saved successfully.")