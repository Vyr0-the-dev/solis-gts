"""
FAL partition dump: multi-phase approach to access uRPC and read flash.
Phase 1: Pair + encrypted channel MCF/D2D test
Phase 2: Raw D2D on normal channel (bypass _link_up)
Phase 3: Eastapex protobuf read-only fallback
Phase 4: FAL read if access achieved
"""
import sys
import os
import asyncio
import queue
import json
import struct

APK_PYTHON_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "recon", "qcy_apk", "qcy_unzipped", "assets", "python"))
sys.path.append(APK_PYTHON_DIR)

from bleak import BleakClient, BleakScanner
from mcf.mcf_utils import crc16
from urpc.src.ffi import Arg, U8, ARRAY, U32, EDITABLE
from urpc.server.service_status_manage import ServiceStatusManage
from mcf.link.link import MCFLinkStatus
from mcf.trans.d2d import D2DPacket, D2DProto
from datetime import datetime
import global_var

MAC = "78:02:B7:E1:28:10"
TX_URPC = "000033f1-0000-1000-8000-00805f9b34fb"
RX_URPC = "000033f2-0000-1000-8000-00805f9b34fb"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
RX_OTA = "000034f2-0000-1000-8000-00805f9b34fb"
TX_ENC = "0000fd03-0000-1000-8000-00805f9b34fb"
RX_ENC = "0000fd04-0000-1000-8000-00805f9b34fb"
MCF_HEAD = bytes([0xFC])
MCF_END = bytes([0xCF])
DAEMON_ID = 1
DID = 254  # App device ID


def pack_d2d(dst_id, src_id, pkt_id, pkt_type, need_ack, need_rsp, payload):
    attr = (pkt_type << 6) | (1 if need_ack else 0) << 5 | (1 if need_rsp else 0) << 4
    return bytes([src_id, dst_id, pkt_id, attr]) + payload


def pack_mcf(payload):
    frame_len = 5 + 3 + len(payload)
    frame = bytearray([0xFC])
    frame.append((frame_len >> 8) & 0xFF)
    frame.append(frame_len & 0xFF)
    frame.append(1)
    frame.append(0)
    frame += payload
    crc = crc16(frame[1:])
    frame.append((crc >> 8) & 0xFF)
    frame.append(crc & 0xFF)
    frame += b"\xCF"
    return bytes(frame)


def make_ffi_call(func_name, args=[]):
    """Build a D2D packet payload for an FFI call (no _link_up needed)."""
    payload = bytearray(b"ffi\x00\x01")  # svc_name=ffi, ver=1
    payload += Arg(U8 | ARRAY, bytearray(func_name, "utf8")).to_bytes()
    for a in args:
        payload += a.to_bytes()
    return bytes(payload)


def make_ffi_fal_read(part_name, addr, size):
    """Build payload for fal_partition_read FFI call."""
    part_arg = Arg(U8 | ARRAY, bytearray(part_name + "\0", "utf8"))
    addr_arg = Arg(U32, addr)
    buf_arg = Arg(U8 | ARRAY | EDITABLE, list(range(size)))
    len_arg = Arg(U32, size)
    return make_ffi_call("fal_partition_read", [part_arg, addr_arg, buf_arg, len_arg])


def make_ffi_fal_probe(part_name):
    """Build payload for fal_partition_find FFI call."""
    part_arg = Arg(U8 | ARRAY, bytearray(part_name + "\0", "utf8"))
    return make_ffi_call("fal_partition_find", [part_arg])


class MCFParser:
    def __init__(self):
        self.buf = bytearray()
        self.packets = []

    def feed(self, data):
        self.buf += data
        while len(self.buf) >= 8:
            if self.buf[0] != 0xFC:
                self.buf.pop(0)
                continue
            frame_len = (self.buf[1] << 8) | self.buf[2]
            if len(self.buf) < frame_len:
                break
            if self.buf[frame_len - 1] != 0xCF:
                self.buf.pop(0)
                continue
            payload = bytes(self.buf[5:frame_len - 3])
            self.packets.append(payload)
            self.buf = self.buf[frame_len:]

    def get(self):
        if self.packets:
            return self.packets.pop(0)
        return None


async def phase1_encrypted_channel(client, results):
    """Phase 1: Try MCF/D2D through encrypted fd03/fd04 channel."""
    print("\n=== PHASE 1: Encrypted Channel (fd03/fd04) ===")

    mcf = MCFParser()

    def on_enc_notify(sender, data):
        mcf.feed(data)
        print(f"  [fd04 RX] {data.hex()}")

    try:
        await client.start_notify(RX_ENC, on_enc_notify)
        print("  fd04 notify subscribed")
    except Exception as e:
        print(f"  fd04 subscribe failed: {e}")
        return False

    # Try sending various packet types through encrypted channel
    # 1. Raw heartbeat-like packet
    print("\n  1.1 Sending heartbeat-like packet...")
    await client.write_gatt_char(TX_ENC, bytes([0xE5, 0x11, 0x00, 0x01]), response=False)
    await asyncio.sleep(1)

    # 2. MCF-framed D2D _dev_info request (no _link_up needed per urpc.py)
    print("\n  1.2 Sending MCF _dev_info via encrypted channel...")
    payload = pack_d2d(DAEMON_ID, DID, 1, 0, 0, 1, make_ffi_call("_dev_info"))
    pkt = pack_mcf(payload)
    await client.write_gatt_char(TX_ENC, pkt, response=False)
    await asyncio.sleep(2)

    # 3. MCF-framed D2D _ping
    print("\n  1.3 Sending MCF _ping via encrypted channel...")
    ping_payload = bytearray(b"_ping\x00\x01") + Arg(U8 | ARRAY, bytearray("_ping", "utf8")).to_bytes() + Arg(U8, 0xFF).to_bytes()
    payload = pack_d2d(DAEMON_ID, DID, 2, 0, 0, 1, ping_payload)
    pkt = pack_mcf(payload)
    await client.write_gatt_char(TX_ENC, pkt, response=False)
    await asyncio.sleep(2)

    # 4. Send raw D2D _link_up
    print("\n  1.4 Sending _link_up via encrypted...")
    link_up_args = Arg(U8 | ARRAY, bytearray("_link_up", "utf8")).to_bytes()
    link_up_payload = bytearray(b"ffi\x00\x01") + link_up_args
    payload = pack_d2d(DAEMON_ID, DID, 3, 0, 0, 1, link_up_payload)
    pkt = pack_mcf(payload)
    await client.write_gatt_char(TX_ENC, pkt, response=False)
    await asyncio.sleep(2)

    # Check for responses
    collected = []
    while True:
        p = mcf.get()
        if p is None:
            break
        collected.append(p)

    if collected:
        print(f"\n  Got {len(collected)} MCF responses from encrypted channel!")
        for i, p in enumerate(collected):
            print(f"    [{i}] {p.hex()}")
        results["encrypted_responses"] = collected
        return True
    else:
        print("\n  No MCF responses from encrypted channel.")
        return False


async def phase2_raw_d2d_normal(client, results):
    """Phase 2: Try raw D2D packets on normal 0x33f1 channel with local state bypass."""
    print("\n=== PHASE 2: Raw D2D on Normal Channel ===")

    mcf = MCFParser()
    all_rx = []

    def on_rx(sender, data):
        mcf.feed(data)
        all_rx.append(data)
        print(f"  [33f2 RX] {data.hex()}")

    try:
        await client.start_notify(RX_URPC, on_rx)
        print("  33f2 notify subscribed")
    except Exception as e:
        print(f"  33f2 subscribe failed: {e}")
        return

    # OTA bind first (handshake)
    print("\n  2.0 OTA Bind handshake...")
    await client.write_gatt_char(TX_OTA, bytes([0x33, 0x01]), response=False)
    await asyncio.sleep(0.5)
    now = datetime.now()
    time_cmd = bytes([0xA3, int(str(now.year)[2:]), now.month, now.day, now.hour, now.minute, now.second, 0])
    await client.write_gatt_char(TX_OTA, time_cmd, response=False)
    await asyncio.sleep(0.5)

    # Set local service status to True (bypass local check)
    MCFLinkStatus().set_link_status(True)
    ServiceStatusManage().set_wear_service_status(True)
    ServiceStatusManage().set_link_layer_status(True)

    # 1. Try _dev_info directly (allowed without _link_up per urpc.py:93-94)
    print("\n  2.1 _dev_info on normal channel...")
    payload = pack_d2d(DAEMON_ID, DID, 10, 0, 0, 1, make_ffi_call("_dev_info"))
    pkt = pack_mcf(payload)
    print(f"  TX MCF frame: {pkt.hex()}")
    await client.write_gatt_char(TX_URPC, pkt, response=False)
    await asyncio.sleep(2)

    # 2. Try _ping
    print("\n  2.2 _ping on normal channel...")
    ping_payload = bytearray(b"_ping\x00\x01") + Arg(U8 | ARRAY, bytearray("_ping", "utf8")).to_bytes() + Arg(U8, 0xFF).to_bytes()
    payload = pack_d2d(DAEMON_ID, DID, 11, 0, 0, 1, ping_payload)
    pkt = pack_mcf(payload)
    await client.write_gatt_char(TX_URPC, pkt, response=False)
    await asyncio.sleep(2)

    # 3. Try FAL probe for "download" partition
    print("\n  2.3 FAL probe 'download' partition...")
    payload = pack_d2d(DAEMON_ID, DID, 12, 0, 0, 1, make_ffi_fal_probe("download"))
    pkt = pack_mcf(payload)
    await client.write_gatt_char(TX_URPC, pkt, response=False)
    await asyncio.sleep(2)

    # 4. Try FAL probe for "app" partition
    print("\n  2.4 FAL probe 'app' partition...")
    payload = pack_d2d(DAEMON_ID, DID, 13, 0, 0, 1, make_ffi_fal_probe("app"))
    pkt = pack_mcf(payload)
    await client.write_gatt_char(TX_URPC, pkt, response=False)
    await asyncio.sleep(2)

    # Check responses
    collected = []
    while True:
        p = mcf.get()
        if p is None:
            break
        collected.append(p)

    if collected:
        print(f"\n  Got {len(collected)} MCF responses from normal channel!")
        for i, p in enumerate(collected):
            # Try to parse as D2D
            if len(p) >= 4:
                src, dst, pid, attr = p[0], p[1], p[2], p[3]
                pkt_type = attr >> 6
                need_ack = (attr >> 5) & 1
                need_rsp = (attr >> 4) & 1
                ptype_names = {0: "REQ", 1: "RSP", 2: "ACK", 3: "BCAST", 4: "PROXY"}
                print(f"    [{i}] D2D src={src} dst={dst} id={pid} type={ptype_names.get(pkt_type, '?')} payload={p[4:].hex()}")
            else:
                print(f"    [{i}] short packet: {p.hex()}")
    else:
        print("\n  No MCF responses from normal channel.")

    # Dump raw notifications too
    if all_rx:
        print(f"\n  Raw 33f2 notifications received: {len(all_rx)}")
        for i, d in enumerate(all_rx):
            print(f"    [{i}] {d.hex()}")


async def phase3_protobuf_info(client, results):
    """Phase 3: Try Eastapex protobuf on 0x8801 channel for device info."""
    print("\n=== PHASE 3: Eastapex Protobuf (8801) ===")

    # Check if 8801 service exists
    rx_data = []

    def on_8804(sender, data):
        rx_data.append(data)
        print(f"  [8804 RX] {data.hex()}")

    # Try to find the service
    service_found = None
    for s in client.services:
        if "8800" in s.uuid.upper():
            service_found = s
            print(f"  Found service: {s.uuid}")
            for c in s.characteristics:
                print(f"    Char: {c.uuid} props={','.join(c.properties)}")
            break

    if not service_found:
        print("  8800 service not found on this watch.")
        return

    # Subscribe to 8804 (notify)
    try:
        await client.start_notify("00008804-0000-1000-8000-00805f9b34fb", on_8804)
        print("  8804 notify subscribed")
    except Exception as e:
        print(f"  8804 subscribe failed: {e}")
        # Try 8802
        try:
            await client.start_notify("00008802-0000-1000-8000-00805f9b34fb", on_8804)
            print("  8802 notify subscribed instead")
        except:
            pass

    # Protobuf wire format: length(2) + id(2) + data
    # Read request: id=2 (d8801_read) with request_id=3 (watch_info)
    # Wire: id=2, data contains request_id=3, type=0
    def make_read_req(req_id):
        """Make a protobuf read request packet."""
        # d8801_read: request_id=1, type=2
        # Proto encoding: field 1 (uint32) = req_id, field 2 (uint32) = 0
        data = bytes([])
        # field 1: varint request_id
        data += bytes([0x08])  # field 1, wire type 0 (varint)
        while req_id > 0x7F:
            data += bytes([(req_id & 0x7F) | 0x80])
            req_id >>= 7
        data += bytes([req_id & 0x7F])
        # field 2: varint type=0
        data += bytes([0x10, 0x00])  # field 2, wire type 0 (varint), value 0
        # Wire format: length(2 LE) + id(2 LE) + data
        wire = struct.pack("<HH", len(data), 2) + data
        return wire

    # Read watch_info (id=3 via read request id=2)
    print("\n  3.1 Read watch_info...")
    pkt = make_read_req(3)
    print(f"  TX 8801: {pkt.hex()}")

    # Need to find the write characteristic (8801)
    write_char = "00008801-0000-1000-8000-00805f9b34fb"
    try:
        await client.write_gatt_char(write_char, pkt, response=True)
        await asyncio.sleep(2)
    except Exception as e:
        print(f"  8801 write failed: {e}")
        try:
            await client.write_gatt_char(write_char, pkt, response=False)
            await asyncio.sleep(2)
        except Exception as e2:
            print(f"  8801 write (no response) failed: {e2}")

    if rx_data:
        print(f"\n  Got {len(rx_data)} responses from protobuf channel!")
        for i, d in enumerate(rx_data):
            print(f"    [{i}] {d.hex()}")
            if len(d) > 4:
                plen, pid = struct.unpack("<HH", d[:4])
                print(f"      Len={plen} ID={pid} Data={d[4:].hex()}")
    else:
        print("  No protobuf responses.")


async def phase4_fal_dump(client, channel_tx, channel_name, part_name="download", size=4096):
    """Phase 4: Attempt FAL read if we have a working channel."""
    print(f"\n=== PHASE 4: FAL Read ({part_name}, {size}B) via {channel_name} ===")

    mcf = MCFParser()
    rx_log = []

    def on_rx(sender, data):
        mcf.feed(data)
        rx_log.append(data)

    # Subscribe based on channel
    rx_char = RX_URPC if "33f1" in channel_tx else RX_ENC
    try:
        await client.start_notify(rx_char, on_rx)
    except Exception:
        pass

    # Try multiple partition names
    parts = ["download", "app", "dial", "factory", "params", "boot"]
    for pname in parts:
        print(f"\n  4.1 Probe partition '{pname}'...")
        payload = pack_d2d(DAEMON_ID, DID, 20 + parts.index(pname), 0, 0, 1, make_ffi_fal_probe(pname))
        pkt = pack_mcf(payload)
        await client.write_gatt_char(channel_tx, pkt, response=False)
        await asyncio.sleep(1.5)

        probe_resp = []
        while True:
            p = mcf.get()
            if p is None:
                break
            probe_resp.append(p)
        if probe_resp:
            for i, p in enumerate(probe_resp):
                print(f"    Response {i}: {p.hex()}")
        else:
            print(f"    No response for probe '{pname}'")

    # If probe succeeded, try read
    print(f"\n  4.2 Read first {size}B from '{part_name}'...")
    payload = pack_d2d(DAEMON_ID, DID, 30, 0, 0, 1, make_ffi_fal_read(part_name, 0, size))
    pkt = pack_mcf(payload)
    await client.write_gatt_char(channel_tx, pkt, response=False)
    await asyncio.sleep(3)

    read_resp = []
    while True:
        p = mcf.get()
        if p is None:
            break
        read_resp.append(p)
    if read_resp:
        print(f"  Got {len(read_resp)} responses!")
        for i, p in enumerate(read_resp):
            print(f"    [{i}] {len(p)}B: {p[:64].hex()}...")
    else:
        print(f"  No FAL read response from '{part_name}'")


async def main():
    print("=" * 60)
    print("FAL PARTITION DUMP - Multi-Phase Attack")
    print("=" * 60)
    print(f"\nMAC: {MAC}")
    print(f"Time: {datetime.now().isoformat()}")

    device = await BleakScanner.find_device_by_address(MAC, timeout=15.0)
    if not device:
        print("\nERROR: Watch not found! Wake up the screen and turn off phone BT.")
        return

    async with BleakClient(device, timeout=60.0) as client:
        print(f"\nConnected: {client.is_connected}")
        print(f"  MTU: {client.mtu_size}")
        results = {}

        # Phase 1: Encrypted channel
        enc_ok = await phase1_encrypted_channel(client, results)

        # Phase 2: Raw D2D on normal channel
        await phase2_raw_d2d_normal(client, results)

        # Phase 3: Protobuf fallback
        await phase3_protobuf_info(client, results)

        print("\n" + "=" * 60)
        print("SUMMARY")
        print("=" * 60)
        if results.get("encrypted_responses"):
            print("  Encrypted channel: RESPONSES RECEIVED!")
            print("  => Try Phase 4 with fd03/fd04 channel")
        else:
            print("  Encrypted channel: no response")
        print("\n  Check output above for details.")

    print("\n=== DONE ===")


if __name__ == "__main__":
    asyncio.run(main())
