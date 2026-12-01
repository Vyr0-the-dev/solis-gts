#!/usr/bin/env python3
"""Analyze function pointers from the Type dispatch table."""

import struct

FW_PATH = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware\firmware_downloaded.bin"
with open(FW_PATH, "rb") as f:
    fw = f.read()

# Function pointers from dispatch table
func_ptrs = [
    0x0215b959, 0x0215b962,
    0x0215eb5f, 0x0215eb74,
    0x0216403f, 0x0216404e,
    0x02167a79, 0x02167a84,
    0x0216b7eb, 0x0216b800,
    0x02171167, 0x02171180,
    0x02176ff9, 0x0217700e,
]

print("=== Checking function pointer addresses ===")
for fp in func_ptrs:
    addr = fp & ~1
    for base in [0x02000000, 0x00000000]:
        offset = addr - base
        if 0 <= offset < len(fw):
            # Check if Thumb prologue: PUSH {r4-r11, LR} = 0xb5xx or 0xb4xx
            first_byte = fw[offset]
            is_thumb_push = (first_byte & 0xf0) == 0xb0  # PUSH instruction
            chunk = fw[offset:offset+8]
            hex_str = " ".join(f"{b:02x}" for b in chunk)
            print(f"  0x{fp:08x} -> 0x{offset:x} (base=0x{base:08x}): {hex_str}"
                  f"{' [PUSH]' if is_thumb_push else ''}")
            break
    else:
        print(f"  0x{fp:08x}: OUTSIDE FIRMWARE")

# Search for literal pool references to these addresses
print("\n=== Literal pool references to Type 17 handler addresses ===")
for fp in func_ptrs[:2]:  # Just first Type 17 pair
    target = struct.pack("<I", fp)
idx = 0
count = 0
while idx < len(fw):
    idx = fw.find(target, idx)
    if idx == -1 or idx > 0x1AA000:
        break
    found_in = "Unknown"
    for sname, start, end in [
        ("ARM Thumb", 0x002CA0, 0x036000),
        ("App Main", 0x036000, 0x096200),
        ("Data+Patch", 0x096200, 0x0B7E00),
        ("Graphics+GUI", 0x0C2200, 0x116000),
        ("More Code", 0x120000, 0x12BE00),
    ]:
        if start <= idx < end:
            found_in = sname
            break
    print(f"  Ref to 0x{fp:08x} at 0x{idx:x} ({found_in})")
    idx += 4
    count += 1
    if count > 5:
        break

# Also check if the dispatch table pointers are within the firmware
# after adjusting for some offset
print("\n=== Checking if pointers are offsets relative to table ===")
table_addr = 0x0C3D80
for fp in func_ptrs:
    addr = fp & ~1
    rel_to_table = addr - table_addr
    rel_abs = addr  # Direct offset
    print(f"  0x{fp:08x}: abs_offset=0x{rel_abs:x} rel_to_table=0x{rel_to_table:x}")
    if 0 <= rel_abs < len(fw):
        chunk = fw[rel_abs:rel_abs+16]
        print(f"    Content: {' '.join(f'{b:02x}' for b in chunk)}")

print("\nDone.")
