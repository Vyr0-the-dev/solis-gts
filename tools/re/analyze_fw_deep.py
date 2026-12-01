"""Deep dive into top Type 17 handler candidates."""
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

FW_PATH = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware\firmware_downloaded.bin"
with open(FW_PATH, "rb") as f:
    fw = f.read()

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)

def disasm_func(addr, max_bytes=1024, max_insns=150):
    """Disassemble a function starting at addr."""
    code = fw[addr:addr+max_bytes]
    insns = []
    for insn in md.disasm(code, addr):
        insns.append(insn)
        if len(insns) >= max_insns:
            break
        if (insn.mnemonic == "pop" and "pc" in insn.op_str) or insn.mnemonic == "bx":
            break
    return insns

CANDIDATES = [
    (0x00D7E6, 626, "Type17 + offset-14 load"),
    (0x00AB0C, 732, "Type17 + #0x32 (50)"),  
    (0x005580, 188, "Type17 cmp r0,#0x11"),
    (0x006014,  48, "Type17 cmp r4,#0x11"),
    (0x00de00, 788, "Type17 cmp r6,#0x11"),
    (0x00f688, 178, "Type17 cmp r0,#0x11"),
    (0x0182c4, 260, "Type17 cmp r4,#0x11"),
]

for addr, size, desc in CANDIDATES:
    print(f"\n{'='*80}")
    print(f"FUNCTION 0x{addr:06X} ({size}B) — {desc}")
    print(f"{'='*80}")
    insns = disasm_func(addr, max_bytes=size+50, max_insns=120)
    for insn in insns:
        line = f"  0x{insn.address:06X}:  {insn.mnemonic:8s} {insn.op_str}"
        print(line)
