from pathlib import Path
from PIL import Image
import json

src_gif = Path(r'C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test2.gif')
dst = Path(r'C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test_output\test2_bg_20ms')
assets = dst / 'assets'
assets.mkdir(parents=True, exist_ok=True)

bg_frames = []
gif = Image.open(src_gif)
for i in range(7):
    try:
        gif.seek(i)
        frame = gif.convert('RGB').resize((240, 280), Image.Resampling.LANCZOS)
        frame.save(assets / 'bg_frame_{}.png'.format(i))
        bg_frames.append('assets/bg_frame_{}.png'.format(i))
    except EOFError:
        break
print('{} frame extracted'.format(len(bg_frames)))

watchface = {
    'version': '1.0',
    'width': 240,
    'height': 280,
    'screen_type': 0,
    'has_bg': 1,
    'is_valid': 255,
    'entries': [
        {'type': 0x000a, 'pos_x': 0, 'pos_y': 0, 'width': 240, 'height': 280, 'animation_time': 0, 'frames': ['assets/bg_frame_0.png']},
        {'type': 0x0011, 'pos_x': 0, 'pos_y': 0, 'width': 240, 'height': 280, 'animation_time': 20, 'frames': bg_frames},
    ]
}

with open(dst / 'watchface.json', 'w', encoding='utf-8') as f:
    json.dump(watchface, f, indent=2)
print('JSON written')
print('Test plan: Type 17 full-screen (240x280), 7 frames, 20ms/frame = 0.14s loop')
