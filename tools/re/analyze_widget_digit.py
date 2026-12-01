from PIL import Image

def main():
    img = Image.open("Minimalist_extracted/type0008_f00.png").convert('L')
    w, h = img.size
    print(f"Widget digit image size: {w}x{h}")
    # Print row 8 (middle of the height 17) to see where the pixels are
    row8 = "".join("#" if img.getpixel((x, 8)) > 40 else "." for x in range(w))
    print("Row 8 of widget digit:", row8)

if __name__ == '__main__':
    main()
