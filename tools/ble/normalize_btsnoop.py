"""
Normalize Android/Samsung Bluetooth snoop artifacts into standard btsnoop.

Some Samsung bugreports contain files named btsnooz_hci.log under
FS/data/log/bt/. They may start with a btsnoop file header, but the following
records are btsnooz v2 records rather than RFC-style btsnoop records. This tool
converts those records so tools/parse_btsnoop.py can read them.
"""

from __future__ import annotations

import argparse
import base64
import struct
import sys
import zipfile
import zlib
from pathlib import Path


BTSNOOP_HEADER = b"btsnoop\x00\x00\x00\x00\x01\x00\x00\x03\xea"

TYPE_IN_EVT = 0x10
TYPE_IN_ACL = 0x11
TYPE_IN_SCO = 0x12
TYPE_IN_ISO = 0x17
TYPE_OUT_CMD = 0x20
TYPE_OUT_ACL = 0x21
TYPE_OUT_SCO = 0x22
TYPE_OUT_ISO = 0x2D


def type_to_direction(snooz_type: int) -> int:
    return 1 if snooz_type in {TYPE_IN_EVT, TYPE_IN_ACL, TYPE_IN_SCO, TYPE_IN_ISO} else 0


def type_to_hci(snooz_type: int) -> bytes:
    if snooz_type == TYPE_OUT_CMD:
        return b"\x01"
    if snooz_type in {TYPE_IN_ACL, TYPE_OUT_ACL}:
        return b"\x02"
    if snooz_type in {TYPE_IN_SCO, TYPE_OUT_SCO}:
        return b"\x03"
    if snooz_type == TYPE_IN_EVT:
        return b"\x04"
    if snooz_type in {TYPE_IN_ISO, TYPE_OUT_ISO}:
        return b"\x05"
    raise ValueError(f"unknown btsnooz packet type 0x{snooz_type:02x}")


def looks_like_standard_btsnoop(data: bytes) -> bool:
    if not data.startswith(b"btsnoop\x00") or len(data) < 40:
        return False
    orig_len, inc_len, _flags, _drops, _ts_hi, _ts_lo = struct.unpack_from(">IIIIII", data, 16)
    if inc_len == 0 or inc_len > 4096:
        return False
    if orig_len == 0 or orig_len > 4096:
        return False
    return 40 + inc_len <= len(data)


def convert_decompressed_v2_records(records: bytes) -> bytes:
    out = bytearray(BTSNOOP_HEADER)
    offset = 0
    timestamp_us = 0
    count = 0

    while offset + 9 <= len(records):
        length, packet_length, delta_time_ms, snooz_type = struct.unpack_from("<HHIb", records, offset)
        if length < 1:
            raise ValueError(f"invalid record length {length} at offset {offset}")
        offset += 9
        payload_len = length - 1
        if offset + payload_len > len(records):
            raise ValueError(f"truncated record at offset {offset}")
        payload = records[offset : offset + payload_len]
        offset += payload_len

        timestamp_us += int(delta_time_ms) * 1000
        packet = type_to_hci(snooz_type) + payload
        included_length = len(packet)
        original_length = packet_length if packet_length else included_length

        out.extend(struct.pack(">II", original_length, included_length))
        out.extend(struct.pack(">II", type_to_direction(snooz_type), 0))
        out.extend(struct.pack(">II", (timestamp_us >> 32) & 0xFFFFFFFF, timestamp_us & 0xFFFFFFFF))
        out.extend(packet)
        count += 1

    if count == 0:
        raise ValueError("no btsnooz v2 records found")
    if any(records[offset:]):
        raise ValueError(f"trailing non-zero data at offset {offset}")
    return bytes(out)


def convert_decompressed_v1_records(records: bytes) -> bytes:
    out = bytearray(BTSNOOP_HEADER)
    offset = 0
    timestamp_us = 0
    count = 0

    while offset + 7 <= len(records):
        length, delta_time_ms, snooz_type = struct.unpack_from("<HIb", records, offset)
        if length < 1:
            raise ValueError(f"invalid record length {length} at offset {offset}")
        offset += 7
        payload_len = length - 1
        if offset + payload_len > len(records):
            raise ValueError(f"truncated record at offset {offset}")
        payload = records[offset : offset + payload_len]
        offset += payload_len

        timestamp_us += int(delta_time_ms) * 1000
        packet = type_to_hci(snooz_type) + payload
        included_length = len(packet)

        out.extend(struct.pack(">II", included_length, included_length))
        out.extend(struct.pack(">II", type_to_direction(snooz_type), 0))
        out.extend(struct.pack(">II", (timestamp_us >> 32) & 0xFFFFFFFF, timestamp_us & 0xFFFFFFFF))
        out.extend(packet)
        count += 1

    if count == 0:
        raise ValueError("no btsnooz v1 records found")
    if any(records[offset:]):
        raise ValueError(f"trailing non-zero data at offset {offset}")
    return bytes(out)


def decode_btsnooz_blob(blob: bytes) -> bytes:
    version, _last_timestamp_ms = struct.unpack_from("<bQ", blob)
    if version not in {1, 2}:
        raise ValueError(f"unsupported btsnooz version {version}")
    records = zlib.decompress(blob[9:])
    if version == 1:
        return convert_decompressed_v1_records(records)
    return convert_decompressed_v2_records(records)


def normalize_bytes(data: bytes) -> bytes:
    if looks_like_standard_btsnoop(data):
        return data
    if data.startswith(BTSNOOP_HEADER):
        return convert_decompressed_v2_records(data[len(BTSNOOP_HEADER) :])
    if data and data[0] in {1, 2}:
        return decode_btsnooz_blob(data)
    raise ValueError("unsupported snoop artifact format")


def extract_summary_blob_from_text(data: bytes) -> bytes | None:
    begin = b"--- BEGIN:BTSNOOP_LOG_SUMMARY"
    end = b"--- END:BTSNOOP_LOG_SUMMARY"
    start = data.find(begin)
    if start == -1:
        return None
    start = data.find(b"\n", start)
    if start == -1:
        return None
    stop = data.find(end, start)
    if stop == -1:
        return None
    encoded = b"".join(line.strip() for line in data[start:stop].splitlines() if line.strip())
    return base64.b64decode(encoded)


def iter_zip_candidates(path: Path):
    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            lowered = name.lower()
            if info.file_size > 0 and lowered.endswith(".txt") and "dumpstate" in lowered:
                text = zf.read(info)
                blob = extract_summary_blob_from_text(text)
                if blob:
                    yield f"{name}:BTSNOOP_LOG_SUMMARY", blob
            if "snoop" in lowered or "snooz" in lowered:
                if info.file_size > 0:
                    yield name, zf.read(info)


def candidate_priority(item: tuple[str, bytes]) -> tuple[int, int]:
    name, data = item
    lowered = name.lower().replace("\\", "/")
    base = lowered.rsplit("/", 1)[-1]
    if base == "btsnoop_hci.log":
        return (0, -len(data))
    if base == "btsnooz_hci.log":
        return (1, -len(data))
    if "btsnoop_log_summary" in lowered:
        return (2, -len(data))
    if base.endswith(".last"):
        return (3, -len(data))
    return (4, -len(data))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="bugreport zip, btsnoop file, or btsnooz_hci.log")
    parser.add_argument("output", help="output standard btsnoop log")
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    candidates: list[tuple[str, bytes]]
    if zipfile.is_zipfile(input_path):
        candidates = list(iter_zip_candidates(input_path))
    else:
        candidates = [(str(input_path), input_path.read_bytes())]

    errors: list[str] = []
    normalized: tuple[str, bytes] | None = None
    for name, data in sorted(candidates, key=candidate_priority):
        try:
            normalized = (name, normalize_bytes(data))
            break
        except Exception as exc:  # noqa: BLE001 - report all candidate failures.
            errors.append(f"{name}: {exc}")

    if normalized is None:
        for line in errors:
            print(line, file=sys.stderr)
        return 1

    source_name, output = normalized
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(output)
    print(f"normalized {source_name} -> {output_path} ({len(output)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
