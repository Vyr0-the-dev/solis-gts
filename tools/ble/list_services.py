import asyncio
from bleak import BleakClient

async def run():
    client = BleakClient('78:02:B7:E1:28:10')
    await client.connect()
    print('Connected')
    for s in client.services:
        print(f"Service: {s.uuid}")
        for c in s.characteristics:
            print(f"  Char: {c.uuid}")
    await client.disconnect()

asyncio.run(run())
