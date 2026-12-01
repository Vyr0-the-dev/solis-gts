#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GIF -> QCY Watch GTS Animasyonlu Background
GIF'in tum frame'lerini cikarir, saatin ekran boyutuna uydurur,
ve animasyonlu arka plan olarak watchface.json + .bin uretir.

Kullanim: python gif_to_watchface.py <test.gif> [animation_time_ms]
"""

import sys
import json
import subprocess
from pathlib import Path
from PIL import Image

# QCY Watch GTS ekran boyutu
SCREEN_W = 240
SCREEN_H = 280

def gif_to_watchface(gif_path, anim_time_ms=100, output_dir="test_output/gif_watchface", max_frames=None, resize=None):
    """
    GIF dosyasindan animasyonlu watchface olusturur.
    
    resize: tuple (width, height) - None ise tam ekran (240x280) kullanilir.
            Verilirse hem frame'ler hem Type 17 hem preview bu boyuta getirilir.
    """
    gif_path = Path(gif_path)
    output_dir = Path(output_dir)
    assets_dir = output_dir / "assets"
    
    if not gif_path.exists():
        print(f"HATA: Dosya bulunamadi: {gif_path}")
        return
    
    # Cikti dizinini olustur
    output_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(parents=True, exist_ok=True)
    
    # Hedef boyut
    if resize is None:
        target_w, target_h = SCREEN_W, SCREEN_H
    else:
        target_w, target_h = resize
        print(f"KUCULTME: {resize[0]}x{resize[1]} (orijinal 240x280 yerine)")
    
    print(f"GIF aciliyor: {gif_path.name}")
    
    # GIF'i ac
    with Image.open(gif_path) as img:
        original_w, original_h = img.size
        print(f"Orijinal boyut: {original_w}x{original_h}")
        
        # Frame sayisini bul
        frame_count = 0
        durations = []
        
        try:
            while True:
                duration = img.info.get('duration', 100)
                durations.append(duration)
                frame_count += 1
                
                try:
                    img.seek(frame_count)
                except EOFError:
                    break
        except Exception as e:
            print(f"Frame sayimi hatasi: {e}")
            return
        
        print(f"Frame sayisi: {frame_count}")
        print(f"Frame sureleri: min={min(durations)}ms, max={max(durations)}ms, ort={sum(durations)/len(durations):.0f}ms")
        
        # Sinirlar
        if frame_count > 255:
            print(f"UYARI: 255'ten fazla frame var (anim_cnt u8). Sadece ilk 255'i kullanilacak.")
            frame_count = 255
            durations = durations[:frame_count]
        
        # max_frames parametresi ile user-specified limit
        if max_frames is not None and frame_count > max_frames:
            print(f"NOT: max_frames={max_frames} belirtildi. Sadece ilk {max_frames} frame alinacak.")
            frame_count = max_frames
            durations = durations[:max_frames]
        
        # Herhangi bir frame'in boyutu (GIF P modunda olabilir)
        frame_list = []
        
        img.seek(0)
        for i in range(frame_count):
            # Frame'i RGB'ye cevir (palette moddan)
            frame_rgb = img.convert("RGB")
            
            # Frame'i hedef boyuta uydur
            if resize is not None:
                # Kucultme aktif: GIF'i aspect ratio korunarak hedef boyuta sigdir
                ratio = min(target_w / original_w, target_h / original_h)
                new_w = int(original_w * ratio)
                new_h = int(original_h * ratio)
                frame_resized = frame_rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)
                
                # Canvas ortala
                canvas = Image.new("RGB", (target_w, target_h), (0, 0, 0))
                x_offset = (target_w - new_w) // 2
                y_offset = (target_h - new_h) // 2
                canvas.paste(frame_resized, (x_offset, y_offset))
            else:
                # Tam ekran (eski davranis)
                canvas = Image.new("RGB", (SCREEN_W, SCREEN_H), (0, 0, 0))
                x_offset = (SCREEN_W - original_w) // 2
                y_offset = (SCREEN_H - original_h) // 2
                canvas.paste(frame_rgb, (x_offset, y_offset))
            
            # PNG olarak kaydet
            frame_path = assets_dir / f"bg_frame_{i:03d}.png"
            canvas.save(frame_path, "PNG")
            frame_list.append(f"assets/bg_frame_{i:03d}.png")
            
            # Sonraki frame
            try:
                img.seek(i + 1)
            except EOFError:
                break
            
            # Ilerleme
            if i % 10 == 0 or i == frame_count - 1:
                print(f"  Frame {i+1}/{frame_count} cikarildi")
    
    # Preview (ilk frame + son birkaç frame kompozit)
    preview_img = Image.open(assets_dir / "bg_frame_000.png").convert("RGB")
    preview_path = assets_dir / "preview.png"
    preview_img.save(preview_path, "PNG")
    print(f"Preview olusturuldu: {preview_path}")
    
    # watchface.json olustur
    # Type 17'yi ekranin ortasina yerlestirmek icin offset hesapla
    type17_pos_x = (SCREEN_W - target_w) // 2
    type17_pos_y = (SCREEN_H - target_h) // 2
    
    config = {
        "width": SCREEN_W,
        "height": SCREEN_H,
        "screen_type": 0,
        "has_bg": 1,
        "is_valid": 255,
        "sn_no": "00000000",
        "header_tail": "00ffffffff",
        "entries": [
            {
                "type": 0x000A,  # Type 10: Gallery Preview (once gelir - dusuk ID)
                "pos_x": type17_pos_x,
                "pos_y": type17_pos_y,
                "width": target_w,
                "height": target_h,
                "animation_time": 0,
                "frames": ["assets/preview.png"]
            },
            {
                "type": 0x0011,  # Type 17: Active Background (animasyonlu)
                "pos_x": type17_pos_x,
                "pos_y": type17_pos_y,
                "width": target_w,
                "height": target_h,
                "animation_time": anim_time_ms,
                "frames": frame_list
            }
        ]
    }
    
    config_path = output_dir / "watchface.json"
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    
    print(f"\nwatchface.json olusturuldu: {config_path}")
    print(f"  - Type 10 (Preview): 1 frame (statik)")
    print(f"  - Type 17 (Background): {frame_count} frames, animasyon {anim_time_ms}ms")
    
    # .bin derle
    print("\nBinary derleniyor...")
    compile_script = Path(__file__).parent / "compile_anim_watchface.py"
    bin_path = output_dir / "watchface.bin"
    
    result = subprocess.run(
        [sys.executable, str(compile_script), str(config_path), str(bin_path)],
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        print(f"Derleme Hatasi:\n{result.stderr}")
        return
    
    print(f"\nBasarili!")
    print(f"  Boyut: {bin_path.stat().st_size:,} bytes ({bin_path.stat().st_size / 1024:.1f} KB)")
    print(f"  Konum: {bin_path}")
    
    # Upload komutu
    print("\n" + "=" * 60)
    print("SAATE YUKLEME KOMUTU:")
    print("=" * 60)
    print(f'  & ".\\venv\\Scripts\\python.exe" ".\\tools\\upload_anim_test.py" "{bin_path}"')
    print("=" * 60)
    
    return bin_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Kullanim: python gif_to_watchface.py <test.gif> [animation_time_ms] [WIDTHxHEIGHT]")
        print(f"Ornek: python gif_to_watchface.py test.gif 50 96x112")
        print(f"       python gif_to_watchface.py test.gif 100        (tam ekran)")
        sys.exit(1)
    
    gif_file = sys.argv[1]
    anim_time = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    
    resize = None
    if len(sys.argv) > 3:
        try:
            rw, rh = sys.argv[3].lower().split("x")
            resize = (int(rw), int(rh))
        except ValueError:
            print(f"HATA: Resize format hatali. WIDTHxHEIGHT olmali (ornek: 96x112)")
            sys.exit(1)
    
    gif_to_watchface(gif_file, anim_time, max_frames=None, resize=resize)
