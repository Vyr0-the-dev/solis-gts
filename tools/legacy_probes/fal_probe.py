import asyncio, os, sys
from datetime import datetime
from bleak import BleakClient, BleakScanner

DEFAULT_MAC = "78:02:B7:E1:28:10"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
TX_DATA = "00006101-0000-1000-8000-00805f9b34fb"
RX_33 = "000033f2-0000-1000-8000-00805f9b34fb"
RX_34 = "000034f2-0000-1000-8000-00805f9b34fb"
RX_61 = "00006102-0000-1000-8000-00805f9b34fb"
RX_LOG = []

def hx(b):
    return b.hex(" ", -1) if isinstance(b, (bytes, bytearray)) else ""

def on_rx(sender, data):
    tag = "??"
    if "34f2" in sender: tag = "34f2"
    elif "33f2" in sender: tag = "33f2"
    elif "6102" in sender: tag = "6102"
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

def make_urpc_call(service, func, args_bytes=b""):
    payload = bytearray(service, "utf-8") + b"\x00\x01"
    payload += bytearray(func, "utf-8") + b"\x00"
    payload += args_bytes
    return bytes(payload)

def arg_scalar(v, fmt="<I"):
    return v.to_bytes(4, "little")

def arg_string(s):
    b = bytearray(s, "utf-8") + b"\x00"
    return bytes([0x81]) + len(b).to_bytes(2, "little") + b

def arg_editable(size):
    return bytes([0xC1]) + size.to_bytes(2, "little")

def arg_u32(val):
    return bytes([0x04]) + val.to_bytes(4, "little")

SVC_FFI = "ffi"
DID_APP = 254
DID_DAEMON = 1

def now_ts():
    now = datetime.now()
    return bytes([0xA3, now.year % 100, now.month, now.day, now.hour, now.minute, now.second, 0])

async def send_ota(client, name, data, wait=2.0):
    RX_LOG.clear()
    print(f"\n>>> OTA {name}: {hx(data)}")
    try:
        await client.write_gatt_char(TX_OTA, data, response=True)
    except Exception as e:
        print(f"  !! OTA write error: {e}")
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

async def send_data(client, tx_char, name, data, wait=3.0):
    RX_LOG.clear()
    print(f"\n>>> DATA {name}: {hx(data)}")
    try:
        await client.write_gatt_char(tx_char, data, response=False)
    except Exception as e:
        print(f"  !! DATA write error: {e}")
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

def make_ffi_call_mcf(func_name, args=b"", frame_id=1):
    payload = make_urpc_call(SVC_FFI, func_name, args)
    d2d = make_d2d(DID_APP, DID_DAEMON, frame_id, 0, 0, 1, payload)
    trans = bytes([0x01]) + d2d
    return make_mcf(trans, frame_id)

async def dry_run(mac):
    print("=== DRY RUN ===")
    print(f"Target: {mac}\n")
    uid = os.urandom(3)
    cmds = [
        ("BIND (33 02 01 <uid>)", bytes([0x33, 0x02, 0x01]) + uid),
        ("TIME SYNC", now_ts()),
        ("FLASH INFO (26 01)", bytes([0x26, 0x01])),
        ("CAPABILITIES (AF AA)", bytes([0xAF, 0xAA])),
    ]
    print("-- OTA channel commands --")
    for name, cmd in cmds:
        print(f"  {name:35s} => {hx(cmd)}")

    print("\n-- Data channel MCF commands (6101) --")
    mcf_ping = make_ffi_call_mcf("_ping", arg_string("_ping") + bytes([0xFF]), 1)
    mcf_dev_info = make_ffi_call_mcf("_dev_info", b"", 2)
    mcf_probe = make_ffi_call_mcf("fal_partition_find", arg_string("download"), 3)
    mcf_probe2 = make_ffi_call_mcf("fal_partition_find", arg_string("app"), 4)
    mcf_read = make_ffi_call_mcf("fal_partition_read",
        arg_string("download") + arg_u32(0) + arg_editable(256) + arg_u32(256), 5)

    for name, frame in [
        ("MCF _ping on 6101", mcf_ping),
        ("MCF _dev_info on 6101", mcf_dev_info),
        ("MCF fal_partition_find(download)", mcf_probe),
        ("MCF fal_partition_find(app)", mcf_probe2),
        ("MCF fal_partition_read(download,256)", mcf_read),
    ]:
        print(f"  {name:45s}")
        print(f"  {'':45s} frame({len(frame)}B) = {hx(frame)}")
    print()

async def phase_data_channel(client):
    print("\n=== DATA CHANNEL: MCF on 6101 ===")
    await client.start_notify(RX_61, on_rx)

    for fid, svc_func_args in [
        (1, ("_ping", arg_string("_ping") + bytes([0xFF]))),
        (2, ("_dev_info", b"")),
        (3, ("fal_partition_find", arg_string("download"))),
        (4, ("fal_partition_find", arg_string("app"))),
        (5, ("fal_partition_find", arg_string("dial"))),
        (6, ("fal_partition_find", arg_string("factory"))),
        (7, ("fal_partition_find", arg_string("params"))),
        (8, ("_ping", arg_string("_ping") + bytes([0xFF]))),
    ]:
        func, args = svc_func_args
        frame = make_ffi_call_mcf(func, args, fid)
        await send_data(client, TX_DATA, f"MCF {func}", frame, wait=2.5)
        await asyncio.sleep(0.5)

    print("\n--- Trying fal_partition_read on 6101 ---")
    for part in ["download", "app", "dial"]:
        for fid, read_args in [
            (20, (part, arg_u32(0) + arg_editable(64) + arg_u32(64))),
        ]:
            func, args = ("fal_partition_read", arg_string(read_args[0]) + read_args[1])
            frame = make_ffi_call_mcf(func, args, fid)
            await send_data(client, TX_DATA, f"MCF {func}({part})", frame, wait=3.0)
            await asyncio.sleep(0.5)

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
        await client.start_notify(RX_33, on_rx)
        await client.start_notify(RX_34, on_rx)

        uid = os.urandom(3)
        print(f"\nUser ID: {hx(uid)}")

        await send_ota(client, "BIND (33 02 01 <uid>)", bytes([0x33, 0x02, 0x01]) + uid)
        await send_ota(client, "TIME SYNC", now_ts())
        await send_ota(client, "FLASH INFO (26 01)", bytes([0x26, 0x01]))
        await send_ota(client, "CAPABILITIES (AF AA)", bytes([0xAF, 0xAA]))

        await phase_data_channel(client)

        print("\n=== FAL PROBE complete ===")

if __name__ == "__main__":
    asyncio.run(main())
