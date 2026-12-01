# -*- coding: utf-8 -*-
"""
vyr0 DoubleLineBlue Watchface Generator
Bu betik, referans olarak verdiğin DoubleLineBlue JSON yapısına birebir uygun
şekilde görselleri ve klasör yapısını (14 frame'lik saat/dakika) sıfırdan oluşturur.
"""
import json
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PROJECT_NAME = "Vyr0_DoubleLineBlue"
OUTPUT_DIR = Path(os.getcwd()) / PROJECT_NAME
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# --- RENK PALETİ ---
BG_COLOR = "#080C16"       # Koyu lacivert/siyah arka plan
TEXT_COLOR = "#00F0FF"     # Neon Mavi (İç dolgu)
STROKE_COLOR = "#0055AA"   # Koyu Mavi (Dış hat / Double Line efekti)

def get_font(size):
    # Sistemde bulunabilecek standart kalın fontlardan birini seç
    paths = [
        "C:/Windows/Fonts/impact.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    ]
    for p in paths:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

# 1. ARKA PLAN OLUŞTURMA (Tip 17 / 0x0011) - 241x281
bg = Image.new("RGB", (241, 281), BG_COLOR)
draw_bg = ImageDraw.Draw(bg)
# DoubleLine temasına uygun ince ızgara/çizgi detayları
draw_bg.line([(20, 0), (20, 281)], fill="#112233", width=2)
draw_bg.line([(26, 0), (26, 281)], fill="#112233", width=1)
bg.save(OUTPUT_DIR / "type0011.png")

# 2. RAKAMLARI OLUŞTURMA (Tip 4 ve Tip 5)
font_h = get_font(75) # Saat için
font_m = get_font(75) # Dakika için

def generate_digits(prefix, w, h, font):
    frames = []
    # Orijinal JSON'da 14 kare (frame) istenmiş. 
    # 0-9 arası sayılar, 10-13 arası boş bırakılacak (standart QCY mimarisi)
    for i in range(14):
        # Arka planı transparan (RGBA) yapıyoruz ki arka planın üstüne otursun
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0)) 
        draw = ImageDraw.Draw(img)
        
        if i < 10:
            text = str(i)
            bbox = draw.textbbox((0, 0), text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            x = (w - tw) // 2
            y = (h - th) // 2 - 12
            
            # Double Line efekti için: Önce kalın dış hat (stroke), sonra iç renk çizilir
            draw.text((x, y), text, font=font, fill=TEXT_COLOR, stroke_width=3, stroke_fill=STROKE_COLOR)
            
        filename = f"{prefix}_f{i:02d}.png"
        img.save(OUTPUT_DIR / filename)
        # JSON'da kullanılacak isim formatı
        frames.append(f"{PROJECT_NAME}\\{filename}") 
    return frames

# JSON verilerine göre boyutlar: Saat 87x83, Dakika 90x86
frames_t4 = generate_digits("type0004", 87, 83, font_h)
frames_t5 = generate_digits("type0005", 90, 86, font_m)

# 3. ÖNİZLEME (GALERİ) GÖRSELİ (Tip 10 / 0x000A) - 240x280
preview = Image.new("RGB", (240, 280), BG_COLOR)
p_draw = ImageDraw.Draw(preview)
p_draw.line([(20, 0), (20, 280)], fill="#112233", width=2)
p_draw.line([(26, 0), (26, 280)], fill="#112233", width=1)

# Saat "10:30" olarak önizleme oluştur
try:
    h1 = Image.open(OUTPUT_DIR / "type0004_f01.png")
    h0 = Image.open(OUTPUT_DIR / "type0004_f00.png")
    m3 = Image.open(OUTPUT_DIR / "type0005_f03.png")
    m0 = Image.open(OUTPUT_DIR / "type0005_f00.png")
    
    # 30 px soldan, Saat y=44, Dakika y=152 (Rakamları yan yana koyuyoruz)
    preview.paste(h1, (30, 44), h1)
    preview.paste(h0, (30 + 44, 44), h0)
    preview.paste(m3, (30, 152), m3)
    preview.paste(m0, (30 + 45, 152), m0)
except Exception as e:
    pass # Render hatası olursa boş kalsın
    
preview.save(OUTPUT_DIR / "type000A.png")

# 4. JSON KONFİGÜRASYONU YAZMA
config = {
    "width": 240,
    "height": 280,
    "screen_type": 0,
    "has_bg": 1,
    "is_valid": 255,
    "sn_no": "baf55001",
    "header_tail": "00ffffffff",
    "entries": [
        {
            "type": 4,
            "pos_x": 30,
            "pos_y": 44,
            "width": 87,
            "height": 83,
            "animation_time": 0,
            "frames": frames_t4
        },
        {
            "type": 5,
            "pos_x": 30,
            "pos_y": 152,
            "width": 90,
            "height": 86,
            "animation_time": 0,
            "frames": frames_t5
        },
        {
            "type": 10,
            "pos_x": 0,
            "pos_y": 0,
            "width": 240,
            "height": 280,
            "animation_time": 0,
            "frames": [f"{PROJECT_NAME}\\type000A.png"]
        },
        {
            "type": 17,
            "pos_x": 0,
            "pos_y": 0,
            "width": 241,
            "height": 281,
            "animation_time": 0,
            "frames": [f"{PROJECT_NAME}\\type0011.png"]
        }
    ]
}

# Klasörün dışına (üst dizine) json'u kaydediyoruz (Orijinal yapıda DoubleLineBlue\... dendiği için)
with open(f"{PROJECT_NAME}.json", "w", encoding="utf-8") as f:
    json.dump(config, f, indent=4)

print(f"\n--- BAŞARILI ---")
print(f"1. Resimler {OUTPUT_DIR} klasöründe üretildi.")
print(f"2. {PROJECT_NAME}.json dosyası ana dizine oluşturuldu.")
print("Tasarım programında bu JSON dosyasını açabilirsin!")
