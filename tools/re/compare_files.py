import os

def main():
    f1 = "Minimalist_extracted/type0004_f04.png"
    f2 = "Minimalist_extracted/type0005_f04.png"
    
    if os.path.exists(f1) and os.path.exists(f2):
        with open(f1, 'rb') as a, open(f2, 'rb') as b:
            data_a = a.read()
            data_b = b.read()
            if data_a == data_b:
                print("Files are byte-for-byte IDENTICAL!")
            else:
                print(f"Files differ! Lengths: {len(data_a)} vs {len(data_b)}")
    else:
        print("Files not found")

if __name__ == '__main__':
    main()
