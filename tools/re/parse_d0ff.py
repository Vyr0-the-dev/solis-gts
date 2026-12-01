"""
Parse d0ff OTA service data from the watch.

ffe0 contains partition table / flash layout.
fff4 contains extended partition info.
"""
import struct

# ffd2: MAC address
ffd2 = bytes.fromhex("7802b7e128107802b7e12810")
print(f"ffd2: MAC = {':'.join(f'{b:02x}' for b in ffd2[:6])}")
print()

# fff1: metadata
fff1 = bytes.fromhex("0b011d00510100f70000000000")
print(f"fff1: {fff1.hex()}")
print(f"  ver?={fff1[0]}, ?={fff1[1]}, ?={fff1[2]}, ?={fff1[3]}")
print(f"  ?={fff1[4]}, ?={fff1[5]}, ?={fff1[6]}")
print()

# fff3: some value
fff3 = bytes.fromhex("1400")
print(f"fff3: {fff3.hex()} => {struct.unpack('<H', fff3)[0]}")
print()

# ffe0: partition table
ffe0 = bytes.fromhex("000a9027010000009127023014009327401020759427190100019527190100019727103d68009627000000009827000000009c2702b018009d2702600f00")
print(f"ffe0 ({len(ffe0)} bytes):")
print(f"  raw: {ffe0.hex()}")
print()

# Try parsing as partition entries
# Each partition entry seems to be 8 bytes: type(2) + offset(4) + size(2)
# Or maybe: name(2) + offset(4) + size(2)? 
# Or: id(2) + addr(4) + length(2)

print("--- Attempt to parse ffe0 as partition table ---")
# Let's look at the structure
# The first 2 bytes: 000a = 10 (entry count?)
count = struct.unpack('<H', ffe0[0:2])[0]
print(f"Entry count: {count}")

# Remaining data
data = ffe0[2:]
print(f"Entry data: {len(data)} bytes = {len(data)//8} entries of 8 bytes")

for i in range(len(data)//8):
    entry = data[i*8:(i+1)*8]
    if len(entry) < 8:
        break
    id_or_flag = struct.unpack('<H', entry[0:2])[0]
    addr = struct.unpack('<I', entry[2:6])[0]
    size = struct.unpack('<H', entry[6:8])[0]
    print(f"  [{i}] id=0x{id_or_flag:04x} addr=0x{addr:08x} size=0x{size:04x} ({size})")

print()
print("--- Attempt as 12-byte entries ---")
for i in range(len(ffe0)//12):
    entry = ffe0[i*12:(i+1)*12]
    if len(entry) < 12:
        break
    print(f"  [{i}] {entry.hex()}")

print()
print("--- fff4 analysis ---")
# fff4: 09912700200000932700f01400942700000200952700000600972700a000009627002000009827002003009c2700a001009d2700900200
fff4 = bytes.fromhex("09912700200000932700f01400942700000200952700000600972700a000009627002000009827002003009c2700a001009d2700900200")
print(f"fff4 ({len(fff4)} bytes):")

# 8-byte entries again?
for i in range(len(fff4)//8):
    entry = fff4[i*8:(i+1)*8]
    if len(entry) < 8:
        break
    val1 = struct.unpack('<H', entry[0:2])[0]
    val2 = struct.unpack('<I', entry[2:6])[0]
    val3 = struct.unpack('<H', entry[6:8])[0]
    print(f"  [{i}] 0x{val1:04x} 0x{val2:08x} 0x{val3:04x}")
