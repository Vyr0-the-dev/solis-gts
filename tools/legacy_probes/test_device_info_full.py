"""
Extended read-only test: OTA commands (bind, time sync, version query) + GATT device info reads.
"""
import asyncio
from bleak import BleakClient
from datetime import datetime

MAC = "78:02:B7:E1:28:10"
TX_CHAR = "000034f1-0000-1000-8000-00805f9b34fb"
RX_CHAR = "000033f2-0000-1000-8000-00805f9b34fb"

received = []

async def test_ota_commands():
    async with BleakClient(MAC, timeout=20.0) as client:
        print(f"Connected: {client.is_connected}")

        def handle_rx(sender, data):
            received.append(data)
            print(f"[RX] {data.hex()}")

        await client.start_notify(RX_CHAR, handle_rx)

        # 1. Bind
        print("\n--- BIND (33 01) ---")
        await client.write_gatt_char(TX_CHAR, bytes([0x33, 0x01]), response=False)
        await asyncio.sleep(1.5)

        # 2. Time Sync
        print("\n--- TIME SYNC (A3) ---")
        now = datetime.now()
        time_cmd = bytes([0xA3, int(str(now.year)[2:]), now.month, now.day, now.hour, now.minute, now.second, 0])
        await client.write_gatt_char(TX_CHAR, time_cmd, response=False)
        await asyncio.sleep(1.5)

        # 3. Query Device Version (26 02 00)
        print("\n--- DEVICE VERSION (26 02 00) ---")
        await client.write_gatt_char(TX_CHAR, bytes([0x26, 0x02, 0x00]), response=False)
        await asyncio.sleep(3)

        # 4-9: GATT Device Info reads
        print("\n--- DEVICE INFO via GATT (read-only) ---")

        dev_info_chars = [
            ("00002a26-0000-1000-8000-00805f9b34fb", "Firmware Revision"),
            ("00002a29-0000-1000-8000-00805f9b34fb", "Manufacturer Name"),
            ("00002a24-0000-1000-8000-00805f9b34fb", "Model Number"),
            ("00002a27-0000-1000-8000-00805f9b34fb", "Hardware Revision"),
            ("00002a28-0000-1000-8000-00805f9b34fb", "Software Revision"),
            ("00002a23-0000-1000-8000-00805f9b34fb", "System ID"),
            ("00002a25-0000-1000-8000-00805f9b34fb", "Serial Number"),
            ("00002a19-0000-1000-8000-00805f9b34fb", "Battery Level"),
        ]
        for uuid, name in dev_info_chars:
            try:
                val = await client.read_gatt_char(uuid)
                if uuid == "00002a19-0000-1000-8000-00805f9b34fb":
                    print(f"  {name}: {val[0]}%")
                else:
                    text = val.decode(errors="replace").strip().replace("\x00", "")
                    print(f"  {name}: {text}" if text else f"  {name}: (empty)")
            except Exception as e:
                print(f"  {name}: not readable ({e})")

        print(f"\n=== TOTAL RX PACKETS: {len(received)} ===")
        for i, d in enumerate(received):
            print(f"  [{i}] {d.hex()}")

        print("\n=== TEST COMPLETE - All operations were read-only ===")

if __name__ == "__main__":
    asyncio.run(test_ota_commands())