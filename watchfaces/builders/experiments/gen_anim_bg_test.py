#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QCY Watch GTS - Animasyonlu Background Test Üreteci
Amaç: Type 17 (Active Background) için RGB döngüsü (Kırmızı→Yeşil→Mavi→Sarı) animasyonu
"""

import json
import os
from pathlib import Path
from PIL import Image, ImageDraw

# Proje yapılandırması
PROJECT_NAME = "anim_bg_test"
OUTPUT_DIR = Path("test_output") / PROJECT_NAME
ASSETS_DIR = OUTPUT_DIR / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

SCREEN_W = 240
SCREEN_H = 280

# RGB döngüsü renkleri
COLORS = [
    "#FF0000",  # Kırmızı
    "#00FF00",  # Yeşil
    "#0000FF",  # Mavi
    "#FFFF00",  # Sarı
]

def hex_to_rgb(hex_color):
    """Hex color kodunu RGB tuple'a çevir"""
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

def create_gradient_background(base_color, intensity_factor=1.0):
    """Taban renkten gradientli bir arka plan oluşturur"""
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), base_color)
    draw = ImageDraw.Draw(img)
    
    # Hafif gradient efekti için kenarlarda transparan overlay
    for i in range(20):
        alpha = int(255 * (1 - i/20) * 0.3 * intensity_factor)
        if alpha > 0:
            r, g, b = hex_to_rgb(base_color)
            overlay_color = (r, g, b, alpha)
            # Köşegen efekt
            draw.rectangle([i, i, SCREEN_W-i, SCREEN_H-i], outline=overlay_color, width=1)
    
    return img

def main():
    print(f"Generating {PROJECT_NAME}...")
    
    # Frame PNG'lerini oluştur
    frame_paths = []
    for i, color in enumerate(COLORS):
        # Daha doğal gradient efekti
        img = create_gradient_background(color, intensity_factor=1.0 - (i * 0.1))
        
        # Her frame'e numara yazmak için (debug purposes)
        draw = ImageDraw.Draw(img)
        try:
            # Fontu sistemden al
            from PIL import ImageFont
            font = ImageFont.load_default()
            # Ortaya numara yaz
            text = f"Frame {i}"
            bbox = draw.textbbox((0, 0), text, font=font)
            w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
            x = (SCREEN_W - w) // 2
            y = (SCREEN_H - h) // 2 - 20  # Orta üst
            draw.text((x, y), text, fill="white", font=font)
        except:
            # Font yoksa sadece frame numarasını göster
            pass
            
        frame_path = ASSETS_DIR / f"bg_frame_{i:02d}.png"
        img.save(frame_path)
        # Create relative path from the output directory perspective
        relative_frame_path = str(frame_path.relative_to(OUTPUT_DIR.parent)).replace('\\', '/')
        frame_paths.append(relative_frame_path)
        print(f"  Created: {frame_path} ({color})")
    
    # Preview image (ilk frame + diğerleri küçük köşede)
    preview_img = Image.new("RGB", (SCREEN_W, SCREEN_H), COLORS[0])
    first_frame = Image.open(ASSETS_DIR / "bg_frame_00.png")
    preview_img.paste(first_frame, (0, 0))
    
    # Küçük preview kareleri
    small_size = (60, 70)
    positions = [(0, 0), (SCREEN_W - small_size[0], 0), (0, SCREEN_H - small_size[1]), (SCREEN_W - small_size[0], SCREEN_H - small_size[1])]
    
    for i, pos in enumerate(positions[1:], 1):  # İlk frame zaten var
        small_frame = Image.open(ASSETS_DIR / f"bg_frame_{i:02d}.png")
        small_frame = small_frame.resize(small_size, Image.Resampling.LANCZOS)
        preview_img.paste(small_frame, pos)
    
    preview_path = ASSETS_DIR / "preview.png"
    preview_img.save(preview_path)
    print(f"  Created: {preview_path} (composite preview)")
    
    # JSON yapılandırması oluştur
    # IMPORTANT: Entries MUST be sorted by type_id ascending per firmware spec (§2.1)
    config = {
        "width": SCREEN_W,
        "height": SCREEN_H,
        "screen_type": 0,  # 0=TFT, 1=AMOLED (bizim saatin desteklediği)
        "has_bg": 1,
        "is_valid": 255,
        "sn_no": "00000000",  # Default
        "header_tail": "00ffffffff",
        "entries": [
            {
                "type": 0x000A,  # Type 10: Gallery Preview (comes first - lower ID)
                "pos_x": 0,
                "pos_y": 0,
                "width": SCREEN_W,
                "height": SCREEN_H,
                "animation_time": 0,  # Preview sabit
                "frames": [str(preview_path.relative_to(OUTPUT_DIR)).replace('\\', '/')]
            },
            {
                "type": 0x0011,  # Type 17: Active Background (animated, comes second)
                "pos_x": 0,
                "pos_y": 0,
                "width": SCREEN_W,
                "height": SCREEN_H,
                "animation_time": 500,  # 500ms (2 Hz)
                "frames": [str((ASSETS_DIR / f"bg_frame_{i:02d}.png").relative_to(OUTPUT_DIR)).replace('\\', '/') for i in range(len(COLORS))]
            }
        ]
    }
    
    config_path = OUTPUT_DIR / "watchface.json"
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    
    print(f"\nConfiguration written to: {config_path}")
    print(f"Assets generated in: {ASSETS_DIR}")
    print(f"Total frames: {len(COLORS)} (RGB cycle animation)")
    print(f"Animation time: {config['entries'][1]['animation_time']} ms (Type 17 background)")
    print(f"Screen: {SCREEN_W}x{SCREEN_H}, screen_type: {config['screen_type']}")
    print(f"Entry order: Type 10 (preview), Type 17 (animated bg) — sorted ascending")
    
    return config_path

if __name__ == "__main__":
    main()