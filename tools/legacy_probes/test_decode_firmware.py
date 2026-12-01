"""Decode firmware info and partition map from d0ff service."""
import asyncio
from bleak import BleakClient, BleakScanner

MAC = "78:02:B7:E1:28:10"


def decode_partition_map(data):
    """Attempt to decode ffe0 partition map (62 bytes)."""
    print("\n=== PARTITION MAP DECODE (ffe0) ===")
    print(f"Raw hex: {data.hex()}")
    print(f"Length: {len(data)} bytes")
    
    # Try various partition descriptor formats
    # Pattern seems to be: [id] [27] [size_lo] [size_hi] [addr_lo] [addr_mid] [addr_hi]
    i = 0
    partitions = []
    while i < len(data) - 1:
        b = data[i]
        if i + 1 < len(data) and data[i + 1] == 0x27:
            # Looks like a partition descriptor: id 27 size addr...
            if i + 6 < len(data):
                size_lo = data[i + 2]
                size_hi = data[i + 3]
                addr_lo = data[i + 4]
                addr_mid = data[i + 5]
                addr_hi = data[i + 6]
                size = (size_hi << 8) | size_lo
                addr = (addr_hi << 16) | (addr_mid << 8) | addr_lo
                partitions.append((b, size, addr))
                print(f"  Partition {b:02x}h: size=0x{size:04x} ({size}), addr=0x{addr:06x} ({addr})")
                i += 7
                continue
        i += 1
    
    return partitions


def decode_fff1(data):
    """Attempt to decode fff1 firmware/hardware info."""
    print("\n=== FIRMWARE INFO DECODE (fff1) ===")
    print(f"Raw hex: {data.hex()}")
    print(f"Length: {len(data)} bytes")
    
    # Byte-by-byte analysis
    for i, b in enumerate(data):
        print(f"  [{i:2d}] 0x{b:02x} ({b:3d}) = {chr(b) if 32 <= b < 127 else '.'}")
    
    # Possible interpretation:
    if len(data) >= 2:
        ver1 = data[0]
        ver2 = data[1]
        print(f"\n  Possible version: {ver1}.{ver2} (first 2 bytes)")
    
    if len(data) >= 4:
        val16_1 = data[0] | (data[1] << 8)
        val16_2 = data[2] | (data[3] << 8)
        print(f"  16-bit LE pair 1: 0x{val16_1:04x} ({val16_1})")
        print(f"  16-bit LE pair 2: 0x{val16_2:04x} ({val16_2})")
    
    if len(data) >= 6:
        val32 = data[0] | (data[1] << 8) | (data[2] << 16) | (data[3] << 24)
        print(f"  32-bit LE (first 4): 0x{val32:08x} ({val32})")


def decode_fff4(data):
    """Attempt to decode fff4 partition descriptors."""
    print("\n=== PARTITION DESCRIPTORS DECODE (fff4) ===")
    print(f"Raw hex: {data.hex()}")
    print(f"Length: {len(data)} bytes")
    
    i = 0
    descriptors = []
    while i + 3 < len(data):
        # Pattern: [id] [27] [data...]
        if data[i + 1] == 0x27:
            part_id = data[i]
            # Read remaining bytes until next 0x27 or end
            j = i + 2
            vals = []
            while j < len(data) and (j + 1 >= len(data) or data[j + 1] != 0x27):
                vals.append(data[j])
                j += 1
            print(f"  Partition {part_id:02x}h: raw_data={bytes(vals).hex()} len={len(vals)}")
            i = j
        else:
            i += 1


async def main():
    device = await BleakScanner.find_device_by_address(MAC, timeout=10.0)
    if not device:
        print("Watch not found!")
        return

    async with BleakClient(device, timeout=30.0) as client:
        print(f"Connected: {client.is_connected}")

        # Read all interesting chars
        chars_to_decode = [
            ("0000fff1-0000-1000-8000-00805f9b34fb", "Firmware Info (fff1)", decode_fff1),
            ("0000ffe0-0000-1000-8000-00805f9b34fb", "Partition Map (ffe0)", decode_partition_map),
            ("0000fff4-0000-1000-8000-00805f9b34fb", "Partition Descriptors (fff4)", decode_fff4),
        ]

        for uuid, label, decoder in chars_to_decode:
            try:
                val = await client.read_gatt_char(uuid)
                print(f"\n{'='*60}")
                print(f"  {label}")
                print(f"{'='*60}")
                decoder(val)
            except Exception as e:
                print(f"  Error reading {label}: {e}")

        # Also read fff3 and try to interpret
        print("\n=== FFF3 CONFIG DECODE ===")
        try:
            val = await client.read_gatt_char("0000fff3-0000-1000-8000-00805f9b34fb")
            print(f"Raw: {val.hex()}")
            val16 = val[0] | (val[1] << 8) if len(val) >= 2 else val[0]
            print(f"As LE uint16: {val16}")
        except Exception as e:
            print(f"  Error: {e}")

        # Check if ffd1 accepts any read (it shouldn't but test)
        print("\n=== FFD1 WRITE TEST ===")
        try:
            val = await client.read_gatt_char("0000ffd1-0000-1000-8000-00805f9b34fb")
            print(f"ffd1 readable! {val.hex()}")
        except Exception as e:
            print(f"ffd1 not readable (expected): {e}")

        # Try to read descriptors for d0ff chars
        print("\n=== D0FF DESCRIPTORS ===")
        try:
            for service in client.services:
                if "d0ff" in str(service.uuid).lower():
                    for char in service.characteristics:
                        for desc in char.descriptors:
                            try:
                                val = await client.read_gatt_char(desc.uuid)
                                print(f"  {desc.uuid} = {val.hex()}")
                            except Exception as e:
                                print(f"  {desc.uuid}: {e}")
        except Exception as e:
            print(f"  Error: {e}")

asyncio.run(main())