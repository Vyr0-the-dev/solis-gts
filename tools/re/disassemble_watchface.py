"""
QCY Watchface Disassembler
Parses a Yucheng SDK .bin watchface file into its component images.
Binary format reverse-engineered from com.yc.pedometer.dial.Rgb.java
"""
import json
import struct
import os
import sys
from PIL import Image

from watchface_studio import rgb565_to_rgb888_image

HEADER_SIZE = 24
ENTRY_SIZE  = 24

def le16(data, offset):
    return struct.unpack_from('<H', data, offset)[0]

def le32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def parse_header(data):
    """Parse the first 24-byte WatchConfigInfo block."""
    return {
        'sn_no':        data[0:4].hex(),
        'file_size':    le32(data, 4),
        'file_crc':     le32(data, 8),
        'pixel_width':  le16(data, 12),
        'pixel_height': le16(data, 14),
        'screen_type':  data[16],
        'has_bg':       data[17],
        'is_valid':     data[18],
        'header_tail':   data[19:24].hex(),
    }

def parse_entries(data, entry_count):
    """Parse subsequent 24-byte PicTypeConfigInfo blocks."""
    entries = []
    for i in range(1, entry_count):  # index 0 is the header
        offset = i * ENTRY_SIZE
        e = {
            'type':          le16(data, offset),
            'pic_width':     le16(data, offset + 2),
            'pic_start_addr':le32(data, offset + 4),
            'pic_height':    le16(data, offset + 8),
            'x':             le16(data, offset + 10),
            'y':             le16(data, offset + 12),
            'animation_time':le16(data, offset + 14),
            'animation_cnt': data[offset + 16],
        }
        # Stop at empty/null entry
        if e['type'] == 0:
            break
        entries.append(e)
    return entries

def extract_image(data, start_addr, width, height, anim_cnt):
    """Extract one or more animation frames from pixel data."""
    frame_size = width * height * 2  # RGB565 = 2 bytes/pixel
    frames = []
    for frame_idx in range(max(anim_cnt, 1)):
        frame_start = start_addr + frame_idx * frame_size
        raw = data[frame_start : frame_start + frame_size]
        frames.append(rgb565_to_rgb888_image(raw, width, height))
    return frames

def disassemble(bin_path, out_dir):
    with open(bin_path, 'rb') as f:
        data = f.read()

    os.makedirs(out_dir, exist_ok=True)

    # Step 1: Count valid 24-byte entries at start of file
    entry_count = 0
    while entry_count < len(data) // ENTRY_SIZE:
        offset = entry_count * ENTRY_SIZE
        type_val = le16(data, offset)
        if type_val == 0 and entry_count > 1:
            break
        entry_count += 1

    header = parse_header(data)
    entries = parse_entries(data, entry_count)

    print(f"Watch Resolution : {header['pixel_width']}x{header['pixel_height']}")
    print(f"Screen Type      : {header['screen_type']}")
    print(f"File Size        : {header['file_size']} bytes (actual: {len(data)})")
    print(f"CRC32            : 0x{header['file_crc']:08x}")
    print(f"Entries          : {len(entries)}")
    print()

    config_json = {
        'width': header['pixel_width'],
        'height': header['pixel_height'],
        'screen_type': header['screen_type'],
        'has_bg': header['has_bg'],
        'is_valid': header['is_valid'],
        'sn_no': header['sn_no'],
        'header_tail': header['header_tail'],
        'entries': []
    }

    for i, entry in enumerate(entries):
        w        = entry['pic_width']
        h        = entry['pic_height']
        anim_cnt = max(entry['animation_cnt'], 1)
        x        = entry['x']
        y        = entry['y']
        anim_ms  = entry['animation_time']
        start    = entry['pic_start_addr']

        # Yucheng/QCY stores pic_start_addr as an absolute file offset.
        abs_start = start

        print(f"  [{i:02d}] type=0x{entry['type']:04x}  {w}x{h}  pos=({x},{y})  "
              f"frames={anim_cnt}  interval={anim_ms}ms  "
              f"offset=0x{abs_start:08x}")

        if w == 0 or h == 0:
            continue
        if abs_start + w * h * 2 * anim_cnt > len(data):
            print(f"       WARNING: data out of bounds, skipping.")
            continue

        frames = extract_image(data, abs_start, w, h, anim_cnt)
        frame_paths = []
        for fi, frame in enumerate(frames):
            suffix = f"_f{fi:02d}" if len(frames) > 1 else ""
            fname_only = f"type{entry['type']:04X}{suffix}.png"
            fname = os.path.join(out_dir, fname_only)
            frame.save(fname)
            frame_paths.append(os.path.join(os.path.basename(out_dir), fname_only))
            print(f"       -> {fname}")

        config_json['entries'].append({
            'type': entry['type'],
            'pos_x': x,
            'pos_y': y,
            'width': w,
            'height': h,
            'animation_time': anim_ms,
            'frames': frame_paths
        })

    json_path = os.path.join(out_dir, "watchface.json")
    with open(json_path, "w", encoding="utf-8") as jf:
        json.dump(config_json, jf, indent=4)

    print(f"\nDone. Output in: {out_dir}")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python disassemble_watchface.py <file.bin> [output_dir]")
        sys.exit(1)
    bin_file = sys.argv[1]
    out      = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(bin_file)[0] + "_extracted"
    disassemble(bin_file, out)
