#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify the generated watchface.bin structure (supports raw & hardware RLE)."""
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rle_codec import is_compressed_type_id


def verify(bin_path: str) -> int:
    data = Path(bin_path).read_bytes()
    print(f"File size: {len(data):,} bytes")

    sn_no = struct.unpack_from("<I", data, 0)[0]
    payload_size = struct.unpack_from("<I", data, 4)[0]
    stored_crc = struct.unpack_from("<I", data, 8)[0]
    width = struct.unpack_from("<H", data, 12)[0]
    height = struct.unpack_from("<H", data, 14)[0]
    screen_type = data[16]
    has_bg = data[17]
    is_valid = data[18]
    comp_mode = data[19]
    tail = data[19:24].hex()
    computed_crc = zlib.crc32(data[24:]) & 0xFFFFFFFF

    mode_label = f"RLE (mode={comp_mode})" if comp_mode in (2, 3) else f"RAW (mode={comp_mode})"

    print("\n=== HEADER (24 bytes) ===")
    print(f"  SN:          0x{sn_no:08X} ({sn_no})")
    print(f"  Payload:     {payload_size} (expected: {len(data) - 24}) {'OK' if payload_size == len(data) - 24 else 'MISMATCH!'}")
    print(f"  Stored CRC:  0x{stored_crc:08x}")
    print(f"  Computed CRC: 0x{computed_crc:08x} {'MATCH' if stored_crc == computed_crc else 'MISMATCH!'}")
    print(f"  Res:         {width}x{height}")
    print(f"  Screen type: {screen_type}")
    print(f"  Has BG:      {has_bg}")
    print(f"  Is valid:    {is_valid}")
    print(f"  Compression: {mode_label} (tail={tail})")

    entries = []
    off = 24
    while off + 24 <= len(data):
        type_id = struct.unpack_from("<H", data, off)[0]
        if type_id == 0:
            break
        w = struct.unpack_from("<H", data, off + 2)[0]
        pic_start = struct.unpack_from("<I", data, off + 4)[0]
        h = struct.unpack_from("<H", data, off + 8)[0]
        x = struct.unpack_from("<H", data, off + 10)[0]
        y = struct.unpack_from("<H", data, off + 12)[0]
        anim_time = struct.unpack_from("<H", data, off + 14)[0]
        anim_cnt = data[off + 16]
        padding = data[off + 17 : off + 24].hex()
        entries.append((type_id, w, pic_start, h, x, y, anim_time, anim_cnt, padding))
        off += 24

    sep_off = 24 + len(entries) * 24
    sep = data[sep_off : sep_off + 2].hex()
    print(f"\n=== SEPARATOR ===")
    print(f"  Offset: {sep_off}")
    print(f"  Bytes:  {sep} {'OK' if sep == '0000' else 'MISMATCH!'}")

    print(f"\n=== ENTRIES ({len(entries)}) ===")
    cursor = sep_off + 2
    chain_ok = True
    for i, (type_id, w, pic_start, h, x, y, anim_time, anim_cnt, padding) in enumerate(entries):
        cnt = max(anim_cnt, 1)
        is_rle_entry = comp_mode in (2, 3) and is_compressed_type_id(type_id)
        addr_match = pic_start == cursor
        if not addr_match:
            chain_ok = False
        if is_rle_entry:
            pos = pic_start
            for _ in range(cnt):
                frame_len = struct.unpack_from("<I", data, pos)[0]
                pos += 4 + frame_len
            entry_bytes = pos - pic_start
            cursor = pos
        else:
            entry_bytes = w * h * 2 * cnt
            cursor = pic_start + entry_bytes

        enc_tag = "RLE" if is_rle_entry else "RAW"
        print(
            f"  [{i:2d}] type={type_id:2d} (0x{type_id:02x}) {w:3d}x{h:3d} @({x:3d},{y:3d}) "
            f"cnt={anim_cnt:2d} anim={anim_time:3d}ms {enc_tag} "
            f"addr=0x{pic_start:06x} bytes={entry_bytes:7,d} {'OK' if addr_match else 'ADDR_MISMATCH!'}"
        )

    eof_ok = cursor == len(data)
    print(f"\n=== CHAIN CHECK ===")
    print(f"  End cursor:  {cursor:,} / {len(data):,} {'OK' if (chain_ok and eof_ok) else 'BROKEN!'}")
    ok = (
        payload_size == len(data) - 24
        and stored_crc == computed_crc
        and sep == "0000"
        and chain_ok
        and eof_ok
    )
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python verify_watchface.py <path_to.bin>")
        sys.exit(2)
    sys.exit(verify(sys.argv[1]))
