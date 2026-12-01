"""
Comprehensive protocol test for QCY Watch GTS flash reading.

Strategy:
1. List ALL services/chars not seen before
2. Bind on 34f1 (Yucheng OTA) -> then try MCF on 6001/33f1
3. Test d0ff ffd1 write commands with various payloads
4. Test 6287 Goodix DFU commands
"""

import asyncio
import time
import struct
from bleak import BleakClient, BleakScanner

MAC = "78:02:B7:E1:28:10"

# Known characteristics
TX_URPC = "000033f1-0000-1000-8000-00805f9b34fb"
RX_URPC = "000033f2-0000-1000-8000-00805f9b34fb"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
RX_OTA = "000034f2-0000-1000-8000-00805f9b34fb"
TX_60 = "00006001-0000-1000-8000-00805f9b34fb"
RX_60 = "00006002-0000-1000-8000-00805f9b34fb"
TX_61 = "00006101-0000-1000-8000-00805f9b34fb"
RX_61 = "00006102-0000-1000-8000-00805f9b34fb"

# d0ff service characteristics
D0FF_FFD1 = "0000ffd1-0000-1000-8000-00805f9b34fb"  # write-without-response
D0FF_FFD2 = "0000ffd2-0000-1000-8000-00805f9b34fb"  # read (MAC)
D0FF_FFE0 = "0000ffe0-0000-1000-8000-00805f9b34fb"  # read (partition table)
D0FF_FFF1 = "0000fff1-0000-1000-8000-00805f9b34fb"  # read (unknown)
D0FF_FFF3 = "0000fff3-0000-1000-8000-00805f9b34fb"  # read (partition count)
D0FF_FFF4 = "0000fff4-0000-1000-8000-00805f9b34fb"  # read (partition sizes)
D0FF_FFE1 = "0000ffe1-0000-1000-8000-00805f9b34fb"  # read (empty)
D0FF_FFF5 = "0000fff5-0000-1000-8000-00805f9b34fb"  # read (empty)

# 6287 Goodix DFU
GOODIX_TX = "00006387-3c17-d293-8e48-14fe2e4da212"  # write-without-response
GOODIX_RX = "00006487-3c17-d293-8e48-14fe2e4da212"  # notify, write

# 02fd encrypted
ENC_TX = "0000fd03-0000-1000-8000-00805f9b34fb"  # write-without-response, write
ENC_RX = "0000fd04-0000-1000-8000-00805f9b34fb"  # notify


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
    """Build MCF UART frame (FC + 2B len + frame_id + 00 + payload + 2B CRC + CF)."""
    frame_len = 5 + len(payload) + 3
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


def make_d2d(src=254, dst=1, sid=1, flags=0, d2d_flags=1, data=b""):
    """Build a D2D packet (D2DPacket format from the APK)."""
    pkt = bytes([src, dst, sid & 0xFF, (sid >> 8) & 0xFF, flags, d2d_flags, len(data)])
    pkt += data
    return pkt


async def read_char(client, uuid, name):
    try:
        val = await client.read_gatt_char(uuid)
        print(f"  [READ {name}] ({len(val)}B) {val.hex()}")
        return val
    except Exception as e:
        print(f"  [READ {name}] error: {e}")
        return None


async def send_and_dump(client, tx_uuid, name, data, rx_handlers, wait=2.0):
    """Send to a characteristic and collect responses."""
    for h in rx_handlers.values():
        h["data"] = []
    print(f"\n>> [{tx_uuid[-4:]}] {name}: {data.hex()}")
    await client.write_gatt_char(tx_uuid, data, response=False)
    await asyncio.sleep(wait)
    found = False
    for ch, h in rx_handlers.items():
        non_hb = [d for d in h["data"] if len(d) < 3 or not d.hex().startswith("e511")]
        for d in non_hb:
            print(f"  << [{ch}] ({len(d)}B) {d.hex()[:120]}")
            found = True
    if not found:
        total = sum(len(h["data"]) for h in rx_handlers.values())
        hb_note = f" [{total} total packets]" if total > 0 else ""
        print(f"  << no data{hb_note}")
    return rx_handlers


async def main():
    print("=" * 60)
    print("COMPREHENSIVE PROTOCOL TEST")
    print("=" * 60)

    dev = await BleakScanner.find_device_by_address(MAC, timeout=10)
    if not dev:
        print("Watch not found! Make phone BT OFF, watch screen ON.")
        return

    async with BleakClient(dev, timeout=30.0) as client:
        print(f"Connected! MTU: {client.mtu_size}")

        # Setup notification handlers
        rx_handlers = {}
        notify_setup = []

        def make_handler(ch_name):
            def cb(s, d):
                rx_handlers[ch_name]["data"].append(d)
            return cb

        for ch_uuid, ch_name in [
            (RX_URPC, "33f2"), (RX_OTA, "34f2"),
            (RX_60, "6002"), (RX_61, "6102"),
            (GOODIX_RX, "6487"), (ENC_RX, "fd04"),
        ]:
            rx_handlers[ch_name] = {"uuid": ch_uuid, "data": []}
            try:
                await client.start_notify(ch_uuid, make_handler(ch_name))
                print(f"  Subscribed to {ch_name}")
            except Exception as e:
                print(f"  [NOTIFY {ch_name}] error: {e}")

        # === STEP 1: Update service list ===
        print("\n--- Step 1: Full service list ---")
        for s in client.services:
            print(f"  Service: {s.uuid}")
            for c in s.characteristics:
                print(f"    Char: {c.uuid} props={c.properties}")

        # === STEP 2: Read d0ff read-only characteristics ===
        print("\n--- Step 2: Read d0ff characteristics ---")
        for uuid, name in [
            (D0FF_FFD2, "ffd2-MAC"),
            (D0FF_FFF1, "fff1-unk"),
            (D0FF_FFE0, "ffe0-part-tbl"),
            (D0FF_FFE1, "ffe1-unk"),
            (D0FF_FFF3, "fff3-count"),
            (D0FF_FFF4, "fff4-sizes"),
            (D0FF_FFF5, "fff5-unk"),
        ]:
            await read_char(client, uuid, name)

        # === STEP 3: Bind on 34f1, THEN try MCF on 6001 ===
        print("\n--- Step 3: Bind + MCF on 6001 ---")
        # First bind
        await send_and_dump(client, TX_OTA, "BIND", bytes([0x33, 0x01]), rx_handlers, wait=0.5)
        # Time sync
        now = time.localtime()
        ts = bytes([0xA3, now.tm_year % 100, now.tm_mon, now.tm_mday,
                    now.tm_hour, now.tm_min, now.tm_sec, 0])
        await send_and_dump(client, TX_OTA, "TIME SYNC", ts, rx_handlers, wait=0.5)

        # Now try MCF _ping on 6001 (protected channel, after auth)
        d2d = make_d2d(src=254, dst=1, sid=1, flags=0, d2d_flags=1, data=b"_ping\x00\x01_ping\x00\xFF")
        mcf_frame = make_mcf_frame(bytes([1]) + d2d)
        await send_and_dump(client, TX_60, "MCF _ping on 6001 (after bind)", mcf_frame,
                           {"6002": rx_handlers["6002"], "33f2": rx_handlers["33f2"]}, wait=3.0)

        # Also try on 33f1 after bind
        d2d2 = make_d2d(src=254, dst=1, sid=2, flags=0, d2d_flags=1, data=b"_ping\x00\x01_ping\x00\xFF")
        mcf_frame2 = make_mcf_frame(bytes([1]) + d2d2)
        await send_and_dump(client, TX_URPC, "MCF _ping on 33f1 (after bind)", mcf_frame2,
                           {"33f2": rx_handlers["33f2"]}, wait=3.0)

        # === STEP 4: d0ff ffd1 write commands ===
        print("\n--- Step 4: d0ff ffd1 commands ---")

        # Read ffe0 and fff4 before any writes for comparison
        print("  Reading before...")
        part_tbl_before = await read_char(client, D0FF_FFE0, "ffe0-before")
        sizes_before = await read_char(client, D0FF_FFF4, "fff4-before")

        # Try various command patterns on ffd1
        cmd_patterns = [
            ("empty", bytes([])),
            ("0x01", bytes([0x01])),
            ("0x02", bytes([0x02])),
            ("0x05", bytes([0x05])),
            ("0x10", bytes([0x10])),
            ("0x11", bytes([0x11])),
            ("0x12", bytes([0x12])),
            ("0x13", bytes([0x13])),
            ("0xFE", bytes([0xFE])),
            ("0xFF", bytes([0xFF])),
            ("0x00 0x01", bytes([0x00, 0x01])),
            ("0x01 0x00", bytes([0x01, 0x00])),
            ("0x03 0x00", bytes([0x03, 0x00])),
            ("0x06 0x00", bytes([0x06, 0x00])),
            ("0x07 0x00", bytes([0x07, 0x00])),
            ("0x70 0x00", bytes([0x70, 0x00])),
            ("0x71 0x00", bytes([0x71, 0x00])),
            ("0x72 0x00", bytes([0x72, 0x00])),
            ("BUFFER_CHECK 0xFF 0x00 0x00 0x00", bytes([0x03, 0xFF, 0x00, 0x00, 0x00])),
        ]

        for name, payload in cmd_patterns:
            await send_and_dump(client, D0FF_FFD1, f"d0ff {name}", payload, rx_handlers, wait=0.5)

        # Read after to see if anything changed
        print("  Reading after...")
        part_tbl_after = await read_char(client, D0FF_FFE0, "ffe0-after")
        sizes_after = await read_char(client, D0FF_FFF4, "fff4-after")

        if part_tbl_before != part_tbl_after:
            print("  *** ffe0 CHANGED after writes! ***")
        if sizes_before != sizes_after:
            print("  *** fff4 CHANGED after writes! ***")

        # === STEP 5: Goodix DFU (6287) ===
        print("\n--- Step 5: Goodix DFU (6287) ---")
        goodix_cmds = [
            ("version", bytes([0x01])),
            ("start", bytes([0x02])),
            ("read_info", bytes([0x10])),
            ("read_flash_offset_0", bytes([0x11, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00])),
            ("reset", bytes([0xFF])),
        ]
        for name, payload in goodix_cmds:
            await send_and_dump(client, GOODIX_TX, f"6287 {name}", payload,
                               {"6487": rx_handlers["6487"]}, wait=1.0)

        # === STEP 6: Encrypted channel (02fd) ===
        print("\n--- Step 6: Encrypted fd03 ---")
        enc_cmds = [
            ("ping", bytes([0x01])),
            ("hello", bytes([0x00])),
            ("MCF _ping", mcf_frame),
        ]
        for name, payload in enc_cmds:
            await send_and_dump(client, ENC_TX, f"fd03 {name}", payload,
                               {"fd04": rx_handlers["fd04"]}, wait=1.0)

        # === STEP 7: Yucheng 34f1 - try all command IDs 0x20-0x3F ===
        print("\n--- Step 7: Yucheng 34f1 command bruteforce (0x20-0x3F) ---")
        for cmd_id in range(0x20, 0x40):
            await send_and_dump(client, TX_OTA, f"Yucheng {cmd_id:02x}", bytes([cmd_id]),
                               {"34f2": rx_handlers["34f2"]}, wait=0.2)

        # === STEP 8: Yucheng 33f1 - command bruteforce ===
        print("\n--- Step 8: Yucheng 33f1 command bruteforce (0x20-0x3F) ---")
        for cmd_id in range(0x20, 0x50):
            await send_and_dump(client, TX_URPC, f"Yucheng 33f1 {cmd_id:02x}", bytes([cmd_id]),
                               {"33f2": rx_handlers["33f2"]}, wait=0.15)

        print("\n=== DONE ===")


if __name__ == "__main__":
    asyncio.run(main())
