"""Read-only test: reads device name, appearance, and battery level from the watch."""
import asyncio
from bleak import BleakClient

MAC = '78:02:B7:E1:28:10'

async def read_device_info():
    print(f"Connecting to {MAC} (read-only)...")
    async with BleakClient(MAC, timeout=15.0) as client:
        print(f"Connected: {client.is_connected}")
        
        # Read device name (2a00)
        name_bytes = await client.read_gatt_char('00002a00-0000-1000-8000-00805f9b34fb')
        print(f"Device Name: {name_bytes.decode(errors='ignore')}")
        
        # Read appearance (2a01)
        appearance = await client.read_gatt_char('00002a01-0000-1000-8000-00805f9b34fb')
        print(f"Appearance: {int.from_bytes(appearance, 'little')}")
        
        # Read battery level (2a19) - safe read
        battery = await client.read_gatt_char('00002a19-0000-1000-8000-00805f9b34fb')
        print(f"Battery Level: {battery[0]}%")
        
    print("Disconnected - all read-only operations completed safely")

if __name__ == "__main__":
    asyncio.run(read_device_info())