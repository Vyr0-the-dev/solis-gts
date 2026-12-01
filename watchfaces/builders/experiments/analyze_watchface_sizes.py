#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Firmware watchface boyut limitlerini analiz et ve topluluk watchface'lerini parse et.
"""
import struct
import sys
from pathlib import Path

HEADER_LEN = 24
ENTRY_LEN = 24

def parse_watchface(bin_path):
    with open(bin_path, 'rb') as f:
        data = f.read()
    
    file_size = len(data)
    # Header parse
    sn_no = data[0:4].hex()
    payload_size = struct.unpack_from('<I', data, 4)[0]
    crc32 = struct.unpack_from('<I', data, 8)[0]
    width = struct.unpack_from('<H', data, 12)[0]
    height = struct.unpack_from('<H', data, 14)[0]
    screen_type = data[16]
    has_bg = data[17]
    is_valid = data[18]
    
    # Count entries
    entry_count = 0
    off = HEADER_LEN
    while off + ENTRY_LEN <= len(data):
        type_id = struct.unpack_from('<H', data, off)[0]
        if type_id == 0:
            break
        entry_count += 1
        off += ENTRY_LEN
    
    entries = []
    for i in range(entry_count):
        off = HEADER_LEN + i * ENTRY_LEN
        type_id = struct.unpack_from('<H', data, off)[0]
        w = struct.unpack_from('<H', data, off+2)[0]
        pic_start = struct.unpack_from('<I', data, off+4)[0]
        h = struct.unpack_from('<H', data, off+8)[0]
        x = struct.unpack_from('<H', data, off+10)[0]
        y = struct.unpack_from('<H', data, off+12)[0]
        anim_time = struct.unpack_from('<H', data, off+14)[0]
        anim_cnt = data[off+16]
        frame_bytes = w * h * 2
        total_bytes = frame_bytes * anim_cnt
        entries.append({
            'index': i,
            'type_id': type_id,
            'width': w,
            'height': h,
            'pos_x': x,
            'pos_y': y,
            'animation_time': anim_time,
            'animation_cnt': anim_cnt,
            'frame_bytes': frame_bytes,
            'total_bytes': total_bytes,
        })
    
    return {
        'file_size': file_size,
        'sn_no': sn_no,
        'payload_size': payload_size,
        'crc32': crc32,
        'width': width,
        'height': height,
        'screen_type': screen_type,
        'entries': entries,
        'entry_count': entry_count,
    }

def main():
    print("=" * 70)
    print("QCY Watch GTS - Watchface Boyut Analizi")
    print("=" * 70)
    
    dials_dir = Path(r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\downloaded_dials")
    
    results = []
    for bin_path in sorted(dials_dir.glob("*.bin")):
        try:
            info = parse_watchface(bin_path)
            results.append((bin_path.name, info))
        except Exception as e:
            print(f"ERROR: {bin_path.name}: {e}")
    
    # Sort by size desc
    results.sort(key=lambda x: x[1]['file_size'], reverse=True)
    
    print("\n### Topluluk Watchface Boyutları")
    print(f"{'İsim':<40} {'Boyut':>10} {'Entry':>6} {'Frames':>8}")
    print("-" * 70)
    
    max_size = 0
    max_frame_count = 0
    max_pixel_data = 0
    
    for name, info in results:
        total_frames = sum(e['animation_cnt'] for e in info['entries'])
        total_pixel = sum(e['total_bytes'] for e in info['entries'])
        
        print(f"{name:<40} {info['file_size']:>10,} {info['entry_count']:>6} {total_frames:>8}")
        
        if info['file_size'] > max_size:
            max_size = info['file_size']
        if total_frames > max_frame_count:
            max_frame_count = total_frames
        if total_pixel > max_pixel_data:
            max_pixel_data = total_pixel
    
    print("-" * 70)
    print(f"### Özet")
    print(f"  Minimum boyut:         {min(i['file_size'] for _, i in results):>10,} bytes")
    print(f"  Ortalama boyut:        {sum(i['file_size'] for _, i in results)//len(results):>10,} bytes")
    print(f"  Maksimum boyut:        {max_size:>10,} bytes ({max_size/1024:.1f} KB)")
    print(f"  Maksimum frame sayisi: {max_frame_count:>10}")
    print(f"  Maksimum piksel verisi: {max_pixel_data:>10,} bytes ({max_pixel_data/1024:.1f} KB)")
    
    print("\n" + "=" * 70)
    print("### En Buyuk Watchface Detayli Analiz:")
    print("=" * 70)
    largest_name, largest_info = results[0]
    print(f"Dosya: {largest_name}")
    print(f"Boyut: {largest_info['file_size']:,} bytes ({largest_info['file_size']/1024:.1f} KB)")
    print(f"Entry count: {largest_info['entry_count']}")
    print(f"Resolution: {largest_info['width']}x{largest_info['height']}")
    print()
    
    for entry in largest_info['entries']:
        frame_kb = (entry['frame_bytes'] / 1024)
        total_kb = (entry['total_bytes'] / 1024)
        print(f"  Entry {entry['index']}: Type 0x{entry['type_id']:04x}, {entry['width']}x{entry['height']}, "
              f"{entry['animation_cnt']} frames, {entry['animation_time']}ms")
        print(f"    Frame boyutu: {frame_kb:.1f} KB, Toplam: {total_kb:.1f} KB")

if __name__ == "__main__":
    main()
