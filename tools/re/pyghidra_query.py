#!/usr/bin/env python3
"""Use pyghidra to open existing project and search for animation code."""
import os, sys

os.environ["GHIDRA_INSTALL_DIR"] = r"C:\Ghidra\ghidra_12.1.2_PUBLIC"
os.environ["JAVA_HOME"] = r"C:\Program Files\Eclipse Adoptium\jdk-17.0.17.10-hotspot"

# Use pyghidra's launcher to start Ghidra within this process
from pyghidra.launcher import HeadlessPyGhidraLauncher

launcher = HeadlessPyGhidraLauncher()
launcher.register_package()

# Now import Ghidra classes
from ghidra.program.model.address import AddressSet
from ghidra.util.task import ConsoleTaskMonitor
from ghidra.app.decompiler import DecompInterface

pj = launcher.open_project(
    r"C:\Users\feaz\AppData\Local\Temp\ghidra_proj",
    "FW"
)

monitor = ConsoleTaskMonitor()

# Iterate over programs in the project
from ghidra.framework.model import ProjectData

root = pj.getProjectData().getRootFolder()
for file in root.getFiles():
    print(f"File: {file.getName()}")
    
# Get the actual program folder
from ghidra.framework.data import DomainFile
from ghidra.program.database import ProgramDB

for domain_file in root.getFiles():
    if domain_file.getName() == "firmware_downloaded.bin":
        prog = domain_file.getDomainObject(monitor, True, False, True)
        break
else:
    print("ERROR: firmware_downloaded.bin not found in project")
    sys.exit(1)

print(f"Program: {prog.getName()}")
print(f"Language: {prog.getLanguageID()}")

addr_factory = prog.getAddressFactory()
default_space = addr_factory.getDefaultAddressSpace()
fman = prog.getFunctionManager()
listing = prog.getListing()

# Find the dispatch table in the GUI section
print("\n=== DISPATCH TABLE AT 0x0C3D80 ===")
mem = prog.getMemory()

# Read the table and identify adjacent entries
table_start = default_space.getAddress(0x0C3D80)
# Read 256 bytes to see more entries
data = bytearray()
for i in range(256):
    data.append(mem.getByte(table_start.add(i)))

# Parse 16-byte entries
print("Entries (16 bytes each):")
for i in range(0, 256, 16):
    entry = data[i:i+16]
    if entry[0] == 0 and entry[1] == 0:
        continue  # Skip zero entries
    size = int.from_bytes(entry[0:4], 'little')
    val2 = int.from_bytes(entry[4:8], 'little')
    type_id = int.from_bytes(entry[8:12], 'little')
    idx = int.from_bytes(entry[12:16], 'little')
    
    # Resolve the reference
    addr = default_space.getAddress(val2 & ~1)
    func = fman.getFunctionContaining(addr)
    func_name = func.getName() if func else f"(no func at 0x{val2:08x})"
    
    print(f"  [{i//16:2d}] size={size:3d} ref=0x{val2:08x} type=0x{type_id:04x} idx={idx:2d} -> {func_name}")

# Try to decompile functions that handle Type 17
# Find Type 17 handler functions by cross-reference
print("\n=== SEARCHING FOR TYPE 17 HANDLER FUNCTIONS ===")
# Search for 0x0011 as a 32-bit value in GUI section
gs = default_space.getAddress(0x0C2200)
ge = default_space.getAddress(0x116000)

# Find functions containing 0x00000011 (Type 17 as 32-bit LE)
type17_funcs = set()
try:
    addr = gs
    while addr < ge:
        b = mem.getByte(addr)
        b2 = mem.getByte(addr.add(1))
        b3 = mem.getByte(addr.add(2))
        b4 = mem.getByte(addr.add(3))
        if b == 0x11 and b2 == 0x00 and b3 == 0x00 and b4 == 0x00:
            func = fman.getFunctionContaining(addr)
            if func:
                type17_funcs.add((func.getBody().getMinAddress(), func.getName()))
            addr = addr.add(4)
        else:
            addr = addr.add(1)
except Exception as e:
    print(f"  Error: {e}")

print(f"  Functions referencing Type 17 as 32-bit value: {len(type17_funcs)}")
for faddr, fname in sorted(type17_funcs)[:10]:
    print(f"    {fname} @ {faddr}")

# Now decompile the first few to find animation timing logic
print("\n=== DECOMPILING TYPE 17 HANDLERS ===")
decomp = DecompInterface()
decomp.openProgram(prog)

for faddr, fname in sorted(type17_funcs)[:5]:
    func = fman.getFunctionContaining(faddr)
    if not func:
        continue
    res = decomp.decompileFunction(func, 15, monitor)
    if res and res.getHighFunction():
        body = res.getDecompiledFunction().getC()
        lines = body.split('\n')
        print(f"\n  {fname} @ {faddr}:")
        for line in lines[:40]:
            if line.strip():
                print(f"    {line}")

# Search for animation_time field reads (offset 10 = 0x0A)
print("\n=== SEARCHING FOR OFFSET 0x0A (animation_time field) ===")
# Search for LDRH with offset 10 in the GUI section
# ARM Thumb LDRH Rd, [Rn, #imm5] = 0x8800 | (Rm << 3) | (imm5 << 6) | Rd
# offset 10 = 0b01010, so imm5 = 01010 = 0x0A
# LDRH Rt, [Rn, #10] encoding: 0x89 | (Rt << 8) | ...

# Look for byte 0x8A near the dispatch table area
addr = gs
found_offsets = []
while addr < ge:
    try:
        b = mem.getByte(addr)
        if b == 0x8A:  # Upper byte of LDRH encoding
            b2 = mem.getByte(addr.add(1))
            if (b2 & 0x07) in range(8):  # Valid LDRH encoding
                # Check if we're in a function
                func = fman.getFunctionContaining(addr)
                if func and func not in found_offsets:
                    print(f"  LDRH #10 at {addr} in {func.getName()} @ {func.getBody().getMinAddress()}")
                    found_offsets.append(func)
        addr = addr.add(1)
    except:
        addr = addr.add(1)

prog.release(monitor)
pj.close()
print("\nDone.")
