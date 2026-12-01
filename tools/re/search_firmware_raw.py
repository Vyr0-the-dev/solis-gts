#!/usr/bin/env python3
"""
Search firmware binary for watchface/animation-related code patterns.
No Ghidra dependency - direct binary search + XREF analysis.
"""

import struct

FW_PATH = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware\firmware_downloaded.bin"

with open(FW_PATH, "rb") as f:
    fw = f.read()

print(f"Firmware size: {len(fw)} bytes ({len(fw)/1024:.1f} KB)")

# Known sections from FIRMWARE_MAP.md
sections = {
    "ARM Thumb": (0x002CA0, 0x036000),
    "App Main": (0x036000, 0x096200),
    "Data+Patch": (0x096200, 0x0B7E00),
    "UTE Layer": (0x0B7E00, 0x0BB600),
    "BLE Stack": (0x0BB600, 0x0BD600),
    "Graphics+GUI": (0x0C2200, 0x116000),
    "Fonts": (0x116000, 0x120000),
    "More Code": (0x120000, 0x12BE00),
}

# ---- SEARCH 1: Type constants ----
print("\n=== TYPE CONSTANT SEARCH (LE 16-bit) IN EACH SECTION ===")
type_constants = {
    "Type 4 (0x0004)": b"\x04\x00",
    "Type 5 (0x0005)": b"\x05\x00",
    "Type 10 (0x000A)": b"\x0A\x00",
    "Type 11 (0x000B)": b"\x0B\x00",
    "Type 12 (0x000C)": b"\x0C\x00",
    "Type 13 (0x000D)": b"\x0D\x00",
    "Type 14 (0x000E)": b"\x0E\x00",
    "Type 15 (0x000F)": b"\x0F\x00",
    "Type 17 (0x0011)": b"\x11\x00",
    "Type 31 (0x001F)": b"\x1F\x00",
    "Type 49 (0x0031)": b"\x31\x00",
}

for tname, tbytes in type_constants.items():
    occurrences = []
    for sname, (start, end) in sections.items():
        pos = start
        while True:
            idx = fw.find(tbytes, pos, end)
            if idx == -1:
                break
            occurrences.append((sname, idx))
            pos = idx + 2
    print(f"  {tname}: {len(occurrences)} total")
    # Show distribution
    sects = {}
    for sname, _ in occurrences:
        sects[sname] = sects.get(sname, 0) + 1
    for sname, cnt in sorted(sects.items(), key=lambda x: -x[1]):
        print(f"    {sname}: {cnt}")

# ---- SEARCH 2: Animation timing constants ----
print("\n=== ANIMATION TIME CONSTANTS IN CODE SECTIONS ===")
time_vals = [10, 20, 30, 50, 80, 100, 150, 200, 250, 300, 500, 1000, 2000, 5000]
for t in time_vals:
    tbytes = struct.pack("<H", t)
    total = 0
    for sname, (start, end) in sections.items():
        if sname in ("ARM Thumb", "App Main", "Graphics+GUI", "More Code"):
            cnt = fw[start:end].count(tbytes)
            total += cnt
    if total > 0:
        print(f"  {t}ms ({hex(t)}): {total} occurrences in code")

# ---- SEARCH 3: Watchface binary magic ----
print("\n=== WATCHFACE BINARY MAGIC ===")
# Common magic for watchface bin
magics = [
    (b"KCYW", "KCYW magic"),
    (b"QCY", "QCY text"),
    (b"\x31\x20\x00\x00", "type header"),
    (b"\x11\x00", "Type 17 + offset"),
]
for magic, name in magics:
    idx = fw.find(magic)
    if idx != -1:
        print(f"  {name}: found at offset {hex(idx)}")
    else:
        print(f"  {name}: not found")

# ---- SEARCH 4: BLE command handlers ----
print("\n=== BLE COMMAND HANDLERS (0xd0ff) ===")
idx = 0
count = 0
while True:
    idx = fw.find(b"\xd0\xff", idx)
    if idx == -1 or idx > 0x0C0000:
        break
    # Check if this is in code section
    for sname, (start, end) in sections.items():
        if start <= idx < end and sname not in ("Fonts",):
            print(f"  0xd0ff at {hex(idx)} ({sname})")
            count += 1
            break
    idx += 2
    if count > 15:
        print("  ... (truncated)")
        break
print(f"  Total: {count}+")

# ---- SEARCH 5: Look for Thumb BL/ BLX patterns near Type 17 references ----
# This helps find the actual dispatch code
print("\n=== CODE AROUND TYPE 17 REFERENCES (GUI section) ===")
gs_start, gs_end = sections["Graphics+GUI"]
pos = gs_start
type17_hits = []
while True:
    idx = fw.find(b"\x11\x00", pos, gs_end)
    if idx == -1:
        break
    type17_hits.append(idx)
    pos = idx + 2

for idx in type17_hits[:15]:
    # Show 16 bytes before and after
    ctx_start = max(0, idx - 8)
    ctx_end = min(len(fw), idx + 8)
    ctx = fw[ctx_start:ctx_end]
    # Disassemble context
    hex_str = " ".join(f"{b:02x}" for b in ctx)
    arrow = " " * (3 * (8 if idx >= 8 else idx - ctx_start)) + "^"
    print(f"\n  offset {hex(idx)}:")
    print(f"    {hex_str}")
    print(f"    {arrow}")

print("\nDone.")
