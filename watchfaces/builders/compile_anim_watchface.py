#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QCY Watch GTS - JSON'dan .bin derleyici (Native Python port)
facelab-core Rust mantığının Python portu (binary.rs)
"""

import json
import struct
import os
import zlib
from pathlib import Path
from PIL import Image
import base64

# Sabitler
HEADER_SIZE = 24
ENTRY_SIZE = 24
SEPARATOR = b"\x00\x00"

def rgb888_to_rgb565_bytes(img):
    """PIL Image'ı 16-bit RGB565 big-endian bytes'a çevir."""
    width, height = img.size
    result = bytearray()
    for y in range(height):
        for x in range(width):
            r, g, b = img.getpixel((x, y))
            # Convert to RGB565: RRRRR GGGGGG BBBBB
            val = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            result.append(val >> 8)  # High byte
            result.append(val & 0xFF)  # Low byte
    return bytes(result)

def compile_watchface(json_path, output_bin_path):
    """JSON yapılandırmasından watchface .bin dosyası oluşturur."""
    
    with open(json_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    print(f"Compiling {json_path} ...")
    
    # Header oluştur (24 byte)
    sn_no = bytes.fromhex(config.get('sn_no', '00000000'))
    payload_size = 0  # Henüz bilmiyoruz
    crc32 = 0  # Henüz bilmiyoruz
    canvas_width = config['width']
    canvas_height = config['height']
    screen_type = config['screen_type']
    has_bg = config['has_bg']
    is_valid = config['is_valid']
    header_tail = bytes.fromhex(config.get('header_tail', '00ffffffff'))
    
    # Entry'leri Type ascending sıraya al (watchface rehberi kuralı)
    sorted_entries = sorted(config['entries'], key=lambda e: e['type'])
    print(f"  Entries sorted by Type: {[hex(e['type']) for e in sorted_entries]}")
    
    # Entry'leri işle (ön hesaplama)
    entries_data = []
    pixel_data = b""
    current_offset = HEADER_SIZE + len(sorted_entries) * ENTRY_SIZE + len(SEPARATOR)
    
    for i, entry in enumerate(sorted_entries):
        type_id = entry['type']
        x = entry['pos_x']
        y = entry['pos_y']
        entry_width = entry['width']
        entry_height = entry['height']
        animation_time = entry['animation_time']
        
        # Frame'leri işle
        frames_data = b""
        frame_count = 0
        for frame_path in entry['frames']:
            abs_path = Path(frame_path) if Path(frame_path).is_absolute() else Path(json_path).parent / Path(frame_path)
            
            # PNG'yi yükle ve RGB565'e çevir
            img = Image.open(abs_path)
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            if img.size != (entry_width, entry_height):
                print(f"Warning: Resizing frame {frame_path} from {img.size} to ({entry_width}, {entry_height})")
                img = img.resize((entry_width, entry_height), Image.Resampling.LANCZOS)
            
            frame_data = rgb888_to_rgb565_bytes(img)
            frames_data += frame_data
            frame_count += 1
        
        # Entry kaydını oluştur (24 byte)
        # Format: H(2B) + H(2B) + I(4B) + H(2B) + H(2B) + H(2B) + H(2B) + B(1B) + padding(7B)
        # 7 H's + 1 I + 1 B = 18 bytes + 6 bytes padding = 24 bytes
        entry_record = struct.pack('<HHIHHHHBB', 
            type_id,           # 0-1: Type ID
            entry_width,       # 2-3: Width
            current_offset,    # 4-7: Pic start address
            entry_height,      # 8-9: Height
            x,                 # 10-11: X position
            y,                 # 12-13: Y position
            animation_time,    # 14-15: Animation time (ms)
            frame_count,       # 16: Animation count (B - 1 byte)
            0                  # 17: Extra padding B
        )
        
        # Remaining 6 bytes of padding to reach 24 bytes (18 bytes packed + 6 padding = 24)
        entry_record = entry_record + b'\x00' * 6
        
        entries_data.append(entry_record)
        pixel_data += frames_data
        current_offset += len(frames_data)
    
    # Payload'u oluştur: entries + separator + pixel_data
    body = b"".join(entries_data) + SEPARATOR + pixel_data
    
    # Header'ı tamamla (şimdi payload size belli)
    payload_size = len(body)
    
    header = struct.pack('<4sIIHHBBB5s',
        sn_no,           # 0-3: SN No
        payload_size,    # 4-7: Payload size
        crc32,           # 8-11: CRC32 (henüz fake)
        canvas_width,    # 12-13: Width
        canvas_height,   # 14-15: Height
        screen_type,     # 16: Screen type
        has_bg,          # 17: Has BG
        is_valid,        # 18: Is valid
        header_tail      # 19-23: Header tail
    )
    
    # CRC32 hesapla (header hariç her şey)
    full_payload = body
    computed_crc32 = zlib.crc32(full_payload) & 0xFFFFFFFF
    
    # Header'ı CRC ile yeniden oluştur
    header = struct.pack('<4sIIHHBBB5s',
        sn_no,
        payload_size,
        computed_crc32,  # Gerçek CRC32
        canvas_width,
        canvas_height,
        screen_type,
        has_bg,
        is_valid,
        header_tail
    )
    
    # Tam binary oluştur
    full_binary = header + body
    
    # Yaz
    with open(output_bin_path, 'wb') as f:
        f.write(full_binary)
    
    print(f"Compiled to: {output_bin_path}")
    print(f"Size: {len(full_binary)} bytes ({len(full_binary)/1024:.1f} KB)")
    print(f"CRC32: 0x{computed_crc32:08x}")
    print(f"Entry count: {len(entries_data)}")
    
    # Entry bilgilerini yazdır
    for i, entry in enumerate(config['entries']):
        print(f"  Entry {i}: Type 0x{entry['type']:04x}, {entry['width']}x{entry['height']}, "
              f"Pos({entry['pos_x']},{entry['pos_y']}), Anim: {entry['animation_time']}ms, "
              f"{len(entry['frames'])} frames")

def main():
    import sys
    if len(sys.argv) < 2:
        print("Usage: python compile_anim_watchface.py <input_json> [output_bin]")
        return
    
    json_path = sys.argv[1]
    if len(sys.argv) > 2:
        bin_path = sys.argv[2]
    else:
        bin_path = str(Path(json_path).with_suffix('.bin'))
    
    compile_watchface(json_path, bin_path)

if __name__ == "__main__":
    main()
