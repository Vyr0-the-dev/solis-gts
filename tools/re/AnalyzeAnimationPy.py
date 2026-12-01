# Jython GhidraScript - analyze App Main and More Code for animation code
# @category: Analysis
from ghidra.program.model.address import AddressSet
from ghidra.util.task import ConsoleTaskMonitor
from ghidra.app.decompiler import DecompInterface

monitor = ConsoleTaskMonitor()
prog = getCurrentProgram()
addr_factory = prog.getAddressFactory()
default_space = addr_factory.getDefaultAddressSpace()
fman = prog.getFunctionManager()
mem = prog.getMemory()

print "=" * 60
print "ANALYZING APP MAIN AND MORE CODE SECTIONS"
print "=" * 60
print "Program: " + prog.getName()

# Analyze sections
sections = [
    ("ARM Thumb", 0x002CA0, 0x036000),
    ("App Main", 0x036000, 0x096200),
    ("Graphics+GUI", 0x0C2200, 0x116000),
    ("More Code", 0x120000, 0x12BE00),
]

print "\n=== FUNCTION COUNTS ==="
for name, s, e in sections:
    sa = default_space.getAddress(s)
    ea = default_space.getAddress(e)
    aset = AddressSet(sa, ea)
    cnt = 0
    for _ in fman.getFunctions(aset, True):
        cnt += 1
    print "  %s (0x%x-0x%x): %d functions" % (name, s, e, cnt)

# === SEARCH 1: Find Type 17 reference functions in App Main ===
print "\n=== FUNCTIONS REFERENCING TYPE 17 (0x0011) IN APP MAIN ==="
app_main_start = default_space.getAddress(0x036000)
app_main_end = default_space.getAddress(0x096200)
app_main_set = AddressSet(app_main_start, app_main_end)

type17_funcs = {}
addr = app_main_start
while addr < app_main_end:
    try:
        v = mem.getInt(addr)
        if v == 0x00000011:
            func = fman.getFunctionContaining(addr)
            if func:
                key = func.getName()
                if key not in type17_funcs:
                    type17_funcs[key] = []
                type17_funcs[key].append(str(addr))
        addr = addr.add(1)
    except:
        addr = addr.add(1)

print "  Found %d functions referencing Type 17:" % len(type17_funcs)
for fname in sorted(type17_funcs.keys())[:30]:
    refs = type17_funcs[fname]
    print "    %s (%d references)" % (fname, len(refs))

# === SEARCH 2: Find functions referencing multiple type constants ===
print "\n=== FUNCTIONS REFERENCING MULTIPLE TYPE CONSTANTS ==="
type_constants = {
    0x0004: "Type4", 0x0005: "Type5", 0x000A: "Type10",
    0x000F: "Type15", 0x0011: "Type17", 0x001F: "Type31", 0x0031: "Type49"
}

func_types = {}
for type_val, type_name in type_constants.items():
    addr = app_main_start
    while addr < app_main_end:
        try:
            v = mem.getInt(addr)
            if v == type_val:
                func = fman.getFunctionContaining(addr)
                if func:
                    key = func.getName()
                    if key not in func_types:
                        func_types[key] = {"addr": func.getBody().getMinAddress(), "types": set()}
                    func_types[key]["types"].add(type_name)
            addr = addr.add(1)
        except:
            addr = addr.add(1)

multi_funcs = [(fname, info) for fname, info in func_types.items() if len(info["types"]) >= 3]
multi_funcs.sort(key=lambda x: -len(x[1]["types"]))

print "  Found %d functions referencing 3+ type constants:" % len(multi_funcs)
for fname, info in multi_funcs[:15]:
    print "    %s @ %s: %s" % (fname, str(info["addr"]), ", ".join(sorted(info["types"])))

# === SEARCH 3: Find animation-related constants in App Main ===
print "\n=== ANIMATION TIMING CONSTANTS IN FUNCTIONS ==="
time_constants = [10, 20, 30, 50, 100, 150, 200, 250, 300, 500, 1000]
from ghidra.program.model.scalar import Scalar

# Search by disassembling and looking for MOV/MVN with time values
# Just search byte patterns
for tval in time_constants:
    addr = app_main_start
    count = 0
    while addr < app_main_end:
        try:
            v = mem.getShort(addr) & 0xFFFF
            if v == tval:
                func = fman.getFunctionContaining(addr)
                if func:
                    count += 1
                addr = addr.add(2)
            else:
                addr = addr.add(1)
        except:
            addr = addr.add(1)
    if count > 0:
        print "  %dms: %d occurrences in functions" % (tval, count)

# === SEARCH 4: Decompile multi-type functions ===
print "\n=== DECOMPILING TOP MULTI-TYPE FUNCTION ==="
decomp = DecompInterface()
decomp.openProgram(prog)

if multi_funcs:
    best_name, best_info = multi_funcs[0]
    func = fman.getFunctionContaining(best_info["addr"])
    if func:
        print "\n  Function: %s @ %s" % (best_name, str(best_info["addr"]))
        print "  Types: %s" % ", ".join(sorted(best_info["types"]))
        res = decomp.decompileFunction(func, 30, monitor)
        if res and res.getHighFunction():
            body = res.getDecompiledFunction().getC()
            lines = body.split("\n")
            for line in lines[:80]:
                s = line.strip()
                if s:
                    print "    " + s

# Also try to find the function at the start of the More Code section
print "\n=== DECOMPILING FIRST FUNCTION IN MORE CODE ==="
mc_start = default_space.getAddress(0x120000)
mc_end = default_space.getAddress(0x12BE00)
mc_set = AddressSet(mc_start, mc_end)
mc_funcs = []
for func in fman.getFunctions(mc_set, True):
    mc_funcs.append((func.getBody().getNumAddresses(), func))
mc_funcs.sort(key=lambda x: -x[0])

for size, func in mc_funcs[:3]:
    print "\n  %s @ %s (%d addresses)" % (func.getName(), str(func.getBody().getMinAddress()), size)
    res = decomp.decompileFunction(func, 30, monitor)
    if res and res.getHighFunction():
        body = res.getDecompiledFunction().getC()
        lines = body.split("\n")
        for line in lines[:50]:
            s = line.strip()
            if s:
                print "    " + s

print "\nDone."
