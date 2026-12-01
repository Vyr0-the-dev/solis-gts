"""
Read the QCY Watch GTS real-battery candidate from the proprietary UTE notify
stream.

Why this exists:
- Standard GATT Battery Level 0x2A19 has repeatedly reported a fake 100%.
- Official-app snoop sessions show repeated 33f2 notifications shaped as
  e5 11 00 XX. The final byte tracks plausible battery percentages:
  0x40=64, 0x5f=95, 0x60=96, etc. `0x00` appears during
  upload/apply transitions and is treated as a sentinel, not a battery level.

This script is passive after a normal bind/time-sync handshake. It does not send
OTA start, factory reset, FAL, shell, file, or raw destructive commands.
"""
from __future__ import annotations

import argparse
import asyncio
import statistics
import time
from dataclasses import dataclass

from bleak import BleakClient, BleakScanner


DEFAULT_MAC = "78:02:B7:E1:28:10"
TX_UTE = "000033f1-0000-1000-8000-00805f9b34fb"
RX_UTE = "000033f2-0000-1000-8000-00805f9b34fb"
RX_OTA = "000034f2-0000-1000-8000-00805f9b34fb"
GATT_BATTERY_LEVEL = "00002a19-0000-1000-8000-00805f9b34fb"


@dataclass
class BatteryCandidate:
    channel: str
    raw_hex: str
    level: int
    timestamp: float


def build_time_sync() -> bytes:
    now = time.localtime()
    return bytes(
        [
            0xA3,
            now.tm_year % 100,
            now.tm_mon,
            now.tm_mday,
            now.tm_hour,
            now.tm_min,
            now.tm_sec,
            0x00,
        ]
    )


def decode_e511_battery(packet: bytes) -> int | None:
    if len(packet) != 4:
        return None
    if packet[:3] != bytes.fromhex("e51100"):
        return None
    level = packet[3]
    if 1 <= level <= 100:
        return level
    return None


async def safe_write(client: BleakClient, label: str, data: bytes, wait_s: float = 0.35) -> None:
    print(f">> {label}: {data.hex()}")
    await client.write_gatt_char(TX_UTE, data, response=True)
    await asyncio.sleep(wait_s)


async def run(args: argparse.Namespace) -> int:
    print(f"Scanning for {args.mac}...")
    device = await BleakScanner.find_device_by_address(args.mac, timeout=args.scan_timeout)
    if device is None:
        print("Watch not found. Turn phone Bluetooth off, wake the watch, then retry.")
        return 2

    candidates: list[BatteryCandidate] = []

    def notify_handler(channel: str):
        def handler(_sender, data: bytearray) -> None:
            packet = bytes(data)
            level = decode_e511_battery(packet)
            if level is not None:
                item = BatteryCandidate(channel, packet.hex(), level, time.time())
                candidates.append(item)
                print(f"<< {channel}: {item.raw_hex}  real-battery-candidate={level}%")
            elif args.verbose:
                print(f"<< {channel}: {packet.hex()}")

        return handler

    async with BleakClient(device, timeout=args.connect_timeout) as client:
        print(f"Connected. MTU={client.mtu_size}")

        try:
            gatt_value = await client.read_gatt_char(GATT_BATTERY_LEVEL)
            if gatt_value:
                print(f"GATT 0x2A19 battery: {gatt_value[0]}% (known unreliable on this watch)")
        except Exception as exc:
            print(f"GATT 0x2A19 battery: read failed ({exc})")

        await client.start_notify(RX_UTE, notify_handler("33f2"))
        await client.start_notify(RX_OTA, notify_handler("34f2"))

        if not args.no_handshake:
            await safe_write(client, "BIND", bytes([0x33, 0x01]))
            await safe_write(client, "TIME_SYNC", build_time_sync())

        print(f"Listening for e51100XX notifications for {args.listen_seconds:.1f}s...")
        await asyncio.sleep(args.listen_seconds)

    if not candidates:
        print("No e51100XX battery candidates observed.")
        print("Try again immediately after official app connection or capture a dedicated battery/device-info snoop.")
        return 1

    levels = [item.level for item in candidates]
    print()
    print("Observed real-battery candidates:")
    print(f"  count : {len(levels)}")
    print(f"  first : {levels[0]}%")
    print(f"  last  : {levels[-1]}%")
    print(f"  median: {statistics.median(levels):.0f}%")
    print(f"  unique: {', '.join(str(x) + '%' for x in sorted(set(levels)))}")
    print()
    print("Treat this as confirmed once it matches the QCY app/watch UI within a few percent.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mac", default=DEFAULT_MAC)
    parser.add_argument("--scan-timeout", type=float, default=12.0)
    parser.add_argument("--connect-timeout", type=float, default=30.0)
    parser.add_argument("--listen-seconds", type=float, default=12.0)
    parser.add_argument("--no-handshake", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
