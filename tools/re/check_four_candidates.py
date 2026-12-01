import os
from PIL import Image

def measure_seam(filename):
    if not os.path.exists(filename):
        print(f"{filename} does not exist.")
        return
        
    img = Image.open(filename).convert('RGB')
    w, h = img.size
    
    # Check top bezel row coordinates around column 85 (col 75 to 95)
    row_y_85 = []
    for x in range(75, 96):
        found_y = None
        for y in range(40):
            r, g, b = img.getpixel((x, y))
            if 30 < r < 120 and abs(r-g) < 5 and abs(g-b) < 5:
                found_y = y
                break
        row_y_85.append(found_y)
        
    # Check top bezel row coordinates around column 155 (col 145 to 165)
    row_y_155 = []
    for x in range(145, 166):
        found_y = None
        for y in range(40):
            r, g, b = img.getpixel((x, y))
            if 30 < r < 120 and abs(r-g) < 5 and abs(g-b) < 5:
                found_y = y
                break
        row_y_155.append(found_y)
        
    # Check if there is a step in either list
    has_step_85 = len(set(row_y_85)) > 1 if None not in row_y_85 else True
    has_step_155 = len(set(row_y_155)) > 1 if None not in row_y_155 else True
    
    print(f"\nImage: {filename}")
    print(f"  Col 75-95 (around 85): {row_y_85}")
    print(f"  Col 145-165 (around 155): {row_y_155}")
    print(f"  Seamless at 85? {not has_step_85}")
    print(f"  Seamless at 155? {not has_step_155}")

def main():
    measure_seam("preview_unshift_1d_155.png")
    measure_seam("preview_unshift_1d_neg155.png")
    measure_seam("preview_unshift_1d_85.png")
    measure_seam("preview_unshift_1d_neg85.png")
    measure_seam("Minimalist_extracted/type000a.png")

if __name__ == '__main__':
    main()
