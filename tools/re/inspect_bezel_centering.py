import os
from PIL import Image

def inspect_centering(filename):
    if not os.path.exists(filename):
        print(f"{filename} does not exist.")
        return
        
    img = Image.open(filename).convert('RGB')
    w, h = img.size
    
    # At row Y = 140, let's print the X coordinates where the grey bezel is.
    y = 140
    bezel_xs = []
    for x in range(w):
        r, g, b = img.getpixel((x, y))
        if 30 < r < 120 and abs(r-g) < 5 and abs(g-b) < 5:
            bezel_xs.append(x)
            
    # Find the left bezel border and right bezel border
    # The bezel is a line, so we look for groups of pixels
    if not bezel_xs:
        print(f"No bezel found in {filename}")
        return
        
    left_bezel = [x for x in bezel_xs if x < w // 2]
    right_bezel = [x for x in bezel_xs if x > w // 2]
    
    left_x = sum(left_bezel) / len(left_bezel) if left_bezel else None
    right_x = sum(right_bezel) / len(right_bezel) if right_bezel else None
    
    if left_x is not None and right_x is not None:
        center_x = (left_x + right_x) / 2
        print(f"\n{filename}:")
        print(f"  Left bezel X: {left_x:.1f}")
        print(f"  Right bezel X: {right_x:.1f}")
        print(f"  Center X: {center_x:.1f} (Ideal: 120.0, Deviation: {center_x - 120.0:.1f})")
    else:
        print(f"{filename}: left={left_x}, right={right_x}")

def main():
    inspect_centering("preview_unshift_1d_155.png")
    inspect_centering("preview_unshift_1d_neg85.png")
    inspect_centering("Minimalist_extracted/type000a.png")

if __name__ == '__main__':
    main()
