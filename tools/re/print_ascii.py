import sys
from PIL import Image

def print_ascii(path):
    img = Image.open(path).convert('L')
    w, h = img.size
    print(f"--- ASCII Art for {path} ({w}x{h}) ---")
    
    # Scale down horizontally to fit in console if needed, but 32 columns is small enough to print directly!
    # Let's print every row and column
    for y in range(h):
        line = []
        for x in range(w):
            val = img.getpixel((x, y))
            if val < 30:
                char = "."
            elif val < 80:
                char = "-"
            elif val < 150:
                char = "+"
            elif val < 210:
                char = "*"
            else:
                char = "#"
            line.append(char)
        print("".join(line))

if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else "Minimalist_extracted/type0004_f03.png"
    print_ascii(path)
