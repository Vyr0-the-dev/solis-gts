"""Dump all readable d0ff service chars - explore firmware info."""
import asyncio
from bleak import BleakClient, BleakScanner

MAC = "78:02:B7:E1:28:10"


async def main():
    device = await BleakScanner.find_device_by_address(MAC, timeout=10.0)
    if not device:
        print("Watch not found!")
        return

    async with BleakClient(device, timeout=30.0) as client:
        print(f"Connected: {client.is_connected}")

        # Dump all readable chars in d0ff service
        print("\n=== D0FF SERVICE FULL DUMP ===")
        try:
            for service in client.services:
                if "d0ff" in str(service.uuid).lower():
                    print(f"\n[SERVICE] {service.uuid}")
                    for char in service.characteristics:
                        print(f"  Char: {char.uuid} ({','.join(char.properties)})")
                        if "read" in char.properties:
                            try:
                                val = await client.read_gatt_char(char.uuid)
                                print(f"    [READ] len={len(val)}, hex={val.hex()[:120]}")
                                ascii_chars = "".join(chr(b) if 32 <= b < 127 else "." for b in val)
                                print(f"    [ASCII] {ascii_chars}")
                            except Exception as e:
                                print(f"    [READ ERROR] {e}")
        except Exception as e:
            print(f"Error: {e}")

        # Also 6287 service
        print("\n=== 6287 SERVICE FULL DUMP ===")
        try:
            for service in client.services:
                if "6287" in str(service.uuid).lower():
                    print(f"\n[SERVICE] {service.uuid}")
                    for char in service.characteristics:
                        print(f"  Char: {char.uuid} ({','.join(char.properties)})")
                        if "read" in char.properties:
                            try:
                                val = await client.read_gatt_char(char.uuid)
                                print(f"    [READ] len={len(val)}, hex={val.hex()[:120]}")
                                ascii_chars = "".join(chr(b) if 32 <= b < 127 else "." for b in val)
                                print(f"    [ASCII] {ascii_chars}")
                            except Exception as e:
                                print(f"    [READ ERROR] {e}")
        except Exception as e:
            print(f"Error: {e}")

        # Encrypted fd
        print("\n=== ENCRYPTED FD SERVICE ===")
        try:
            for service in client.services:
                if "000002fd" in str(service.uuid).lower():
                    print(f"\n[SERVICE] {service.uuid}")
                    for char in service.characteristics:
                        print(f"  Char: {char.uuid} ({','.join(char.properties)})")
                        if "read" in char.properties:
                            try:
                                val = await client.read_gatt_char(char.uuid)
                                print(f"    [READ] len={len(val)}, hex={val.hex()[:60]}")
                            except Exception as e:
                                print(f"    [READ ERROR] {e}")
        except Exception as e:
            print(f"Error: {e}")


asyncio.run(main())