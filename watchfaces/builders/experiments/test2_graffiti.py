"""
test2.gif Type 17 animasyonu + graffiti saat kadranı
Type 17 animasyonu test1'de çalışmıştı (939KB, akıcı)
graffiti 36x67 pixel kadranları ekleyerek gerçek saat + animasyon birleştiriyoruz
"""
from pathlib import Path
from PIL import Image
import json, shutil

src_gif = Path(r'C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test2.gif')
graffiti = Path(r'C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\downloaded_dials_extracted\graffiti')
dst = Path(r'C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test_output\test2_graffiti')
assets = dst / 'assets'
assets.mkdir(parents=True, exist_ok=True)

# 1) graffiti kadranlarını kopyala
for i in range(14):
    shutil.copy(graffiti / 'type0004_f{:02d}.png'.format(i), assets / 'type0004_f{:02d}.png'.format(i))
    shutil.copy(graffiti / 'type0005_f{:02d}.png'.format(i), assets / 'type0005_f{:02d}.png'.format(i))
shutil.copy(graffiti / 'type0031.png', assets / 'type0031.png')
print('Graffiti kadran kopyalandi (Type4,5,31)')

# 2) test2.gif Type 17 - 240x280 full screen (4 frame, 200ms = hızlı + güvenli boyut)
bg_frames = []
gif = Image.open(src_gif)
for i in range(4):
    try:
        gif.seek(i)
        frame = gif.convert('RGB').resize((240, 280), Image.Resampling.LANCZOS)
        frame.save(assets / 'bg_frame_{}.png'.format(i))
        bg_frames.append('assets/bg_frame_{}.png'.format(i))
    except EOFError:
        break
print('{} bg frame extracted'.format(len(bg_frames)))

# 3) Preview: ilk bg_frame
# 4) Watchface JSON - Type 4,5 ön planda, Type 17 arkaplanda
watchface = {
    'width': 240,
    'height': 280,
    'screen_type': 0,
    'has_bg': 1,
    'is_valid': 255,
    'entries': [
        # Type 4 (Saat) - ön planda, graffiti pozisyonunda
        {'type': 0x0004, 'pos_x': 42, 'pos_y': 108, 'width': 36, 'height': 67, 'animation_time': 0, 'frames': ['assets/type0004_f{:02d}.png'.format(i) for i in range(14)]},
        # Type 5 (Dakika) - ön planda
        {'type': 0x0005, 'pos_x': 124, 'pos_y': 108, 'width': 36, 'height': 67, 'animation_time': 0, 'frames': ['assets/type0005_f{:02d}.png'.format(i) for i in range(14)]},
        # Type 0031 (Colon) - ön planda, saat:dakika arasında
        {'type': 0x0031, 'pos_x': 101, 'pos_y': 108, 'width': 16, 'height': 16, 'animation_time': 0, 'frames': ['assets/type0031.png']},
        # Preview (Type 000a) - ilk frame
        {'type': 0x000a, 'pos_x': 0, 'pos_y': 0, 'width': 240, 'height': 280, 'animation_time': 0, 'frames': ['assets/bg_frame_0.png']},
        # Type 17 (Background animasyon) - arkaplanda, 200ms (hızlı döngü)
        {'type': 0x0011, 'pos_x': 0, 'pos_y': 0, 'width': 240, 'height': 280, 'animation_time': 200, 'frames': bg_frames},
    ]
}

with open(dst / 'watchface.json', 'w', encoding='utf-8') as f:
    json.dump(watchface, f, indent=2)
print('watchface.json written')
print('Test plan: Graffiti kadranları (Type4+5+31) + Type17 bg (test2.gif 7frame 20ms)')
