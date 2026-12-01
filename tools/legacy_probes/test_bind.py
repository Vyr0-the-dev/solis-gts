import asyncio
from bleak import BleakClient
from datetime import datetime

MAC = '78:02:B7:E1:28:10'
# As confirmed earlier, Yucheng SDK writes to 34f1
TX_CHAR = '000034f1-0000-1000-8000-00805f9b34fb'
RX_CHAR = '000033f2-0000-1000-8000-00805f9b34fb'

async def run():
    print(f"Connecting to {MAC}...")
    try:
        async with BleakClient(MAC) as client:
            print("Connected!")
            
            def handle_rx(sender, data):
                print(f"[RX from {sender}]: {data.hex()}")
                
            await client.start_notify(RX_CHAR, handle_rx)
            # Also notify on 34f2 just in case
            await client.start_notify('000034f2-0000-1000-8000-00805f9b34fb', handle_rx)
            
            print("Sending 'Ignore Bind' (33 01)...")
            await client.write_gatt_char(TX_CHAR, bytes([0x33, 0x01]), response=False)
            await asyncio.sleep(2)
            
            print("Sending 'Time Sync' (A3)...")
            now = datetime.now()
            # A3 + YY MM DD HH MM SS 00
            time_cmd = bytes([0xA3, int(str(now.year)[2:]), now.month, now.day, now.hour, now.minute, now.second, 0])
            await client.write_gatt_char(TX_CHAR, time_cmd, response=False)
            await asyncio.sleep(2)
            
            print("Sending 'Device Version' (26 02 00)...")
            await client.write_gatt_char(TX_CHAR, bytes([0x26, 0x02, 0x00]), response=False)
            await asyncio.sleep(4)
            print("Test complete.")
    except Exception as e:
        print(f"Error: {e}")

asyncio.run(run())
