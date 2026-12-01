# Ghidra Python script - runs inside Ghidra JVM
from ghidra.program.model.address import AddressSet
from ghidra.util.task import ConsoleTaskMonitor
from ghidra.app.decompiler import DecompInterface

monitor = ConsoleTaskMonitor()
prog = getCurrentProgram()

print("Program: " + prog.getName())
print("Language: " + str(prog.getLanguageID()))
print("Min: " + str(prog.getMinAddress()))
print("Max: " + str(prog.getMaxAddress()))

fman = prog.getFunctionManager()
addr_factory = prog.getAddressFactory()
default_space = addr_factory.getDefaultAddressSpace()
mem = prog.getMemory()

# Count total functions
total = 0
for _ in fman.getFunctions(True):
    total += 1
print("Total functions: " + str(total))

# List some functions in the GUI section
gs = default_space.getAddress(0x0C2200)
ge = default_space.getAddress(0x116000)
print("\nGUI section: " + str(gs) + " - " + str(ge))

gui_set = AddressSet(gs, ge)
gui_funcs = []
for func in fman.getFunctions(gui_set, True):
    name = func.getName()
    size = func.getBody().getNumAddresses()
    gui_funcs.append((size, func.getBody().getMinAddress(), name))

gui_funcs.sort(key=lambda x: -x[0])
print("Functions in GUI section: " + str(len(gui_funcs)))
for size, addr, name in gui_funcs[:15]:
    print("  " + name + " @ " + str(addr) + " (" + str(size) + ")")

# Read dispatch table simpler
print("\n=== DISPATCH TABLE RAW BYTES ===")
table_start = default_space.getAddress(0x0C3D80)
for i in range(16):
    addr = table_start.add(i * 16)
    vals = []
    for j in range(16):
        try:
            val = mem.getByte(addr.add(j))
            vals.append(val & 0xFF)
        except:
            vals.append(0)
    hex_str = " ".join("{:02x}".format(v) for v in vals)
    # Parse
    size = vals[0] | (vals[1] << 8) | (vals[2] << 16) | (vals[3] << 24)
    ref = vals[4] | (vals[5] << 8) | (vals[6] << 16) | (vals[7] << 24)
    type_id = vals[8] | (vals[9] << 8) | (vals[10] << 16) | (vals[11] << 24)
    idx = vals[12] | (vals[13] << 8) | (vals[14] << 16) | (vals[15] << 24)
    
    if size == 0 and ref == 0 and type_id == 0 and idx == 0:
        continue
    
    # Find function at ref
    ref_addr = default_space.getAddress(ref & ~1)
    func = fman.getFunctionContaining(ref_addr)
    func_name = func.getName() if func else "(none)"
    
    print("  [{:2d}] {} size={} ref=0x{:08x} type=0x{:04x} idx={} -> {}".format(
        i, hex_str, size, ref, type_id, idx, func_name))

# Search for 0x0011 pattern
print("\n=== SEARCHING 0x0011 (Type 17 32-bit LE) ===")
count = 0
addr = gs
while addr < ge:
    try:
        v = mem.getInt(addr)
        if v == 0x00000011:
            func = fman.getFunctionContaining(addr)
            if func:
                print("  " + str(addr) + " in " + func.getName() + " @ " + str(func.getBody().getMinAddress()))
                count += 1
        addr = addr.add(1)
    except:
        addr = addr.add(1)
print("Total: " + str(count))

# Decompile a large function
print("\n=== DECOMPILING FIRST LARGE FUNCTION ===")
if gui_funcs:
    decomp = DecompInterface()
    decomp.openProgram(prog)
    size, faddr, fname = gui_funcs[0]
    func = fman.getFunctionContaining(faddr)
    if func:
        res = decomp.decompileFunction(func, 20, monitor)
        if res and res.getHighFunction():
            body = res.getDecompiledFunction().getC()
            for line in body.split('\n')[:60]:
                s = line.strip()
                if s:
                    print("  " + s)
