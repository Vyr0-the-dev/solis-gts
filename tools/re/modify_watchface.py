"""
Modify an extracted watchface: recolor digits + colon to cyan.
"""
import os, json, sys
from PIL import Image

def recolor_png(path, target_color=(0, 245, 255), threshold=200):
    img = Image.open(path).convert('RGB')
    px = img.load()
    for y in range(img.size[1]):
        for x in range(img.size[0]):
            r, g, b = px[x, y]
            if r > threshold or g > threshold or b > threshold:
                px[x, y] = target_color
    img.save(path)

def main():
    extract_dir = sys.argv[1]
    color_hex = sys.argv[2] if len(sys.argv) > 2 else "00f5ff"
    r, g, b = int(color_hex[0:2], 16), int(color_hex[2:4], 16), int(color_hex[4:6], 16)

    json_path = os.path.join(extract_dir, "watchface.json")
    with open(json_path) as f:
        cfg = json.load(f)

    for entry in cfg["entries"]:
        for frame_rel in entry["frames"]:
            frame_path = os.path.join(extract_dir, os.path.basename(frame_rel))
            if os.path.exists(frame_path):
                recolor_png(frame_path, (r, g, b))
                print(f"  Recolored {os.path.basename(frame_path)} -> #{color_hex}")

    with open(json_path, 'w') as f:
        json.dump(cfg, f, indent=4)

    print(f"\nDone. All white pixels in {extract_dir} recolored to #{color_hex}")
    print(f"Run: python tools/watchface_studio.py build {json_path} <output.bin>")

if __name__ == "__main__":
    main()
