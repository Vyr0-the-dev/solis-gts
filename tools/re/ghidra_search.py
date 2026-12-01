#!/usr/bin/env python
# Ghidra Jython script
# Run with: analyzeHeadless ... -postScript ghidra_search.py

import sys

from ghidra.program.model.address import AddressSet
from ghidra.util.task import ConsoleTaskMonitor
from ghidra.app.decompiler import DecompInterface

monitor = ConsoleTaskMonitor()
prog = getCurrentProgram()
addr_factory = prog.getAddressFactory()
default_space = addr_factory.getDefaultAddressSpace()
listing = prog.getListing()
fman = prog.getFunctionManager()

print("Program: {}".format(prog.getName()))
print("  Language: {}".format(prog.getLanguageID()))

funcs = list(fman.getFunctions(True))
print("  Total functions: {}".format(len(funcs)))

# Count functions per section
sections = [
    ("ARM Thumb", 0x002CA0, 0x036000),
    ("App Main", 0x036000, 0x096200),
    ("Graphics/GUI", 0x0C2200, 0x116000),
    ("More Code", 0x120000, 0x12BE00),
]

for name, s, e in sections:
    sa = default_space.getAddress(s)
    ea = default_space.getAddress(e)
    aset = AddressSet(sa, ea)
    cnt = 0
    for _ in fman.getFunctions(aset, True):
        cnt += 1
    print("  {} ({:#x}-{:#x}): {} functions".format(name, s, e, cnt))

# Search for 0x0011 (Type 17) in GUI section
print("\n=== SEARCHING 0x0011 (Type 17) IN GRAPHICS/GUI SECTION ===")
gs = default_space.getAddress(0x0C2200)
ge = default_space.getAddress(0x116000)
gui_set = AddressSet(gs, ge)
mem = prog.getMemory()

addr = gs
count = 0
while addr < ge:
    try:
        b = mem.getByte(addr)
        b2 = mem.getByte(addr.add(1))
        if b == 0x11 and b2 == 0x00:
            func = fman.getFunctionContaining(addr)
            if func:
                func_addr = func.getBody().getMinAddress()
                print("  {}: inside {} @ {}".format(addr, func.getName(), func_addr))
                count += 1
            addr = addr.add(2)
        else:
            addr = addr.add(1)
    except:
        addr = addr.add(1)

print("  Total: {}".format(count))

# Try to find frame-timing constants
print("\n=== SEARCHING FOR FRAME-TIMING CONSTANTS ===")
constants = [
    ("Type 15 (0x000F)", [0x0F, 0x00]),
    ("Type 17 (0x0011)", [0x11, 0x00]),
    ("Type 31 (0x001F)", [0x1F, 0x00]),
    ("Type 49 (0x0031)", [0x31, 0x00]),
    ("Type 4 (0x0004)", [0x04, 0x00]),
    ("Type 5 (0x0005)", [0x05, 0x00]),
    ("100ms (0x0064)", [0x64, 0x00]),
    ("200ms (0x00C8)", [0xC8, 0x00]),
    ("500ms (0x01F4)", [0xF4, 0x01]),
    ("1000ms (0x03E8)", [0xE8, 0x03]),
    ("50ms (0x0032)", [0x32, 0x00]),
    ("20ms (0x0014)", [0x14, 0x00]),
]

for name, pattern in constants:
    addr = default_space.getAddress(0x0C2200)
    end = default_space.getAddress(0x116000)
    func_count = 0
    while addr < end:
        try:
            match = True
            for i, pbyte in enumerate(pattern):
                if mem.getByte(addr.add(i)) != pbyte:
                    match = False
                    break
            if match:
                func = fman.getFunctionContaining(addr)
                if func:
                    func_count += 1
                addr = addr.add(len(pattern))
            else:
                addr = addr.add(1)
        except:
            addr = addr.add(1)
    print("  {}: {} occurrences in functions".format(name, func_count))

# Try to decompile potential watchface parsing functions
print("\n=== DECOMPILING FUNCTIONS WITH SWITCH/COMPARE PATTERNS ===")
decomp = DecompInterface()
decomp.openProgram(prog)

# Search for functions that have multiple of our constants
# (potential type dispatch for watchface entries)
func_types = {}
for name, pattern in constants[:6]:  # Just type constants
    addr = default_space.getAddress(0x0C2200)
    end = default_space.getAddress(0x116000)
    while addr < end:
        try:
            match = True
            for i, pbyte in enumerate(pattern):
                if mem.getByte(addr.add(i)) != pbyte:
                    match = False
                    break
            if match:
                func = fman.getFunctionContaining(addr)
                if func:
                    key = func.getName()
                    if key not in func_types:
                        func_types[key] = {"addr": func.getBody().getMinAddress(), "types": set()}
                    func_types[key]["types"].add(name)
                addr = addr.add(len(pattern))
            else:
                addr = addr.add(1)
        except:
            addr = addr.add(1)

# Show functions that reference multiple type constants
print("Functions referencing multiple watchface types:")
for fname, info in sorted(func_types.items(), key=lambda x: -len(x[1]["types"])):
    if len(info["types"]) >= 3:
        print("\n  {} @ {}:".format(fname, info["addr"]))
        print("    Types: {}".format(", ".join(sorted(info["types"]))))
        res = decomp.decompileFunction(fman.getFunctionContaining(info["addr"]), 30, monitor)
        if res and res.getHighFunction():
            body = res.getDecompiledFunction().getC()
            lines = body.split('\n')
            for line in lines[:50]:
                striped = line.strip()
                if striped:
                    print("    " + striped)
        print("")

print("\nDone.")
