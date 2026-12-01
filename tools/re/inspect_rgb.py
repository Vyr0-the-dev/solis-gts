from PIL import Image

def main():
    img = Image.open("Minimalist_extracted/type000a.png")
    w, h = img.size
    print("Coordinates (130, 100):", [img.getpixel((x, 100)) for x in range(130, 144)])
    print("Coordinates (166, 100):", [img.getpixel((x, 100)) for x in range(166, 180)])
    print("Coordinates (144, 100):", [img.getpixel((x, 100)) for x in range(144, 166)])

if __name__ == '__main__':
    main()
