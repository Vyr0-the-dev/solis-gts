from PIL import Image, ImageChops

def main():
    img = Image.open("Minimalist_extracted/type000a.png").convert('RGB')
    w, h = img.size
    
    # We want to find the shift S (0..239) such that when we shift the image visually,
    # the rounded rectangle is perfectly centered at X=120.
    # The rounded rectangle has a grey border. Let's find the border pixels.
    # Let's check row Y = 140 (middle of the screen heightwise).
    # Let's print the RGB values at row 140 for the original image to understand what the border looks like.
    y = 140
    print("Row 140 pixels:")
    row_pixels = [img.getpixel((x, y)) for x in range(w)]
    
    # Let's find columns where there is a border.
    # The border is a grey line. Let's look for pixels that are grey: e.g., r == g == b and r > 30 and r < 100.
    # Let's print their indices.
    grey_cols = []
    for x in range(w):
        r, g, b = img.getpixel((x, y))
        # Check if it is a grey border pixel
        if 40 < r < 100 and abs(r-g) < 5 and abs(g-b) < 5:
            grey_cols.append(x)
    print("Grey columns at row 140:", grey_cols)

if __name__ == '__main__':
    main()
