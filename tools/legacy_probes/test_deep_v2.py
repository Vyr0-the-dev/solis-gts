"""Deep watch exploration v2 - READ ONLY with proper retries."""
import asyncio
from bleak import BleakClient, BleakScanner

MAC = "78:02:B7:E1:28:10"


async def read_battery_properly(client):
    values = []
    for i in range(5):
        try:
            bat = await client.read_gatt_char("00002a19-0000-1000-8000-00805f9b34fb")
            values.append(bat[0])
            await asyncio.sleep(0.5)
        except Exception as e:
            values.append(f"err:{e}")
    return values


async def explore():
    print("=== DEEP WATCH EXPLORATION V2 ===")
    device = await BleakScanner.find_device_by_address(MAC, timeout=10.0)
    if not device:
        print("Watch not found! Wake it up and try again.")
        return

    async with BleakClient(device, timeout=30.0) as client:
        print(f"Connected: {client.is_connected}")

        # 1. Battery - multiple reads
        print("\n1. Battery level (5 reads for stability)...")
        bat_values = await read_battery_properly(client)
        print(f"  Reads: {bat_values}")
        unique_bat = set(v for v in bat_values if isinstance(v, int))
        if unique_bat:
            real_bat = max(unique_bat)
            print(f"  --> Real battery level: {real_bat}%")
        else:
            print("  --> Could not read battery")

        # 2. Read standard GATT chars
        print("\n2. Standard GATT chars (Device Info Service)...")
        readable_uuids = [
            ("00002a00-0000-1000-8000-00805f9b34fb", "Device Name"),
            ("00002a19-0000-1000-8000-00805f9b34fb", "Battery Level"),
            ("00006001-0000-1000-8000-00805f9b34fb", "DFU-60ff TX"),
            ("00006002-0000-1000-8000-00805f9b34fb", "DFU-60ff RX"),
            ("00006101-0000-1000-8000-00805f9b34fb", "DFU-61ff TX"),
            ("00006102-0000-1000-8000-00805f9b34fb", "DFU-61ff RX"),
        ]
        for uuid, name in readable_uuids:
            try:
                val = await client.read_gatt_char(uuid)
                text = val.decode("utf-8", errors="replace").strip("\x00").strip()
                if text and len(text) > 0 and text.isprintable():
                    print(f"  {name:30s}: \"{text}\"")
                else:
                    print(f"  {name:30s}: {val.hex()}")
            except Exception:
                pass

        # 3. Proprietary d0ff service
        print("\n3. Proprietary d0ff service - all chars...")
        try:
            for service in client.services:
                if "d0ff" in str(service.uuid).lower():
                    print(f"  Service: {service.uuid}")
                    for char in service.characteristics:
                        try:
                            val = await client.read_gatt_char(char.uuid)
                            print(f"    Char {char.uuid} ({','.join(char.properties)}): {val.hex()[:60]}...")
                        except Exception as e:
                            print(f"    Char {char.uuid} ({','.join(char.properties)}): [not readable: {e}]")
        except Exception as e:
            print(f"  Error: {e}")

        # 4. Yucheng OTA dial info commands (read-only)
        print("\n4. Yucheng OTA commands - dial info queries (26 0X)...")
        try:
            TX = "000034f1-0000-1000-8000-00805f9b34fb"
            RX = "000033f2-0000-1000-8000-00805f9b34fb"

            rx_data = []
            def rx_handler(sender, data):
                rx_data.append(data.hex())

            await client.start_notify(RX, rx_handler)

            # First do bind + time sync for handshake
            await client.write_gatt_char(TX, bytes([0x33, 0x01]), response=False)
            await asyncio.sleep(0.5)

            for cmd in [[0x26, 0x0C], [0x26, 0x0D], [0x26, 0x0E], [0x26, 0x0F], [0x26, 0x10], [0x26, 0x20], [0x26, 0x30]]:
                rx_data.clear()
                await client.write_gatt_char(TX, bytes(cmd), response=False)
                await asyncio.sleep(1.5)
                cmd_hex = " ".join(f"{b:02x}" for b in cmd)
                print(f"  {cmd_hex} -> {rx_data}")

        except Exception as e:
            print(f"  Error: {e}")

        print("\n=== DONE ===")


if __name__ == "__main__":
    asyncio.run(explore())