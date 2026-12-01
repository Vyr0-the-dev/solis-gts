#!/usr/bin/env python
"""pyghidra script: search firmware for animation-related code."""

import sys
import os

# GHIDRA_INSTALL_DIR must be set
from pyghidra.script import GhidraScript

@GhidraScript
def search_firmware(script):
    from ghidra.program.model.address import AddressSet
    from ghidra.util.task import ConsoleTaskMonitor
    
    monitor = ConsoleTaskMonitor()
    prog = script.getCurrentProgram()
    
    print(f"Program: {prog.getName()}")
    print(f"  Language: {prog.getLanguageID()}")
    
    listing = prog.getListing()
    fman = prog.getFunctionManager()
    
    funcs = list(fman.getFunctions(True))
    print(f"  Total functions: {len(funcs)}")
    
    # Count functions per section
    print("\n=== FUNCTIONS BY SECTION ===")
    sections = [
        ("ARM Thumb", 0x002CA0, 0x036000),
        ("App Main", 0x036000, 0x096200),
        ("Graphics/GUI", 0x0C2200, 0x116000),
        ("More Code", 0x120000, 0x12BE00),
    ]
    addr_factory = prog.getAddressFactory()
    default_space = addr_factory.getDefaultAddressSpace()
    
    for name, s, e in sections:
        sa = default_space.getAddress(s)
        ea = default_space.getAddress(e)
        try:
            aset = AddressSet(sa, ea)
            cnt = sum(1 for _ in fman.getFunctions(aset, True))
            print(f"  {name} ({hex(s)}-{hex(e)}): {cnt} functions")
        except Exception as x:
            print(f"  {name}: error: {x}")
    
    # Search for 0x0011 (Type 17 constant in LE) in GUI section
    print("\n=== SEARCHING 0x0011 (Type 17) IN GUI SECTION ===")
    gs = default_space.getAddress(0x0C2200)
    ge = default_space.getAddress(0x116000)
    gui_set = AddressSet(gs, ge)
    mem = prog.getMemory()
    addr = gs
    count = 0
    while addr < ge:
        try:
            found = mem.findBytes(addr, ge, 0x11, 0x00)
            if found is None:
                break
            func = fman.getFunctionContaining(found)
            if func:
                print(f"  {found}: inside {func.getName()} @ {func.getBody().getMinAddress()}")
                count += 1
            addr = found.add(2)
        except:
            addr = addr.add(1)
    print(f"  Total in functions: {count}")
    
    # Search for 0x0015 (Type 21 / Type 15)
    print("\n=== SEARCHING 0x0015 (Type 21) IN GUI SECTION ===")
    addr = gs
    count = 0
    while addr < ge:
        try:
            found = mem.findBytes(addr, ge, 0x15, 0x00)
            if found is None:
                break
            func = fman.getFunctionContaining(found)
            if func:
                print(f"  {found}: inside {func.getName()} @ {func.getBody().getMinAddress()}")
                count += 1
            addr = found.add(2)
        except:
            addr = addr.add(1)
    print(f"  Total in functions: {count}")
    
    # Look for big switch statements (dispatch based on type field)
    print("\n=== FUNCTIONS WITH MANY EQUALITY CHECKS (potential type dispatch) ===")
    from ghidra.app.decompiler import DecompInterface
    decomp = DecompInterface()
    decomp.openProgram(prog)
    
    # Try decompiling first few functions in GUI section
    count = 0
    for func in fman.getFunctions(gui_set, True):
        if count >= 5:
            break
        name = func.getName()
        if name.startswith("FUN_"):
            res = decomp.decompileFunction(func, 10, monitor)
            if res and res.getHighFunction():
                body = res.getDecompiledFunction().getC()
                # Look for switch or many if/else
                if "case " in body:
                    print(f"\n  {func.getName()} @ {func.getBody().getMinAddress()} has switch!")
                    lines = body.split('\n')
                    for line in lines[:30]:
                        if any(x in line for x in ['case 0x', 'Type']):
                            print(f"    {line.strip()}")
                    count += 1

if __name__ == "__main__":
    search_firmware()
