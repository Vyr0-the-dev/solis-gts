"""BLE command dispatch table finder for QCY Watch GTS firmware.
Finds command→handler mappings by analyzing ARM Thumb code patterns.
"""
import struct, os, re
from capstone import *

FW_PATH = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware_downloaded.bin"
OUT_DIR = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\research"

with open(FW_PATH, "rb") as f:
    fw = f.read()

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
md.detail = True

# Executable code regions (based on section analysis)
CODE_REGIONS = [
    (0x002CA0, 0x096200, "App_Firmware"),
    (0x0B7E00, 0x0BD600, "UTE+BLE"),
    (0x0C2200, 0x116000, "Graphics_GUI"),
    (0x120000, 0x12BE00, "More_Code"),
]

# Known command values from earlier research
KNOWN_CMDS = [0x33, 0x26, 0xA3, 0x44, 0xA4, 0xA1, 0xA9, 0xA0, 0x18, 0x21, 0x23, 0x38, 0x3F, 0xD1, 0xD3]

def find_switch_table(code, base_addr):
    """Find CMP/BEQ switch-case patterns and extract cmd→target mappings."""
    results = {}
    i = 0
    while i < len(code) - 16:
        # Look for single_cmp/bne patterns: cmd dispatch
        # CMP r?, #imm8 → BEQ target
        if (code[i] & 0xF8) == 0x28:  # CMP Rn, #imm8 (0x28-0x2F)
            reg = code[i] & 0x07
            imm = code[i+1]
            cmd_val = imm
            
            # Check if next instruction is BEQ (0xD0) or BNE (0xD1)
            if (code[i+2] & 0xF0) == 0xD0:  # Bcc
                cond = code[i+2] & 0x0F
                offset = code[i+3]
                # sign extend
                if offset & 0x80:
                    offset -= 0x100
                target = base_addr + i + 4 + offset * 2
                
                if cond == 0:  # BEQ
                    if base_addr + i not in results:
                        results[base_addr + i] = []
                    results[base_addr + i].append({
                        'cmd': cmd_val,
                        'target': target,
                        'cond': 'EQ',
                        'addr': base_addr + i
                    })
                elif cond == 1:  # BNE
                    pass  # skip BNE chains
        
        # Also look for MOVS followed by CMP 
        # (function arg prep: movs r0, #cmd → bl handler)
        # Actually this is the CALLER pattern, not dispatch
        
        i += 2
    return results

def find_bl_callers(code, base_addr, target_func):
    """Find all BL instructions that call a specific function."""
    callers = []
    i = 0
    while i < len(code) - 4:
        # BL is a 32-bit Thumb2 instruction
        # First halfword: 0xF000-0xF7FF (BL) or 0xF800-0xFFFF (BL with prediction)
        hw0 = code[i] | (code[i+1] << 8)
        if (hw0 & 0xF800) == 0xF000:
            hw1 = code[i+2] | (code[i+3] << 8)
            # Check if this is BL (bit 14 of hw1 = 1 for BL, 0 for BLX)
            if hw1 & 0x7000 == 0x3000 or hw1 & 0x7000 == 0x2000:  # Could be BL or B.W
                # Calculate target
                S = (hw0 >> 10) & 1
                J1 = (hw1 >> 13) & 1
                J2 = (hw1 >> 11) & 1
                imm10 = hw0 & 0x3FF
                imm11 = hw1 & 0x7FF
                
                # For BL: I1 = NOT(J1 XOR S), I2 = NOT(J2 XOR S)
                I1 = 1 - (J1 ^ S)
                I2 = 1 - (J2 ^ S)
                
                offset = (S << 24) | (I1 << 23) | (I2 << 22) | (imm10 << 12) | (imm11 << 1)
                if S:
                    offset -= 0x2000000  # sign extend 25-bit
                
                tgt = base_addr + i + 4 + offset
                if hw1 & 0x7000 == 0x3000:  # B.W (unconditional branch)
                    pass
                else:  # BL
                    if abs(tgt - target_func) < 4:
                        callers.append((base_addr + i, tgt))
        i += 2
    return callers

# Find all switch-case dispatch tables
print("=" * 70)
print("BLE COMMAND DISPATCH TABLE ANALYSIS")
print("=" * 70)

# Strategy 1: Find functions that check multiple command bytes
# Look for clusters of CMP/BEQ patterns in close proximity
print("\n[1] Finding CMP/BEQ command dispatch patterns...")

all_dispatch = []
for start, end, name in CODE_REGIONS:
    code = fw[start:end]
    results = find_switch_table(code, start)
    # Cluster results that are within 32 bytes of each other (same dispatch function)
    sorted_addrs = sorted(results.keys())
    
    clusters = []
    current_cluster = []
    for addr in sorted_addrs:
        if not current_cluster:
            current_cluster = [addr]
        elif addr - current_cluster[-1] < 64:
            current_cluster.append(addr)
        else:
            if len(current_cluster) >= 2:  # Need at least 2 cmds
                clusters.append(current_cluster)
            current_cluster = [addr]
    if len(current_cluster) >= 2:
        clusters.append(current_cluster)
    
    for cluster in clusters:
        entries = []
        for addr in cluster:
            for entry in results[addr]:
                entries.append(entry)
        if len(entries) >= 2:
            all_dispatch.append((cluster[0], name, entries))

print(f"Found {len(all_dispatch)} dispatch clusters")

# Print clusters with known BLE commands
print("\n[2] Dispatch clusters matching known BLE commands:")
for base_addr, name, entries in sorted(all_dispatch, key=lambda x: x[0]):
    cmds = [e['cmd'] for e in entries]
    known_match = [c for c in cmds if c in KNOWN_CMDS]
    interesting = [c for c in cmds if c in [0x44, 0x45, 0x4B, 0x4C, 0x7C, 0x40, 0x41, 0x48, 0x49]]
    
    if known_match or interesting:
        print(f"\n  0x{base_addr:06x} [{name}]")
        for e in sorted(entries, key=lambda x: x['cmd']):
            marker = ""
            if e['cmd'] in KNOWN_CMDS:
                marker += " [BLE_CMD]"
            if e['cmd'] in [0x44, 0x45, 0x4B, 0x4C, 0x7C]:
                names = {0x44: "PLAY", 0x45: "PAUSE", 0x4B: "NEXT", 0x4C: "PREV", 0x7C: "PASSTHROUGH"}
                marker += f" [AVRCP_{names.get(e['cmd'],'')}]"
            print(f"    CMD 0x{e['cmd']:02x} → 0x{e['target']:06x}{marker}")

# Strategy 2: Find command dispatch specifically for AVRCP
print("\n[3] Searching for AVRCP passthrough chain...")
print("Looking for all callers of key AVRCP functions...")

key_funcs = {
    0x19096: "avrcp_core_handler",
    0x1911e: "avrcp_state_setter",
    0x2a668: "avrcp_cmd_2",
    0x2a698: "avrcp_cmd_4",
    0x2a6b0: "avrcp_cmd_3",
    0x2a1e0: "avrcp_unknown_cmd2",
    0x7021c: "avrcp_unknown_cmd4",
    0x2a6c2: "avrcp_unknown_cmd3",
}

for func_addr, func_name in key_funcs.items():
    callers = []
    for start, end, name in CODE_REGIONS:
        code = fw[start:end]
        found = find_bl_callers(code, start, func_addr)
        callers.extend(found)
    if callers:
        print(f"\n  {func_name} @ 0x{func_addr:06x}:")
        for caller_addr, tgt in callers[:10]:
            # Find which region this caller is in
            ctx_region_start = 0x2CA0
            for rs, re, _ in CODE_REGIONS:
                if rs <= caller_addr < re:
                    ctx_region_start = rs
                    break
            ctx_start = max(ctx_region_start, caller_addr - 16)
            ctx = fw[ctx_start:caller_addr - ctx_start + 8]
            print(f"    Called from 0x{caller_addr:06x}")
            for insn in md.disasm(ctx, ctx_start):
                if insn.address > caller_addr + 4: break
                print(f"      {insn.address:06x}: {insn.mnemonic} {insn.op_str}")

# Strategy 3: Look for the BLE packet handler
print("\n[4] Searching for main BLE command handler...")
# This function typically:
# 1. Takes a buffer pointer
# 2. Extracts command byte from known offset (usually byte 1 or 2)
# 3. Dispatches based on command byte

# Look for patterns: LDRB rx, [ry, #N] then CMP #many_values
print("Looking for LDRB + multiple CMP patterns (packet dispatch)...")
for start, end, name in CODE_REGIONS:
    code = fw[start:end]
    # Find LDRB followed by many CMP/BEQ
    i = 0
    while i < len(code) - 20:
        # LDRB Rt, [Rn, #imm5] in 16-bit Thumb: 0x7C00-0x7FFF
        if (code[i] & 0xFC) == 0x78:  # LDRB with imm5
            ldrb_target_reg = code[i] & 0x07  # Rt
            ldrb_base_reg = (code[i] >> 3) & 0x07  # Rn
            offset5 = (code[i+1] >> 6) & 0x1F  # imm5
            
            # How many CMP/BEQ follow within next 32 bytes?
            cmps = 0
            for j in range(i+2, min(i+32, len(code)-2), 2):
                if (code[j] & 0xF8) == 0x28:  # CMP Rn, #imm8
                    if (code[j] & 0x07) == ldrb_target_reg:  # same register
                        cmps += 1
                elif cmps > 0 and (code[j] & 0xF0) != 0xD0:  # not Bcc
                    break
            
            if cmps >= 3:  # At least 3 comparisons = real dispatch
                print(f"  0x{start+i:06x} [{name}]: LDRB r{ldrb_target_reg}, [r{ldrb_base_reg}, #{offset5}] + {cmps} CMPs")
                # Show the dispatch
                ctx = code[max(0,i-8):i+48]
                for insn in md.disasm(ctx, start+max(0,i-8)):
                    if insn.address > start+i+48: break
                    print(f"    {insn.address:06x}: {insn.mnemonic} {insn.op_str}")
                print()
                i += 48
                continue
        i += 2

# Strategy 4: Find urpc/protocol handler
print("\n[5] Looking for custom BLE protocol (Kadran/URPC) handler...")
# Search for strings that indicate URPC or FAL protocol handlers
protocol_strings = [
    b"urpc", b"fal", b"rpc_", b"cmd_handler", b"dispatch",
    b"process_cmd", b"handle_cmd", b"packet_handler",
    b"_cmd_", b"_handle_"
]
# These are in the all_strings.txt, let's find their locations in the firmware
for s in protocol_strings:
    idx = 0
    while True:
        i = fw.find(s, idx)
        if i < 0: break
        # Check if it's in a code section
        for start, end, name in CODE_REGIONS:
            if start <= i < end:
                print(f"  '{s.decode()}' @ 0x{i:06x} [{name}]")
                break
        idx = i + 1

# Save all findings
print("\n" + "=" * 70)
print("RESULTS SUMMARY")
print("=" * 70)
print(f"Total dispatch clusters: {len(all_dispatch)}")
print(f"Total known BLE cmds: {len(KNOWN_CMDS)}")
print("Detailed results saved to dispatch_table_analysis.txt")

results_path = os.path.join(OUT_DIR, "dispatch_table_analysis.txt")
with open(results_path, "w") as f:
    f.write("QCY Watch GTS - BLE Command Dispatch Table Analysis\n")
    f.write("=" * 60 + "\n\n")
    
    f.write("ALL DISPATCH CLUSTERS:\n")
    for base_addr, name, entries in sorted(all_dispatch, key=lambda x: x[0]):
        f.write(f"\n0x{base_addr:06x} [{name}]:\n")
        avrcp_names = {0x44: "PLAY", 0x45: "PAUSE", 0x4B: "NEXT", 0x4C: "PREV", 0x7C: "PASSTHROUGH",
                      0x40: "STOP", 0x41: "STOP", 0x48: "REWIND", 0x49: "FAST_FORWARD"}
        for e in sorted(entries, key=lambda x: x['cmd']):
            note = avrcp_names.get(e['cmd'], "")
            f.write(f"  CMD 0x{e['cmd']:02x} → 0x{e['target']:06x} {note}\n")

print(f"Saved to {results_path}")
