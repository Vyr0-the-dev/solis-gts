"""
Test 6001 as MCF data channel - careful approach.
1. Yucheng bind on 33f1 (same 55ff service as 6001)
2. MCF frame on 6001 with proper D2D format
"""
import asyncio
import time as ttime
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

rx_log = {}

def mklog(name):
    def cb(s, d):
        rx_log.setdefault(name, []).append(d)
        h = d.hex()
        if not h.startswith("e511"):
            print(f"  [{name} RX] {h}")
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

def mcf_frame(payload):
    """MCF UART frame exactly as char_dev.py produces."""
    head_len = 5; tail_len = 3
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

def d2d_pkt(dst, src, pid, ptype, need_ack, need_rsp, payload):
    """Build a D2D packet: src(1) + dst(1) + id(1) + attr(1) + payload."""
    attr = (ptype << 6) | (need_ack << 5) | (need_rsp << 4) | 0
    return bytes([src, dst, pid, attr]) + payload

async def send(tx, name, data, chans, wait=3.0):
    for c in chans:
        rx_log[c] = []
    print(f"\n>> {name}: {data.hex()}")
    try:
        await client.write_gatt_char(tx, data, response=False)
    except Exception as e:
        print(f"  !! WRITE ERROR: {e}")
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

async def main():
    global client
    dev = await BleakScanner.find_device_by_address(MAC, timeout=10)
    if not dev:
        print("Watch not found!")
        return

    async with BleakClient(dev, timeout=30.0) as cli:
        client = cli
        print(f"Connected, MTU: {client.mtu_size}")

        # Subscribe all channels
        await client.start_notify(RX_URPC, mklog("33f2"))
        await client.start_notify(RX_OTA, mklog("34f2"))
        await client.start_notify(RX_60, mklog("6002"))
        await client.start_notify(RX_61, mklog("6102"))

        now = ttime.localtime()
        ts = bytes([0xA3, now.tm_year % 100, now.tm_mon, now.tm_mday,
                    now.tm_hour, now.tm_min, now.tm_sec, 0])

        # === Step 1: Yucheng bind on 33f1 (uRPC channel, same service as 6001) ===
        print("\n=== STEP 1: Yucheng bind on 33f1 ===")
        await send(TX_URPC, "33 02 bind", bytes([0x33, 0x02, 0x01, 0x68, 0x75, 0x19]),
                   ["33f2", "34f2"], wait=2.0)

        if not rx_log.get("33f2"):
            # Try 33 01 on 33f1
            await send(TX_URPC, "33 01 bind", bytes([0x33, 0x01]),
                       ["33f2", "34f2"], wait=2.0)

        # Time sync on 33f1
        await send(TX_URPC, "time sync", ts, ["33f2", "34f2"], wait=1.5)

        # Capabilities
        await send(TX_URPC, "26 01 caps", bytes([0x26, 0x01]),
                   ["33f2", "34f2"], wait=1.5)

        # === Step 2: MCF _ping on 6001 with proper format ===
        print("\n=== STEP 2: MCF _ping on 6001 ===")

        # _ping service payload for uRPC
        ping_svc = b"_ping\x00\x01_ping\x00\xFF"

        # D2D REQ packet: src=0xFE(254=phone), dst=0x01(daemon), id=1,
        # type=0(REQ), need_ack=0, need_rsp=1
        d2d = bytes([0xFE, 0x01, 0x01, 0b00010000])  # REQ + need_rsp only
        d2d += ping_svc

        # TransPacket: proto=1 (D2D)
        trans = bytes([0x01]) + d2d

        # MCF frame
        frame = mcf_frame(trans)
        print(f"MCF frame ({len(frame)}B): {frame.hex()}")
        await send(TX_60, "MCF _ping on 6001", frame,
                   ["6002", "33f2", "34f2"], wait=4.0)

        # === Step 3: MCF _link_up on 6001 ===
        print("\n=== STEP 3: MCF _link_up on 6001 ===")
        link_up = b"_link_up\x00\x01urpc\x00\x01service\x00"
        d2d2 = bytes([0xFE, 0x01, 0x02, 0b00010000]) + link_up
        trans2 = bytes([0x01]) + d2d2
        frame2 = mcf_frame(trans2)
        await send(TX_60, "MCF _link_up on 6001", frame2,
                   ["6002", "33f2", "34f2"], wait=4.0)

        # === Step 4: MCF _dev_info on 6001 ===
        print("\n=== STEP 4: MCF _dev_info on 6001 ===")
        dev_info = b"ffi\x00\x01_dev_info\x00"
        d2d3 = bytes([0xFE, 0x01, 0x03, 0b00010000]) + dev_info
        trans3 = bytes([0x01]) + d2d3
        frame3 = mcf_frame(trans3)
        await send(TX_60, "MCF _dev_info on 6001", frame3,
                   ["6002", "33f2", "34f2"], wait=4.0)

        # === Step 5: Try MCF on 33f1 (after Yucheng bind) ===
        print("\n=== STEP 5: MCF _ping on 33f1 (after bind) ===")
        d2d4 = bytes([0xFE, 0x01, 0x04, 0b00010000]) + ping_svc
        trans4 = bytes([0x01]) + d2d4
        frame4 = mcf_frame(trans4)
        await send(TX_URPC, "MCF _ping on 33f1", frame4,
                   ["33f2", "34f2", "6002"], wait=4.0)

    print("\n=== DONE ===")

if __name__ == "__main__":
    asyncio.run(main())
