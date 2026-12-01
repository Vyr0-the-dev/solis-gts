"""
BLE Snoop Parser - Parse btsnoop/cfa logs to reverse engineer watch protocol.
Handles HCI ACL, L2CAP, ATT layers and dumps writes/notifications by handle.
"""
import struct
import sys
import os
from datetime import datetime, timedelta


def fmt_ts(hi, lo):
    """btsnoop timestamp (hi:lo as uint64 microseconds since 01/01/2000)"""
    epoch = datetime(2000, 1, 1)
    us = (hi << 32) | lo
    return epoch + timedelta(microseconds=us)


KNOWN_HANDLES = {
    # Key: att_handle (from discovery), Value: (name, uuid)
    # These get mapped after reading GATT discovery packets
}


def parse_cfa(file_path):
    """Parse .cfa format (Samsung BLE snoop)."""
    # CFA has a different header; try to detect.
    with open(file_path, "rb") as f:
        magic = f.read(4)
    if magic == b"\x00\x00\x00\x00":
        return parse_cfa_container(file_path)
    print("Unknown format")
    return []


def parse_cfa_container(file_path):
    """Parse CFA container (Samsung)."""
    entries = []
    with open(file_path, "rb") as f:
        while True:
            hdr = f.read(16)
            if len(hdr) < 16:
                break
            # CFA entry: timestamp(8) + length(4) + type(4)
            ts, length, typ = struct.unpack("<QII", hdr)
            data = f.read(length)
            if len(data) < length:
                break
            entries.append({"ts": ts, "type": typ, "data": data})
    return entries


def handle_to_uuid(handles, att_handle):
    """Resolve ATT handle to UUID from stored service discovery."""
    for h, info in handles.items():
        if h == att_handle:
            return info.get("uuid", f"0x{att_handle:04X}")
    return f"0x{att_handle:04X}"


def decode_proto_msg(data):
    """Try to decode known protocols from raw data."""
    results = []

    # Check for MCF frame
    if data and data[0] == 0xFC:
        results.append("MCF")
    # Check for D2D
    if len(data) >= 4:
        src, dst, pid, attr = data[0], data[1], data[2], data[3]
        pkt_type = (attr >> 6)
        results.append(f"D2D(s={src},d={dst},id={pid},t={pkt_type})")

    # Check for Yucheng OTA
    if data and data[0] == 0x33:
        results.append("YC/Bind")
    elif data and data[0] == 0xA3:
        results.append("YC/TimeSync")
    elif data and data[0] == 0x26:
        sub = data[1] if len(data) > 1 else 0
        results.append(f"YC/Cmd26:{sub:02X}")
    elif data and data[0] == 0x27:
        results.append("YC/Data")
    elif data and data[0] == 0xE5:
        results.append("YC/Heartbeat")

    return "|".join(results) if results else "?"


def parse_btsnoop(file_path):
    att_handles = {}  # handle -> {uuid, props}
    writes = []
    notifies = []

    with open(file_path, "rb") as f:
        magic = f.read(8)
        f.seek(0)

        if magic == b"btsnoop\x00":
            return parse_btsnoop_v1(f, att_handles, writes, notifies)
        elif file_path.lower().endswith(".cfa"):
            entries = parse_cfa(file_path)
            print(f"CFA format: {len(entries)} entries")
            for e in entries:
                data = e["data"]
                if len(data) < 1:
                    continue
                # CFA ATT packets have HCI type byte
                if data[0] != 0x02:  # Not ACL
                    continue
                parse_hci_acl(data, att_handles, writes, notifies)
        else:
            print(f"Unknown format: magic={magic.hex()}")
            return

    print_results(att_handles, writes, notifies)


def parse_btsnoop_v1(f, att_handles, writes, notifies):
    f.read(16)  # skip btsnoop header
    while True:
        hdr = f.read(24)
        if len(hdr) < 24:
            break
        orig_len, inc_len, flags, drops, ts_hi, ts_lo = struct.unpack(">IIIIII", hdr)
        data = f.read(inc_len)
        if len(data) != inc_len:
            break
        parse_hci_acl(data, att_handles, writes, notifies, flags, ts_hi, ts_lo)


def parse_hci_acl(data, att_handles, writes, notifies, flags=0, ts_hi=0, ts_lo=0):
    pkt_type = data[0]
    if pkt_type != 0x02:  # ACL
        return

    if len(data) < 9:
        return
    handle_flags = struct.unpack("<H", data[1:3])[0]
    handle = handle_flags & 0x0FFF
    l2cap_len, l2cap_cid = struct.unpack("<HH", data[5:9])

    if l2cap_cid != 0x0004:  # ATT
        return

    att_data = data[9:]
    if not att_data:
        return

    opcode = att_data[0]
    # Direction: bit 0 of flags = 0 means Sent (Host->Controller), 1 means Received
    direction = ">>>" if (flags & 1) == 0 else "<<<"

    # ATT Read By Group Type (0x10) - Service discovery
    if opcode == 0x10 and len(att_data) >= 7:
        entries = parse_att_read_grp(att_data)
        if entries and direction == "<<<":
            start, end, uuid = entries[0]
            print(f"  [Service] {uuid}: handles {start}-{end}")

    # ATT Read By Type (0x08) - Char discovery
    elif opcode == 0x08 and len(att_data) >= 5:
        pass  # We capture char discovery from responses

    # ATT Read Response (0x0B)
    elif opcode == 0x0B and len(att_data) >= 1:
        val = att_data[1:]
        # We may not know which handle this corresponds to
        if val and len(val) < 256:
            proto = decode_proto_msg(val)
            print(f"  {direction} ATT ReadRsp: {val.hex()} [{proto}]")

    # ATT Write Request (0x12) / ATT Write Command (0x52)
    elif opcode in (0x12, 0x52) and len(att_data) >= 3:
        atth = struct.unpack("<H", att_data[1:3])[0]
        val = att_data[3:]
        proto = decode_proto_msg(val)
        print(f"  {direction} {opcode_name(opcode)} h={atth:04X}: {val.hex()} [{proto}]")
        if direction == ">>>":
            writes.append((atth, val.hex()))
            if len(writes) <= 200:
                writes.append((atth, val))

    # ATT Write Response (0x13)
    elif opcode == 0x13:
        pass  # ACK for write request

    # ATT Handle Value Notification (0x1B)
    elif opcode == 0x1B and len(att_data) >= 3:
        atth = struct.unpack("<H", att_data[1:3])[0]
        val = att_data[3:]
        proto = decode_proto_msg(val)
        print(f"  {direction} NOTIFY h={atth:04X}: {val.hex()} [{proto}]")
        notifies.append((atth, val.hex()))

    # ATT Handle Value Indication (0x1D)
    elif opcode == 0x1D and len(att_data) >= 3:
        atth = struct.unpack("<H", att_data[1:3])[0]
        val = att_data[3:]
        proto = decode_proto_msg(val)
        print(f"  {direction} INDICATE h={atth:04X}: {val.hex()} [{proto}]")


def parse_att_read_grp(data):
    """Parse ATT Read By Group Type response."""
    attr_len = data[1]
    entries = []
    if attr_len < 4:
        return []
    pos = 2
    while pos + attr_len <= len(data):
        start = struct.unpack("<H", data[pos:pos+2])[0]
        end = struct.unpack("<H", data[pos+2:pos+4])[0]
        uuid_bytes = data[pos+4:pos+attr_len]
        if len(uuid_bytes) == 2:
            uuid = f"{struct.unpack('<H', uuid_bytes)[0]:04x}"
        elif len(uuid_bytes) == 16:
            uuid = uuid_bytes.hex()
        else:
            uuid = uuid_bytes.hex()
        entries.append((start, end, uuid))
        pos += attr_len
    return entries


def opcode_name(op):
    names = {0x12: "WREQ", 0x52: "WCMD", 0x1B: "NTFY", 0x1D: "IND", 0x0B: "RDRSP"}
    return names.get(op, f"0x{op:02X}")


def print_results(att_handles, writes, notifies):
    print("\n" + "=" * 60)
    print("UNIQUE WRITE COMMANDS FROM PHONE")
    print("=" * 60)
    seen = set()
    for h, v in writes:
        key = (h, v)
        if key not in seen:
            seen.add(key)
            # Truncate long values
            display = v if len(v) <= 80 else v[:80] + "..."
            print(f"  Handle 0x{h:04X}: {display}")

    print(f"\nTotal writes: {len(writes)}, unique: {len(seen)}")

    print("\n" + "=" * 60)
    print("NOTIFICATIONS FROM WATCH")
    print("=" * 60)
    seen_n = set()
    for h, v in notifies:
        key = (h, v)
        if key not in seen_n:
            seen_n.add(key)
            display = v if len(v) <= 80 else v[:80] + "..."
            print(f"  Handle 0x{h:04X}: {display}")

    print(f"\nTotal notifications: {len(notifies)}, unique: {len(seen_n)}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python parse_btsnoop.py <btsnoop.log|btsnoop_hci.log|*.cfa>")
        sys.exit(1)

    path = sys.argv[1]
    if not os.path.exists(path):
        print(f"File not found: {path}")
        sys.exit(1)

    print(f"Parsing: {path}")
    print(f"Size: {os.path.getsize(path)} bytes\n")
    parse_btsnoop(path)
