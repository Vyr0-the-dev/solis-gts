"""
Step 2: MCF probe after successful bind.
Try MCF on both OTA (34f1) and uRPC (33f1) channels.
"""
import asyncio, sys
from datetime import datetime
from bleak import BleakClient, BleakScanner

MAC = "78:02:B7:E1:28:10"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
TX_URPC = "000033f1-0000-1000-8000-00805f9b34fb"
RX_MAIN = "000033f2-0000-1000-8000-00805f9b34fb"
RX_DATA = "000034f2-0000-1000-8000-00805f9b34fb"
RX_LOG = []

def hx(b):
    return b.hex(" ", -1) if isinstance(b, (bytes, bytearray)) else ""

def on_rx(sender, data):
    tag = "34f2" if "34f2" in sender.uuid else "33f2"
    RX_LOG.append((tag, data))
    if not data.hex().startswith("e511"):
        print(f"  [RX {tag}] {hx(data)}")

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

def make_mcf(payload, frame_id=1):
    frame_len = 5 + 3 + len(payload)
    frame = bytearray([0xFC])
    frame.append((frame_len >> 8) & 0xFF)
    frame.append(frame_len & 0xFF)
    frame.append(frame_id)
    frame.append(0)
    frame += payload
    c = crc16(frame[1:])
    frame.append((c >> 8) & 0xFF)
    frame.append(c & 0xFF)
    frame += b"\xCF"
    return bytes(frame)

def make_d2d(src, dst, pid, ptype, need_ack, need_rsp, payload):
    attr = (ptype << 6) | (need_ack << 5) | (need_rsp << 4)
    return bytes([src, dst, pid, attr]) + payload

def make_ffi_call(func, args=b""):
    payload = bytearray(b"ffi\x00\x01")
    payload += bytearray(func, "utf-8") + b"\x00"
    payload += args
    return bytes(payload)

def arg_str(s):
    return bytes([0x81]) + len(s).to_bytes(2, "little") + bytearray(s, "utf-8") + b"\x00"

def arg_u32(v):
    return bytes([0x04]) + v.to_bytes(4, "little")

def arg_editable(size):
    return bytes([0xC1]) + size.to_bytes(2, "little")

def now_ts():
    now = datetime.now()
    return bytes([0xA3, now.year % 100, now.month, now.day, now.hour, now.minute, now.second, 0])

async def send(client, name, data, wait=2.0):
    RX_LOG.clear()
    print(f"\n>>> {name}: {hx(data)}")
    await client.write_gatt_char(TX_OTA, data, response=False)
    await asyncio.sleep(wait)
    found = [(t, d) for t, d in RX_LOG if not d.hex().startswith("e511")]
    if found:
        for t, d in found:
            print(f"  <<< [{t}] {hx(d)}")
    else:
        print(f"  <<< no response")
    return [d for _, d in found]

async def send_channel(client, tx_char, name, data, wait=2.0):
    RX_LOG.clear()
    print(f"\n>>> [{tx_char[-4:-1]}] {name}: {hx(data)}")
    await client.write_gatt_char(tx_char, data, response=False)
    await asyncio.sleep(wait)
    found = [(t, d) for t, d in RX_LOG if not d.hex().startswith("e511")]
    if found:
        for t, d in found:
            print(f"  <<< [{t}] {hx(d)}")
    else:
        print(f"  <<< no response")
    return [d for _, d in found]

async def main():
    mac = MAC
    if len(sys.argv) > 1:
        mac = sys.argv[1]

    print(f"Scanning for {mac}...")
    dev = await BleakScanner.find_device_by_address(mac, timeout=15.0)
    if not dev:
        print("Watch not found!")
        return

    async with BleakClient(dev, timeout=60.0) as client:
        print(f"Connected. MTU: {client.mtu_size}")
        await client.start_notify(RX_MAIN, on_rx)
        await client.start_notify(RX_DATA, on_rx)

        # Phase 1: Bind + Time Sync
        print("\n=== PHASE 1: OTA Bind ===")
        await send(client, "BIND (33 01)", bytes([0x33, 0x01]))
        await send(client, "TIME SYNC", now_ts())

        # Phase 2: More 26 family commands
        print("\n=== PHASE 2: 26 family sweep ===")
        for sub in [0x00, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F]:
            await send(client, f"26 {sub:02x}", bytes([0x26, sub]), 0.5)
        for sub in [0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x20, 0x30, 0x40, 0x50, 0xFF]:
            await send(client, f"26 {sub:02x}", bytes([0x26, sub]), 0.5)

        # Phase 3: MCF on OTA channel (34f1)
        print("\n=== PHASE 3: MCF on OTA channel ===")

        # MCF _ping 
        ping_payload = b"_ping\x00\x01_ping\x00\xFF"
        d2d = make_d2d(254, 1, 1, 0, 0, 1, ping_payload)
        mcf = make_mcf(d2d)
        await send_channel(client, TX_URPC, "MCF _ping on 33f1", mcf, 3.0)

        # MCF _dev_info
        info_payload = b"ffi\x00\x01_dev_info\x00"
        d2d = make_d2d(254, 1, 2, 0, 0, 1, info_payload)
        mcf = make_mcf(d2d)
        await send_channel(client, TX_URPC, "MCF _dev_info on 33f1", mcf, 3.0)

        # MCF _link_up
        link_payload = b"_link_up\x00\x01urpc\x00\x01service\x00"
        d2d = make_d2d(254, 1, 3, 0, 0, 1, link_payload)
        mcf = make_mcf(d2d)
        await send_channel(client, TX_URPC, "MCF _link_up on 33f1", mcf, 3.0)

        # MCF fal_probe on 33f1
        fal_payload = make_ffi_call("fal_partition_find", arg_str("download"))
        d2d = make_d2d(254, 1, 4, 0, 0, 1, fal_payload)
        mcf = make_mcf(d2d)
        await send_channel(client, TX_URPC, "MCF fal_find(download) on 33f1", mcf, 3.0)

        # MCF fal_read on 33f1
        read_payload = make_ffi_call("fal_partition_read",
            arg_str("download") + arg_u32(0) + arg_editable(64) + arg_u32(64))
        d2d = make_d2d(254, 1, 5, 0, 0, 1, read_payload)
        mcf = make_mcf(d2d)
        await send_channel(client, TX_URPC, "MCF fal_read(download,64) on 33f1", mcf, 3.0)

        # Phase 4: Try MCF directly on OTA channel too
        print("\n=== PHASE 4: MCF on OTA channel (34f1) ===")
        mcf2 = make_mcf(make_d2d(254, 1, 1, 0, 0, 1, ping_payload))
        await send_channel(client, TX_OTA, "MCF _ping on 34f1", mcf2, 3.0)

        print("\n=== DONE ===")

if __name__ == "__main__":
    asyncio.run(main())
