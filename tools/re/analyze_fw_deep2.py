"""Critical animation timing code paths."""
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

FW_PATH = r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\firmware\firmware_downloaded.bin"
with open(FW_PATH, "rb") as f:
    fw = f.read()

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)

def disasm_range(start, end):
    code = fw[start:end]
    for insn in md.disasm(code, start):
        line = f"  0x{insn.address:06X}:  {insn.mnemonic:10s} {insn.op_str}"
        if "#0x" in insn.op_str or "#0x" in insn.op_str.upper():
            for part in insn.op_str.split(","):
                part = part.strip()
                if part.startswith("#0x") or part.startswith("#"):
                    try:
                        val_str = part.lstrip("#")
                        if val_str.startswith("0x"):
                            val = int(val_str, 16)
                        else:
                            val = int(val_str)
                        if 10 <= val <= 60000:
                            line += f"  ; decimal = {val}"
                    except:
                        pass
        print(line)

REGIONS = [
    (0x00AC26, 0x00AD40, "AB0C: Type 17 branch target (0xAC26 -> 0xAC72)"),
    (0x00AC72, 0x00AD60, "AB0C: Type 17 actual handler start (0xAC72)"),
    (0x01C296, 0x01C360, "Timer setup function (BL target from 0xDE92)"),
    (0x00DE80, 0x00DEA0, "DE00: Type 17 timer call context"),
    (0x006068, 0x0060C0, "6014: Type 17 handler (0x607c target)"),
    (0x006040, 0x0060A0, "6014: Type 14/16 handler region"),
    (0x00AE6C, 0x00AF10, "Type 0xE handler (called from 0x603E)"),
    (0x00F06A, 0x00F120, "BLE Type17 data processor (BL from 0xF718)"),
    (0x0062106, 0x0062180, "AB0C: Type 4 handler (via ABBC)"),
    (0x0062146, 0x0062180, "AB0C: Type 5 handler (via ABD4)"),
]

for start, end, name in REGIONS:
    print(f"\n{'='*80}")
    print(f"  {name}")
    print(f"  0x{start:06X} - 0x{end:06X}")
    print(f"{'='*80}")
    disasm_range(start, end)
