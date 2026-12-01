"""
QCY Watchface Assembler
Compiles a Yucheng SDK .bin watchface file from scratch using a folder of image assets and a configuration.
"""
import struct
import os
import sys
import zlib
from PIL import Image, ImageChops

HEADER_SIZE = 24
ENTRY_SIZE  = 24

def rgb888_to_rgb565_bytes(img):
    """Convert PIL RGB image to 16-bit RGB565 bytearray, plain row-by-row (no hardware shift).
    Per Yucheng SDK Rgb.bitmapToRgb565Byte() the data is written sequentially without any 1D wrap-around.
    """
    width, height = img.size
    result = bytearray()
    for y in range(height):
        for x in range(width):
            r, g, b = img.getpixel((x, y))
            val = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            result.append(val >> 8)
            result.append(val & 0xFF)
    return bytes(result)

def assemble_watchface(config, output_bin_path):
    """
    Assemble a watchface binary from a config dictionary.
    
    config structure:
    {
        'width': 240,
        'height': 280,
        'screen_type': 1,
        'has_bg': 1,
        'is_valid': 1,
        'sn_no': '00000000',
        'entries': [
            {
                'type': 0x0011,          # Active background
                'pos_x': 0,
                'pos_y': 0,
                'width': 240,
                'height': 280,
                'animation_time': 0,
                'frames': ['assets/bg.png']
            },
            ...
        ]
    }
    """
    print(f"Assembling watchface {config['width']}x{config['height']}...")
    
    # 1. Compile pixel data and determine start addresses for each entry
    pixel_data = bytearray()
    entry_offsets = []
    
    for idx, entry in enumerate(config['entries']):
        w = entry['width']
        h = entry['height']
        type_val = entry['type']
        
        # Calculate current relative offset in the pixel data block
        current_offset = len(pixel_data)
        entry_offsets.append(current_offset)
        
        print(f"  Asset [{idx:02d}] type=0x{type_val:04X} size={w}x{h} frames={len(entry['frames'])}: offset=0x{current_offset:08x}")
        
        for f_idx, frame_path in enumerate(entry['frames']):
            if not os.path.exists(frame_path):
                raise FileNotFoundError(f"Frame image not found: {frame_path}")
                
            img = Image.open(frame_path).convert('RGB')
            if img.size != (w, h):
                print(f"    WARNING: Resizing frame {f_idx} from {img.size} to expected {w}x{h}")
                img = img.resize((w, h), Image.Resampling.LANCZOS)
                
            # Convert to RGB565 bytes (shift is applied inside rgb888_to_rgb565_bytes)
            frame_bytes = rgb888_to_rgb565_bytes(img)
            pixel_data.extend(frame_bytes)
            
    # 2. Build the watchface binary array
    bin_data = bytearray()
    
    # Placeholder for the global header (24 bytes)
    # We will write this header in full later
    bin_data.extend(b'\x00' * HEADER_SIZE)
    
    # Write the asset entries (each is 24 bytes)
    for idx, entry in enumerate(config['entries']):
        type_val = entry['type']
        w = entry['width']
        h = entry['height']
        pos_x = entry['pos_x']
        pos_y = entry['pos_y']
        anim_time = entry['animation_time']
        anim_cnt = len(entry['frames'])
        data_start = HEADER_SIZE + len(config['entries']) * ENTRY_SIZE + 2
        offset_rel = data_start + entry_offsets[idx]
        
        # Write entry metadata (type, width, rel offset, height, x, y, anim_time, anim_cnt)
        # Format mapping:
        # H (2) + H (2) + I (4) + H (2) + H (2) + H (2) + H (2) + B (1) = 17 bytes
        # + 7 bytes padding = 24 bytes total per entry
        # Let's write the exact pack pattern:
        # H (2) + H (2) + I (4) + H (2) + H (2) + H (2) + H (2) + B (1) = 17 bytes
        # + 7 bytes padding = 24 bytes
        entry_bytes = struct.pack(
            '<HHIHHHHB',
            type_val,
            w,
            offset_rel,
            h,
            pos_x,
            pos_y,
            anim_time,
            anim_cnt
        ) + b'\x00' * 7
        
        bin_data.extend(entry_bytes)
        
    # Write the 2-byte separator (0x00 0x00) between entries and pixel data
    bin_data.extend(b'\x00\x00')
    
    # Check if the pixel data starts at the correct data start address
    expected_data_start = HEADER_SIZE + len(config['entries']) * ENTRY_SIZE + 2
    actual_data_start = len(bin_data)
    assert actual_data_start == expected_data_start, f"Data start offset mismatch: {actual_data_start} vs {expected_data_start}"
    
    # Append the pixel data
    bin_data.extend(pixel_data)
    
    # 3. Write the global header (first 24 bytes) at the start of bin_data
    # Header format:
    # bytes 0-3: sn_no (4 bytes hex or bytes, e.g. 00000000)
    # bytes 4-7: file_size (32-bit LE)
    # bytes 8-11: CRC32 (32-bit LE)
    # bytes 12-13: width (16-bit LE)
    # bytes 14-15: height (16-bit LE)
    # byte 16: screen_type (1 byte)
    # byte 17: has_bg (1 byte)
    # byte 18: is_valid (1 byte)
    # bytes 19-23: padding (5 bytes)
    
    sn_bytes = bytes.fromhex(config.get('sn_no', '00000000'))
    # Stock QCY/Yucheng bins store payload size here, excluding the 24-byte
    # global header. Minimalist.bin: actual 361472, header file_size 361448.
    file_size = len(bin_data) - HEADER_SIZE
    
    # Calculate CRC32 starting from byte 24 to the end
    # We write a dummy CRC first, calculate zlib.crc32, then write the correct one
    header_tail = bytes.fromhex(config.get('header_tail', '00ffffffff'))
    if len(header_tail) != 5:
        raise ValueError("header_tail must be exactly 5 bytes as hex, e.g. 00ffffffff")
    
    dummy_header = struct.pack(
        '<4sIIHHBBB',
        sn_bytes,
        file_size,
        0, # dummy CRC
        config['width'],
        config['height'],
        config['screen_type'],
        config['has_bg'],
        config['is_valid']
    ) + header_tail
    
    struct.pack_into('<24s', bin_data, 0, dummy_header)
    
    # Recalculate CRC32 over bin_data[24:]
    crc_val = zlib.crc32(bytes(bin_data[24:])) & 0xFFFFFFFF
    
    # Write the correct CRC32 back into the header at offset 8
    struct.pack_into('<I', bin_data, 8, crc_val)
    
    # Write to output file
    with open(output_bin_path, 'wb') as f:
        f.write(bin_data)
        
    print(f"Successfully assembled watchface binary!")
    print(f"Output: {output_bin_path}")
    print(f"File size: {len(bin_data)} bytes")
    print(f"CRC32: 0x{crc_val:08X}")
    print()

if __name__ == '__main__':
    # Simple self-test
    pass
