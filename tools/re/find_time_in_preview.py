from PIL import Image

def get_ranges(row_str):
    ranges = []
    in_range = False
    start = 0
    for i, c in enumerate(row_str):
        if c == 'X' and not in_range:
            in_range = True
            start = i
        elif c == '.' and in_range:
            in_range = False
            ranges.append((start, i - 1))
    if in_range:
        ranges.append((start, len(row_str) - 1))
    return ranges

def main():
    img = Image.open("Minimalist_extracted/type000a.png")
    w, h = img.size
    
    for y in [100, 110, 120, 130, 140, 150]:
        row_pixels = []
        for x in range(w):
            r, g, b = img.getpixel((x, y))
            row_pixels.append("X" if (r+g+b) > 40 else ".")
        row_str = "".join(row_pixels)
        ranges = get_ranges(row_str)
        print(f"Row {y:03d}: ranges = {ranges}")

if __name__ == '__main__':
    main()
