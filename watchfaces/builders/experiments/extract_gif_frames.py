# -*- coding: utf-8 -*-
"""
Convert test2.gif (240x240) frames to 180x210 watchface backgrounds.
Produces PNG frames for Type 17 (0x11) entry.
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from PIL import Image
from pathlib import Path

# Source GIF
GIF_PATH = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test2.gif")
OUTPUT_DIR = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test_output\test2_gif_8f")
ASSETS_DIR = OUTPUT_DIR / "assets"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(exist_ok=True)

# Target dimensions (75% of watch screen)
TARGET_W, TARGET_H = 180, 210
WATCH_W, WATCH_H = 240, 280

# Open and extract GIF frames
print(f"Loading {GIF_PATH}...")
im = Image.open(GIF_PATH)
print(f"  Source size: {im.size}")
print(f"  Frames: {im.n_frames}")

print(f"\nExtracting and resizing to {TARGET_W}x<TARGET_H>...")

frame_files = []
for i in range(im.n_frames):
    im.seek(i)
    
    # Convert palette to RGB
    frame = im.convert('RGB')
    
    # Resize with high quality
    frame = frame.resize((TARGET_W, TARGET_H), Image.LANCZOS)
    
    # Save as PNG
    frame_path = ASSETS_DIR / f"bg_frame_{i}.png"
    frame.save(frame_path, "PNG", optimize=True)
    frame_files.append(frame_path.name)
    
    print(f"  Frame {i}: {frame_path.name} ({frame_path.stat().st_size} bytes)")

print(f"\nExtracted {len(frame_files)} frames")

# Create watchface.json
print("\nGenerating watchface.json...")
watchface = {
    "width": WATCH_W,
    "height": WATCH_H,
    "screen_type": 0,  # RGB565
    "has_bg": 1,
    "is_valid": 255,
    "entries": [
        # Type 17 (0x11) - animated background
        {
            "type": 0x11,
            "pos_x": (WATCH_W - TARGET_W) // 2,
            "pos_y": (WATCH_H - TARGET_H) // 2,
            "width": TARGET_W,
            "height": TARGET_H,
            "animation_time": 500,
            "frames": [f"assets/{f}" for f in frame_files]
        }
    ]
}

import json
json_path = OUTPUT_DIR / "watchface.json"
with open(json_path, 'w') as f:
    json.dump(watchface, f, indent=2)

print(f"  watchface.json created")
print(f"  Type 17 entry:")
print(f"    Position: ({watchface['entries'][0]['pos_x']}, {watchface['entries'][0]['pos_y']})")
print(f"    Size: {TARGET_W}x{TARGET_H}")
print(f"    Animation: 500ms/frame")
print(f"    Frames: {len(frame_files)}")

print(f"\n[DONE] Ready for compile:")
print(f"  .\\venv\\Scripts\\python.exe scripts/compile_anim_watchface.py {OUTPUT_DIR}/watchface.json")
