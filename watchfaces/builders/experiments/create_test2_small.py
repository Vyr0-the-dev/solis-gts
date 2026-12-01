#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test2.gif'i 96x112'ye küçült, güvenli boyut (~900KB) altında
"""
from PIL import Image
import json
from pathlib import Path
import shutil

# DigitalMatrix'den saat frame'leri kopyala
src = Path(r'C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\downloaded_dials_extracted\DigitalMatrix')
dst = Path(r'C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test_output\test2_small')
assets = dst / 'assets'
assets.mkdir(parents=True, exist_ok=True)

# Type 4 (saat) ve Type 5 (dakika) - 14'er frame
for i in range(14):
    shutil.copy(src / f'type0004_f{i:02d}.png', assets / f'type0004_f{i:02d}.png')
    shutil.copy(src / f'type0005_f{i:02d}.png', assets / f'type0005_f{i:02d}.png')
print('Saat frame kopyalandi')

# test2.gif'i küçült
gif_path = Path(r'C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test2.gif')
gif = Image.open(gif_path)
frames = []
bg_frames = []

for i in range(4):  # Sadece 4 frame
    try:
        gif.seek(i)
        frame = gif.convert('RGB').resize((96, 112), Image.Resampling.LANCZOS)
        frame_path = assets / f'bg_frame_{i}.png'
        frame.save(frame_path)
        bg_frames.append(f'assets/bg_frame_{i}.png')
    except EOFError:
        break

print(f'{len(bg_frames)} GIF frame 96x112 boyutunda kaydedildi')
gif.close()

# Placeholder'lar
for i in range(14):
    Image.new('RGB', (22, 28), (255, 255, 255)).save(assets / f'type000b_{i}.png')
    Image.new('RGB', (22, 28), (255, 255, 255)).save(assets / f'type000d_{i}.png')
    Image.new('RGB', (50, 28), (255, 255, 255)).save(assets / f'type000f_{i}.png')

Image.new('RGB', (14, 28), (255, 255, 255)).save(assets / 'type000e.png')
Image.new('RGB', (26, 60), (0, 0, 0)).save(assets / 'type0031.png')
Image.new('RGB', (240, 280), (0, 0, 0)).save(assets / 'type000a.png')

# Watchface JSON
watchface = {
    'version': '1.0',
    'width': 240,
    'height': 280,
    'screen_type': 0,
    'has_bg': 1,
    'is_valid': 255,
    'entries': [
        {'type': 0x0004, 'pos_x': 40, 'pos_y': 100, 'width': 58, 'height': 58, 'animation_time': 0, 'frames': [f'assets/type0004_f{i:02d}.png' for i in range(14)], 'name': 'HOUR_DIGITS'},
        {'type': 0x0005, 'pos_x': 85, 'pos_y': 100, 'width': 58, 'height': 58, 'animation_time': 0, 'frames': [f'assets/type0005_f{i:02d}.png' for i in range(14)], 'name': 'MINUTE_DIGITS'},
        {'type': 0x000a, 'pos_x': 0, 'pos_y': 0, 'width': 240, 'height': 280, 'animation_time': 0, 'frames': ['assets/bg_frame_0.png'], 'name': 'BACKGROUND'},
        {'type': 0x0031, 'pos_x': 75, 'pos_y': 130, 'width': 16, 'height': 16, 'animation_time': 0, 'frames': ['assets/type0031.png'], 'name': 'COLON'},
        {'type': 0x0015, 'pos_x': 72, 'pos_y': 20, 'width': 96, 'height': 112, 'animation_time': 100, 'frames': [f'assets/bg_frame_{i}.png' for i in range(4)], 'name': 'ANIM_PREVIEW'},
    ]
}

with open(dst / 'watchface.json', 'w', encoding='utf-8') as f:
    json.dump(watchface, f, indent=2)

print(f'Watchface JSON olusturuldu: {dst / "watchface.json"}')
print(f'Toplam frame: {4 + 14*3 + 1 + 1 + 1} frame')
