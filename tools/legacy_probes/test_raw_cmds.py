"""
Quick test: Send various raw command formats on 33f1/34f1 to discover the protocol.
"""
import asyncio
from bleak import BleakClient, BleakScanner
from datetime import datetime

MAC = "78:02:B7:E1:28:10"
TX_URPC = "000033f1-0000-1000-8000-00805f9b34fb"
RX_URPC = "000033f2-0000-1000-8000-00805f9b34fb"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
RX_OTA = "000034f2-0000-1000-8000-00805f9b34fb"

rx_log = []

def on_rx(sender, data):
    rx_log.append((sender, data.hex()))

async def main():
    device = await BleakScanner.find_device_by_address(MAC, timeout=10)
    if not device:
        print("Watch not found!")
        return

    async with BleakClient(device, timeout=30.0) as client:
        print(f"Connected: {client.is_connected}")
        await client.start_notify(RX_URPC, on_rx)
        await client.start_notify(RX_OTA, on_rx)

        # OTA bind + time sync first (required handshake)
        await client.write_gatt_char(TX_OTA, bytes([0x33, 0x01]), response=False)
        await asyncio.sleep(0.5)
        now = datetime.now()
        time_cmd = bytes([0xA3, int(str(now.year)[2:]), now.month, now.day, now.hour, now.minute, now.second, 0])
        await client.write_gatt_char(TX_OTA, time_cmd, response=False)
        await asyncio.sleep(0.5)

        # Test: Send OTA commands on 33f1 (uRPC channel) instead of 34f1
        test_cmds = {
            "33f1:26 02 00": (TX_URPC, bytes([0x26, 0x02, 0x00])),
            "33f1:26 0C 00": (TX_URPC, bytes([0x26, 0x0C, 0x00])),
            "33f1:26 0D 00": (TX_URPC, bytes([0x26, 0x0D, 0x00])),
            "33f1:26 10 00": (TX_URPC, bytes([0x26, 0x10, 0x00])),
            "33f1:A3 time": (TX_URPC, time_cmd),
            "33f1:01": (TX_URPC, bytes([0x01])),
            "33f1:02 03": (TX_URPC, bytes([0x02, 0x03])),
        }

        for name, (char, cmd) in test_cmds.items():
            rx_log.clear()
            await client.write_gatt_char(char, cmd, response=False)
            await asyncio.sleep(1.5)
            non_heartbeat = [(s, d) for s, d in rx_log if not d.startswith("e51100")]
            if non_heartbeat:
                print(f"{name} → {non_heartbeat}")
            else:
                hb_count = sum(1 for _, d in rx_log if d.startswith("e51100"))
                print(f"{name} → [{hb_count}x heartbeat]")

        print("\n=== DONE ===")

asyncio.run(main())
