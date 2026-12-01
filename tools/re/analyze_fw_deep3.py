"""Check Type 17 render function at 0x621DC and surrounding GUI code."""
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

FW_PATH = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware\firmware_downloaded.bin"
with open(FW_PATH, "rb") as f:
    fw = f.read()

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)

def disasm_with_notes(start, max_bytes=400):
    code = fw[start:start+max_bytes]
    lines = []
    for insn in md.disasm(code, start):
        note = ""
        o = insn.op_str.lower()
        # Mark timing-related constants
        if "#0x1f4" in o or "#500" in o:
            note = "  [500 MS]"
        if "#0x3e8" in o or "#1000" in o:
            note = "  [1000 MS]"
        if "#0x7530" in o or "#30000" in o:
            note = "  [30000]"
        if "#0xe" in o and (insn.mnemonic.startswith("ldr") or insn.mnemonic.startswith("str")):
            if insn.mnemonic.startswith("ldrh") or insn.mnemonic.startswith("strh"):
                note = "  [OFFSET 14 halfword - animation_time?]"
        if insn.mnemonic == "bl":
            target = int(o.lstrip("#"), 16) if o.startswith("#0x") else None
            if target and 0 < target < 0x170000:
                note = f"  CALL 0x{target:06X}"
        lines.append(f"  0x{insn.address:06X}: {insn.mnemonic:10s} {insn.op_str}{note}")
        if insn.mnemonic == "pop" and "pc" in insn.op_str:
            break
    return lines

TARGETS = [
    (0x0621DC, "Type 17 render handler (from AC84)"),
    (0x06220A, "Type 18? render handler (from AC9A)"),
    (0x062240, "Type 20? render handler (from ACB0)"),
    (0x062286, "Type 0 render handler (from AC0C)"),
    (0x06230C, "Branch target from AC04"),
    (0x062340, "Branch target from AC38"),
    (0x06237A, "Branch target from AC4E"),
]

for addr, desc in TARGETS:
    print(f"\n{'='*70}")
    print(f"0x{addr:06X} - {desc}")
    print(f"{'='*70}")
    for line in disasm_with_notes(addr):
        print(line)
