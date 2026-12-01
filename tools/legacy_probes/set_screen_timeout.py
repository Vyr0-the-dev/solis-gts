"""
Set the QCY Watch GTS / WA22GTSA display-off timeout through the UTEPed
device-parameters command.

This uses the same safe settings plane seen in the QCY APK:
  A9 00 ... byte[5]=offScreenTime ... byte[12]=00

WA22GTSA routes through the older UTEPed SDK path. That path sends normal
settings writes with WriteCommandToBLE.writeChara(), which targets 33f1. The
alternate 34f1/BLE5 channel is kept as an explicit option for comparisons.
Android uses write-with-response on the 33f1 path; the 34f1 comparison path uses
write-without-response.

It does not send d0ff/ffd1, factory reset, disconnect, OTA-start, FAL, or uRPC
shell/file commands.
"""
import argparse
import asyncio
import time

from bleak import BleakClient, BleakScanner


DEFAULT_MAC = "78:02:B7:E1:28:10"
TX_UTE = "000033f1-0000-1000-8000-00805f9b34fb"
TX_BLE5 = "000034f1-0000-1000-8000-00805f9b34fb"
RX_URPC = "000033f2-0000-1000-8000-00805f9b34fb"
RX_OTA = "000034f2-0000-1000-8000-00805f9b34fb"


def build_set_timeout_command(seconds: int) -> bytes:
    if not 1 <= seconds <= 255:
        raise ValueError("seconds must fit in one byte: 1..255")

    # Mirrors WriteCommandToBLE.sendDeviceParametersInfoToBLE:
    # bArr[0]=0xA9, bArr[1]=0x00, bArr[2..18]=0xFF, bArr[5]=offScreenTime,
    # bArr[12]=0x00. Unset 0xFF fields mean "leave unchanged" in this SDK path.
    cmd = bytearray([0xA9, 0x00] + [0xFF] * 17)
    cmd[5] = seconds & 0xFF
    cmd[12] = 0x00
    return bytes(cmd)


def build_full_known_sync_command(seconds: int) -> bytes:
    if not 1 <= seconds <= 255:
        raise ValueError("seconds must fit in one byte: 1..255")

    # Observed full device-parameter sync packet from logs/btsnoop_full.txt.
    # Byte 5 is offScreenTime in the UTEPed SDK builder. Unlike the sparse
    # packet, this can overwrite multiple profile/settings fields.
    cmd = bytearray.fromhex("a900a000320500001f4001fe00120100000100")
    cmd[5] = seconds & 0xFF
    return bytes(cmd)


async def write_cmd(
    client: BleakClient,
    tx_char: str,
    use_response: bool,
    label: str,
    data: bytes,
    wait_s: float,
) -> None:
    mode = "write-response" if use_response else "write-no-response"
    print(f">> {label}: {data.hex()} ({mode})")
    await client.write_gatt_char(tx_char, data, response=use_response)
    await asyncio.sleep(wait_s)


async def run(args: argparse.Namespace) -> int:
    if args.packet_mode == "sparse":
        cmd = build_set_timeout_command(args.seconds)
    else:
        cmd = build_full_known_sync_command(args.seconds)
    tx_char = TX_UTE if args.channel == "ute" else TX_BLE5
    use_response = args.channel == "ute"
    print(f"Duration: {args.seconds}s")
    print(f"Command : {cmd.hex()}")
    print(f"Packet  : {args.packet_mode}")
    print(f"Channel : {args.channel} ({tx_char})")
    print(f"Write   : {'response' if use_response else 'no-response'}")
    if args.packet_mode == "full-known-sync":
        print("Warning : full-known-sync may overwrite profile/settings fields from the observed template.")

    if args.seconds > 60:
        print("Note: values above 60s are experimental and may be ignored or clamped.")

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
        await client.start_notify(RX_URPC, on_rx("33f2"))
        await client.start_notify(RX_OTA, on_rx("34f2"))

        if not args.no_handshake:
            await write_cmd(client, tx_char, use_response, "BIND", bytes([0x33, 0x01]), 0.35)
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
            await write_cmd(client, tx_char, use_response, "TIME_SYNC", time_cmd, 0.35)

        await write_cmd(client, tx_char, use_response, f"SET_SCREEN_TIMEOUT_{args.seconds}s", cmd, args.wait)
        print(f"Done. RX packets observed: {len(rx_packets)}")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seconds", type=int, help="screen-on duration to request, e.g. 30 or 60")
    parser.add_argument("--mac", default=DEFAULT_MAC)
    parser.add_argument(
        "--channel",
        choices=("ute", "ble5"),
        default="ute",
        help="write channel: ute=33f1 official UTEPed path, ble5=34f1 previous experimental path",
    )
    parser.add_argument(
        "--packet-mode",
        choices=("sparse", "full-known-sync"),
        default="sparse",
        help="sparse changes only timeout byte; full-known-sync replays an observed full A9 template with byte 5 changed",
    )
    parser.add_argument("--dry-run", action="store_true", help="print command only")
    parser.add_argument("--no-handshake", action="store_true", help="skip bind/time sync")
    parser.add_argument("--scan-timeout", type=float, default=12.0)
    parser.add_argument("--connect-timeout", type=float, default=30.0)
    parser.add_argument("--wait", type=float, default=1.5, help="seconds to wait after setting write")
    args = parser.parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
