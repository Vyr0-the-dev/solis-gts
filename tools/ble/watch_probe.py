#!/usr/bin/env python3
"""Strictly read-only BLE diagnostic probe for QCY Watch GTS (WA22GTSA).

Reads GATT identity/feature descriptors and issues only verified read-only UTE
getters (standard: A1, A2, 26 01, 26 05 00; --deep adds: AF AA, BE 01, BE 02,
DB AA, 34 AA, 37 AA plus extra read-only GATT characteristics). Never sends
OTA, bind, time-sync, settings, RealSil d0ff/ffd1, or 6287 silent-DFU writes.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import struct
import sys
import time
from pathlib import Path
from typing import Any

from bleak import BleakClient, BleakScanner

CATALOG_PATH = Path(__file__).resolve().parents[2] / "watchfaces" / "custom" / "catalog.json"


def load_custom_dial_names() -> dict[int, str]:
    if not CATALOG_PATH.exists():
        return {}
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    return {int(item["snNo"]): str(item["name"]) for item in data.get("watchfaces", [])}

DEFAULT_MAC = "78:02:B7:E1:28:10"

UUID_DEVICE_NAME = "00002a00-0000-1000-8000-00805f9b34fb"
UUID_PPCP = "00002a04-0000-1000-8000-00805f9b34fb"
UUID_GATT_BATTERY = "00002a19-0000-1000-8000-00805f9b34fb"
UUID_UTE_CTRL_WRITE = "000033f1-0000-1000-8000-00805f9b34fb"
UUID_UTE_CTRL_NOTIFY = "000033f2-0000-1000-8000-00805f9b34fb"
UUID_UTE_DATA_WRITE = "000034f1-0000-1000-8000-00805f9b34fb"
UUID_UTE_DATA_NOTIFY = "000034f2-0000-1000-8000-00805f9b34fb"
UUID_MIRROR_6001 = "00006001-0000-1000-8000-00805f9b34fb"
UUID_MIRROR_6101 = "00006101-0000-1000-8000-00805f9b34fb"
UUID_REALSIL_BDADDR = "0000ffd2-0000-1000-8000-00805f9b34fb"
UUID_REALSIL_INFO = "0000fff1-0000-1000-8000-00805f9b34fb"
UUID_REALSIL_VERSIONS = "0000ffe0-0000-1000-8000-00805f9b34fb"
UUID_REALSIL_INACTIVE_BANK = "0000ffe1-0000-1000-8000-00805f9b34fb"
UUID_REALSIL_LIMITS = "0000fff4-0000-1000-8000-00805f9b34fb"

COMMAND_SPACING_SECONDS = 0.45

# Strictly read-only UTE control getters verified on RH303LDV002985 (no bind needed)
# Format: (name, characteristic_uuid, write_with_response, command_bytes)
CORE_GETTERS: tuple[tuple[str, str, bool, bytes], ...] = (
    ("firmware", UUID_UTE_CTRL_WRITE, True, bytes.fromhex("A1")),
    ("battery_a2", UUID_UTE_CTRL_WRITE, True, bytes.fromhex("A2")),
    ("dial_config", UUID_UTE_CTRL_WRITE, True, bytes.fromhex("2601")),
    ("dial_slot_0", UUID_UTE_CTRL_WRITE, True, bytes.fromhex("260500")),
)

DEEP_GETTERS: tuple[tuple[str, str, bool, bytes], ...] = (
    ("language", UUID_UTE_CTRL_WRITE, True, bytes.fromhex("AFAA")),
    ("quick_switch_supported", UUID_UTE_CTRL_WRITE, True, bytes.fromhex("BE01")),
    ("quick_switch_status", UUID_UTE_CTRL_WRITE, True, bytes.fromhex("BE02")),
    ("push_msg_settings", UUID_UTE_CTRL_WRITE, True, bytes.fromhex("DBAA")),
    ("spo2_status", UUID_UTE_CTRL_WRITE, True, bytes.fromhex("34AA")),
    ("sos_contacts_count", UUID_UTE_DATA_WRITE, False, bytes.fromhex("37AA")),
)

# Verified feature bit checks from APK UTEPedManager + WriteCommandToBLE
KNOWN_FEATURE_BITS: tuple[tuple[str, int, int], ...] = (
    ("weather7Day", 1, 0x002000),
    ("unicodeTextPush", 1, 0x000004),
    ("newParameterSettings", 2, 0x000001),
    ("sedentaryReminder", 2, 0x000010),
    ("findPhone", 2, 0x000020),
    ("multipleSports", 3, 0x000001),
    ("queryLanguage", 3, 0x000020),
    ("alertMinHeart", 4, 0x000800),
    ("musicControl", 5, 0x000001),
    ("accountIdBind", 5, 0x000004),
    ("spo2Oxygen", 5, 0x000040),
    ("songInfoPush", 5, 0x001000),
    ("moodPressureFatigue", 6, 0x000020),
    ("customSmsReply", 6, 0x000200),
    ("bt3Calling", 6, 0x040000),
    ("sosContacts", 7, 0x000002),
)


def decode_feature_bitmap_33f1(raw: bytes) -> dict[str, Any]:
    """Split the 20-byte 33F1 characteristic into APK functionList1..7 words and flags."""
    if len(raw) != 20:
        return {"rawHex": raw.hex()}
    hex_str = raw.hex().upper()
    words = {
        1: int(hex_str[34:40], 16),
        2: int(hex_str[28:34], 16),
        3: int(hex_str[22:28], 16),
        4: int(hex_str[16:22], 16),
        5: int(hex_str[10:16], 16),
        6: int(hex_str[4:10], 16),
        7: int(hex_str[0:4], 16),
    }
    capabilities = {
        name: ((words[list_num] & mask) == mask)
        for name, list_num, mask in KNOWN_FEATURE_BITS
    }
    return {
        "rawHex": raw.hex(" "),
        "words": {f"list{k}": f"0x{v:06x}" for k, v in words.items()},
        "capabilities": capabilities,
    }


def decode_ble5_info_34f1(raw: bytes) -> dict[str, Any]:
    """Decode the 20-byte 34F1 characteristic: BE u16 maxCommLen + list8..13."""
    if len(raw) < 2:
        return {"rawHex": raw.hex()}
    max_comm_len = struct.unpack_from(">H", raw, 0)[0]
    return {
        "rawHex": raw.hex(" "),
        "maxCommunicationLength": max_comm_len,
        "recommendedChunkPayloadBytes": max(max_comm_len - 3, 0),
    }


def decode_dial_config(frame: bytes) -> dict[str, Any]:
    if len(frame) < 17 or frame[:2] != b"\x26\x01":
        return {"rawHex": frame.hex(" ")}
    dial_id = struct.unpack_from(">I", frame, 2)[0]
    width, height = struct.unpack_from(">HH", frame, 6)
    screen_type = frame[10]
    max_dial_size = struct.unpack_from(">I", frame, 11)[0]
    compat_level = frame[15]
    slot_count = frame[16]
    return {
        "rawHex": frame.hex(" "),
        "activeDialId": dial_id,
        "activeDialIdHex": f"0x{dial_id:08x}",
        "resolution": f"{width}x{height}",
        "screenType": screen_type,
        "maxDialDataSizeBytes": max_dial_size,
        "compatibilityLevel": compat_level,
        "watchFaceCount": slot_count,
    }


def decode_dial_slot(frame: bytes) -> dict[str, Any]:
    if len(frame) < 7 or frame[:2] != b"\x26\x05":
        return {"rawHex": frame.hex(" ")}
    slot = frame[2]
    dial_id = struct.unpack_from(">I", frame, 3)[0]
    return {
        "slot": slot,
        "dialId": None if dial_id == 0xFFFFFFFF else dial_id,
        "dialIdHex": f"0x{dial_id:08x}",
        "isEmpty": dial_id == 0xFFFFFFFF,
    }


def decode_realsil_info(raw: bytes) -> dict[str, Any]:
    if len(raw) < 9:
        return {"rawHex": raw.hex(" ")}
    return {
        "rawHex": raw.hex(" "),
        "icType": raw[0],
        "specVersion": raw[1],
        "secureVersion": raw[2],
        "mode": f"0x{raw[4]:02x}",
        "mtuReported": struct.unpack_from("<H", raw, 7)[0],
    }


def decode_realsil_bdaddr(raw: bytes) -> dict[str, Any]:
    if len(raw) == 12:
        ble_mac = ":".join(f"{b:02X}" for b in raw[:6])
        bt3_mac = ":".join(f"{b:02X}" for b in raw[6:12])
        return {"bleMac": ble_mac, "btClassicMac": bt3_mac, "identical": ble_mac == bt3_mac}
    if len(raw) == 6:
        ble_mac = ":".join(f"{b:02X}" for b in raw)
        return {"bleMac": ble_mac}
    return {"rawHex": raw.hex(" ")}


def decode_language_response(frame: bytes) -> dict[str, Any]:
    if len(frame) < 3 or frame[:2] != b"\xAF\xAA":
        return {"rawHex": frame.hex(" ")}
    return {
        "currentLanguageId": frame[2],
        "supportedMaskHex": frame[15:20].hex(" ") if len(frame) >= 20 else frame[3:].hex(" "),
        "rawHex": frame.hex(" "),
    }


def decode_quick_switch_response(frame: bytes) -> dict[str, Any]:
    if len(frame) < 4 or frame[0] != 0xBE:
        return {"rawHex": frame.hex(" ")}
    return {
        "subCommand": frame[1],
        "flagsHex": frame[2:4].hex(" "),
        "rawHex": frame.hex(" "),
    }


def decode_ppcp(raw: bytes) -> dict[str, Any]:
    if len(raw) != 8:
        return {"rawHex": raw.hex(" ")}
    min_int, max_int, latency, sup_timeout = struct.unpack("<HHHH", raw)
    return {
        "minIntervalMs": min_int * 1.25,
        "maxIntervalMs": max_int * 1.25,
        "latency": latency,
        "supervisionTimeoutMs": sup_timeout * 10,
        "isAllZero": raw == b"\x00" * 8,
    }


async def read_if_present(
    client: BleakClient,
    char_map: dict[str, Any],
    uuid: str,
) -> bytes | None:
    char = char_map.get(uuid)
    if char is None or "read" not in char.properties:
        return None
    return bytes(await client.read_gatt_char(uuid))


async def run_probe(
    mac: str,
    scan_timeout: float,
    connect_timeout: float,
    deep: bool = False,
) -> dict[str, Any]:
    discovered = await BleakScanner.discover(timeout=scan_timeout, return_adv=True)
    target_device = None
    target_adv = None

    for address, (device, adv) in discovered.items():
        if address.upper() == mac.upper():
            target_device = device
            target_adv = adv
            break

    if target_device is None or target_adv is None:
        raise RuntimeError(
            f"Watch {mac} not found in {scan_timeout:.1f}s BLE scan. "
            "Ensure phone Bluetooth is off, PC Bluetooth is on, and the watch is awake."
        )

    rx_frames: list[tuple[str, bytes]] = []

    def make_handler(channel: str):
        def handler(_sender: Any, data: bytearray) -> None:
            rx_frames.append((channel, bytes(data)))

        return handler

    report: dict[str, Any] = {
        "mac": mac.upper(),
        "mode": "deep-readonly" if deep else "standard-readonly",
        "advertisedName": target_device.name,
        "rssiDbm": target_adv.rssi,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    if deep:
        report["advertisement"] = {
            "serviceUuids": list(target_adv.service_uuids),
            "manufacturerData": {f"0x{k:04x}": v.hex(" ") for k, v in target_adv.manufacturer_data.items()},
        }

    async with BleakClient(target_device, timeout=connect_timeout) as client:
        report["mtu"] = client.mtu_size
        char_map: dict[str, Any] = {}
        service_uuids: list[str] = []

        for service in client.services:
            service_uuids.append(service.uuid.lower())
            for char in service.characteristics:
                char_map[char.uuid.lower()] = char

        report["serviceCount"] = len(service_uuids)
        report["hasUrpcService0800"] = any(u.startswith("00000800") for u in service_uuids)
        report["hasSilentDfuService6287"] = any(u.startswith("00006287") for u in service_uuids)

        name_raw = await read_if_present(client, char_map, UUID_DEVICE_NAME)
        if name_raw is not None:
            report["gattDeviceName"] = name_raw.rstrip(b"\x00").decode("utf-8", errors="replace")

        fake_batt = await read_if_present(client, char_map, UUID_GATT_BATTERY)
        if fake_batt:
            report["gattBattery2A19"] = {
                "value": fake_batt[0],
                "isReliable": False,
                "note": "Known fake constant 100% on WA22GTSA; use A2 instead.",
            }

        feat_33f1 = await read_if_present(client, char_map, UUID_UTE_CTRL_WRITE)
        if feat_33f1 is not None:
            report["featureBitmap33F1"] = decode_feature_bitmap_33f1(feat_33f1)

        ble5_34f1 = await read_if_present(client, char_map, UUID_UTE_DATA_WRITE)
        if ble5_34f1 is not None:
            report["ble5Info34F1"] = decode_ble5_info_34f1(ble5_34f1)

        realsil_info = await read_if_present(client, char_map, UUID_REALSIL_INFO)
        if realsil_info is not None:
            report["realsilFff1"] = decode_realsil_info(realsil_info)

        realsil_ver = await read_if_present(client, char_map, UUID_REALSIL_VERSIONS)
        if realsil_ver is not None:
            report["realsilFfe0Bytes"] = len(realsil_ver)

        realsil_lim = await read_if_present(client, char_map, UUID_REALSIL_LIMITS)
        if realsil_lim is not None:
            report["realsilFff4Bytes"] = len(realsil_lim)

        if deep:
            ppcp_raw = await read_if_present(client, char_map, UUID_PPCP)
            if ppcp_raw is not None:
                report["ppcp2A04"] = decode_ppcp(ppcp_raw)

            bdaddr_raw = await read_if_present(client, char_map, UUID_REALSIL_BDADDR)
            if bdaddr_raw is not None:
                report["realsilFfd2"] = decode_realsil_bdaddr(bdaddr_raw)

            inactive_raw = await read_if_present(client, char_map, UUID_REALSIL_INACTIVE_BANK)
            if inactive_raw is not None:
                report["singleBankOtaConfirmed"] = len(inactive_raw) == 0

            m6001 = await read_if_present(client, char_map, UUID_MIRROR_6001)
            m6101 = await read_if_present(client, char_map, UUID_MIRROR_6101)
            if m6001 is not None and m6101 is not None and ble5_34f1 is not None:
                report["mirrorChannelsMatch34F1"] = (m6001 == ble5_34f1 and m6101 == ble5_34f1)

        if UUID_UTE_CTRL_NOTIFY in char_map:
            await client.start_notify(UUID_UTE_CTRL_NOTIFY, make_handler("33F2"))
        if UUID_UTE_DATA_NOTIFY in char_map:
            await client.start_notify(UUID_UTE_DATA_NOTIFY, make_handler("34F2"))
        await asyncio.sleep(0.3)

        getters = CORE_GETTERS + (DEEP_GETTERS if deep else ())
        for _label, uuid, with_rsp, cmd in getters:
            await client.write_gatt_char(uuid, cmd, response=with_rsp)
            await asyncio.sleep(COMMAND_SPACING_SECONDS)

        await asyncio.sleep(0.5)

    for _channel, frame in rx_frames:
        if frame.startswith(b"\xA1"):
            report["firmwareVersion"] = frame[1:].decode("ascii", errors="replace")
        elif frame.startswith(b"\xA2") and len(frame) >= 2:
            report["realBatteryA2"] = {
                "percent": min(frame[1], 100),
                "rawHex": frame.hex(" "),
                "isReliable": True,
            }
        elif frame.startswith(b"\x26\x01"):
            report["dialConfig"] = decode_dial_config(frame)
        elif frame.startswith(b"\x26\x05"):
            report["dialSlot0"] = decode_dial_slot(frame)
        elif frame.startswith(b"\xAF\xAA"):
            report["language"] = decode_language_response(frame)
        elif frame.startswith(b"\xBE\x01"):
            report["quickSwitchSupported"] = decode_quick_switch_response(frame)
        elif frame.startswith(b"\xBE\x02"):
            report["quickSwitchStatus"] = decode_quick_switch_response(frame)
        elif frame.startswith(b"\xDB\xAA"):
            report["pushMessageSettings"] = {"rawHex": frame.hex(" ")}
        elif frame.startswith(b"\x34\xAA") and len(frame) >= 3:
            report["spo2Status"] = {"rawByte": f"0x{frame[2]:02x}", "idle": frame[2] == 0xFF}
        elif frame.startswith(b"\x37\xAA") and len(frame) >= 3:
            report["sosContactsCount"] = frame[2]

    return report


def print_human_summary(report: dict[str, Any]) -> None:
    print(f"Device    : {report.get('gattDeviceName') or report.get('advertisedName')} ({report['mac']})")
    print(f"Link      : RSSI={report.get('rssiDbm')} dBm, MTU={report.get('mtu')}, Services={report.get('serviceCount')}")
    print(f"Firmware  : {report.get('firmwareVersion', 'N/A')}")
    real_bat = report.get("realBatteryA2")
    fake_bat = report.get("gattBattery2A19")
    if real_bat:
        fake_str = f" (GATT 2A19 fake={fake_bat['value']}%)" if fake_bat else ""
        print(f"Battery   : {real_bat['percent']}% via A2{fake_str}")
    ble5 = report.get("ble5Info34F1")
    if ble5:
        print(
            f"BLE5 34F1 : maxCommLen={ble5.get('maxCommunicationLength')} B "
            f"(chunk payload={ble5.get('recommendedChunkPayloadBytes')} B)"
        )
    dial_names = load_custom_dial_names()
    dial = report.get("dialConfig")
    if dial:
        name = dial_names.get(dial.get("activeDialId"))
        name_tag = f" [{name}]" if name else ""
        print(
            f"Dial 2601 : activeId={dial.get('activeDialId')} ({dial.get('activeDialIdHex')}){name_tag}, "
            f"{dial.get('resolution')}, screenType={dial.get('screenType')}, "
            f"maxSize={dial.get('maxDialDataSizeBytes'):,} B, slots={dial.get('watchFaceCount')}"
        )
    slot0 = report.get("dialSlot0")
    if slot0:
        name = dial_names.get(slot0.get("dialId"))
        name_tag = f" [{name}]" if name else ""
        print(f"Slot 0    : id={slot0.get('dialId')} ({slot0.get('dialIdHex')}){name_tag}, empty={slot0.get('isEmpty')}")
    print(f"uRPC 0800 : {'PRESENT' if report.get('hasUrpcService0800') else 'absent (confirmed)'}")

    if report.get("mode") == "deep-readonly":
        print("--- Deep Read-Only Details ---")
        print(f"DFU 6287  : {'PRESENT (PROHIBITED WRITE)' if report.get('hasSilentDfuService6287') else 'absent'}")
        if "singleBankOtaConfirmed" in report:
            print(f"OTA Bank  : {'single-bank (FFE1 empty)' if report['singleBankOtaConfirmed'] else 'dual-bank'}")
        if "realsilFfd2" in report:
            bd = report["realsilFfd2"]
            print(f"Dual MAC  : BLE={bd.get('bleMac')} | BT3={bd.get('btClassicMac')}")
        if "ppcp2A04" in report:
            print(f"PPCP 2A04 : allZero={report['ppcp2A04'].get('isAllZero')} (Android needs CONNECTION_PRIORITY_HIGH)")
        if "language" in report:
            lg = report["language"]
            print(f"Language  : id={lg['currentLanguageId']} (supportedMask={lg['supportedMaskHex']})")
        if "quickSwitchSupported" in report and "quickSwitchStatus" in report:
            print(
                f"QuickSw   : supported={report['quickSwitchSupported']['flagsHex']} | "
                f"active={report['quickSwitchStatus']['flagsHex']}"
            )
        if "spo2Status" in report:
            print(f"SpO2 34AA : {report['spo2Status']['rawByte']} (idle={report['spo2Status']['idle']})")
        if "sosContactsCount" in report:
            print(f"SOS 37AA  : {report['sosContactsCount']} contact(s)")
        feat = report.get("featureBitmap33F1", {}).get("capabilities", {})
        if feat:
            enabled = [k for k, v in feat.items() if v]
            disabled = [k for k, v in feat.items() if not v]
            print(f"Features+ : {', '.join(enabled)}")
            print(f"Features- : {', '.join(disabled)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only BLE diagnostic probe for QCY Watch GTS.")
    parser.add_argument("--mac", default=DEFAULT_MAC, help=f"Watch BLE MAC (default: {DEFAULT_MAC})")
    parser.add_argument("--deep", action="store_true", help="Include deep read-only GATT & extended getters (AF/BE/DB/34/37)")
    parser.add_argument("--scan-timeout", type=float, default=10.0, help="BLE scan timeout in seconds")
    parser.add_argument("--connect-timeout", type=float, default=20.0, help="BLE connect timeout in seconds")
    parser.add_argument("--json", action="store_true", help="Output full JSON report")
    args = parser.parse_args()

    try:
        report = asyncio.run(run_probe(args.mac, args.scan_timeout, args.connect_timeout, deep=args.deep))
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_human_summary(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
