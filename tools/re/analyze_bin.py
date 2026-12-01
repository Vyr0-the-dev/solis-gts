import sys
import struct
import os

def parse_yucheng_bin(filename):
    with open(filename, 'rb') as f:
        data = f.read()

    print(f"Analyzing {filename} (Size: {len(data)} bytes)")
    
    # Yucheng bins often have a header.
    # Let's print the first 64 bytes.
    header = data[:64]
    print("Header Hex:")
    for i in range(0, 64, 16):
        chunk = header[i:i+16]
        hex_str = ' '.join(f'{b:02x}' for b in chunk)
        ascii_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
        print(f"  {i:04x}: {hex_str:<48} | {ascii_str}")
        
    # Usually images are RGB565 and stored sequentially.
    # A common smartwatch resolution is 240x280 or 240x240.
    # We can try to guess where images are.

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python analyze_bin.py <file.bin>")
    else:
        parse_yucheng_bin(sys.argv[1])
