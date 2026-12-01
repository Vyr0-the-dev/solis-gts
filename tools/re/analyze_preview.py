import os
from PIL import Image

def analyze_image(path):
    img = Image.open(path).convert('RGB')
    w, h = img.size
    print(f"Analyzing {path}: size={w}x{h}")
    
    # Let's check for a vertical seam. A seam might occur where the background wraps.
    # But this is a preview image, which has a background. What is the background of Minimalist?
    # Let's print the colors of some rows/columns.
    # For example, let's print the average color of each column to find patterns or boundaries.
    col_averages = []
    for x in range(w):
        r_sum, g_sum, b_sum = 0, 0, 0
        for y in range(h):
            r, g, b = img.getpixel((x, y))
            r_sum += r
            g_sum += g
            b_sum += b
        col_averages.append((r_sum/h, g_sum/h, b_sum/h))
    
    # Print first few columns and last few columns average brightness
    print("Column brightness (first 10):", [round(sum(c)/3, 1) for c in col_averages[:10]])
    print("Column brightness (last 10):", [round(sum(c)/3, 1) for c in col_averages[-10:]])
    
    # Find if there is a sudden change in column averages or if there is a known shift.
    # Let's save a visual analysis of where the pixels are.
    # Let's inspect the actual pixels of Minimalist_extracted/type000a.png.
    # Where does the "12:00" or other content start in X?
    # Usually, a watchface preview shows the time in the center. If it is shifted, the time will be off-center or wrapped.
    # Let's see if we can find any text or features.
    
if __name__ == '__main__':
    if os.path.exists("Minimalist_extracted/type000a.png"):
        analyze_image("Minimalist_extracted/type000a.png")
    else:
        print("Minimalist_extracted/type000a.png not found")
        
    if os.path.exists("test_pattern.png"):
        analyze_image("test_pattern.png")
