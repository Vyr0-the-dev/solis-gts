"""
Replay the official QCY app "find watch" action for QCY Watch GTS / WA22GTSA.

Static APK trace:
  QCYWatchManager.findWatch()
  -> UTEPedManager.findWatch()
  -> WriteCommandToBLE.findBand(2)
  -> writeChara(AB 00 00 00 01 02 07 01)

WA22GTSA uses the older UTEPed path, so normal writes go to 33f1 and responses
come back on 33f2. Android's SDK path uses writeCharacteristic() without
switching to write-without-response, so 33f1 writes are sent with response.

This script only sends bind, time sync, and the safe find-watch command. It
does not touch OTA, d0ff/ffd1, factory reset, disconnect, FAL, or shell/uRPC
commands.
"""
import argparse
import asyncio
import time

from bleak import BleakClient, BleakScanner


DEFAULT_MAC = "78:02:B7:E1:28:10"
TX_UTE = "000033f1-0000-1000-8000-00805f9b34fb"
RX_UTE = "000033f2-0000-1000-8000-00805f9b34fb"
RX_BLE5 = "000034f2-0000-1000-8000-00805f9b34fb"


def build_find_watch_command(mode: int = 2) -> bytes:
    if not 0 <= mode <= 255:
        raise ValueError("mode must fit in one byte: 0..255")
    return bytes([0xAB, 0x00, 0x00, 0x00, 0x01, mode & 0xFF, 0x07, 0x01])


async def write_cmd(client: BleakClient, label: str, data: bytes, wait_s: float) -> None:
    print(f">> {label}: {data.hex()} (write-response)")
    await client.write_gatt_char(TX_UTE, data, response=True)
    await asyncio.sleep(wait_s)


async def run(args: argparse.Namespace) -> int:
    command = build_find_watch_command(args.mode)
    print(f"Command : {command.hex()}")
    print(f"Channel : ute ({TX_UTE})")

    if args.dry_run:
        return 0

    print(f"Scanning for {args.mac}...")
    device = await BleakScanner.find_device_by_address(args.mac, timeout=args.scan_timeout)
    if device is None:
        print("Watch not found. Turn phone Bluetooth off and wake the watch screen, then retry.")
        return 2

    rx_packets: list[tuple[str, bytes]] = []

    def on_rx(label: str):
        def handler(_sender, data: bytearray) -> None:
            packet = bytes(data)
            rx_packets.append((label, packet))
            print(f"<< {label}: {packet.hex()}")

        return handler

    async with BleakClient(device, timeout=args.connect_timeout) as client:
        print(f"Connected. MTU={client.mtu_size}")
        await client.start_notify(RX_UTE, on_rx("33f2"))
        await client.start_notify(RX_BLE5, on_rx("34f2"))

        if not args.no_handshake:
            await write_cmd(client, "BIND", bytes([0x33, 0x01]), 0.35)
            now = time.localtime()
            time_cmd = bytes(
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
            await write_cmd(client, "TIME_SYNC", time_cmd, 0.35)

        await write_cmd(client, "FIND_WATCH", command, args.wait)
        print(f"Done. RX packets observed: {len(rx_packets)}")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mac", default=DEFAULT_MAC)
    parser.add_argument("--mode", type=int, default=2, help="UTE findBand argument; official app uses 2")
    parser.add_argument("--dry-run", action="store_true", help="print command only")
    parser.add_argument("--no-handshake", action="store_true", help="skip bind/time sync")
    parser.add_argument("--scan-timeout", type=float, default=12.0)
    parser.add_argument("--connect-timeout", type=float, default=30.0)
    parser.add_argument("--wait", type=float, default=8.0, help="seconds to observe after find-watch write")
    args = parser.parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
