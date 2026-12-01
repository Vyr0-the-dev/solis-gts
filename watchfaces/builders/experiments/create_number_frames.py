# -*- coding: utf-8 -*-
"""
Create numbered frames (1-8, 1-10, etc.) to test max frame count.
Each frame shows a giant number centered on the watchface.
"""
import sys
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# Config
OUTPUT_BASE = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test_output")

# Frame boyutu ve sayısı (güvenli limit ~920 KB)
# 155×180 = 27,900 pixel × 2 byte = 55,800 byte/frame
# 16 frame × 55,800 = 892,800 byte = 872 KB ✓
import sys
if len(sys.argv) >= 3:
    TARGET_W = int(sys.argv[1])
    TARGET_H = int(sys.argv[2])
else:
    TARGET_W, TARGET_H = 155, 180

WATCH_W, WATCH_H = 240, 280
ANIM_TIME = 500  # ms per frame

# Colors for each number (high contrast)
COLORS = {
    1: (255, 50, 50),    # Red
    2: (50, 255, 50),    # Green
    3: (50, 50, 255),    # Blue
    4: (255, 255, 50),   # Yellow
    5: (255, 50, 255),   # Magenta
    6: (50, 255, 255),   # Cyan
    7: (255, 150, 50),   # Orange
    8: (200, 50, 255),   # Purple
    9: (255, 200, 200),  # Light pink
    10: (200, 255, 200), # Light green
    11: (200, 200, 255), # Light blue
    12: (255, 255, 200), # Light yellow
    13: (128, 0, 128),   # Dark purple
    14: (255, 128, 0),   # Dark orange
    15: (0, 128, 128),   # Teal
    16: (128, 128, 0),   # Olive
}

def create_number_frame(num, bg_color=(0,0,0)):
    """Create a frame with a big number."""
    img = Image.new('RGB', (TARGET_W, TARGET_H), bg_color)
    draw = ImageDraw.Draw(img)
    
    text = str(num)
    color = COLORS.get(num, (255, 255, 255))
    
    # Draw big number centered
    font_size = 120
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except:
        font = ImageFont.load_default()
    
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (TARGET_W - tw) // 2
    y = (TARGET_H - th) // 2 - 20
    
    draw.text((x, y), text, fill=color, font=font)
    
    # Small label showing frame number and total
    label = f"Frame {num}"
    draw.text((10, 190), label, fill=(150, 150, 150))
    
    return img

def create_watchface(num_frames, test_name):
    """Create a watchface with numbered frames."""
    output_dir = OUTPUT_BASE / test_name
    assets_dir = output_dir / "assets"
    output_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(exist_ok=True)
    
    frame_files = []
    for i in range(1, num_frames + 1):
        img = create_number_frame(i)
        fname = f"frame_{i}.png"
        img.save(assets_dir / fname, "PNG")
        frame_files.append(fname)
    
    # Create watchface.json
    watchface = {
        "width": WATCH_W,
        "height": WATCH_H,
        "screen_type": 0,
        "has_bg": 1,
        "is_valid": 255,
        "entries": [
            {
                "type": 0x11,  # Type 17 (0x11)
                "pos_x": (WATCH_W - TARGET_W) // 2,
                "pos_y": (WATCH_H - TARGET_H) // 2,
                "width": TARGET_W,
                "height": TARGET_H,
                "animation_time": ANIM_TIME,
                "frames": [f"assets/{f}" for f in frame_files]
            }
        ]
    }
    
    json_path = output_dir / "watchface.json"
    with open(json_path, 'w') as f:
        json.dump(watchface, f, indent=2)
    
    # Calculate expected size
    # header(24) + entry(24) + separator(2) + frames(8 * 180*210*2)
    frame_data_size = num_frames * TARGET_W * TARGET_H * 2
    total = 24 + 24 + 2 + frame_data_size
    
    print(f"Created {test_name}:")
    print(f"  Frames: {num_frames}")
    print(f"  Expected size: {total} bytes ({total/1024:.1f} KB)")
    print(f"  Animation: {ANIM_TIME}ms/frame = {num_frames * ANIM_TIME / 1000:.1f}s cycle")
    print(f"  JSON: {json_path}")
    
    return output_dir

# Create test watchfaces
test_sets = [
    (16, "test_frames_1to16"),
]

for num_frames, name in test_sets:
    out = create_watchface(num_frames, name)
    # Compile
    bin_out = out / "watchface.bin"
    
    import subprocess
    result = subprocess.run([
        sys.executable,
        r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\scripts\compile_anim_watchface.py",
        str(out / "watchface.json"),
        str(bin_out)
    ], capture_output=True, text=True)
    
    if result.returncode == 0:
        actual_size = bin_out.stat().st_size
        print(f"  Compiled: {bin_out} ({actual_size/1024:.1f} KB)")
        if actual_size > 900 * 1024:
            print(f"  WARNING: Exceeds 900 KB safe limit!")
    else:
        print(f"  ERROR: {result.stderr}")
    print()

print("Start with test_frames_1to8 - upload and check which numbers you see.")
print("Then try 1to10, 1to12, 1to16 to find the max.")
