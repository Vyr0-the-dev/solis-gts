"""ARM Thumb2 call chain tracer using capstone for accurate BL detection."""
import struct, os
from capstone import *

FW_PATH = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware_downloaded.bin"
OUT_DIR = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\research"

with open(FW_PATH, "rb") as f:
    fw = f.read()

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
md.detail = True

CODE_REGIONS = [
    (0x002CA0, 0x096200, "App"),
    (0x0B7E00, 0x0BD600, "UTE_BLE"),
    (0x120000, 0x12BE00, "More"),
]

KEY_FUNCS = {
    0x19096: "AVRCP_core_handler",
    0x1911e: "AVRCP_state_setter",
    0x2a668: "CMD2_PLAY_PAUSE",
    0x2a698: "CMD4_PREV",
    0x2a6b0: "CMD3_NEXT",
    0x7021c: "AUDIO_INIT",
    0x6ffb8: "NEXT_SIGNAL",
    0x709ea: "AUDIO_CALL_1",
    0x70174: "AUDIO_CALL_2",
    0x2a1e0: "CMD2_PLAY_ACTION",
    0x2a6c2: "CMD3_CLEAR_FLAG",
}

def find_bl_with_capstone(code, base_addr, target):
    """Use capstone to find all BL/B.W instructions targeting a given function."""
    callers = []
    for insn in md.disasm(code, base_addr):
        if insn.mnemonic in ('bl', 'b.w', 'bl.w', 'b'):
            # Extract target address from operand
            op_str = insn.op_str
            if op_str.startswith('#0x') or op_str.startswith('0x'):
                tgt_str = op_str.replace('#', '')
                try:
                    tgt = int(tgt_str, 16)
                    if abs(tgt - target) <= 1:
                        callers.append((insn.address, tgt, insn.mnemonic))
                except:
                    pass
            # Capstone might also use e.g. "bl #0x19096"
            elif op_str.startswith('#'):
                try:
                    tgt = int(op_str[1:])
                    if abs(tgt - target) <= 1:
                        callers.append((insn.address, tgt, insn.mnemonic))
                except:
                    pass
    return callers

def find_all_bl(code, base_addr):
    """Return all BL/B.W instructions with targets."""
    calls = []
    for insn in md.disasm(code, base_addr):
        if insn.mnemonic in ('bl', 'b.w', 'bl.w', 'b'):
            op_str = insn.op_str
            tgt = None
            for prefix in ('#0x', '0x'):
                if prefix in op_str:
                    tgt_str = op_str.split(prefix)[1].split()[0]
                    try:
                        tgt = int(tgt_str, 16)
                    except:
                        pass
                    break
            if tgt:
                calls.append((insn.address, tgt, insn.mnemonic))
    return calls

# Step 1: Find callers of each key function
print("=" * 70)
print("AVRCP FUNCTION CALL CHAIN TRACE (Capstone)")
print("=" * 70)

all_callers = {}
all_caller_info = {}
for func_addr, func_name in KEY_FUNCS.items():
    func_callers = []
    for start, end, region_name in CODE_REGIONS:
        code = fw[start:end]
        found = find_bl_with_capstone(code, start, func_addr)
        for addr, tgt, mnem in found:
            func_callers.append((addr, region_name, mnem))
    all_callers[func_addr] = func_callers
    
    # Also get the context for each caller
    for addr, region, mnem in func_callers:
        for rs, re, rn in CODE_REGIONS:
            if rs <= addr < re:
                ctx = fw[addr-rs-8:addr-rs+16]
                ctx_base = addr - 8
                break
        else:
            ctx, ctx_base = b'', 0
        calls_from_here = []
        for insn in md.disasm(ctx, ctx_base):
            if insn.mnemonic in ('bl', 'b.w', 'bl.w', 'b'):
                calls_from_here.append(f"{insn.mnemonic} {insn.op_str}")
        all_caller_info[addr] = (func_addr, func_name, region, calls_from_here)

# Print call graph
print("\n[1] CALL GRAPH:")
for func_addr, func_name in sorted(KEY_FUNCS.items()):
    callers = all_callers[func_addr]
    if callers:
        print(f"\n{func_name} @ 0x{func_addr:06x}")
        print(f"  ← Called from ({len(callers)}):")
        for addr, region, mnem in sorted(callers):
            print(f"    0x{addr:06x} [{region}] ({mnem})")
            # Show disassembly around caller
            ctx = b''
            ctx_base = 0
            for rs, re, rn in CODE_REGIONS:
                if rs <= addr < re:
                    ctx = fw[max(rs, addr-4):min(re, addr+8)]
                    ctx_base = max(rs, addr-4)
                    break
            for insn in md.disasm(ctx, ctx_base):
                if insn.address >= addr + 6: break
                print(f"      {insn.address:06x}: {insn.mnemonic} {insn.op_str}")
    else:
        print(f"\n{func_name} @ 0x{func_addr:06x}")
        print(f"  ← NO DIRECT CALLERS (function pointer / tail chain)")

# Step 2: Find dispatchers (functions calling multiple AVRCP funcs)
print("\n[2] DISPATCHER FUNCTIONS:")
caller_to_funcs = {}
for func_addr, func_name in KEY_FUNCS.items():
    for addr, region, mnem in all_callers.get(func_addr, []):
        if addr not in caller_to_funcs:
            caller_to_funcs[addr] = set()
        caller_to_funcs[addr].add(func_name)

for addr, funcs in sorted(caller_to_funcs.items(), key=lambda x: -len(x[1])):
    if len(funcs) >= 2:
        # Find the containing function for this caller
        for start, end, name in CODE_REGIONS:
            if start <= addr < end:
                code = fw[start:end]
                # Find function start by looking backwards for PUSH {lr}
                func_start = addr
                for j in range(addr-start-2, 0, -2):
                    if code[j] == 0xB5 or (code[j] == 0x2D and code[j+1] == 0xE9):
                        func_start = start + j
                        break
                print(f"\n  Disp @ ~0x{func_start:06x} calls:")
                for fn in sorted(funcs):
                    print(f"    ← {fn}")
                # Show this function header
                print(f"  At 0x{addr:06x} [{name}]:")
                ctx = fw[max(start, addr-4):addr-start+16]
                for insn in md.disasm(ctx, max(start, addr-4)):
                    if insn.address > addr + 12: break
                    print(f"    {insn.address:06x}: {insn.mnemonic} {insn.op_str}")
                break

# Step 3: Build the FULL call chain by finding what calls our dispatchers
print("\n[3] TRACING UPWARD - finding what calls the dispatchers:")
dispatcher_addrs = list(caller_to_funcs.keys())
# Add key dispatchers we know about
all_targets = set(KEY_FUNCS.keys()) | set(dispatcher_addrs)

# For each dispatcher, find what calls IT
for disp_addr in dispatcher_addrs[:10]:
    callers_of_disp = []
    for start, end, name in CODE_REGIONS:
        code = fw[start:end]
        found = find_bl_with_capstone(code, start, disp_addr)
        callers_of_disp.extend(found)
    if callers_of_disp:
        print(f"\n  Dispatcher 0x{disp_addr:06x} ← called by:")
        for addr, tgt, mnem in callers_of_disp:
            print(f"    0x{addr:06x} [{mnem}]")

# Step 4: Find function pointer tables (indirect dispatch)
print("\n[4] FUNCTION POINTER TABLES (indirect dispatch candidates):")
for start, end, name in CODE_REGIONS:
    code = fw[start:end]
    cluster_addrs = []
    cluster_start = 0
    for i in range(0, len(code)-4, 4):
        val = struct.unpack('<I', code[i:i+4])[0]
        is_func_ptr = (0x2CA0 < val < 0x200000) and (val & 1)
        if is_func_ptr:
            if not cluster_addrs:
                cluster_start = start + i
            cluster_addrs.append(val)
        else:
            if len(cluster_addrs) >= 4:
                print(f"\n  Table at 0x{cluster_start:06x} [{name}] ({len(cluster_addrs)} fptrs):")
                for v in cluster_addrs[:10]:
                    fn = ""
                    for fa, fn2 in KEY_FUNCS.items():
                        if v == (fa | 1):
                            fn = f" ← {fn2}"
                            break
                    print(f"    0x{v-1:06x}{fn}")
            cluster_addrs = []
