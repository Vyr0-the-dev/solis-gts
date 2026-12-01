"""
Round 2: Test Goodix DFU (6287), encrypted channel, Yucheng bruteforce, d0ff safe commands.
Avoids the 0x02 on ffd1 which crashes.
"""

import asyncio
import time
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
D0FF_FFD1 = "0000ffd1-0000-1000-8000-00805f9b34fb"
GOODIX_TX = "00006387-3c17-d293-8e48-14fe2e4da212"
GOODIX_RX = "00006487-3c17-d293-8e48-14fe2e4da212"
ENC_TX = "0000fd03-0000-1000-8000-00805f9b34fb"
ENC_RX = "0000fd04-0000-1000-8000-00805f9b34fb"


async def main():
    print("=" * 60)
    print("ROUND 2: Goodix DFU + Encrypted + Yucheng Bruteforce")
    print("=" * 60)

    dev = await BleakScanner.find_device_by_address(MAC, timeout=10)
    if not dev:
        print("Watch not found!")
        return

    async with BleakClient(dev, timeout=30.0) as client:
        print(f"Connected! MTU: {client.mtu_size}")

        # Subscribe to all notification channels
        rx_log = {}

        def make_handler(ch):
            def cb(s, d):
                rx_log[ch].append(d)
            return cb

        for uuid, ch in [
            (RX_URPC, "33f2"), (RX_OTA, "34f2"),
            (RX_60, "6002"), (RX_61, "6102"),
            (GOODIX_RX, "6487"), (ENC_RX, "fd04"),
        ]:
            rx_log[ch] = []
            try:
                await client.start_notify(uuid, make_handler(ch))
            except Exception as e:
                print(f"  [NOTIFY {ch}] fail: {e}")

        def show_rx(ch, min_len=0):
            for d in rx_log[ch]:
                if len(d) > min_len:
                    print(f"  << [{ch}] ({len(d)}B) {d.hex()[:200]}")
            rx_log[ch].clear()

        async def send(tx, name, data, wait=1.0):
            print(f">> {name}: {data.hex()}")
            await client.write_gatt_char(tx, data, response=False)
            await asyncio.sleep(wait)

        # === 1. Yucheng bind on 34f1 first ===
        print("\n--- 1. Bind on 34f1 ---")
        await send(TX_OTA, "BIND", bytes([0x33, 0x01]), wait=0.5)
        show_rx("33f2")

        now = time.localtime()
        ts = bytes([0xA3, now.tm_year % 100, now.tm_mon, now.tm_mday,
                    now.tm_hour, now.tm_min, now.tm_sec, 0])
        await send(TX_OTA, "TIME SYNC", ts, wait=0.5)
        show_rx("33f2")

        # === 2. Yucheng command bruteforce on 34f1 ===
        print("\n--- 2. Yucheng 34f1 bruteforce 0x20-0x4F ---")
        for cmd in range(0x20, 0x50):
            await send(TX_OTA, f"34f1 0x{cmd:02x}", bytes([cmd]), wait=0.05)
            if rx_log["34f2"]:
                d = rx_log["34f2"][0]
                print(f"  !! 34f1 0x{cmd:02x} got response: {d.hex()}")
                rx_log["34f2"].clear()
            if not client.is_connected:
                print(f"  !! DISCONNECTED at 0x{cmd:02x}")
                return

        # === 3. Try multi-byte Yucheng commands on 34f1 ===
        print("\n--- 3. Multi-byte Yucheng on 34f1 ---")
        multi_cmds = [
            ("26 04", bytes([0x26, 0x04])),
            ("26 05", bytes([0x26, 0x05])),
            ("26 10", bytes([0x26, 0x10])),
            ("26 20", bytes([0x26, 0x20])),
            ("26 30", bytes([0x26, 0x30])),
            ("26 40", bytes([0x26, 0x40])),
            ("26 50", bytes([0x26, 0x50])),
            ("27 00", bytes([0x27, 0x00])),
            ("33 02", bytes([0x33, 0x02])),
            ("33 03", bytes([0x33, 0x03])),
            ("AF AA", bytes([0xAF, 0xAA])),
            ("AF 01", bytes([0xAF, 0x01])),
            ("A1", bytes([0xA1])),
            ("A2", bytes([0xA2])),
            ("AA", bytes([0xAA])),
            ("AB", bytes([0xAB])),
        ]
        for name, data in multi_cmds:
            await send(TX_OTA, f"34f1 {name}", data, wait=0.3)
            for ch in ["34f2", "33f2"]:
                show_rx(ch)
            if not client.is_connected:
                print(f"  !! DISCONNECTED at {name}")
                return

        # === 4. Yucheng bruteforce on 33f1 ===
        print("\n--- 4. Yucheng 33f1 bruteforce ---")
        for cmd in range(0x01, 0x30):
            await send(TX_URPC, f"33f1 0x{cmd:02x}", bytes([cmd]), wait=0.05)
            if rx_log["33f2"]:
                d = rx_log["33f2"][0]
                if d != bytes([cmd]):  # skip echoes
                    print(f"  !! 33f1 0x{cmd:02x} got: {d.hex()}")
                rx_log["33f2"].clear()
            if not client.is_connected:
                print(f"  !! DISCONNECTED at 0x{cmd:02x}")
                return

        # === 5. Goodix DFU (6287) ===
        print("\n--- 5. Goodix DFU (6287) ---")
        goodix_commands = [
            ("0x01 (version?)", bytes([0x01])),
            ("0x10 (info?)", bytes([0x10])),
            ("0x11 + addr 0 + len 0x100", bytes([0x11, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01])),
            ("0x30 (cmd?)", bytes([0x30])),
            ("0x40 (cmd?)", bytes([0x40])),
            ("0xFF (reset?)", bytes([0xFF])),
            ("0x12 + addr 0 + len 16", bytes([0x12, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00])),
            ("0x13 0x00 0x01", bytes([0x13, 0x00, 0x01])),
            ("0x14 + addr 0", bytes([0x14, 0x00, 0x00, 0x00, 0x00])),
        ]
        for name, data in goodix_commands:
            await send(GOODIX_TX, f"6287 {name}", data, wait=0.5)
            show_rx("6487")
            if not client.is_connected:
                print(f"  !! DISCONNECTED at 6287 {name}")
                return

        # === 6. Encrypted channel ===
        print("\n--- 6. Encrypted fd03 ---")
        enc_cmds = [
            ("0x00 (hello)", bytes([0x00])),
            ("0x01", bytes([0x01])),
            ("0x0F", bytes([0x0F])),
            ("0x10", bytes([0x10])),
            ("0xFE", bytes([0xFE])),
            ("0x05", bytes([0x05])),
            ("0xAA", bytes([0xAA])),
            ("0x12 0x34", bytes([0x12, 0x34])),
        ]
        for name, data in enc_cmds:
            await send(ENC_TX, f"fd03 {name}", data, wait=0.5)
            show_rx("fd04")
            if not client.is_connected:
                print(f"  !! DISCONNECTED at fd03 {name}")
                return

        # === 7. d0ff ffd1 safe commands (AVOID 0x02!) ===
        print("\n--- 7. d0ff ffd1 safe commands ---")
        safe_cmds = [
            ("0x01", bytes([0x01])),
            ("0x10", bytes([0x10])),
            ("0x11", bytes([0x11])),
            ("0x03 0x00", bytes([0x03, 0x00])),   # BUFFER_CHECK?
            ("0x04 0x00", bytes([0x04, 0x00])),
            ("0x05 0x00", bytes([0x05, 0x00])),   # ACTIVE?
            ("0x06 0x00", bytes([0x06, 0x00])),   # READ?
            ("0x07 0x00", bytes([0x07, 0x00])),
            ("0x70 0x00", bytes([0x70, 0x00])),
            ("0x71 0x00", bytes([0x71, 0x00])),
            ("0x72 0x00", bytes([0x72, 0x00])),
        ]
        for name, data in safe_cmds:
            await send(D0FF_FFD1, f"d0ff {name}", data, wait=0.3)
            # Check all channels for response
            for ch in ["33f2", "34f2", "6002", "6102", "6487", "fd04"]:
                show_rx(ch, min_len=0)
            if not client.is_connected:
                print(f"  !! DISCONNECTED at d0ff {name}")
                return

        # === 8. Read d0ff characteristics to see if any state changed ===
        print("\n--- 8. Re-read d0ff ---")
        for uuid, name in [
            (D0FF_FFD1, "ffd1 (no read)"),
        ]:
            pass  # ffd1 is write-only, can't read

        print("\n=== ALL DONE (no crash) ===")


if __name__ == "__main__":
    asyncio.run(main())
