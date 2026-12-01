"""
YC Protocol v2 — write to OTA channel (34f1), read from 33f2/34f2.

Discovery: the watch IGNORES writes on 33f1. Commands must go to 34f1 (OTA TX).
Responses arrive on 33f2 (acks/echoes) and 34f2 (data).
Bind is 33 01 (not 33 02).
"""
import asyncio
import struct
from datetime import datetime
from bleak import BleakClient, BleakScanner

MAC = "78:02:B7:E1:28:10"
TX_URPC = "000033f1-0000-1000-8000-00805f9b34fb"
RX_URPC = "000033f2-0000-1000-8000-00805f9b34fb"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
RX_OTA = "000034f2-0000-1000-8000-00805f9b34fb"

urpc_rx = []
ota_rx = []

def on_urpc(sender, data):
    urpc_rx.append(data)
    h = data.hex()
    if h.startswith("e511"):
        print(f"  [33f2 HB] len={len(data)}")
    else:
        print(f"  [33f2 RX] {h}")

def on_ota(sender, data):
    ota_rx.append(data)
    h = data.hex()
    print(f"  [34f2 RX] {h}")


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


def make_mcf(payload):
    """Build MCF frame around payload."""
    frame_len = 5 + 3 + len(payload)
    frame = bytearray([0xFC])
    frame.append((frame_len >> 8) & 0xFF)
    frame.append(frame_len & 0xFF)
    frame.append(1)  # ver
    frame.append(0)  # type
    frame += payload
    c = crc16(frame[1:])
    frame.append((c >> 8) & 0xFF)
    frame.append(c & 0xFF)
    frame += b"\xCF"
    return bytes(frame)


async def send(tx_char, name, cmd, wait=1.5):
    """Send a command to tx_char, collect responses."""
    print(f"\n  >> [{tx_char[-4:-1]}] {name}: {cmd.hex()}")
    urpc_rx.clear()
    ota_rx.clear()
    await client.write_gatt_char(tx_char, cmd, response=False)
    await asyncio.sleep(wait)
    non_hb_u = [d for d in urpc_rx if not d.hex().startswith("e511")]
    non_hb_o = [d for d in ota_rx if not d.hex().startswith("e511")]
    hb_u = sum(1 for d in urpc_rx if d.hex().startswith("e511"))
    hb_o = sum(1 for d in ota_rx if d.hex().startswith("e511"))
    total = non_hb_u + non_hb_o
    if total:
        for d in non_hb_u:
            print(f"  << [33f2] {d.hex()}")
        for d in non_hb_o:
            print(f"  << [34f2] {d.hex()}")
        return non_hb_u + non_hb_o
    else:
        print(f"  << no response [{hb_u}hbu {hb_o}hbo]")
        return []


async def main():
    global client
    print("=" * 60)
    print("YC PROTOCOL v2 — OTA channel (34f1) focused")
    print("=" * 60)

    device = await BleakScanner.find_device_by_address(MAC, timeout=10)
    if not device:
        print("Watch not found! Wake up screen, turn off phone BT.")
        return

    async with BleakClient(device, timeout=30.0) as cli:
        client = cli
        print(f"\nConnected: {client.is_connected}, MTU: {client.mtu_size}")

        await client.start_notify(RX_URPC, on_urpc)
        await client.start_notify(RX_OTA, on_ota)

        now = datetime.now()
        ts = bytes([0xA3, int(str(now.year)[2:]), now.month, now.day,
                    now.hour, now.minute, now.second, 0])

        # === PHASE 1: Bind on OTA channel ===
        print("\n--- Phase 1: Bind on 34f1 ---")
        await send(TX_OTA, "BIND 33 01", bytes([0x33, 0x01]))
        await send(TX_OTA, "TIME SYNC", ts)
        await send(TX_OTA, "CAPS 26 01", bytes([0x26, 0x01]))
        await send(TX_OTA, "DEVINFO AF AA", bytes([0xAF, 0xAA]))

        # === PHASE 2: Try FEATURES + FIRMWARE ===
        print("\n--- Phase 2: Features ---")
        await send(TX_OTA, "FEATURES BE 01", bytes([0xBE, 0x01]))
        await send(TX_OTA, "FIRMWARE 44 0F", bytes([0x44, 0x0F]))

        # === PHASE 3: MCF on OTA channel (this is the goal) ===
        print("\n--- Phase 3: MCF commands on OTA channel ---")
        d2d_ping = bytes([254, 1, 11, 0, 0, 0, 1])
        ping_payload = b"_ping\x00\x01_ping\x00\xFF"
        await send(TX_OTA, "MCF _ping", make_mcf(d2d_ping + ping_payload))

        d2d_info = bytes([254, 1, 10, 0, 0, 0, 1])
        info_payload = b"ffi\x00\x01_dev_info\x00"
        await send(TX_OTA, "MCF _dev_info", make_mcf(d2d_info + info_payload))

        # === PHASE 4: Try raw FAL commands ===
        print("\n--- Phase 4: FAL access ---")

        # Try raw FAL probe/read
        await send(TX_OTA, "FAL PROBE", b"fal probe\x00")
        await send(TX_OTA, "FAL LIST", b"fal list\x00")

        # Try shell commands
        await send(TX_OTA, "SHELL msh_exec", b"msh_exec\x00fal probe\x00")

        # Try _link_up on OTA channel
        d2d_link = bytes([254, 1, 12, 0, 0, 0, 1])
        link_payload = b"_link_up\x00\x01urpc\x00\x01service\x00"
        await send(TX_OTA, "MCF _link_up", make_mcf(d2d_link + link_payload))

        # === PHASE 5: Longer wait MCF ===
        print("\n--- Phase 5: MCF with longer wait ---")
        d2d_ping2 = bytes([254, 1, 13, 0, 0, 0, 1])
        p2 = b"_ping\x00\x01_ping\x00\xFF"
        await send(TX_OTA, "MCF _ping 3s", make_mcf(d2d_ping2 + p2), wait=3.0)

    print("\n=== DONE ===")


if __name__ == "__main__":
    asyncio.run(main())
