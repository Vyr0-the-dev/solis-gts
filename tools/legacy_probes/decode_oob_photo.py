import struct, sys, os
from PIL import Image

W = 240
H = 280
FW = 134400

def rgb565(r, g, b):
    r5 = (r >> 3) & 0x1F
    g6 = (g >> 2) & 0x3F
    b5 = (b >> 3) & 0x1F
    val = (r5 << 11) | (g6 << 5) | b5
    return struct.pack('<H', val)

def decode(photo_path, output_bin, crop=None, rotate=0):
    img = Image.open(photo_path).convert('RGB')
    if rotate:
        img = img.rotate(rotate, expand=True)

    pw, ph = img.size

    if crop:
        x1, y1, x2, y2 = crop
        img = img.crop((x1, y1, x2, y2))
    else:
        # auto-detect screen region
        px = img.load()
        # find bounding box of non-black content
        xs, ys = [], []
        for y in range(ph):
            for x in range(pw):
                r, g, b = px[x, y]
                if r > 20 or g > 20 or b > 20:
                    xs.append(x)
                    ys.append(y)
        if len(xs) < 100:
            print("ERROR: Could not auto-detect screen. Use --crop.")
            sys.exit(1)
        x1, x2 = min(xs), max(xs)
        y1, y2 = min(ys), max(ys)
        img = img.crop((x1, y1, x2, y2))
        print(f"Auto-crop: ({x1},{y1})-({x2},{y2}) -> {x2-x1}x{y2-y1}")

    # Resize to 240x280
    img = img.resize((W, H), Image.LANCZOS)
    px = img.load()

    buf = bytearray()
    for y in range(H):
        for x in range(W):
            r, g, b = px[x, y]
            buf.extend(rgb565(r, g, b))

    with open(output_bin, 'wb') as f:
        f.write(buf)

    print(f"Wrote {len(buf)} bytes to {output_bin}")
    print(f"  (expected: {FW} for raw RGB565 frame)")
    print(f"\nTo verify: python tools/watchface_studio.py extract photos\\reference.bin")
    print(f"  Then diff with original to check accuracy.")

def compare(bin_a, bin_b):
    with open(bin_a, 'rb') as f:
        a = f.read()
    with open(bin_b, 'rb') as f:
        b = f.read()
    if len(a) != len(b):
        print(f"Size mismatch: {len(a)} vs {len(b)}")
        return
    match = sum(1 for i in range(len(a)) if a[i] == b[i])
    pct = 100 * match / len(a)
    print(f"Match: {match}/{len(a)} bytes ({pct:.1f}%)")
    return pct

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("photo", help="Photo file to decode")
    parser.add_argument("output", nargs="?", default="decoded.bin")
    parser.add_argument("--crop", type=int, nargs=4, help="Crop: x1 y1 x2 y2")
    parser.add_argument("--rotate", type=int, default=0, help="Rotation degrees")
    parser.add_argument("--compare", help="Compare with known bin (accuracy check)")

    args = parser.parse_args()

    if args.compare:
        compare(args.photo, args.compare)
    else:
        decode(args.photo, args.output, args.crop, args.rotate)
