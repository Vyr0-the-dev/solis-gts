"""
Extract binary payloads from BLE btsnoop captures.

Handles standard btsnoop v1 format and reconstructs data from UTE/Yucheng
watchface transfers (27 <seq_hi> <seq_lo> <payload> on h=0018/34f1).

Usage:
  python extract_ble_binary.py <btsnoop.log> [--handle HANDLE] [--cmd CMD]
"""

import struct
import sys
import os
from collections import defaultdict


def parse_btsnoop(path):
    """Parse btsnoop v1, yield (direction, handle, opcode, val, flags)."""
    with open(path, "rb") as f:
        magic = f.read(8)
        if magic != b"btsnoop\x00":
            print(f"Unknown format: magic={magic.hex()}")
            return

        f.read(16)  # skip rest of header
        while True:
            hdr = f.read(24)
            if len(hdr) < 24:
                break
            orig_len, inc_len, flags, drops, ts_hi, ts_lo = struct.unpack(
                ">IIIIII", hdr
            )
            data = f.read(inc_len)
            if len(data) != inc_len:
                break

            if len(data) < 1 or data[0] != 0x02:  # not ACL
                continue
            if len(data) < 9:
                continue

            handle_flags = struct.unpack("<H", data[1:3])[0]
            l2cap_len, l2cap_cid = struct.unpack("<HH", data[5:9])
            if l2cap_cid != 0x0004:  # not ATT
                continue

            att_data = data[9:]
            if not att_data:
                continue

            opcode = att_data[0]
            direction = ">>>" if (flags & 1) == 0 else "<<<"

            if opcode in (0x12, 0x52) and len(att_data) >= 3:  # WREQ or WCMD
                h = struct.unpack("<H", att_data[1:3])[0]
                val = att_data[3:]
                yield (direction, h, opcode, val)

            elif opcode == 0x1B and len(att_data) >= 3:  # NOTIFY
                h = struct.unpack("<H", att_data[1:3])[0]
                val = att_data[3:]
                yield (direction, h, opcode, val)


def extract_27_payloads(path):
    """Extract binary from 27 <seq_hi> <seq_lo> <payload> chunks on h=0018."""
    chunks = []  # (sequence, payload)

    for direction, h, opcode, val in parse_btsnoop(path):
        if direction == ">>>" and h == 0x0018 and val and val[0] == 0x27:
            if len(val) < 3:
                continue
            sequence = (val[1] << 8) | val[2]
            payload = val[3:]
            chunks.append((sequence, payload))
        elif direction == ">>>" and h == 0x0012 and val and val[0] == 0x26:
            sub = val[1] if len(val) > 1 else 0
            if sub == 0x02:
                print(f"[marker] 26 02: START upload")
            elif sub == 0x03:
                print(f"[marker] 26 03: END upload (param={val[2:].hex()})")
        elif direction == "<<<":
            if val and val[0] == 0x26 and len(val) > 1:
                print(f"[ack] 26 {val[1]:02x}: {val[2:].hex()}")

    if not chunks:
        print("No 27-chunks found")
        return None

    chunks.sort(key=lambda x: x[0])
    sequences = [sequence for sequence, _ in chunks]
    expected = list(range(sequences[0], sequences[0] + len(sequences)))
    if sequences != expected:
        missing = sorted(set(expected) - set(sequences))
        duplicate_count = len(sequences) - len(set(sequences))
        print(
            "WARNING: non-contiguous chunk sequence "
            f"start={sequences[0]} end={sequences[-1]} "
            f"missing={missing[:10]} duplicates={duplicate_count}"
        )

    print(f"Chunks: {len(chunks)}")
    print(f"Sequence range: {sequences[0]} - {sequences[-1]}")
    print(f"Payload bytes: {sum(len(c[1]) for c in chunks)}")

    return b"".join(payload for _, payload in chunks)


def extract_writes_by_handle(path, handle=0x0012):
    """Extract all writes/notifies for a given handle, grouped by direction."""
    out = {"<<<": [], ">>>": []}
    for direction, h, opcode, val in parse_btsnoop(path):
        if h == handle:
            out[direction].append(val)
    return out


def extract_init_sequence(path):
    """Extract the init protocol sequence with context."""
    seq = []
    for direction, h, opcode, val in parse_btsnoop(path):
        if h != 0x0012:
            continue
        label = guess_cmd(val)
        seq.append((direction, h, val.hex(), label))
    return seq


CMD_TABLE = {
    (0x33, 0x02): "Bind",
    (0xA3,): "TimeSync",
    (0x26, 0x01): "FlashInfo",
    (0xAF, 0xAA): "Capabilities",
    (0xBE, 0x01): "ConfigQ1",
    (0xBE, 0x02): "ConfigQ2",
    (0x44, 0x0F): "VersionQ",
    (0xA9,): "FeatureCfg",
    (0xD3,): "StatusQ",
    (0xA0,): "FeatureCfg2",
    (0xA2,): "FeatureStatus",
    (0x3F, 0x04): "DevFeatureCfg",
    (0x3F, 0x03): "DevFeatureCfg2",
    (0x3F, 0x05): "DevFeatureCfg3",
    (0x44, 0x03): "ServiceCfg",
    (0x34, 0x03): "HealthCfg",
    (0x34, 0x04): "HealthCfg2",
    (0x3B, 0x03): "HealthCfg3",
    (0x3B, 0x04): "HealthCfg4",
    (0x44, 0x04): "ServiceCfg2",
    (0xF7, 0xFA): "DataQ1",
    (0x34, 0xFA): "HeartRateQ",
    (0x44, 0xFA): "HealthHistoryQ",
    (0xB2, 0xFA): "StepCountQ",
    (0x31, 0x01): "ActivityQ",
    (0xC8, 0xFA): "DataQ2",
    (0xFD, 0xFA): "EndDataSession",
    (0xD7, 0x08): "UnknownCmd",
    (0xA1,): "DeviceInfoQ",
    (0x44, 0x0D): "UnknownInfo",
    (0x64, 0xAA): "UnknownCmd2",
    (0xC5,): "UserProfile",
    (0xAB,): "ProfileWrite",
    (0xC1, 0x04): "DialCfg",
    (0xD1,): "ScreenCfg",
    (0xE5,): "Heartbeat",
    (0x45, 0xFA): "ContactSync",
}


def guess_cmd(val):
    """Guess command name from known table."""
    if not val:
        return "?"
    for prefix, name in CMD_TABLE.items():
        if len(val) >= len(prefix):
            if all(val[i] == prefix[i] for i in range(len(prefix))):
                return name
    # Check for 27 (data chunk)
    if val[0] == 0x27:
        return "DataChunk"
    # Check for 26 subcommands
    if val[0] == 0x26:
        sub = val[1] if len(val) > 1 else 0
        return f"Cmd26:0x{sub:02X}"
    if val[0] == 0x38:
        return "Identity"
    return "?"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    path = sys.argv[1]
    if not os.path.exists(path):
        print(f"File not found: {path}")
        sys.exit(1)

    print(f"File: {path} ({os.path.getsize(path)} bytes)")
    print()

    # Always try to extract 27-chunk payloads
    bin_data = extract_27_payloads(path)
    if bin_data:
        outpath = os.path.splitext(path)[0] + "_extracted.bin"
        with open(outpath, "wb") as f:
            f.write(bin_data)
        print(f"Saved: {outpath} ({len(bin_data)} bytes, {len(bin_data)//1024}KB)")

    print()

    # Also extract init sequence
    seq = extract_init_sequence(path)
    if seq:
        print("Init sequence:")
        for direction, h, hexval, label in seq:
            short = hexval[:48] + "..." if len(hexval) > 48 else hexval
            print(f"  {direction} h={h:04X} {short} [{label}]")


if __name__ == "__main__":
    main()
