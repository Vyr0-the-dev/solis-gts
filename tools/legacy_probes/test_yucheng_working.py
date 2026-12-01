"""
Deep test of working Yucheng commands only.
NO d0ff ffd1 writes (0x02 and 0x11 are dangerous).
"""

import asyncio, time
from bleak import BleakClient, BleakScanner

MAC = "78:02:B7:E1:28:10"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
RX_OTA = "000034f2-0000-1000-8000-00805f9b34fb"
RX_URPC = "000033f2-0000-1000-8000-00805f9b34fb"


async def main():
    dev = await BleakScanner.find_device_by_address(MAC, timeout=10)
    if not dev:
        print("Watch not found!")
        return

    async with BleakClient(dev, timeout=30.0) as client:
        print(f"Connected! MTU={client.mtu_size}")
        rx = {"33f2": [], "34f2": []}
        def h33(s, d): rx["33f2"].append(d)
        def h34(s, d): rx["34f2"].append(d)
        await client.start_notify(RX_URPC, h33)
        await client.start_notify(RX_OTA, h34)

        def show(ch):
            for d in rx[ch]:
                print(f"  [{ch}] ({len(d)}B) {d.hex()}")
            rx[ch].clear()

        async def send(name, data, wait=1.0):
            print(f"\n>> {name}: {data.hex()}")
            await client.write_gatt_char(TX_OTA, data, response=False)
            await asyncio.sleep(wait)
            show("33f2")
            show("34f2")

        # === Bind + Time Sync ===
        print("=" * 60)
        print("WORKING YUCHENG COMMANDS (read-only)")
        print("=" * 60)

        await send("BIND", bytes([0x33, 0x01]), 0.3)
        now = time.localtime()
        ts = bytes([0xA3, now.tm_year % 100, now.tm_mon, now.tm_mday,
                    now.tm_hour, now.tm_min, now.tm_sec, 0])
        await send("TIME SYNC", ts, 0.3)

        # === 26 04 variations ===
        print("\n--- 26 04: list/info ---")
        await send("26 04", bytes([0x26, 0x04]), 1.0)

        # try 26 04 with sub-parameters
        for param in [0x00, 0x01, 0x02, 0x10, 0xFF]:
            data = bytes([0x26, 0x04, param])
            await send(f"26 04 {param:02x}", data, 0.3)

        # === 26 05 ===
        print("\n--- 26 05: status ---")
        await send("26 05", bytes([0x26, 0x05]), 0.3)

        # === 0x3a ===
        print("\n--- 0x3a: capabilities ---")
        await send("3a", bytes([0x3a]), 0.3)
        # with parameter
        for p in [0x00, 0x01, 0x02, 0x10]:
            await send(f"3a {p:02x}", bytes([0x3a, p]), 0.3)

        # === 26 family: try ALL 0x00-0x0F + 0x10-0x1F ===
        print("\n--- 26 xx sub-commands ---")
        for sub in list(range(0x00, 0x10)) + list(range(0x10, 0x20)):
            await send(f"26 {sub:02x}", bytes([0x26, sub]), 0.1)

        # === 27 family: data read? ===
        print("\n--- 27 xx - read with seq? ---")
        for seq in [0x00, 0x01, 0x02]:
            await send(f"27 {seq:02x}", bytes([0x27, seq]), 0.2)

        # === Various AF commands ===
        print("\n--- AF commands ---")
        for sub in [0x00, 0x01, 0x02, 0x10, 0x20, 0x50, 0xA0, 0xF0]:
            await send(f"AF {sub:02x}", bytes([0xAF, sub]), 0.2)

        # === A0-AF family ===
        print("\n--- A0-AF family ---")
        for cmd in range(0xA0, 0xB0):
            await send(f"A{cmd-0xA0:01x}?", bytes([cmd]), 0.15)

        # === 33 family ===
        print("\n--- 33 xx sub-commands ---")
        for sub in [0x00, 0x04, 0x05, 0x10, 0x20, 0x30, 0xFF]:
            await send(f"33 {sub:02x}", bytes([0x33, sub]), 0.2)

        # === 34 family ===
        print("\n--- 34 xx ---")
        for sub in range(0x00, 0x10):
            await send(f"34 {sub:02x}", bytes([0x34, sub]), 0.1)

        print("\n=== DONE ===")


if __name__ == "__main__":
    asyncio.run(main())
