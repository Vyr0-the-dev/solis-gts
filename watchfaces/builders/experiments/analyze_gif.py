#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GIF Dosyası Analiz Aracı
QCY Watch GTS animasyonlu watchface için GIF dosyasını analiz eder.
"""

from PIL import Image
import sys
from pathlib import Path

def analyze_gif(gif_path):
    """GIF dosyasını analiz eder ve bilgileri yazdırır"""
    gif_path = Path(gif_path)
    
    if not gif_path.exists():
        print(f"HATA: Dosya bulunamadi: {gif_path}")
        return
    
    # GIF'i ac
    with Image.open(gif_path) as img:
        print(f"GIF Analizi: {gif_path.name}")
        print("=" * 50)
        print(f"Boyut: {gif_path.stat().st_size:,} bytes ({gif_path.stat().st_size / 1024:.1f} KB)")
        print(f"Format: {img.format} ({img.format_description})")
        print(f"Çözünürlük: {img.width}x{img.height} px")
        print(f"Mod: {img.mode}")
        
        # Frame sayısını kontrol et
        try:
            frame_count = 0
            durations = []
            
            while True:
                frame_count += 1
                
                # Frame süresini al
                duration = img.info.get('duration', 0)
                durations.append(duration)
                
                # Sonraki frame'e geç
                try:
                    img.seek(frame_count)
                except EOFError:
                    break
            
            print(f"Frame Sayısı: {frame_count}")
            
            if durations:
                avg_duration = sum(durations) / len(durations)
                print(f"Ortalama Frame Süresi: {avg_duration:.0f} ms")
                print(f"Min Frame Süresi: {min(durations)} ms")
                print(f"Max Frame Süresi: {max(durations)} ms")
                
                # FPS hesapla
                fps = 1000 / avg_duration if avg_duration > 0 else 0
                print(f"Ortalama FPS: {fps:.1f}")
                
                # Toplam animasyon süresi
                total_duration = sum(durations)
                print(f"Toplam Animasyon Süresi: {total_duration} ms ({total_duration / 1000:.1f} s)")
            
            # Boyut hesaplaması
            screen_w, screen_h = 240, 280
            bytes_per_frame = screen_w * screen_h * 2  # RGB565
            total_bytes = bytes_per_frame * frame_count
            
            print("\n" + "=" * 50)
            print("📐 QCY Watch GTS Uyumluluk")
            print("=" * 50)
            print(f"Ekran: {screen_w}x{screen_h} px")
            print(f"Hatalı Frame Sayısı: {frame_count}")
            print(f"Her Frame Boyutu: {bytes_per_frame:,} bytes")
            print(f"Toplam Piksel Verisi: {total_bytes:,} bytes ({total_bytes / 1024:.1f} KB)")
            
            # Uyarılar
            if frame_count > 255:
                print(f"⚠️  UYARI: Frame sayısı 255'ten fazla! Maksimum 255 destekleniyor.")
            if total_bytes > 2000000:  # 2MB
                print(f"⚠️  UYARI: Toplam boyut 2MB'dan fazla. Bellek sorunları olabilir.")
            if img.width != screen_w or img.height != screen_h:
                print(f"⚠️  UYARI: GIF boyutu ({img.width}x{img.height}) ekran boyutundan ({screen_w}x{screen_h}) farklı.")
                print(f"   Frame'ler otomatik olarak {screen_w}x{screen_h} boyutuna ölçeklenecek.")
            
        except Exception as e:
            print(f"❌ Frame analizi sırasında hata: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Kullanım: python analyze_gif.py <gif_dosyası>")
        print(f"Örnek: python analyze_gif.py test.gif")
        sys.exit(1)
    
    analyze_gif(sys.argv[1])
