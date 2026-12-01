# -*- coding: utf-8 -*-
"""Analyze test2.gif and check frame scaling options."""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from PIL import Image
from pathlib import Path

GIF_PATH = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test2.gif")
OUTPUT_DIR = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test_output\test2_graffiti_8f")

# Load GIF
im = Image.open(GIF_PATH)
print("test2.gif analizi:")
print(f"  Frame sayisi: {im.n_frames}")
print(f"  Boyut: {im.size} ({im.size[0]}x{im.size[1]})")
print(f"  Mode: {im.mode}")
print(f"  Loop: {im.info.get('loop', 'N/A')}")
print()

# Frame details
for i in range(im.n_frames):
    im.seek(i)
    duration = im.info.get('duration', 100)
    print(f"  Frame {i:2d}: {duration}ms | palette={im.palette}")

print()

# Calculate sizes at different scales
print("Boyut hesaplamalari (240x280 full watch ekraninda):")
print(f"{'Frame':<10} {'Boyut':<15} {'KB/Frame':<12} {'8 Frame':<12}")
print("-" * 60)

sizes = [
    (240, 280),  # Full screen
    (180, 210),  # 75% scale
    (160, 187),  # ~67% scale
    (144, 168),  # 60% scale
    (120, 140),  # 50% scale
]

OVERHEAD = 24 + 26  # header + entries + separator
SAFE_LIMIT = 900 * 1024  # 900 KB

for w, h in sizes:
    kb_per_frame = w * h * 2 / 1024
    total_8f = OVERHEAD + 8 * (w * h * 2)
    total_kb = total_8f / 1024
    if total_kb <= 900:
        status = "[OK] GUVENLI"
    elif total_kb < 950:
        status = "[!] BORDERLINE"
    else:
        status = "[X] TOO BIG"
    print(f"{w}x{h:<10}  {kb_per_frame:<14.1f} {total_kb:<11.1f} {status}")

print()
print("KONKLUZYON:")
print("  6 frame (240x280 RGB565): ~920 KB -> borderline, test edilmiyor")
print("  7 frame (240x280 RGB565): ~1054 KB -> upload %86'da başarısız olabilir")
print("  8 frame (240x280 RGB565): ~1188 KB -> upload başarısız")
print()
print("SECENEKLER:")
print("  1. 8 frame ama 180x210 cozunurluge kucult -> ~648 KB (guvenli)")
print("  2. 6 frame tut (zaten hazir): ~920 KB (test edilmedi)")
print("  3. 5 frame dusur: ~786 KB (guvenli)")
print("  4. 8 frame + 144x168 (60% scale): ~414 KB (cok guvenli)")
print()
print("Tavsiye: 8 frame yapmak icin cozunurlugu 180x210'a dusur.")
