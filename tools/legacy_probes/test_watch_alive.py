"""Check that watch is still alive and responsive after upload."""
import asyncio
from bleak import BleakClient, BleakScanner

async def check():
    device = await BleakScanner.find_device_by_address("78:02:B7:E1:28:10", timeout=10.0)
    if not device:
        print("ERROR: Watch not found!")
        return
    async with BleakClient(device, timeout=15.0) as c:
        print("Connected! Watch is still ALIVE after dial upload!")
        try:
            name = await c.read_gatt_char("00002a00-0000-1000-8000-00805f9b34fb")
            print(f"Name: {name.decode(errors='ignore')}")
        except Exception as e:
            print(f"Name: error {e}")
        try:
            bat = await c.read_gatt_char("00002a19-0000-1000-8000-00805f9b34fb")
            print(f"Battery: {bat[0]}%")
        except Exception as e:
            print(f"Battery: error {e}")

asyncio.run(check())