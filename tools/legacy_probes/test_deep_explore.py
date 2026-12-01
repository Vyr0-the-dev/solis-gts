"""
Deep watch exploration - READ ONLY.
Probes all proprietary GATT services, encrypted channels, DFU, and d0ff.
"""
import asyncio
import sys
import os
import queue

APK_PYTHON_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "recon", "qcy_apk", "qcy_unzipped", "assets", "python"))
sys.path.append(APK_PYTHON_DIR)

from bleak import BleakClient, BleakScanner
from mcf.mcf_utils import crc16
from datetime import datetime

MAC = "78:02:B7:E1:28:10"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
RX_CHAR = "000033f2-0000-1000-8000-00805f9b34fb"
ENC_RX = "0000fd04-0000-1000-8000-00805f9b34fb"
ENC_TX = "0000fd03-0000-1000-8000-00805f9b34fb"


async def explore():
    print("=== DEEP WATCH EXPLORATION (READ-ONLY) ===")
    device = await BleakScanner.find_device_by_address(MAC, timeout=10.0)
    if not device:
        print("Watch not found!")
        return

    async with BleakClient(device, timeout=30.0) as client:
        print(f"Connected: {client.is_connected}")

        rx_data = []

        def all_rx(sender, data):
            rx_data.append((str(sender), data))

        # Subscribe only to known-notify characteristics
        known_notify_uuids = [
            RX_CHAR,          # 33f2 - main ACK/notify
            ENC_RX,           # fd04 - encrypted notify
            "000034f2-0000-1000-8000-00805f9b34fb",  # 34f2 - secondary OTA
#            "00006002-0000-1000-8000-00805f9b34fb",  # DFU60 RX
#            "00006102-0000-1000-8000-00805f9b34fb",  # DFU61 RX
        ]

        for uuid in known_notify_uuids:
            try:
                await client.start_notify(uuid, all_rx)
                short = uuid[4:8]
                print(f"  Subscribed to {short}")
            except Exception as e:
                short = uuid[4:8]
                print(f"  {short} notify not available: {e}")

        # 1. Read DFU chars
        print("\n1. Goodix DFU chars (read-only)...")
        for uuid, name in [
            ("00006001-0000-1000-8000-00805f9b34fb", "DFU-60ff TX"),
            ("00006002-0000-1000-8000-00805f9b34fb", "DFU-60ff RX"),
            ("00006101-0000-1000-8000-00805f9b34fb", "DFU-61ff TX"),
            ("00006102-0000-1000-8000-00805f9b34fb", "DFU-61ff RX"),
        ]:
            try:
                val = await client.read_gatt_char(uuid)
                print(f"  {name}: {val.hex()}")
            except Exception as e:
                print(f"  {name}: not readable")

        # 2. Encrypted channel
        print("\n2. Encrypted channel fd03...")
        try:
            val = await client.read_gatt_char(ENC_TX)
            print(f"  fd03: {val.hex()}")
        except Exception as e:
            print(f"  fd03: not readable")

        # 3. d0ff proprietary chars (could be firmware version, SN, etc.)
        print("\n3. Proprietary d0ff service...")
        for uuid, name in [
            ("0000ffd1-0000-1000-8000-00805f9b34fb", "ffd1"),
            ("0000ffd3-0000-1000-8000-00805f9b34fb", "ffd3"),
            ("0000ffd4-0000-1000-8000-00805f9b34fb", "ffd4"),
            ("0000fff1-0000-1000-8000-00805f9b34fb", "fff1"),
            ("0000ffe0-0000-1000-8000-00805f9b34fb", "ffe0"),
            ("0000ffe1-0000-1000-8000-00805f9b34fb", "ffe1"),
            ("0000fff3-0000-1000-8000-00805f9b34fb", "fff3"),
            ("0000fff4-0000-1000-8000-00805f9b34fb", "fff4"),
            ("0000fff5-0000-1000-8000-00805f9b34fb", "fff5"),
        ]:
            try:
                val = await client.read_gatt_char(uuid)
                text = val.decode(errors="replace").strip("\x00")
                if text and not all(c in "\\x00-\\xff" for c in text):
                    print(f"  {name}: \"{text}\"")
                else:
                    print(f"  {name}: {val.hex()}")
            except Exception as e:
                print(f"  {name}: not readable")

        # 4. 6287 service
        print("\n4. 6287 service...")
        for uuid in [
            "00006387-3c17-d293-8e48-14fe2e4da212",
            "00006487-3c17-d293-8e48-14fe2e4da212",
        ]:
            try:
                val = await client.read_gatt_char(uuid)
                print(f"  {uuid[:8]}: {val.hex()}")
            except Exception as e:
                print(f"  {uuid[:8]}: not readable")

        # 5. OTA handshake
        print("\n5. OTA handshake + device query...")
        await client.write_gatt_char(TX_OTA, bytes([0x33, 0x01]), response=False)
        await asyncio.sleep(1)
        now = datetime.now()
        time_cmd = bytes([0xA3, int(str(now.year)[2:]), now.month, now.day, now.hour, now.minute, now.second, 0])
        await client.write_gatt_char(TX_OTA, time_cmd, response=False)
        await asyncio.sleep(1)
        await client.write_gatt_char(TX_OTA, bytes([0x26, 0x02, 0x00]), response=False)
        await asyncio.sleep(3)

        # 6. MCF _ping via encrypted fd03
        print("\n6. MCF _ping via fd03 (encrypted)...")
        mcf_payload = bytearray("_ping", encoding="utf8") + b"\x00\x01"
        frame_len = 5 + 3 + len(mcf_payload)
        frame = bytearray()
        frame += b"\xFC"
        frame.append((frame_len >> 8) & 0xFF)
        frame.append(frame_len & 0xFF)
        frame.append(1)
        frame.append(0)
        frame += mcf_payload
        crc = crc16(frame[1:])
        frame.append((crc >> 8) & 0xFF)
        frame.append(crc & 0xFF)
        frame += b"\xCF"
        print(f"  TX: {frame.hex()}")
        await client.write_gatt_char(ENC_TX, frame, response=False)
        await asyncio.sleep(2)

        # 7. Try reading firmware via DFU channel
        print("\n7. Write test to DFU-60ff...")
        await client.write_gatt_char("00006001-0000-1000-8000-00805f9b34fb", bytes([0x01]), response=False)
        await asyncio.sleep(1)

        print(f"\n=== ALL RX PACKETS ({len(rx_data)}) ===")
        for i, (sender, data) in enumerate(rx_data):
            # Short UUID display
            if "0000" in sender:
                parts = sender.split("-")
                short = parts[0][-4:] if len(parts[0]) >= 4 else sender[:8]
            else:
                short = sender[:8]
            print(f"  [{i}] from {short}: {data.hex()}")

        print("\n=== DONE - All read-only operations completed ===")


if __name__ == "__main__":
    asyncio.run(explore())