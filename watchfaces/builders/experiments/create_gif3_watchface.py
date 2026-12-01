# -*- coding: utf-8 -*-
import sys, io, json, shutil
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from pathlib import Path
from PIL import Image

BASE = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS")
GIF = BASE / "test gif 3.gif"
OUTPUT = BASE / "test_output" / "test_gif3_fullscreen"
ASSETS = OUTPUT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

WATCH_W, WATCH_H = 240, 280

im = Image.open(GIF)
print(f"GIF: {GIF}")
print(f"  Frame count: {im.n_frames}")
print(f"  Original size: {im.size}")
print(f"  Mode: {im.mode}")
print(f"  Loop: {im.info.get('loop', 'N/A')}")

# Extract frames, resize to fill screen
frame_files = []
durations = []
for i in range(im.n_frames):
    im.seek(i)
    durations.append(im.info.get("duration", 100))
    
    frame = im.convert('RGB')
    
    # Scale to fill - keep aspect ratio
    src_w, src_h = frame.size
    scale_x = WATCH_W / src_w
    scale_y = WATCH_H / src_h
    scale = max(scale_x, scale_y)
    
    new_w = int(src_w * scale)
    new_h = int(src_h * scale)
    frame = frame.resize((new_w, new_h), Image.LANCZOS)
    
    # Center crop
    left = (new_w - WATCH_W) // 2
    top = (new_h - WATCH_H) // 2
    frame = frame.crop((left, top, left + WATCH_W, top + WATCH_H))
    
    fname = f"frame_{i:02d}.png"
    frame.save(ASSETS / fname, "PNG", optimize=True)
    frame_files.append(fname)
    print(f"  Frame {i:2d}: {fname} ({frame.size[0]}x{frame.size[1]})")

animation_time = int(round(sum(durations) / len(durations))) if durations else 100

# Build watchface.json - ONLY Type 17, full screen, centered at (0,0)
watchface = {
    "width": WATCH_W,
    "height": WATCH_H,
    "screen_type": 0,
    "has_bg": 1,
    "is_valid": 255,
    "entries": [
        {
            "type": 17,
            "pos_x": 0,
            "pos_y": 0,
            "width": WATCH_W,
            "height": WATCH_H,
            "animation_time": animation_time,
            "frames": [f"assets/{f}" for f in frame_files]
        }
    ]
}

json_path = OUTPUT / "watchface.json"
with open(json_path, 'w') as f:
    json.dump(watchface, f, indent=2)

print(f"\nwatchface.json: {json_path}")
print(f"  Type 17: {len(frame_files)} frames at (0,0), {WATCH_W}x{WATCH_H} (full screen), {animation_time}ms")

# Calculate size
frame_data_size = len(frame_files) * WATCH_W * WATCH_H * 2
total_size = 24 + 24 * len(watchface["entries"]) + 2 + frame_data_size
print(f"  Est. size: {total_size} bytes ({total_size/1024:.1f} KB)")

if total_size > 1000 * 1024:
    print("  WARNING: Over 1000 KB!")

# Compile
import subprocess, sys as _sys
bin_out = OUTPUT / "watchface.bin"
r = subprocess.run([_sys.executable,
    str(BASE / "scripts" / "compile_anim_watchface.py"),
    str(json_path), str(bin_out)],
    capture_output=True, text=True)
if r.returncode == 0:
    actual_size = bin_out.stat().st_size
    print(f"  Compiled: {bin_out} ({actual_size/1024:.1f} KB)")
    if actual_size > 1000 * 1024:
        print("  FAIL: Over 1000 KB, upload will likely fail!")
else:
    print(f"  Compile ERROR: {r.stderr}")
