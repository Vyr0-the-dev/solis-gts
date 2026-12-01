"""Calculate max frames based on actual compiled binaries and their configs."""
import json
from pathlib import Path
import struct

def get_binary_size(bin_path):
    return bin_path.stat().st_size

def parse_header(bin_path):
    with open(bin_path, 'rb') as f:
        data = f.read(24)
    sn_no = data[0:4]
    payload_size = struct.unpack('<I', data[4:8])[0]
    cr = struct.unpack('<I', data[8:12])[0]
    width = struct.unpack('<H', data[12:14])[0]
    height = struct.unpack('<H', data[14:16])[0]
    screen_type = data[16]
    has_bg = data[17]
    is_valid = data[18]
    return {
        'payload_size': payload_size,
        'width': width, 'height': height,
        'screen_type': screen_type, 'has_bg': has_bg,
    }

def count_type17_entries(bin_path):
    """Count Type 0x11 entries by scanning entry records."""
    with open(bin_path, 'rb') as f:
        data = f.read()
    header = parse_header(bin_path)
    payload = header['payload_size']
    
    # body = entries + separator(2) + pixel_data
    # entries_start = 24 (after header)
    # separator is at current_offset after all entries
    # We scan entries until we hit separator (0x00 0x00 in entry type position)
    
    entry_count = 0
    type17_data = []
    offset = 24
    
    for _ in range(50):  # Max 50 entries
        if offset + 24 > len(data):
            break
        type_id = struct.unpack('<H', data[offset:offset+2])[0]
        width = struct.unpack('<H', data[offset+2:offset+4])[0]
        pic_start = struct.unpack('<I', data[offset+4:offset+8])[0]
        height = struct.unpack('<H', data[offset+8:offset+10])[0]
        x = struct.unpack('<H', data[offset+10:offset+12])[0]
        y = struct.unpack('<H', data[offset+12:offset+14])[0]
        anim_time = struct.unpack('<H', data[offset+14:offset+16])[0]
        frame_count = data[offset+16]
        
        # Separator check
        if type_id == 0 and width == 0 and pic_start == 0:
            break
        
        entry_count += 1
        if type_id == 0x11:
            type17_data.append({
                'width': width, 'height': height,
                'frame_count': frame_count,
                'anim_time': anim_time,
                'pic_start': pic_start,
            })
        offset += 24
    
    # Calculate image data size
    entries_total = entry_count * 24
    separator_pos = offset
    pixel_data_start = separator_pos + 2
    pixel_data_size = len(data) - pixel_data_start
    
    # Type 17 image data size
    type17_img_size = 0
    for t in type17_data:
        frame_pixels = t['width'] * t['height'] * 2  # RGB565
        type17_img_size += frame_pixels * t['frame_count']
    
    return {
        'total_entries': entry_count,
        'type17_entries': type17_data,
        'type17_frame_total': sum(t['frame_count'] for t in type17_data),
        'pixel_data_size': pixel_data_size,
        'type17_img_size': type17_img_size,
    }

# Analyze
test_dir = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\test_output")
results = []

for bin_file in sorted(test_dir.rglob("watchface*.bin")):
    info = count_type17_entries(bin_file)
    size_kb = bin_file.stat().st_size / 1024
    
    if info['type17_frame_total'] > 0 and info['type17_img_size'] > 0:
        kb_per_frame = (info['type17_img_size'] / 1024) / info['type17_frame_total']
        dims = f"{info['type17_entries'][0]['width']}x{info['type17_entries'][0]['height']}"
    else:
        kb_per_frame = 0
        dims = "N/A"
    
    results.append({
        'name': bin_file.parent.name,
        'size_kb': size_kb,
        'frames': info['type17_frame_total'],
        'kb_per_frame': kb_per_frame,
        'dimens': dims,
        'anim_time': info['type17_entries'][0]['anim_time'] if info['type17_entries'] else 0,
    })

print("=" * 85)
print(f"{'Name':<28} {'KB':>7} {'Frames':>7} {'KB/Fr':>8} {'Anim ms':>8} {'Dims':>12}")
print("=" * 85)
for r in results:
    print(f"{r['name']:<28} {r['size_kb']:>7.1f} {r['frames']:>7} {r['kb_per_frame']:>8.1f} {r['anim_time']:>8} {r['dimens']:>12}")

# Summary
print("\n" + "=" * 85)
SAFE_KB = 900
print(f"SAFE BINARY LIMIT: {SAFE_KB} KB")
print(f"UPLOAD FAILURE LIMIT: ~1024+ KB (>1 MB fails ~86% progress)")
print()

# Calculate per 240x240 frame
FRAME_240 = 240 * 240 * 2 / 1024  # 112.5 KB
FRAME_144 = 144 * 144 * 2 / 1024  # 40.5 KB  
FRAME_120 = 120 * 120 * 2 / 1024  # 28.1 KB

# From our tests we see header/entries overhead ~ 24 + entries*24 + 2
# For N type17 entries at 240x240:
# total = 24 (header) + (N*24) (entries) + 2 (sep) + N * frame_data
# where frame_data = 240*240*2 * frame_count

print(f"THEORETICAL MAX FRAMES at {SAFE_KB} KB:")
print(f"{'Frame size':>15} {'KB/Frame':>9} {'Max Frames':>11}")
print("-" * 40)
for name, size in [("240x240 RGB565", FRAME_240), 
                    ("144x144 RGB565", FRAME_144),
                    ("120x120 RGB565", FRAME_120),
                    ("80x80 RGB565", 80*80*2/1024)]:
    max_f = int(SAFE_KB / size)
    print(f"{name:>15} {size:>9.1f} {max_f:>11}")

# With header overhead for 240x240:
# 24 header + N*24 entries + 2 sep + N*frame_data = file_size
# frame_data = 240*240*2 = 115200 bytes per frame
# 24 + 24N + 2 + 115200N = 921600  (900 KB)
# 26 + 115224N = 921600
# N = 921574 / 115224 = 8.0
# So max 8 frames of 240x240

print(f"\nDETAILED CALCULATION (240x240 RGB565):")
print(f"  Header: 24 bytes")
print(f"  Each entry: 24 bytes")
print(f"  Separator: 2 bytes")
print(f"  Each frame data: 240*240*2 = {240*240*2} bytes = {240*240*2/1024:.1f} KB")
print(f"  Formula: 24 + 24N + 2 + 115200*N = 921600")
n_max = (921600 - 24 - 2) / (24 + 115200)
print(f"  N_max = (921600 - 26) / 115224 = {n_max:.1f} → {int(n_max)} frames")
print(f"\n*** RESULT: Maximum {int(n_max)} frames of 240x240 at safe 900 KB ***")

# At 500ms per frame (firmware minimum):
fps = 2  # 1 frame per 500ms = 2 fps
cycle = int(n_max) / fps
print(f"\nANIMATION TIMING:")
print(f"  At {fps} fps (500ms/frame firmware minimum):")
print(f"  Full cycle of {int(n_max)} frames = {cycle:.1f} seconds")
print(f"  At 4 frames: {4/fps:.1f} seconds per cycle")
