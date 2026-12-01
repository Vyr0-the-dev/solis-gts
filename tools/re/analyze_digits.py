from PIL import Image

def main():
    for filename in ["type0004_f03.png", "type0004_f04.png"]:
        path = f"Minimalist_extracted/{filename}"
        img = Image.open(path)
        w, h = img.size
        col_sums = [0] * w
        for y in range(h):
            for x in range(w):
                r, g, b = img.getpixel((x, y))
                col_sums[x] += r + g + b
        
        non_zero = [x for x in range(w) if col_sums[x] > 0]
        print(f"{filename}: non-zero columns: {non_zero}")

if __name__ == '__main__':
    main()
