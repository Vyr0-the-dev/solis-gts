import asyncio, sys
from datetime import datetime
from bleak import BleakClient, BleakScanner

TX_URPC = "000033f1-0000-1000-8000-00805f9b34fb"

DEFAULT_MAC = "78:02:B7:E1:28:10"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
RX_MAIN = "000033f2-0000-1000-8000-00805f9b34fb"
RX_DATA = "000034f2-0000-1000-8000-00805f9b34fb"
RX_LOG = []

def hx(b):
    return b.hex(" ", -1) if isinstance(b, (bytes, bytearray)) else ""

def on_rx(sender, data):
    tag = "34f2" if "34f2" in sender.uuid else "33f2"
    RX_LOG.append((tag, data))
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

def now_ts():
    now = datetime.now()
    return bytes([0xA3, now.year % 100, now.month, now.day, now.hour, now.minute, now.second, 0])

async def send(client, name, data, wait=2.0, tx_char=None):
    RX_LOG.clear()
    if tx_char is None:
        tx_char = TX_OTA
    print(f"\n>>> [{tx_char[-4:-1]}] {name}: {hx(data)}")
    try:
        await client.write_gatt_char(tx_char, data, response=False)
    except Exception as e:
        print(f"  !! write_gatt_char failed: {e}")
        return []
    await asyncio.sleep(wait)
    found = [(t, d) for t, d in RX_LOG if not d.hex().startswith("e511")]
    if found:
        for t, d in found:
            print(f"  <<< [{t}] {hx(d)}")
    else:
        hb = sum(1 for _, d in RX_LOG if d.hex().startswith("e511"))
        print(f"  <<< no response ({hb} hb)")
    return [d for _, d in found]

async def probe_mcf(client):
    print("\n=== MCF PROBE ===")

    # MCF _ping on uRPC channel (33f1)
    ping = b"_ping\x00\x01_ping\x00\xFF"
    d2d = make_d2d(254, 1, 1, 0, 0, 1, ping)
    await send(client, "MCF _ping", make_mcf(d2d), wait=3.0, tx_char=TX_URPC)

    # MCF _dev_info on uRPC channel
    info = b"ffi\x00\x01_dev_info\x00"
    d2d = make_d2d(254, 1, 2, 0, 0, 1, info)
    await send(client, "MCF _dev_info", make_mcf(d2d), wait=3.0, tx_char=TX_URPC)

    # MCF _link_up on uRPC channel
    link = b"_link_up\x00\x01urpc\x00\x01service\x00"
    d2d = make_d2d(254, 1, 3, 0, 0, 1, link)
    await send(client, "MCF _link_up", make_mcf(d2d), wait=3.0, tx_char=TX_URPC)

    # MCF fal_probe on uRPC channel
    fal = b"ffi\x00\x01fal_partition_find\x00" + bytes([0x81]) + bytes([8, 0]) + b"download\x00"
    d2d = make_d2d(254, 1, 4, 0, 0, 1, fal)
    await send(client, "MCF fal_find(download)", make_mcf(d2d), wait=3.0, tx_char=TX_URPC)

    # MCF _ping on OTA channel (34f1) too
    d2d = make_d2d(254, 1, 5, 0, 0, 1, ping)
    await send(client, "MCF _ping on OTA", make_mcf(d2d), wait=3.0, tx_char=TX_OTA)

async def dry_run(mac):
    print("=== DRY RUN ===")
    print(f"Target: {mac}")
    print()
    cmds = [
        ("BIND (33 01)", bytes([0x33, 0x01])),
        ("TIME SYNC", now_ts()),
        ("FLASH INFO (26 01)", bytes([0x26, 0x01])),
        ("CAPABILITIES (AF AA)", bytes([0xAF, 0xAA])),
        ("FEATURES (BE 01)", bytes([0xBE, 0x01])),
        ("FIRMWARE (44 0F)", bytes([0x44, 0x0F])),
        ("DEVICE VERSION (26 02 00)", bytes([0x26, 0x02, 0x00])),
        ("BATTERY (26 03 00)", bytes([0x26, 0x03, 0x00])),
    ]
    for name, cmd in cmds:
        print(f"  {name:35s} => {hx(cmd)}")
    print()
    ping = b"_ping\x00\x01_ping\x00\xFF"
    d2d = make_d2d(254, 1, 1, 0, 0, 1, ping)
    print(f"  MCF _ping on 33f1            => {hx(make_mcf(d2d))}")
    info = b"ffi\x00\x01_dev_info\x00"
    d2d = make_d2d(254, 1, 2, 0, 0, 1, info)
    print(f"  MCF _dev_info on 33f1        => {hx(make_mcf(d2d))}")
    print()

async def main():
    mac = DEFAULT_MAC
    dry = False
    for a in sys.argv[1:]:
        if a.startswith("--watch="):
            mac = a.split("=", 1)[1]
        elif a == "--dry-run":
            dry = True

    if dry:
        await dry_run(mac)
        return

    print(f"Scanning for {mac}...")
    dev = await BleakScanner.find_device_by_address(mac, timeout=15.0)
    if not dev:
        print("ERROR: Watch not found. Wake it up and turn off phone BT.")
        return

    async with BleakClient(dev, timeout=60.0) as client:
        print(f"Connected. MTU: {client.mtu_size}")

        await client.start_notify(RX_MAIN, on_rx)
        await client.start_notify(RX_DATA, on_rx)

        await send(client, "BIND (33 01)", bytes([0x33, 0x01]))
        await send(client, "TIME SYNC", now_ts())
        await send(client, "FLASH INFO (26 01)", bytes([0x26, 0x01]))
        await send(client, "CAPABILITIES (AF AA)", bytes([0xAF, 0xAA]))
        await send(client, "FEATURES (BE 01)", bytes([0xBE, 0x01]))
        await send(client, "FIRMWARE (44 0F)", bytes([0x44, 0x0F]))
        await send(client, "DEV VERSION (26 02 00)", bytes([0x26, 0x02, 0x00]))
        await send(client, "BATTERY (26 03 00)", bytes([0x26, 0x03, 0x00]))

        await probe_mcf(client)

        print("\n=== BIND + MCF probe complete ===")

if __name__ == "__main__":
    asyncio.run(main())
