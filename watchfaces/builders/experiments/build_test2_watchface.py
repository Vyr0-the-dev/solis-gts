#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test2.gif ile gerçek watchface: Saat + Tarih + Hafta + Type 17 animasyon
"""

import json
import shutil
from pathlib import Path
from PIL import Image, ImageDraw

DIGITAL_MATRIX = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\downloaded_dials_extracted\DigitalMatrix")
GIF_PATH = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test2.gif")
OUTPUT_DIR = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test_output\test2_watchface")
ASSETS_DIR = OUTPUT_DIR / "assets"

def setup():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

def copy_frames(src_pattern, dst_prefix, count):
    """Frame'leri DigitalMatrix'den assets'a kopyala"""
    for i in range(count):
        src = DIGITAL_MATRIX / src_pattern.format(i)
        if not src.exists():
            print(f"UYARI: {src} yok")
            continue
        dst = ASSETS_DIR / f"{dst_prefix}_f{i:02d}.png"
        shutil.copy(src, dst)

def main():
    print("test2.gif ile gerçek watchface oluşturuluyor...")
    setup()
    
    # Saat elementlerini DigitalMatrix'den al
    print("Type 4 (saat) ve Type 5 (dakika) frame'lerini kopyalama...")
    copy_frames("type0004_f{:02d}.png", "hour", 14)
    copy_frames("type0005_f{:02d}.png", "min", 14)
    
    # Type 11, 13, 15 - placeholder
    print("Type 11 (ay), 13 (gün), 15 (gün adı) için placeholder frame'ler...")
    chars = ['-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':']
    
    # Type 11 (ay) - 14 frame, 20x30 piksel
    for i, c in enumerate(chars):
        img = Image.new('RGB', (20, 30), (255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.text((5, 5), c, fill=(0, 0, 0))
        img.save(ASSETS_DIR / f"month_f{i:02d}.png")
    
    # Type 13 (gün) - 14 frame, 20x30 piksel
    for i, c in enumerate(chars):
        img = Image.new('RGB', (20, 30), (255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.text((5, 5), c, fill=(0, 0, 0))
        img.save(ASSETS_DIR / f"day_f{i:02d}.png")
    
    # Type 15 (haftanın günü) - 14 frame, 50x30 piksel
    days_en = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN']
    days_cn = ['一', '二', '三', '四', '五', '六', '日']
    
    for i in range(14):
        img = Image.new('RGB', (50, 30), (255, 255, 255))
        draw = ImageDraw.Draw(img)
        text = days_cn[i] if i < 7 else days_en[i-7]
        draw.text((10, 5), text, fill=(0, 0, 0))
        img.save(ASSETS_DIR / f"weekday_f{i:02d}.png")
    
    # Type 14 (ay-gün ayracı) - 1 frame
    img = Image.new('RGB', (10, 30), (100, 100, 100))
    draw = ImageDraw.Draw(img)
    draw.text((2, 5), "/", fill=(0, 0, 0))
    img.save(ASSETS_DIR / "date_sep.png")
    
    # Type 49 (iki nokta ayracı) - 1 frame
    img = Image.new('RGB', (20, 60), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((8, 10, 12, 14), fill=(0, 0, 0))
    draw.ellipse((8, 40, 12, 44), fill=(0, 0, 0))
    img.save(ASSETS_DIR / "colon.png")
    
    # Type 10 (preview) - 1 frame
    img = Image.new('RGB', (240, 280), (0, 50, 150))
    draw = ImageDraw.Draw(img)
    draw.text((60, 100), "test2.gif", fill=(255, 255, 0))
    draw.text((70, 140), "ANIM", fill=(255, 255, 0))
    img.save(ASSETS_DIR / "preview.png")
    
    # Type 17 (background) - test2.gif frame'leri
    print("Type 17 (background) için test2.gif frame'leri çıkarılıyor...")
    with Image.open(GIF_PATH) as gif:
        frame_idx = 0
        frame_paths = []
        try:
            while True:
                frame = gif.convert('RGB')  # P (palette) modundan RGB'ye çevir
                frame_path = ASSETS_DIR / f"bg_f{frame_idx:02d}.png"
                frame.save(frame_path)
                frame_paths.append(str(frame_path.relative_to(OUTPUT_DIR)))
                frame_idx += 1
                gif.seek(gif.tell() + 1)
        except EOFError:
            pass
        
        print(f"  {frame_idx} frame çıkarıldı")
    
    # Watchface JSON
    print("watchface.json oluşturuluyor...")
    watchface = {
        "width": 240,
        "height": 280,
        "screen_type": 0,
        "has_bg": 1,
        "is_valid": 255,
        "sn_no": "00000000",
        "header_tail": "00ffffffff",
        "entries": [
            # Type 4 - Saat (14 frame)
            {
                "type": 4,
                "pos_x": 40,
                "pos_y": 80,
                "width": 58,
                "height": 58,
                "frames": [f"assets/hour_f{i:02d}.png" for i in range(14)],
                "animation_time": 0
            },
            # Type 5 - Dakika (14 frame)
            {
                "type": 5,
                "pos_x": 142,
                "pos_y": 80,
                "width": 58,
                "height": 58,
                "frames": [f"assets/min_f{i:02d}.png" for i in range(14)],
                "animation_time": 0
            },
            # Type 10 - Preview (1 frame)
            {
                "type": 10,
                "pos_x": 0,
                "pos_y": 0,
                "width": 240,
                "height": 280,
                "frames": ["assets/preview.png"],
                "animation_time": 0
            },
            # Type 11 - Ay (14 frame)
            {
                "type": 11,
                "pos_x": 80,
                "pos_y": 160,
                "width": 20,
                "height": 30,
                "frames": [f"assets/month_f{i:02d}.png" for i in range(14)],
                "animation_time": 0
            },
            # Type 13 - Gün (14 frame)
            {
                "type": 13,
                "pos_x": 120,
                "pos_y": 160,
                "width": 20,
                "height": 30,
                "frames": [f"assets/day_f{i:02d}.png" for i in range(14)],
                "animation_time": 0
            },
            # Type 14 - Ay-Gün ayracı (1 frame)
            {
                "type": 14,
                "pos_x": 105,
                "pos_y": 160,
                "width": 10,
                "height": 30,
                "frames": ["assets/date_sep.png"],
                "animation_time": 0
            },
            # Type 15 - Haftanın günü (14 frame)
            {
                "type": 15,
                "pos_x": 95,
                "pos_y": 200,
                "width": 50,
                "height": 30,
                "frames": [f"assets/weekday_f{i:02d}.png" for i in range(14)],
                "animation_time": 0
            },
            # Type 17 - Background (test2.gif frame'leri)
            {
                "type": 17,
                "pos_x": 0,
                "pos_y": 0,
                "width": 240,
                "height": 280,
                "frames": frame_paths,
                "animation_time": 80  # GIF'in orijinal hızı
            },
            # Type 49 - İki nokta (1 frame)
            {
                "type": 49,
                "pos_x": 110,
                "pos_y": 80,
                "width": 20,
                "height": 60,
                "frames": ["assets/colon.png"],
                "animation_time": 0
            }
        ]
    }
    
    with open(OUTPUT_DIR / "watchface.json", "w", encoding="utf-8") as f:
        json.dump(watchface, f, indent=2, ensure_ascii=False)
    
    print(f"Watchface hazır: {OUTPUT_DIR}")
    print(f"  Type 4 (saat): 14 frame")
    print(f"  Type 5 (dakika): 14 frame")
    print(f"  Type 11 (ay): 14 frame")
    print(f"  Type 13 (gün): 14 frame")
    print(f"  Type 14 (ayrıcı): 1 frame")
    print(f"  Type 15 (gün): 14 frame")
    print(f"  Type 17 (bg): {frame_idx} frame (test2.gif)")
    print(f"  Type 49 (iki nokta): 1 frame")

if __name__ == "__main__":
    main()
