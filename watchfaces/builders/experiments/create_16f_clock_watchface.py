# -*- coding: utf-8 -*-
"""16 frame numbered background + clock elements (Type 4/5/49)."""
import sys, io, json, shutil
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS")
OUTPUT = BASE / "test_output" / "test_16f_clock"
ASSETS = OUTPUT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

# Geometry: watch 240x280
WATCH_W, WATCH_H = 240, 280

# Background: 16 frames, 140x163 (keeps total < 900 KB with clock elements)
BG_W, BG_H = 140, 163

# Clock element geometry (from test2_graffiti)
CLOCK_W, CLOCK_H = 36, 67
COLON_W, COLON_H = 16, 16

HOUR_X, HOUR_Y = 42, 108
MIN_X, MIN_Y = 124, 108
COLON_X, COLON_Y = 101, 108

# Source for clock digit frames
CLOCK_SRC = BASE / "test_output" / "test2_graffiti" / "assets"

def make_number_frame(num, w=BG_W, h=BG_H, bg=(0,0,0)):
    img = Image.new('RGB', (w, h), bg)
    draw = ImageDraw.Draw(img)
    colors = {
        1: (255,50,50), 2: (50,255,50), 3: (50,50,255),
        4: (255,255,50), 5: (255,50,255), 6: (50,255,255),
        7: (255,150,50), 8: (200,50,255), 9: (255,200,200),
        10: (200,255,200), 11: (200,200,255), 12: (255,255,200),
        13: (128,0,128), 14: (255,128,0), 15: (0,128,128), 16: (128,128,0),
    }
    color = colors.get(num, (255,255,255))
    font_size = int(min(w, h) * 0.6)
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except:
        font = ImageFont.load_default()
    text = str(num)
    bbox = draw.textbbox((0,0), text, font=font)
    tw, th = bbox[2]-bbox[0], bbox[3]-bbox[1]
    draw.text(((w-tw)//2, (h-th)//2 - 15), text, fill=color, font=font)
    draw.text((6, h-18), f"Frame {num}", fill=(140,140,140))
    return img

# Copy clock digit frames
print("Copying clock digit frames from test2_graffiti...")
for i in range(14):
    src_h = CLOCK_SRC / f"type0004_f{i:02d}.png"
    src_m = CLOCK_SRC / f"type0005_f{i:02d}.png"
    if src_h.exists():
        shutil.copy(src_h, ASSETS / f"type0004_f{i:02d}.png")
    if src_m.exists():
        shutil.copy(src_m, ASSETS / f"type0005_f{i:02d}.png")
src_colon = CLOCK_SRC / "type0031.png"
if src_colon.exists():
    shutil.copy(src_colon, ASSETS / "type0031.png")

# Generate 16 background frames
print(f"Generating {16} background frames at {BG_W}x{BG_H}...")
bg_files = []
for i in range(1, 17):
    img = make_number_frame(i, BG_W, BG_H)
    fname = f"bg_frame_{i:02d}.png"
    img.save(ASSETS / fname, "PNG", optimize=True)
    bg_files.append(f"assets/{fname}")

# Position background centered
bg_px = (WATCH_W - BG_W) // 2
bg_py = (WATCH_H - BG_H) // 2

# Watchface JSON - Type ascending order: 4, 5, 17, 49
watchface = {
    "width": WATCH_W,
    "height": WATCH_H,
    "screen_type": 0,
    "has_bg": 1,
    "is_valid": 255,
    "entries": [
        {
            "type": 4,
            "pos_x": HOUR_X, "pos_y": HOUR_Y,
            "width": CLOCK_W, "height": CLOCK_H,
            "animation_time": 0,
            "frames": [f"assets/type0004_f{i:02d}.png" for i in range(14)]
        },
        {
            "type": 5,
            "pos_x": MIN_X, "pos_y": MIN_Y,
            "width": CLOCK_W, "height": CLOCK_H,
            "animation_time": 0,
            "frames": [f"assets/type0005_f{i:02d}.png" for i in range(14)]
        },
        {
            "type": 17,
            "pos_x": bg_px, "pos_y": bg_py,
            "width": BG_W, "height": BG_H,
            "animation_time": 500,
            "frames": bg_files
        },
        {
            "type": 49,
            "pos_x": COLON_X, "pos_y": COLON_Y,
            "width": COLON_W, "height": COLON_H,
            "animation_time": 0,
            "frames": ["assets/type0031.png"]
        }
    ]
}

json_path = OUTPUT / "watchface.json"
with open(json_path, 'w') as f:
    json.dump(watchface, f, indent=2)

print(f"\nwatchface.json: {json_path}")
print(f"  Type 4 (hour): 14 frames at ({HOUR_X},{HOUR_Y}), {CLOCK_W}x{CLOCK_H}")
print(f"  Type 5 (min):  14 frames at ({MIN_X},{MIN_Y}), {CLOCK_W}x{CLOCK_H}")
print(f"  Type 17 (bg):  16 frames at ({bg_px},{bg_py}), {BG_W}x{BG_H}")
print(f"  Type 49 (colon): 1 frame at ({COLON_X},{COLON_Y}), {COLON_W}x{COLON_H}")

# Compile
import subprocess, sys as _sys
bin_out = OUTPUT / "watchface.bin"
r = subprocess.run([_sys.executable,
    str(BASE / "scripts" / "compile_anim_watchface.py"),
    str(json_path), str(bin_out)],
    capture_output=True, text=True)
if r.returncode == 0:
    size = bin_out.stat().st_size
    print(f"\nCompiled: {bin_out} ({size/1024:.1f} KB)")
    if size > 920*1024:
        print("WARNING: May fail upload (near safe limit)!")
    else:
        print("OK - within safe limit")
else:
    print(f"\nCompile ERROR: {r.stderr}")
