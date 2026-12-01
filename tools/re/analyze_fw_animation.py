"""Firmware animation timing analysis — improved version."""
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

FW_PATH = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware\firmware_downloaded.bin"
with open(FW_PATH, "rb") as f:
    fw = f.read()

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
md.detail = True

SEARCH_REGIONS = [
    (0x002CA0, 0x036000, "App ARM Thumb"),
    (0x036000, 0x096200, "App Main"),
    (0x0B7E00, 0x0BB600, "UTE Application"),
    (0x120000, 0x12BE00, "More Code"),
]

def find_funcs_improved(start, end):
    """Better function prologue detection."""
    funcs = []
    i = start
    while i < end - 4:
        w = struct.unpack_from("<H", fw, i)[0]
        is_prologue = False
        if 0xB400 <= w <= 0xB5FF and (w & 0x0100):
            is_prologue = True
        if w == 0xE92D:
            is_prologue = True
        if is_prologue:
            func_end = i + 4
            for j in range(i + 2, min(i + 4000, end - 2), 2):
                w2 = struct.unpack_from("<H", fw, j)[0]
                if (w2 & 0xFF00) == 0xBD00:
                    func_end = j + 2
                    break
                if w2 == 0xE8BD and j + 4 <= end:
                    w3 = struct.unpack_from("<H", fw, j + 2)[0]
                    if w3 & 0x8000:
                        func_end = j + 4
                        break
            if func_end - i > 8:
                funcs.append((i, func_end))
            i = func_end
        else:
            i += 2
    return funcs

all_funcs = []
for start, end, name in SEARCH_REGIONS:
    funcs = find_funcs_improved(start, end)
    all_funcs.extend([(a, e, name) for a, e in funcs])
    print(f"  {name}: {len(funcs)} functions")

print(f"  Total: {len(all_funcs)} functions")

def analyze_func(addr, end):
    """Analyze a function for animation-related patterns."""
    code = fw[addr:end]
    results = {"type17": [], "ldrh_14": [], "timer_call": [], "delay": []}
    for insn in md.disasm(code, addr):
        m = insn.mnemonic
        o = insn.op_str.lower()
        if "cmp" in m and ("#0x11" in o or "#17" in o):
            results["type17"].append(f"0x{insn.address:06x}: {m} {o}")
        if m.startswith("ldrh") and "#0xe" in o:
            results["ldrh_14"].append(f"0x{insn.address:06x}: {m} {o}")
        if m.startswith("ldr") and "#0xe" in o:
            results["ldrh_14"].append(f"0x{insn.address:06x}: {m} {o}")
        if m == "bl" and any(kw in o for kw in ["timer", "delay", "sleep", "tick"]):
            results["timer_call"].append(f"0x{insn.address:06x}: {m} {o}")
        if "#0x1f4" in o or "#500" in o or "#0x32" in o:
            results["delay"].append(f"0x{insn.address:06x}: {m} {o}")
    has_any = any(v for v in results.values())
    return results, has_any

print("\n=== Scanning all functions for Type 17 + LDRH offset-14 ===")
interesting = []
for addr, end, region in all_funcs:
    results, has_any = analyze_func(addr, end)
    if has_any:
        interesting.append((addr, end, region, results))

print(f"Found {len(interesting)} interesting functions")
for addr, end, region, results in interesting:
    size = end - addr
    tags = [k for k, v in results.items() if v]
    print(f"\n  [{region}] 0x{addr:06x}-{addr+size-1:06x} ({size}B) tags={tags}")
    for tag, items in results.items():
        for item in items[:5]:
            print(f"    {tag}: {item}")

print("\n=== String search: animation/dial/watchface related ===")
search_strings = [b"animation", b"Anim", b"dial", b"watch", b"dialpage", 
                  b"frame", b"timer", b"type17", b"bg_anim", b"delay",
                  b"ute gui", b"ute app", b"page switch", b"gui_",
                  b"app4", b"APP4", b"face"]
for s in search_strings:
    idx = 0
    found_addrs = []
    while True:
        pos = fw.find(s, idx)
        if pos == -1 or pos >= len(fw):
            break
        found_addrs.append(pos)
        idx = pos + 1
    if found_addrs:
        for a in found_addrs[:5]:
            context = fw[max(0,a-20):a+len(s)+20].decode("ascii", errors="replace")
            region = "unknown"
            for rs, re, rn in SEARCH_REGIONS:
                if rs <= a < re:
                    region = rn
                    break
            print(f"  '{s.decode()}' at 0x{a:06x} [{region}]: ...{context}...")

print("\n=== Scanning App Main for 32-bit immediate values that could be timing ===")
target_region = fw[APP_MAIN_START:APP_MAIN_END] if False else fw[0x036000:0x096200]
base = 0x036000
timing_vals = []
for i in range(0, len(target_region) - 4, 2):
    val32 = struct.unpack_from("<I", target_region, i)[0]
    if val32 in (20, 50, 100, 200, 500, 1000, 2000, 5000):
        context_before = target_region[max(0,i-16):i]
        abs_addr = base + i
        for rs, re, rn in SEARCH_REGIONS:
            if rs <= abs_addr < re:
                region = rn
                break
        else:
            region = "?"
        timing_vals.append((abs_addr, val32, region))

unique_timings = {}
for addr, val, region in timing_vals:
    if val not in unique_timings:
        unique_timings[val] = []
    unique_timings[val].append(addr)

print(f"  Found {len(timing_vals)} timing-like constants")
for val in [20, 50, 100, 200, 500, 1000, 2000, 5000]:
    if val in unique_timings:
        addrs = unique_timings[val][:8]
        print(f"  {val:5d} ms: {len(unique_timings[val])} occurrences: {['0x{:06x}'.format(a) for a in addrs]}")

print("\n=== Disassembly around interesting functions ===")
for addr, end, region, results in interesting[:8]:
    print(f"\n--- [{region}] 0x{addr:06x} ({end-addr}B) ---")
    code = fw[addr:min(addr+200, end)]
    for i, insn in enumerate(md.disasm(code, addr)):
        print(f"  0x{insn.address:06x}: {insn.mnemonic:8s} {insn.op_str}")
        if i > 40:
            break
