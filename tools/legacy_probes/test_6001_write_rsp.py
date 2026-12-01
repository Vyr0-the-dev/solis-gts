"""
Test writing to 6001 with response=True and different payloads.
Also try MTU negotiation.
"""
import asyncio
import time as ttime
from bleak import BleakClient, BleakScanner

MAC = "78:02:B7:E1:28:10"
TX_60 = "00006001-0000-1000-8000-00805f9b34fb"
RX_60 = "00006002-0000-1000-8000-00805f9b34fb"
TX_URPC = "000033f1-0000-1000-8000-00805f9b34fb"
RX_URPC = "000033f2-0000-1000-8000-00805f9b34fb"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
RX_OTA = "000034f2-0000-1000-8000-00805f9b34fb"
RX_61 = "00006102-0000-1000-8000-00805f9b34fb"

rx_log = {}

def mklog(name):
    def cb(s, d):
        rx_log.setdefault(name, []).append(d)
        h = d.hex()
        if not h.startswith("e511"):
            print(f"  [{name} RX] {h}")
    return cb

async def send(tx, name, data, chans, resp=False, wait=3.0):
    for c in chans:
        rx_log[c] = []
    r = "RSP" if resp else "NORSP"
    print(f"\n>> [{r}] {name}: {data.hex()}")
    try:
        await client.write_gatt_char(tx, data, response=resp)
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
        hb = sum(1 for c in chans for d in rx_log.get(c, []) if d.hex().startswith("e511"))
        print(f"  << no data [{total} pkts, {hb} hb]")
    return found

async def main():
    global client
    dev = await BleakScanner.find_device_by_address(MAC, timeout=10)
    if not dev:
        print("Not found!")
        return

    async with BleakClient(dev, timeout=30.0) as cli:
        client = cli
        print(f"Connected, MTU: {client.mtu_size}")

        # MTU is negotiated during connect on Windows

        await client.start_notify(RX_60, mklog("6002"))
        await client.start_notify(RX_URPC, mklog("33f2"))
        await client.start_notify(RX_OTA, mklog("34f2"))
        await client.start_notify(RX_61, mklog("6102"))

        now = ttime.localtime()
        ts = bytes([0xA3, now.tm_year % 100, now.tm_mon, now.tm_mday,
                    now.tm_hour, now.tm_min, now.tm_sec, 0])

        # === Step 1: Yucheng bind on OTA channel (34f1) - this works ===
        print("\n=== Step 1: Yucheng bind on 34f1 (known working) ===")
        await send(TX_OTA, "33 01 bind", bytes([0x33, 0x01]),
                   ["33f2", "34f2"], resp=False, wait=1.5)
        await send(TX_OTA, "time sync", ts,
                   ["33f2", "34f2"], resp=False, wait=1.5)

        # === Step 2: Try reading 6001 (it has read property) ===
        print("\n=== Step 2: Read 6001 ===")
        try:
            val = await client.read_gatt_char(TX_60)
            print(f"  6001 read: {val.hex() if val else 'empty'}")
        except Exception as e:
            print(f"  6001 read error: {e}")

        # === Step 3: Try various payloads on 6001 with response ===
        print("\n=== Step 3: Various writes to 6001 ===")

        # Single byte - test if it's a control channel
        for desc, payload in [
            ("00", bytes([0x00])),
            ("01", bytes([0x01])),
            ("02", bytes([0x02])),
            ("FF", bytes([0xFF])),
        ]:
            r = await send(TX_60, f"6001 [{desc}]", payload,
                          ["6002", "33f2", "34f2"], resp=False, wait=1.5)
            if r:
                print(f"  *** RESPONSE on 6001 for {desc}! ***")
                break

        # === Step 4: Try bigger payloads on 6001 ===
        print("\n=== Step 4: Bigger writes to 6001 ===")
        for desc, payload in [
            ("33 01 bind", bytes([0x33, 0x01])),
            ("26 01 caps", bytes([0x26, 0x01])),
        ]:
            r = await send(TX_60, f"6001 [{desc}]", payload,
                          ["6002", "33f2", "34f2"], resp=False, wait=2.0)
            if r:
                print(f"  *** RESPONSE! ***")

        # === Step 5: Try 6001 with response=True ===
        print("\n=== Step 5: 6001 with response=True ===")
        for desc, payload in [
            ("00", bytes([0x00])),
            ("01", bytes([0x01])),
            ("33 01", bytes([0x33, 0x01])),
        ]:
            r = await send(TX_60, f"6001 RSP [{desc}]", payload,
                          ["6002", "33f2", "34f2"], resp=True, wait=2.0)
            if r:
                print(f"  *** RESPONSE! ***")

    print("\n=== DONE ===")

if __name__ == "__main__":
    asyncio.run(main())
