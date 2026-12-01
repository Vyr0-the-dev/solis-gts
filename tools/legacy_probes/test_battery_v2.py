"""Re-read battery with proper BLE attempt - multiple reads for consistency."""
import asyncio
from bleak import BleakClient, BleakScanner

async def check():
    device = await BleakScanner.find_device_by_address("78:02:B7:E1:28:10", timeout=10.0)
    if not device:
        print("ERROR: Watch not found!")
        return
    async with BleakClient(device, timeout=15.0) as c:
        print("Connected!")
        # Read 3 times for consistency
        for i in range(3):
            try:
                bat = await c.read_gatt_char("00002a19-0000-1000-8000-00805f9b34fb")
                print(f"  Battery read #{i+1}: {bat[0]}% (raw: {bat.hex()})")
            except Exception as e:
                print(f"  Read error: {e}")
            await asyncio.sleep(1)

asyncio.run(check())