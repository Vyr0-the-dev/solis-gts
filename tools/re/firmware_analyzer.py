"""QCY Watch GTS Firmware Comprehensive Analyzer
Extracts everything from the RTL8773E firmware binary.
"""
import sys, struct, math, re, os, json

FW_PATH = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware_downloaded.bin"
OUT_DIR = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware_extract"

with open(FW_PATH, "rb") as f:
    fw = f.read()

os.makedirs(OUT_DIR, exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

def hexdump(offs, size=32):
    return fw[offs:offs+size].hex()

def save_bin(name, data):
    path = os.path.join(OUT_DIR, name)
    with open(path, "wb") as f:
        f.write(data)
    return path

def find_all(pat):
    res = []
    i = 0
    while True:
        i = fw.find(pat, i)
        if i < 0: break
        res.append(i)
        i += 1
    return res

print("=" * 60)
print("QCY Watch GTS - Comprehensive Firmware Analysis")
print("Chip: Realtek RTL8773E | SDK: UTE/Yucheng")
print("=" * 60)

# 1. HEADER ANALYSIS
print("\n[1] OTA HEADER")
print("-" * 40)
magic = struct.unpack("<I", fw[0:4])[0]
hdr_sz = struct.unpack("<I", fw[4:8])[0]
print(f"  Magic: 0x{magic:08x}")
print(f"  Header size: {hdr_sz}")
chip = fw[0xCE:0xCE+8].split(b"\x00")[0].decode("ascii", errors="replace")
print(f"  Chip: {chip}")
vers = fw[0x1F9C:0x1F9C+16].split(b"\x00")[0].decode("ascii", errors="replace")
print(f"  Version: {vers}")

# 2. SECTION MAP (from entropy analysis)
print("\n[2] SECTION MAP")
print("-" * 40)
sections = [
    (0x000000, 0x000200, "OTA Header"),
    (0x000200, 0x000E00, "TLV Configuration Table"),
    (0x000E00, 0x001000, "Boot Vector Table"),
    (0x001000, 0x002BC0, "Bootloader / ROM Patch"),
    (0x002BC0, 0x002CA0, "Config Data"),
    (0x002CA0, 0x036000, "App Firmware (ARM Thumb)"),
    (0x036000, 0x096200, "App Firmware Main"),
    (0x096200, 0x0B7E00, "Data / Patch"),
    (0x0B7E00, 0x0BB600, "UTE Application Layer"),
    (0x0BB600, 0x0BD600, "BLE Stack / Services"),
    (0x0C0000, 0x0C2000, "Runtime Data"),
    (0x0C2200, 0x116000, "Graphics / GUI"),
    (0x116000, 0x120000, "Font / Resource"),
    (0x120000, 0x12BE00, "More Code"),
    (0x12BE00, 0x138000, "Padding (erased flash)"),
    (0x138000, 0x139000, "String Table"),
    (0x139000, 0x150000, "Resource Data"),
    (0x150000, 0x15EA00, "DSP Config + APP4 GUI"),
    (0x15EA00, 0x162E00, "DSP Binary Config"),
    (0x162E00, 0x1AA000, "LittleFS / Compressed FS"),
]
for start, end, name in sections:
    if end > len(fw):
        end = len(fw)
    sz = (end - start) / 1024
    block = fw[start:end]
    nz = sum(1 for b in block if b != 0) / len(block) * 100
    print(f"  0x{start:06x}-0x{end:06x} {sz:6.1f} KB  {nz:3.0f}% non-zero  {name}")

# 3. STRING EXTRACTION
print("\n[3] STRING EXTRACTION")
print("-" * 40)
all_strings = set()
for m in re.finditer(b"[\\x20-\\x7e]{4,}", fw):
    try:
        all_strings.add(m.group().decode("ascii"))
    except:
        pass

categories = {
    "BLE/GATT": ["service", "characteristic", "gatt", "gatts", "gatc", "ble_", "bt_", "uuid", "notify", "indicate"],
    "AT Commands": ["AT+"],
    "System": ["systemparam", "flash", "firmware", "version", "build", "date"],
    "UTE SDK": ["ute", "UTE", "yucheng", "app_", "Application"],
    "Filesystem": ["little_fs", "lfs", "littlefs", "littlefs"],
    "OTA/DFU": ["ota_", "dfu_", "bank", "upgrade", "download"],
    "Security": ["key", "secret", "auth", "token", "password", "encrypt", "bind", "iap", "cert"],
    "Debug": ["debug", "error", "warn", "info", "trace", "log", "printf"],
    "Apple": ["apple", "iphone", "ios", "mac", "iap", "ancs", "ams"],
    "Net/Comms": ["http", "url", "connect", "socket", "tcp", "ip", "dns"],
}

seen = set()
for cat, terms in categories.items():
    items = []
    for s in sorted(all_strings):
        if s in seen:
            continue
        for t in terms:
            if t in s or t.lower() in s.lower():
                items.append(s)
                seen.add(s)
                break
    if items:
        print(f"\n  [{cat}] {len(items)} strings:")
        for s in items[:15]:
            print(f"    {s}")
        if len(items) > 15:
            print(f"    ... ve {len(items)-15} daha")

# Save all strings
with open(os.path.join(OUT_DIR, "all_strings.txt"), "w", encoding="utf-8") as f:
    for s in sorted(all_strings):
        f.write(s + "\n")
print(f"\n  Toplam {len(all_strings)} string kaydedildi")

# 4. EXTRACT SECTIONS
print("\n[4] EXTRACTING SECTIONS")
print("-" * 40)
for start, end, name in sections:
    if end > len(fw):
        end = len(fw)
    safe_name = name.replace(" ", "_").replace("/", "_")
    fname = f"section_0x{start:06x}-0x{end:06x}_{safe_name}.bin"
    path = save_bin(fname, fw[start:end])
    sz = os.path.getsize(path)
    print(f"  {fname} ({sz} bytes)")

# 5. LITTLEFS / FILESYSTEM DETECTION
print("\n[5] FILESYSTEM ANALYSIS")
print("-" * 40)
# Scan for LFS v2 dir blocks
lfs_positions = []
for i in range(0, len(fw)-8):
    if fw[i:i+4] == b"\x00\x00\x00\x00" and fw[i+4:i+8] == b"\xff\xff\xff\xff":
        lfs_positions.append(i)
print(f"  LFS v2 dir markers: {len(lfs_positions)}")
if lfs_positions:
    print(f"  Range: 0x{lfs_positions[0]:x} - 0x{lfs_positions[-1]:x}")
    # Check if they're in the suspected FS section
    fs_section_start = min(lfs_positions)
    fs_section_end = max(lfs_positions) + 4096
    if fs_section_end > len(fw):
        fs_section_end = len(fw)
    print(f"  FS section: 0x{fs_section_start:x} - 0x{fs_section_end:x}")
    save_bin("littlefs_image.bin", fw[fs_section_start:fs_section_end])

# 6. ARM CODE ANALYSIS
print("\n[6] ARM CODE ANALYSIS")
print("-" * 40)
thumb_start = 0
thumb_count = 0
thumb_regions = []
in_thumb = False
region_start = 0
for i in range(512, len(fw)-2, 2):
    is_thumb = (fw[i] == 0xb5)  # PUSH {regs, lr}
    if is_thumb and not in_thumb:
        region_start = i
        in_thumb = True
    elif not is_thumb and in_thumb and (i - region_start) > 100:
        thumb_regions.append((region_start, i))
        in_thumb = False
        thumb_count += 1
if in_thumb:
    thumb_regions.append((region_start, len(fw)))
    thumb_count += 1
print(f"  ARM Thumb code regions: {len(thumb_regions)}")
code_total = sum(e-s for s,e in thumb_regions)
print(f"  Total code: {code_total/1024:.1f} KB")

# 7. SECURITY ANALYSIS
print("\n[7] SECURITY ANALYSIS")
print("-" * 40)
# Look for interesting patterns
securities = []
# AES keys (16/32 byte high-entropy sequences adjacent to "key")
for i in range(len(fw)-32):
    if fw[i:i+3] in [b"key", b"Key", b"aes", b"AES"]:
        securities.append(("AES ref", i, fw[i:i+32].hex()))
# Look for certs
for marker in [b"---BEGIN", b"MI", b"cert", b"Certificate"]:
    idx = fw.find(marker)
    if idx >= 0:
        securities.append(("CERT", idx, marker.decode()))
# Look for passwords
for m in re.finditer(b"password|passwd|pwd|secret|token|Bearer", fw, re.I):
    securities.append(("Credential", m.start(), m.group().decode()))
# Look for backdoor strings
for m in re.finditer(b"backdoor|debug|shell|console|telnet|root|admin", fw, re.I):
    securities.append(("Backdoor", m.start(), m.group().decode()))
if securities:
    for typ, off, val in securities[:30]:
        print(f"  {typ} @ 0x{off:x}: {val}")
else:
    print("  No obvious security issues found")

# 8. APP4 GUI EXTRACTION
print("\n[8] APP4 GUI / RESOURCE EXTRACTION")
print("-" * 40)
pos = 0x158e60
# APP4 might be a LZSS or RLE compressed image
app4_size = len(fw) - 0x158e60
if app4_size > 0x100000:
    app4_size = 0x100000
save_bin("app4_gui_firmware.bin", fw[0x158e60:0x158e60+app4_size])
print(f"  APP4 saved: {app4_size} bytes")

# 9. BLE COMMAND TABLE DETECTION
print("\n[9] BLE COMMAND/DISPATCH TABLE")
print("-" * 40)
# Look for 0x33, 0x26, 0xA3, 0x44 (known BLE commands)
for cmd_id in [0x33, 0x26, 0xA3, 0x44, 0xA4, 0xA1, 0xA9, 0xA0, 0x18, 0x21, 0x23, 0x38, 0x3F, 0xD1, 0xD3]:
    # Search for switch-case tables
    pass
# Extract the command handler table if we can find it
print("  (Command table analysis requires dynamic RE - manual step)")

# 10. SUMMARY
print("\n" + "=" * 60)
print("ANALYSIS COMPLETE")
print("=" * 60)
print(f"Output directory: {OUT_DIR}")
files = sorted(os.listdir(OUT_DIR))
for f in files:
    fp = os.path.join(OUT_DIR, f)
    print(f"  {f} ({os.path.getsize(fp)} bytes)")
