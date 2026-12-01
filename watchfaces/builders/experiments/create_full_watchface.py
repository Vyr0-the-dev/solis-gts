# -*- coding: utf-8 -*-
"""
Complete watchface with:
- Centered animated background (6 frames, 200x240)
- Digital clock (Type 10 hour + Type 11 minute)
- Animation effect: crossfade between frames
"""
import sys, io, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS")
OUTPUT = BASE / "test_output" / "watchface_complete"
ASSETS = OUTPUT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

WATCH_W, WATCH_H = 240, 280
BG_W, BG_H = 180, 220  # 75% of screen

# Background position (centered)
BG_X = (WATCH_W - BG_W) // 2  # 20
BG_Y = (WATCH_H - BG_H) // 2  # 20

# Digital clock geometry
CLOCK_W, CLOCK_H = 40, 60
HOUR_X, HOUR_Y = 60, 120
MIN_X, MIN_Y = 140, 120
COLON_X, COLON_Y = 115, 130
COLON_W, COLON_H = 10, 40

def crossfade(img1, img2, alpha=0.5):
    """Blend two images using PIL Image.blend()."""
    return Image.blend(img1, img2, alpha)

def make_bg_frame(frame_idx, w=BG_W, h=BG_H):
    """Generate a background frame with color gradient."""
    img = Image.new('RGB', (w, h))
    draw = ImageDraw.Draw(img)
    
    # Color palette (rotating)
    colors = [
        (255, 50, 50),    # Red
        (50, 255, 50),    # Green
        (50, 50, 255),    # Blue
        (255, 255, 50),   # Yellow
        (255, 50, 255),   # Magenta
        (50, 255, 255),   # Cyan
    ]
    color = colors[frame_idx % len(colors)]
    
    # Gradient fill
    for y in range(h):
        r = int(color[0] * (y / h))
        g = int(color[1] * (y / h))
        b = int(color[2] * (y / h))
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    
    return img

def draw_digit(digit, w=CLOCK_W, h=CLOCK_H):
    """Draw a single digit (0-9) for clock."""
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    font_size = 48
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except:
        font = ImageFont.load_default()
    
    text = str(digit)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = (w - tw) // 2
    y = (h - th) // 2
    
    # White digit with black outline
    for dx in [-1, 0, 1]:
        for dy in [-1, 0, 1]:
            if dx or dy:
                draw.text((x + dx, y + dy), text, font=font, fill=(0, 0, 0, 255))
    draw.text((x, y), text, font=font, fill=(255, 255, 255, 255))
    
    return img

# Generate 4 background frames + crossfade intermediates
print("Generating background frames with crossfade...")
bg_frames = []
key_frames = [make_bg_frame(i, BG_W, BG_H) for i in range(4)]

for i, key_img in enumerate(key_frames):
    # Key frame
    fname = f"bg_{i:02d}.png"
    key_img.save(ASSETS / fname, "PNG", optimize=True)
    bg_frames.append(f"assets/{fname}")
    print(f"  Key frame {i}: {fname}")
    
    # Crossfade to next frame
    if i < len(key_frames) - 1:
        next_img = key_frames[i + 1]
        mid_img = crossfade(key_img, next_img, alpha=0.5)
        mid_fname = f"bg_{i:02d}_mid.png"
        mid_img.save(ASSETS / mid_fname, "PNG", optimize=True)
        bg_frames.append(f"assets/{mid_fname}")
        print(f"  Crossfade: {mid_fname}")

# Generate clock digit frames (0-9 for hour and minute)
print("\nGenerating clock digit frames (0-9)...")
hour_frames = []
min_frames = []
for digit in range(10):
    img = draw_digit(digit, CLOCK_W, CLOCK_H)
    
    hour_fname = f"hour_{digit}.png"
    img.save(ASSETS / hour_fname, "PNG", optimize=True)
    hour_frames.append(f"assets/{hour_fname}")
    
    min_fname = f"min_{digit}.png"
    img.save(ASSETS / min_fname, "PNG", optimize=True)
    min_frames.append(f"assets/{min_fname}")

print(f"  Hour frames: {len(hour_frames)}")
print(f"  Minute frames: {len(min_frames)}")

# Colon (:) frame
colon_img = Image.new('RGBA', (COLON_W, COLON_H), (0, 0, 0, 0))
colon_draw = ImageDraw.Draw(colon_img)
colon_draw.ellipse([(2, 8), (8, 14)], fill=(255, 255, 255, 255))
colon_draw.ellipse([(2, 28), (8, 34)], fill=(255, 255, 255, 255))
colon_img.save(ASSETS / "colon.png", "PNG", optimize=True)

# Build watchface JSON
watchface = {
    "width": WATCH_W,
    "height": WATCH_H,
    "screen_type": 0,
    "has_bg": 1,
    "is_valid": 255,
    "entries": [
        {
            "type": 17,
            "pos_x": BG_X,
            "pos_y": BG_Y,
            "width": BG_W,
            "height": BG_H,
            "animation_time": 500,
            "frames": bg_frames
        },
        {
            "type": 10,
            "pos_x": HOUR_X,
            "pos_y": HOUR_Y,
            "width": CLOCK_W,
            "height": CLOCK_H,
            "animation_time": 0,
            "frames": hour_frames
        },
        {
            "type": 11,
            "pos_x": MIN_X,
            "pos_y": MIN_Y,
            "width": CLOCK_W,
            "height": CLOCK_H,
            "animation_time": 0,
            "frames": min_frames
        },
        {
            "type": 49,
            "pos_x": COLON_X,
            "pos_y": COLON_Y,
            "width": COLON_W,
            "height": COLON_H,
            "animation_time": 0,
            "frames": ["assets/colon.png"]
        }
    ]
}

json_path = OUTPUT / "watchface.json"
with open(json_path, 'w') as f:
    json.dump(watchface, f, indent=2)

print(f"\nwatchface.json: {json_path}")
print(f"  Type 17 (bg): {len(bg_frames)} frames at ({BG_X},{BG_Y}), {BG_W}x{BG_H}")
print(f"  Type 10 (hour): {len(hour_frames)} frames at ({HOUR_X},{HOUR_Y}), {CLOCK_W}x{CLOCK_H}")
print(f"  Type 11 (min): {len(min_frames)} frames at ({MIN_X},{MIN_Y}), {CLOCK_W}x{CLOCK_H}")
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
    if size > 1000 * 1024:
        print("WARNING: Exceeds safe limit!")
    else:
        print("OK - safe limit")
else:
    print(f"\nCompile ERROR: {r.stderr}")
