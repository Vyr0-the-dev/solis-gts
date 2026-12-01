#!/usr/bin/env python3
"""
Direct firmware search focusing on Type 17 dispatch table and animation timing.
Uses raw binary + Ghidra headless analysis output.
"""

import struct

FW_PATH = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware\firmware_downloaded.bin"

with open(FW_PATH, "rb") as f:
    fw = f.read()

sections_dict = {
    "ARM Thumb": (0x002CA0, 0x036000),
    "App Main": (0x036000, 0x096200),
    "Data+Patch": (0x096200, 0x0B7E00),
    "UTE Layer": (0x0B7E00, 0x0BB600),
    "BLE Stack": (0x0BB600, 0x0BD600),
    "Graphics+GUI": (0x0C2200, 0x116000),
    "Fonts": (0x116000, 0x120000),
    "More Code": (0x120000, 0x12BE00),
    "Resources": (0x139000, 0x150000),
    "DSP+APP4": (0x150000, 0x15EA00),
    "DSP Binary": (0x15EA00, 0x162E00),
    "LittleFS": (0x162E00, 0x1AA000),
}

def get_section_name(addr):
    for sname, (start, end) in sections_dict.items():
        if start <= addr < end:
            return sname
    return "Unknown"

# --- DISPATCH TABLE ANALYSIS ---
# Interesting pattern in GUI section:
#   08 00 00 00 XX XX XX XX 11 00 00 00 YY 00 00 00
# Where XX XX XX XX = function pointer, YY = index
print("=== TYPE DISPATCH TABLE IN GUI SECTION (0x0C2200-0x116000) ===")
gui_start = 0x0C2200
gui_end = 0x116000

# Search for the 16-byte table entries
# Pattern: 08 00 00 00 XX XX XX XX 11 00 00 00 YY 00 00 00
pos = gui_start
entries = {}
while pos < gui_end:
    # Look for 11 00 00 00 at offset 8 within a potential 16-byte entry
    idx = fw.find(b"\x11\x00\x00\x00", pos, gui_end)
    if idx == -1:
        break
    
    # Check if this looks like an entry with 08 00 00 00 prefix
    if idx >= 8:
        prefix = fw[idx-8:idx]
        if prefix[:4] == b"\x08\x00\x00\x00":
            func_ptr_raw = prefix[4:8]
            func_ptr = struct.unpack("<I", func_ptr_raw)[0]
            index = struct.unpack("<I", fw[idx+4:idx+8])[0]
            entries[index] = {
                "func_ptr": func_ptr,
                "offset": idx - 8,
                "func_thumb_addr": func_ptr & ~1,  # Clear Thumb bit
                "func_target_section": get_section_name(func_ptr & ~1)
            }
            if index not in entries:
                print(f"  Index {index}: func @ 0x{func_ptr:08x} (thumb clear: 0x{func_ptr & ~1:08x}) "
                      f"in {get_section_name(func_ptr & ~1)}, table offset 0x{idx-8:x}")
            pos = idx + 8
        elif prefix == b"\x0e\x00\x00\x00" or prefix == b"\x14\x00\x00\x00" or prefix == b"\x0a\x00\x00\x00":
            # Different entry sizes
            size_val = struct.unpack("<I", prefix[:4])[0]
            func_ptr_raw = prefix[4:8]
            func_ptr = struct.unpack("<I", func_ptr_raw)[0]
            index = struct.unpack("<I", fw[idx+4:idx+8])[0]
            if index not in entries:
                print(f"  Index {index}: func @ 0x{func_ptr:08x} (size={size_val}) "
                      f"in {get_section_name(func_ptr & ~1)}, table offset 0x{idx-8:x}")
                entries[index] = {"func_ptr": func_ptr, "offset": idx-8}
            pos = idx + 8
        else:
            pos = idx + 1
    else:
        pos = idx + 1

print(f"\n  Total dispatch entries found: {len(entries)}")
indices = sorted(entries.keys())
if indices:
    print(f"  Index range: {indices[0]} - {indices[-1]}")

# --- NOW LOOK FOR OTHER TYPE TABLES ---
for type_id, type_name in [(0x000F, "Type 15"), (0x001F, "Type 31"), (0x0031, "Type 49")]:
    type_bytes = struct.pack("<I", type_id)
    pos = gui_start
    type_entries = {}
    while pos < gui_end:
        idx = fw.find(type_bytes, pos, gui_end)
        if idx == -1:
            break
        if idx >= 8:
            prefix = fw[idx-8:idx]
            if prefix[:4] in (b"\x08\x00\x00\x00", b"\x0e\x00\x00\x00", b"\x14\x00\x00\x00"):
                func_ptr = struct.unpack("<I", prefix[4:8])[0]
                index = struct.unpack("<I", fw[idx+4:idx+8])[0]
                if index not in type_entries:
                    type_entries[index] = func_ptr
        pos = idx + 1
    
    if type_entries:
        print(f"\n  {type_name} dispatch entries:")
        for idx, func_ptr in sorted(type_entries.items())[:10]:
            print(f"    Index {idx}: func @ 0x{func_ptr:08x} in {get_section_name(func_ptr & ~1)}")

# --- EXPLORE THE FUNCTION POINTER TABLE IN DETAIL ---
# The first entry at 0xc3d88 points to a function
# Let's examine the data around the table start
print("\n=== EXAMINING DISPATCH TABLE START ===")
start_offsets = []
for offset in [0xc3d80, 0xc92c4, 0xccce4, 0xd09c0, 0xd6334, 0xdc1b8, 0xe1b7c]:
    chunk = fw[offset:offset+32]
    hex_str = " ".join(f"{b:02x}" for b in chunk)
    print(f"  0x{offset:x}: {hex_str}")

# --- SEARCH FOR ANIMATION_TIME FIELD PROCESSING ---
# The watchface binary entry format (from WATCHFACE_DESIGN_GUIDE.md):
# type(2B) + x(2B) + y(2B) + w(2B) + h(2B) + animation_time(2B) + ... 
# Total header = 12 bytes before frame data

# In ARM Thumb, reading a 16-bit field from an entry would look like:
# LDRH Rd, [Rn, #offset]  (to read type, x, y, w, h, animation_time)
# The offsets would be: type @ 0, x @ 2, y @ 4, w @ 6, h @ 8, anim_time @ 10

# Search for pattern: LDRH with offset #10 (0x0A) 
# ARM Thumb LDRH Rd, [Rn, #imm5] = 0x88xx or similar encoding
# This is complex for raw binary search

# Instead, search for code that references 0x000A as a field offset
print("\n=== SEARCHING FOR ANIMATION TIME OFFSET (0x000A) ===")
anim_offset_pattern = b"\x0a\x00"
for sname, (start, end) in [("App Main", 0x36000, 0x96200), ("Graphics+GUI", 0xC2200, 0x116000)]:
    pos = start
    count = 0
    while pos < end:
        idx = fw.find(anim_offset_pattern, pos, end)
        if idx == -1:
            break
        # Check context - is it preceded by load instruction? (0x88xx or 0x89xx for LDRH)
        if idx > 0:
            prev = fw[idx-1]
            if prev in (0x88, 0x89, 0x8A, 0x68, 0x69, 0x6A):  # Potential LDRH/LDR encodings
                count += 1
        pos = idx + 1
    print(f"  {sname}: {count} potential LDRH #10 references")

# --- LOOK FOR RENDER LOOP / TIMING CODE ---
# Search for references to common RTOS delay functions near animation code
print("\n=== SEARCHING FOR DELAY/TIMER CONSTANTS NEAR TYPE 17 CODE ===")
# In Graphics+GUI section, look for pattern:
# <constant> 11 00 (where constant might be a delay value)
for sname, (start, end) in [("Graphics+GUI", 0xC2200, 0x116000)]:
    for delay_name, delay_val in [("500ms", 500), ("200ms", 200), ("100ms", 100), ("50ms", 50)]:
        delay_bytes = struct.pack("<H", delay_val)
        pattern = delay_bytes + b"\x11\x00"
        cnt = fw[start:end].count(pattern)
        if cnt > 0:
            print(f"  {delay_name}+Type17: {cnt} at:")
            pos = start
            while pos < end:
                idx = fw.find(pattern, pos, end)
                if idx == -1:
                    break
                print(f"    0x{idx:x}")
                pos = idx + 1

print("\nDone.")
