"""
QCY Watchface Test: Build a simple test watchface by replacing the background
of an existing .bin file. This is the safest approach -- we keep the exact same
header/entry structure and only swap pixel data for type 0x000A (background).

Usage:
    python build_test_watchface.py <source.bin> <output.bin>
"""
import struct
import sys
import os
import zlib
from PIL import Image, ImageDraw
import datetime

from watchface_studio import rgb565_to_rgb888_image, rgb888_to_rgb565_bytes

HEADER_SIZE = 24
ENTRY_SIZE  = 24

def le16(data, offset):
    return struct.unpack_from('<H', data, offset)[0]

def le32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def make_neon_background(width, height):
    """Create the neon-on-dark background used for the active watchface (type 0x0011)."""
    img = Image.new('RGB', (width, height), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    for y in range(height):
        t = y / height
        r = int(0 + 80 * t)
        g = int(0 + 20 * t)
        b = int(60 + 80 * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    cx, cy = width // 2, height // 2
    ring_r = min(width, height) // 2 - 10
    for thickness in range(3):
        r = ring_r - thickness
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(0, 220, 220))

    inner_r = ring_r - 15
    for thickness in range(2):
        r = inner_r - thickness
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(0, 120, 255))

    draw.text((width // 2 - 70, height - 40), "OPERATION GTS", fill=(0, 180, 180))
    draw.text((width // 2 - 35, height - 22), "TEST v0.1",    fill=(0, 120, 100))

    dot_r = 4
    for dx, dy in [(10, 10), (width - 10, 10), (10, height - 10), (width - 10, height - 10)]:
        draw.ellipse([dx - dot_r, dy - dot_r, dx + dot_r, dy + dot_r], fill=(0, 200, 200))

    return img

def make_gallery_preview(width, height, shift=0):
    """Create the gallery carousel preview image (type 0x000A)."""
    img = Image.open('test_pattern.png').convert('RGB')
    draw = ImageDraw.Draw(img)

    cx = width // 2

    # Static time text — no black box, draw with a dark shadow for legibility
    time_x, time_y = cx - 42, 100
    draw.text((time_x + 1, time_y + 1), "12:00", fill=(0, 0, 80))   # shadow
    draw.text((time_x,     time_y),     "12:00", fill=(255, 255, 255))

    # Date line
    date_x = cx - 24
    draw.text((date_x + 1, 155 + 1), "MON 31", fill=(0, 0, 80))
    draw.text((date_x,     155),     "MON 31", fill=(200, 200, 200))

    # Bottom widgets — correct positions: left=Kcal, right=Bpm
    draw.text((18,          height - 60), "140 Kcal", fill=(100, 200, 100))
    draw.text((width - 78,  height - 60), "72 Bpm",   fill=(220, 100, 100))

    return rgb888_to_rgb565_bytes(img)

def make_test_background(width, height, shift=0):
    """Kept for backwards compat — defaults to the active neon background."""
    return make_neon_background(width, height)

def load_or_generate_base(width, height):
    if os.path.exists('test_pattern.png'):
        return Image.open('test_pattern.png').convert('RGB').resize((width, height), Image.Resampling.LANCZOS)
    print("test_pattern.png not found; generating an internal background instead.")
    return make_neon_background(width, height)

def make_neon_digit_frames(width, height, frames_count):
    """Generate digit frames. Non-fullscreen widgets are stored unshifted."""
    from PIL import ImageFont
    
    try:
        font = ImageFont.truetype('consola.ttf', height - 4)
    except:
        font = ImageFont.load_default()
        
    result = bytearray()
    # Firmware frame mapping: 0-2 blank, 3='0', 4='1', ..., 12='9', 13=':'
    chars = [' ', ' ', ' ', '0','1','2','3','4','5','6','7','8','9',':']
    
    for i in range(frames_count):
        char = chars[i] if i < len(chars) else ' '
        img = Image.new('RGB', (width, height), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        # Draw neon digit: outer glow then bright core
        draw.text((3, 3), char, font=font, fill=(0, 100, 255))
        draw.text((2, 2), char, font=font, fill=(0, 255, 255))
        
        result += rgb888_to_rgb565_bytes(img)
    return bytes(result)

def count_entries(data):
    """Count how many 24-byte header entries are at the start of the file."""
    count = 0
    while count < len(data) // ENTRY_SIZE:
        offset = count * ENTRY_SIZE
        type_val = le16(data, offset)
        if type_val == 0 and count > 1:
            break
        count += 1
    return count

def replace_background(source_path, output_path):
    with open(source_path, 'rb') as f:
        data = bytearray(f.read())

    entry_count = count_entries(data)

    width  = le16(data, 12)
    height = le16(data, 14)
    print(f"Watch resolution : {width}x{height}")
    print(f"Entry count      : {entry_count}")

    # We replace digits (0x0004, 0x0005), gallery preview (0x000A), and active bg (0x0011).
    TARGET_TYPES = {0x000A, 0x0011, 0x0004, 0x0005}
    patched = []
    
    # Cache generated bytes so we don't regenerate identical frames for hours and minutes
    digit_bytes_cache = {}

    for i in range(1, entry_count):
        offset   = i * ENTRY_SIZE
        type_val = le16(data, offset)
        if type_val == 0:
            break
        if type_val not in TARGET_TYPES:
            continue

        item_width   = le16(data, offset + 2)
        item_height  = le16(data, offset + 8)
        pos_x        = le16(data, offset + 10)
        frames       = data[offset + 16]  # Frame count is a single byte at offset 16!
        bg_start_abs = le32(data, offset + 4)
        item_size    = item_width * item_height * 2 * max(1, frames)

        print(f"Patching type 0x{type_val:04X}: size={item_width}x{item_height} frames={frames} "
              f"offset=0x{bg_start_abs:08x} ({item_size} bytes)")

        new_bytes = None

        if type_val == 0x000A:
            # Extract the original preview image to use as bezel template
            orig_bytes = bytes(data[bg_start_abs : bg_start_abs + item_size])
            centered_preview = rgb565_to_rgb888_image(orig_bytes, item_width, item_height)
            
            # Load and scale watchface background
            watchface = load_or_generate_base(width, height)
            scaled_wf = watchface.resize((200, 233), Image.Resampling.LANCZOS)
            
            # Mask for screen area (radius=35 matches the rounded screen)
            mask = Image.new('L', (200, 233), 0)
            draw_mask = ImageDraw.Draw(mask)
            draw_mask.rounded_rectangle([0, 0, 200, 233], radius=35, fill=255)
            
            # Paste scaled watchface inside bezel screen area
            centered_preview.paste(scaled_wf, (20, 23), mask)
            
            # Draw preview time text
            draw_text = ImageDraw.Draw(centered_preview)
            draw_text.text((120 - 15, 100), "12:00", fill=(255, 255, 255))
            
            new_bytes = rgb888_to_rgb565_bytes(centered_preview)
            
        elif type_val == 0x0011:
            img = load_or_generate_base(item_width, item_height)
            new_bytes = rgb888_to_rgb565_bytes(img)
            
        elif type_val in (0x0004, 0x0005):
            cache_key = (item_width, item_height, frames)
            if cache_key not in digit_bytes_cache:
                digit_bytes_cache[cache_key] = make_neon_digit_frames(item_width, item_height, frames)
            new_bytes = digit_bytes_cache[cache_key]

        if new_bytes is None or len(new_bytes) != item_size:
            print(f"  WARNING: size mismatch (generated {len(new_bytes) if new_bytes else 0} vs expected {item_size}), skipping.")
            continue

        data[bg_start_abs : bg_start_abs + item_size] = new_bytes
        patched.append(f"0x{type_val:04X}")

    if not patched:
        print("ERROR: No targets found. Aborting.")
        sys.exit(1)

    print(f"Patched entries  : {', '.join(patched)}")


    # Recalculate CRC32 over data[24:] — confirmed match with uteDataCrc32() in Rgb.java
    # standard zlib CRC32 starting from byte 24 (skip the 24-byte header block)
    new_crc = zlib.crc32(bytes(data[24:])) & 0xFFFFFFFF
    struct.pack_into('<I', data, 8, new_crc)
    print(f"Recalculated CRC : 0x{new_crc:08x}")


    with open(output_path, 'wb') as f:
        f.write(data)

    print(f"Written          : {output_path} ({len(data)} bytes)")
    print("\nTest watchface ready! Now upload with:")
    print(f"   .\\venv\\Scripts\\python.exe tools\\upload_dial.py {output_path}")

if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else "Minimalist.bin"
    out = sys.argv[2] if len(sys.argv) > 2 else "test_watchface.bin"
    replace_background(src, out)
