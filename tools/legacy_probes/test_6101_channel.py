"""
Test 6101 channel - same properties as 34f1 (write-without-response).
Try Yucheng commands and MCF frames.
"""
import asyncio
import time as ttime
from bleak import BleakClient, BleakScanner

MAC = "78:02:B7:E1:28:10"
TX_61 = "00006101-0000-1000-8000-00805f9b34fb"
RX_61 = "00006102-0000-1000-8000-00805f9b34fb"
RX_URPC = "000033f2-0000-1000-8000-00805f9b34fb"
RX_OTA = "000034f2-0000-1000-8000-00805f9b34fb"

rx_log = {}

def mklog(name):
    def cb(s, d):
        rx_log.setdefault(name, []).append(d)
        h = d.hex()
        if not h.startswith("e511"):
            print(f"  [{name} RX] {h}")
    return cb

async def send(tx, name, data, chans, wait=2.0):
    for c in chans:
        rx_log[c] = []
    print(f"\n>> {name}: {data.hex()}")
    try:
        await client.write_gatt_char(tx, data, response=False)
    except Exception as e:
        print(f"  !! ERROR: {e}")
        return []
    await asyncio.sleep(wait)
    found = []
    for c in chans:
        for d in rx_log.get(c, []):
            if not d.hex().startswith("e511"):
                print(f"  << [{c}] {d.hex()}")
                found.append(d)
    if not found:
        total = sum(len(rx_log.get(c, [])) for c in chans)
        print(f"  << no data [{total} pkts]")
    return found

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

def mcf_frame(payload):
    head_len = 5; tail_len = 3
    frame_len = head_len + tail_len + len(payload)
    frame = bytearray([0xFC])
    frame.append((frame_len >> 8) & 0xFF)
    frame.append(frame_len & 0xFF)
    frame.append(1)
    frame.append(0)
    frame += payload
    c = crc16(frame[1:])
    frame.append((c >> 8) & 0xFF)
    frame.append(c & 0xFF)
    frame += b"\xCF"
    return bytes(frame)

async def main():
    global client
    dev = await BleakScanner.find_device_by_address(MAC, timeout=10)
    if not dev:
        print("Not found!")
        return

    async with BleakClient(dev, timeout=30.0) as cli:
        client = cli
        print(f"Connected, MTU: {client.mtu_size}")

        await client.start_notify(RX_61, mklog("6102"))
        await client.start_notify(RX_URPC, mklog("33f2"))
        await client.start_notify(RX_OTA, mklog("34f2"))

        now = ttime.localtime()
        ts = bytes([0xA3, now.tm_year % 100, now.tm_mon, now.tm_mday,
                    now.tm_hour, now.tm_min, now.tm_sec, 0])

        # === Step 1: Yucheng commands on 6101 ===
        print("\n=== Step 1: Yucheng bind on 6101 ===")
        await send(TX_61, "33 01 bind", bytes([0x33, 0x01]),
                   ["6102", "33f2", "34f2"], wait=2.0)
        await send(TX_61, "time sync", ts,
                   ["6102", "33f2", "34f2"], wait=1.5)
        await send(TX_61, "26 01 caps", bytes([0x26, 0x01]),
                   ["6102", "33f2", "34f2"], wait=2.0)
        await send(TX_61, "AF AA", bytes([0xAF, 0xAA]),
                   ["6102", "33f2", "34f2"], wait=2.0)
        await send(TX_61, "44 0F fw", bytes([0x44, 0x0F]),
                   ["6102", "33f2", "34f2"], wait=2.0)

        # === Step 2: Read 6101 ===
        print("\n=== Step 2: Read 6101 ===")
        try:
            val = await client.read_gatt_char(TX_61)
            print(f"  6101 read: {val.hex() if val else 'empty'}")
        except Exception as e:
            print(f"  6101 read error: {e}")

        # === Step 3: MCF on 6101 ===
        print("\n=== Step 3: MCF on 6101 ===")
        d2d = bytes([0xFE, 0x01, 0x01, 0b00010000])  # REQ + need_rsp
        d2d += b"_ping\x00\x01_ping\x00\xFF"
        trans = bytes([0x01]) + d2d
        frame = mcf_frame(trans)
        await send(TX_61, "MCF _ping on 6101", frame,
                   ["6102", "33f2", "34f2"], wait=4.0)

        # === Step 4: Simple bytes on 6101 ===
        print("\n=== Step 4: Simple bytes on 6101 ===")
        for desc, payload in [
            ("00", bytes([0x00])),
            ("01", bytes([0x01])),
            ("38 01 id", bytes([0x38, 0x01, 0x02, 0x00, 0x5D, 0x15, 0x75, 0x5F])),
        ]:
            r = await send(TX_61, f"6101 [{desc}]", payload,
                          ["6102", "33f2", "34f2"], wait=2.0)

    print("\n=== DONE ===")

if __name__ == "__main__":
    asyncio.run(main())
