"""
Discover new BLE channels (60ff/61ff/d0ff) - test MCF frames and reads.
"""
import asyncio
from bleak import BleakClient, BleakScanner

MAC = "78:02:B7:E1:28:10"
TX_URPC = "000033f1-0000-1000-8000-00805f9b34fb"
RX_URPC = "000033f2-0000-1000-8000-00805f9b34fb"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
RX_OTA = "000034f2-0000-1000-8000-00805f9b34fb"
TX_60 = "00006001-0000-1000-8000-00805f9b34fb"
RX_60 = "00006002-0000-1000-8000-00805f9b34fb"
TX_61 = "00006101-0000-1000-8000-00805f9b34fb"
RX_61 = "00006102-0000-1000-8000-00805f9b34fb"

rx_log = {"33f2": [], "34f2": [], "6002": [], "6102": []}

def on_rx(chan):
    def cb(sender, data):
        rx_log[chan].append(data)
        h = data.hex()
        if not h.startswith("e511"):
            print(f"  [{chan} RX] {h}")
    return cb

def crc16(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc

def make_mcf_frame(payload):
    """Build MCF UART frame (char_dev format: FC + 2B len + frame_id + 00 + payload + 2B CRC + CF)."""
    head_len = 5
    tail_len = 3  # CRC16(2) + CF(1)
    frame_len = head_len + tail_len + len(payload)
    frame = bytearray([0xFC])
    frame.append((frame_len >> 8) & 0xFF)
    frame.append(frame_len & 0xFF)
    frame.append(1)  # frame_id
    frame.append(0)  # reserve
    frame += payload
    c = crc16(frame[1:])
    frame.append((c >> 8) & 0xFF)
    frame.append(c & 0xFF)
    frame += b"\xCF"
    return bytes(frame)

async def send_and_read(tx_uuid, name, data, rx_chans=None, wait=2.0):
    """Send to a characteristic, collect responses from specified channels."""
    if rx_chans is None:
        rx_chans = ["33f2", "34f2", "6002", "6102"]
    for c in rx_chans:
        rx_log[c].clear()
    print(f"\n>> [{tx_uuid[-4:]}] {name}: {data.hex()}")
    await client.write_gatt_char(tx_uuid, data, response=False)
    await asyncio.sleep(wait)
    found = []
    for c in rx_chans:
        non_hb = [d for d in rx_log[c] if not d.hex().startswith("e511")]
        for d in non_hb:
            print(f"  << [{c}] {d.hex()}")
            found.append((c, d))
    if not found:
        hb = sum(len(rx_log[c]) for c in rx_chans)
        print(f"  << no data [{hb} total packets]")
    return found

async def read_char(uuid, name):
    """Read a characteristic directly."""
    try:
        val = await client.read_gatt_char(uuid)
        print(f"  [READ {name}] {val.hex()}")
        return val
    except Exception as e:
        print(f"  [READ {name}] error: {e}")
        return None

async def main():
    global client
    print("=" * 60)
    print("NEW CHANNEL DISCOVERY")
    print("=" * 60)

    dev = await BleakScanner.find_device_by_address(MAC, timeout=10)
    if not dev:
        print("Watch not found!")
        return

    async with BleakClient(dev, timeout=30.0) as cli:
        client = cli
        print(f"Connected: {client.is_connected}, MTU: {client.mtu_size}")

        # Subscribe to all notification channels
        await client.start_notify(RX_URPC, on_rx("33f2"))
        await client.start_notify(RX_OTA, on_rx("34f2"))
        await client.start_notify(RX_60, on_rx("6002"))
        await client.start_notify(RX_61, on_rx("6102"))

        # === PHASE 1: Read d0ff service characteristics ===
        print("\n--- Phase 1: Read d0ff OTA characteristics ---")
        d0ff_chars = [
            ("0000ffd1-0000-1000-8000-00805f9b34fb", "ffd1"),
            ("0000ffd2-0000-1000-8000-00805f9b34fb", "ffd2"),
            ("0000ffd3-0000-1000-8000-00805f9b34fb", "ffd3"),
            ("0000ffd4-0000-1000-8000-00805f9b34fb", "ffd4"),
            ("0000fff1-0000-1000-8000-00805f9b34fb", "fff1"),
            ("0000ffe0-0000-1000-8000-00805f9b34fb", "ffe0"),
            ("0000ffe1-0000-1000-8000-00805f9b34fb", "ffe1"),
            ("0000fff3-0000-1000-8000-00805f9b34fb", "fff3"),
            ("0000fff4-0000-1000-8000-00805f9b34fb", "fff4"),
            ("0000fff5-0000-1000-8000-00805f9b34fb", "fff5"),
        ]
        for uuid, name in d0ff_chars:
            await read_char(uuid, name)

        # === PHASE 2: Yucheng bind on OTA channel ===
        print("\n--- Phase 2: Yucheng bind on 34f1 ---")
        await send_and_read(TX_OTA, "BIND 33 01", bytes([0x33, 0x01]))
        import time
        now = time.localtime()
        ts = bytes([0xA3, now.tm_year % 100, now.tm_mon, now.tm_mday,
                    now.tm_hour, now.tm_min, now.tm_sec, 0])
        await send_and_read(TX_OTA, "TIME SYNC", ts)

        # === PHASE 3: MCF frames on 6001 ===
        print("\n--- Phase 3: MCF on 6001 ---")
        # Build a simple MCF frame with D2D _ping payload
        d2d_ping = bytes([254, 1, 1, 0, 0, 0, 1])  # src=254, dst=1, id=1, type=REQ+need_rsp
        ping_bytes = b"_ping\x00\x01_ping\x00\xFF"
        mcf = make_mcf_frame(bytes([1]) + d2d_ping + ping_bytes)  # proto_type=1 (D2D)
        await send_and_read(TX_60, "MCF _ping on 6001", mcf, rx_chans=["6002", "33f2", "34f2"], wait=3.0)

        # === PHASE 4: MCF frames on 6101 ===
        print("\n--- Phase 4: MCF on 6101 ---")
        d2d_ping2 = bytes([254, 1, 2, 0, 0, 0, 1])
        mcf2 = make_mcf_frame(bytes([1]) + d2d_ping2 + ping_bytes)
        await send_and_read(TX_61, "MCF _ping on 6101", mcf2, rx_chans=["6102", "33f2", "34f2"], wait=3.0)

        # === PHASE 5: Raw Yucheng commands on 6001 ===
        print("\n--- Phase 5: Raw Yucheng on 6001 ---")
        await send_and_read(TX_60, "26 01 on 6001", bytes([0x26, 0x01]), rx_chans=["6002", "33f2"])
        await send_and_read(TX_60, "AF AA on 6001", bytes([0xAF, 0xAA]), rx_chans=["6002", "33f2"])

        # === PHASE 6: Raw Yucheng commands on 6101 ===
        print("\n--- Phase 6: Raw Yucheng on 6101 ---")
        await send_and_read(TX_61, "33 01 on 6101", bytes([0x33, 0x01]), rx_chans=["6102", "33f2"])
        await send_and_read(TX_61, "26 01 on 6101", bytes([0x26, 0x01]), rx_chans=["6102", "33f2"])

        # === PHASE 7: Try 6287 SUOTA service ===
        print("\n--- Phase 7: SUOTA (6287) ---")
        # SUOTA OTA: 6387 might be for sending, 6487 for notify
        suota_tx = "00006387-3c17-d293-8e48-14fe2e4da212"
        suota_rx = "00006487-3c17-d293-8e48-14fe2e4da212"
        try:
            await client.start_notify(suota_rx, lambda s, d: print(f"  [SUOTA RX] {d.hex()}"))
            await send_and_read(suota_tx, "SUOTA start", bytes([0x01]), rx_chans=["33f2"], wait=2.0)
        except Exception as e:
            print(f"  SUOTA error: {e}")

    print("\n=== DONE ===")

if __name__ == "__main__":
    asyncio.run(main())
