#!/usr/bin/env python
"""Standalone pyghidra script to search firmware for animation-related code.

Usage:
    $env:GHIDRA_INSTALL_DIR="C:\Ghidra\ghidra_12.1.2_PUBLIC"
    $env:JAVA_HOME="C:\Program Files\Eclipse Adoptium\jdk-17.0.17.10-hotspot"
    pyghidra ghidra_search_v2.py
"""

import pyghidra
pyghidra.start()
pyghidra.analyze()

from ghidra.program.model.address import AddressSet
from ghidra.util.task import ConsoleTaskMonitor
from ghidra.app.decompiler import DecompInterface
from ghidra.program.util import ProgramMemoryUtil

monitor = ConsoleTaskMonitor()

pj = pyghidra.open_project(
    r"C:\Users\feaz\AppData\Local\Temp\ghidra_proj",
    "FW"
)

for prog_info in pj.getProjectData().getRootFolder().getFiles():
    domain_obj = pj.getProjectData().getRootFolder().getFile(
        prog_info.getName()
    ).getDomainObject(monitor, True, False, None)
    
    try:
        prog = domain_obj
        print(f"Program: {prog.getName()}")
        print(f"  Language: {prog.getLanguageID()}")
        
        addr_factory = prog.getAddressFactory()
        default_space = addr_factory.getDefaultAddressSpace()
        fman = prog.getFunctionManager()
        
        funcs = list(fman.getFunctions(True))
        print(f"  Total functions: {len(funcs)}")
        
        # Count per section
        sections = [
            ("ARM Thumb", 0x002CA0, 0x036000),
            ("App Main", 0x036000, 0x096200),
            ("Data/Patch", 0x096200, 0x0B7E00),
            ("UTE+BLE", 0x0B7E00, 0x0BD600),
            ("Graphics/GUI", 0x0C2200, 0x116000),
            ("More Code", 0x120000, 0x12BE00),
        ]
        for name, s, e in sections:
            sa = default_space.getAddress(s)
            ea = default_space.getAddress(e)
            aset = AddressSet(sa, ea)
            cnt = sum(1 for _ in fman.getFunctions(aset, True))
            print(f"  {name} ({hex(s)}-{hex(e)}): {cnt} functions")
        
        # Search for byte patterns in GUI section
        mem = prog.getMemory()
        gs = default_space.getAddress(0x0C2200)
        ge = default_space.getAddress(0x116000)
        
        patterns = [
            ("Type 17 (0x0011)", [0x11, 0x00]),
            ("Type 15 (0x000F)", [0x0F, 0x00]),
            ("Type 4 (0x0004)", [0x04, 0x00]),
            ("Type 5 (0x0005)", [0x05, 0x00]),
            ("Type 31 (0x001F)", [0x1F, 0x00]),
            ("Type 49 (0x0031)", [0x31, 0x00]),
            ("Type 10 (0x000A)", [0x0A, 0x00]),
            ("Type 12 (0x000C)", [0x0C, 0x00]),
            ("Type 13 (0x000D)", [0x0D, 0x00]),
        ]
        
        print("\n=== TYPE CONSTANT SEARCH IN GUI SECTION ===")
        func_type_refs = {}
        
        for pname, pbytes in patterns:
            addr = gs
            func_count = 0
            total_occurrences = 0
            while addr < ge:
                try:
                    match = all(mem.getByte(addr.add(i)) == b for i, b in enumerate(pbytes))
                    if match:
                        total_occurrences += 1
                        func = fman.getFunctionContaining(addr)
                        if func:
                            func_count += 1
                            key = func.getName()
                            if key not in func_type_refs:
                                func_type_refs[key] = {"addr": func.getBody().getMinAddress(), "types": set()}
                            func_type_refs[key]["types"].add(pname)
                        addr = addr.add(len(pbytes))
                    else:
                        addr = addr.add(1)
                except:
                    addr = addr.add(1)
            print(f"  {pname}: {total_occurrences} total, {func_count} in functions")
        
        # Show functions referencing multiple type constants
        print("\n=== FUNCTIONS REFERENCING MULTIPLE WATCHFACE TYPES ===")
        decomp = DecompInterface()
        decomp.openProgram(prog)
        
        for fname, info in sorted(func_type_refs.items(), key=lambda x: -len(x[1]["types"])):
            if len(info["types"]) >= 3:
                print(f"\n  {fname} @ {info['addr']}:")
                print(f"    Types: {', '.join(sorted(info['types']))}")
                
                func_obj = fman.getFunctionContaining(info["addr"])
                if func_obj:
                    res = decomp.decompileFunction(func_obj, 10, monitor)
                    if res and res.getHighFunction():
                        body = res.getDecompiledFunction().getC()
                        # Print first 40 lines with type references
                        lines = body.split('\n')
                        for line in lines[:60]:
                            s = line.strip()
                            if s and any(t in s for t in ['case ', '0x', 'type', 'if (']):
                                print(f"    {s[:150]}")
        
        # Search for animation_time related constants
        print("\n=== SEARCHING ANIMATION TIME CONSTANTS ===")
        time_constants = [
            ("50ms", 50),
            ("100ms", 100),
            ("200ms", 200),
            ("500ms", 500),
            ("1000ms", 1000),
            ("20ms", 20),
            ("10ms", 10),
        ]
        for tname, tval in time_constants:
            addr = gs
            count = 0
            tbytes = [tval & 0xFF, (tval >> 8) & 0xFF]
            while addr < ge:
                try:
                    match = all(mem.getByte(addr.add(i)) == b for i, b in enumerate(tbytes))
                    if match:
                        func = fman.getFunctionContaining(addr)
                        if func:
                            count += 1
                        addr = addr.add(2)
                    else:
                        addr = addr.add(1)
                except:
                    addr = addr.add(1)
            print(f"  {tname} ({hex(tval)}): {count} in functions")
        
        # Try to find the watchface parsing/dispatch function
        print("\n=== DECOMPILING LARGEST FUNCTIONS IN GUI SECTION ===")
        gui_funcs = []
        for func in fman.getFunctions(AddressSet(gs, ge), True):
            size = func.getBody().getNumAddresses()
            gui_funcs.append((size, func))
        
        gui_funcs.sort(key=lambda x: -x[0])
        
        decomp = DecompInterface()
        decomp.openProgram(prog)
        
        for size, func in gui_funcs[:5]:
            res = decomp.decompileFunction(func, 10, monitor)
            if res and res.getHighFunction():
                body = res.getDecompiledFunction().getC()
                # Show first 30 lines
                print(f"\n  {func.getName()} @ {func.getBody().getMinAddress()} ({size} addresses):")
                lines = body.split('\n')
                for line in lines[:30]:
                    if line.strip():
                        print(f"    {line.strip()[:200]}")
        
    finally:
        domain_obj.release(monitor)

pj.close()
print("\nDone.")
