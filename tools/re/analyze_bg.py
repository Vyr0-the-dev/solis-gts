from PIL import Image

def main():
    img = Image.open("Minimalist_extracted/type0011.png")
    w, h = img.size
    print(f"Background: Minimalist_extracted/type0011.png, size: {w}x{h}")
    non_zero = []
    for y in range(h):
        for x in range(w):
            r, g, b = img.getpixel((x, y))
            if r > 0 or g > 0 or b > 0:
                non_zero.append((x, y, (r, g, b)))
    print(f"Total non-zero pixels: {len(non_zero)}")
    if len(non_zero) < 100:
        print("Pixels:", non_zero)

if __name__ == '__main__':
    main()
