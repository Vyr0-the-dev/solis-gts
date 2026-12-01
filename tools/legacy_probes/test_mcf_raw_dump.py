"""
Raw MCF frame test: send MCF _ping on 33f1, dump ALL raw data from 33f2
This shows us exactly what the watch sends back (without filtering)
"""
import asyncio, sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "recon", "qcy_apk", "qcy_unzipped", "assets", "python")))
from bleak import BleakClient, BleakScanner
from mcf.mcf_utils import crc16

MAC = "78:02:B7:E1:28:10"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
TX_URPC = "000033f1-0000-1000-8000-00805f9b34fb"
RX_ALL = "000033f2-0000-1000-8000-00805f9b34fb"

raw_log = []

def cb(sender, data):
    raw_log.append(data)
    print(f"  [33f2 RX] {data.hex()}")

def mcf_frame(payload):
    head_len, tail_len = 5, 3
    frame_len = head_len + tail_len + len(payload)
    frame = bytearray([0xFC])
    frame.append((frame_len >> 8) & 0xFF)
    frame.append(frame_len & 0xFF)
    frame.append(1)  # frame id
    frame.append(0)  # reserve
    frame += payload
    c = crc16(frame[1:])
    frame.append((c >> 8) & 0xFF)
    frame.append(c & 0xFF)
    frame += b"\xCF"
    return bytes(frame)

async def main():
    dev = await BleakScanner.find_device_by_address(MAC, timeout=10)
    if not dev:
        print("Watch not found!")
        return
    async with BleakClient(dev, timeout=30.0) as client:
        print(f"Connected, MTU: {client.mtu_size}")
        await client.start_notify(RX_ALL, cb)

        # --- Phase 1: Raw 33f1 write (no prior handshake) ---
        print("\n=== Phase 1: MCF _ping on 33f1 (no handshake) ===")
        d2d = bytes([0xFE, 0x01, 0x01, 0b00010000]) + b"_ping\x00\x01_ping\x00\xFF"
        trans = bytes([0x01]) + d2d
        frame = mcf_frame(trans)
        print(f"  TX: {frame.hex()}")
        await client.write_gatt_char(TX_URPC, frame, response=False)
        await asyncio.sleep(3)
        print(f"  Received {len(raw_log)} packets")

        # --- Phase 2: OTA handshake first, THEN MCF ---
        print("\n=== Phase 2: OTA Bind + Time Sync, then MCF _ping ===")
        raw_log.clear()
        await client.write_gatt_char(TX_OTA, bytes([0x33, 0x01]), response=False)
        await asyncio.sleep(1.5)
        now = __import__('datetime').datetime.now()
        ts = bytes([0xA3, int(str(now.year)[2:]), now.month, now.day, now.hour, now.minute, now.second, 0])
        await client.write_gatt_char(TX_OTA, ts, response=False)
        await asyncio.sleep(1.5)

        raw_log.clear()
        await client.write_gatt_char(TX_URPC, frame, response=False)
        await asyncio.sleep(4)
        print(f"  Received {len(raw_log)} packets")
        for i, pkt in enumerate(raw_log):
            h = pkt.hex()
            if not h.startswith("e511"):
                print(f"  [{i}] NON-HEARTBEAT: {h}")
            if h.startswith("fc"):
                print(f"  [{i}] MCF FRAME FOUND: {h}")

        # --- Phase 3: Try 6101 for MCF ---
        print("\n=== Phase 3: MCF _ping on 6101 (with OTA handshake) ===")
        TX_61 = "00006101-0000-1000-8000-00805f9b34fb"
        RX_61 = "00006102-0000-1000-8000-00805f9b34fb"
        raw_log.clear()
        await client.start_notify(RX_61, lambda s, d: raw_log.append(("6102", d)))
        await client.write_gatt_char(TX_61, frame, response=False)
        await asyncio.sleep(4)
        print(f"  Received {len(raw_log)} packets")
        for tag, pkt in raw_log:
            print(f"  [{tag}] {pkt.hex()}")

    print("\n=== DONE ===")

if __name__ == "__main__":
    asyncio.run(main())
