import os
from PIL import Image

def main():
    img_dir = "Minimalist_extracted"
    for filename in sorted(os.listdir(img_dir)):
        if filename.endswith(".png"):
            path = os.path.join(img_dir, filename)
            img = Image.open(path)
            print(f"{filename}: size={img.size}, mode={img.mode}")
            # print some non-black/non-zero pixels if small
            if img.size[0] < 50 and img.size[1] < 50:
                # print small images' content summary
                pixels = list(img.getdata())
                non_zero = [p for p in pixels if any(c > 0 for c in p)]
                print(f"  Non-zero pixels count: {len(non_zero)} / {len(pixels)}")
            elif filename == "type0011.png":
                pixels = list(img.getdata())
                non_zero = [p for p in pixels if any(c > 0 for c in p)]
                print(f"  type0011 non-zero count: {len(non_zero)} / {len(pixels)}")

if __name__ == '__main__':
    main()
