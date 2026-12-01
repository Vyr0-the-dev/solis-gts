import asyncio
import sys
from bleak import BleakClient

TX_CHAR_4 = "000033f1-0000-1000-8000-00805f9b34fb"
RX_CHAR_4 = "000033f2-0000-1000-8000-00805f9b34fb"
TX_CHAR_5 = "000034f1-0000-1000-8000-00805f9b34fb"
RX_CHAR_5 = "000034f2-0000-1000-8000-00805f9b34fb"

def rx_callback(sender, data):
    print(f"[RX] Received from {sender}: {data.hex()}")

async def test_yc_protocol():
    print("Connecting directly to 78:02:B7:E1:28:10...")
    device_mac = "78:02:B7:E1:28:10"

    print("Connecting...")
    async with BleakClient(device_mac) as client:
        print("Connected!")
        await client.start_notify(RX_CHAR_4, rx_callback)
        await client.start_notify(RX_CHAR_5, rx_callback)
        print(f"Listening on {RX_CHAR_4} and {RX_CHAR_5}...")



        print(f"\n--- Testing Device Version (26 02 00) on {TX_CHAR_4} ---")
        cmd_version = bytes([0x26, 0x02, 0x00])
        print(f"Sending Version Query: {cmd_version.hex()}")
        await client.write_gatt_char(TX_CHAR_4, cmd_version, response=False)
        await asyncio.sleep(2.0)

        print(f"\n--- Testing Battery (26 03 00) on {TX_CHAR_4} ---")
        cmd_battery = bytes([0x26, 0x03, 0x00])
        print(f"Sending Battery Query: {cmd_battery.hex()}")
        await client.write_gatt_char(TX_CHAR_4, cmd_battery, response=False)
        await asyncio.sleep(2.0)

        print(f"\n--- Testing MAC Address (26 04 00) on {TX_CHAR_4} ---")
        cmd_mac = bytes([0x26, 0x04, 0x00])
        print(f"Sending MAC Query: {cmd_mac.hex()}")
        await client.write_gatt_char(TX_CHAR_4, cmd_mac, response=False)
        
        print("\nWaiting 5 seconds for responses...")
        for i in range(5):
            await asyncio.sleep(1.0)
            print(".", end="", flush=True)
            
        print("\nDone.")
        print("Done.")

if __name__ == "__main__":
    asyncio.run(test_yc_protocol())
