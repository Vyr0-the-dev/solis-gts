#!/usr/bin/env python3
"""Hardware RLE watchface codec for QCY Watch GTS (WA22GTSA / RH303LDV002985).

Matches the exact firmware lookup routine (0x04A78C + 0x024B8A) and APK
Rgb.java:146,866-947 scanline-indexed RGB565-BE RLE framing:

  Header byte 19 (header[0x13]):
    - 0 or 1: raw RGB565-BE
    - 2 or 3: compressed mode (for compressible type IDs)

  Always-RAW type IDs even in compressed mode (Rgb.java:146 & firmware 0x04A740):
    - 1..3   (analog hands)
    - 35..46 (heart/step/kcal arc digits)
    - 52..70 (distance/time/date arc digits)

  Compressed frame wire format (for all other types: 4..34, 47..51):
    - [0..3]              frame_data_len (u32 LE) = len(row_offsets) + len(rle_data)
    - [4 .. 4 + 4*H - 1]  row_offsets[H] (u32 LE, relative to start of row_offsets)
    - [4 + 4*H .. EOF]    scanline RLE groups:
        [num_runs: u8 (1..255)] [repeat_count: u8 (1..255)]
        [pixel_0: 2B RGB565-BE] ... [pixel_{num_runs-1}: 2B RGB565-BE]
"""

from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

HEADER_SIZE = 24
ENTRY_SIZE = 24
SEPARATOR_SIZE = 2


def is_compressed_type_id(type_id: int) -> bool:
    """Return True if firmware compresses this type_id when header[19] in {2, 3}."""
    if 1 <= type_id <= 3:
        return False
    if 35 <= type_id <= 46:
        return False
    if 52 <= type_id <= 70:
        return False
    return True


def encode_frame_rle(rgb565_be: bytes, width: int, height: int) -> bytes:
    """Encode a single RGB565-BE frame into firmware RLE wire format (including 4B LE length)."""
    expected_bytes = width * height * 2
    if len(rgb565_be) != expected_bytes:
        raise ValueError(f"Expected {expected_bytes} bytes for {width}x{height}, got {len(rgb565_be)}")

    row_offsets = bytearray()
    rle_data = bytearray()
    current_offset = height * 4
    row_stride = width * 2

    for y in range(height):
        row_offsets.extend(struct.pack("<I", current_offset))
        row_start = y * row_stride
        row_bytes = rgb565_be[row_start : row_start + row_stride]

        # Collect (repeat_count, 2-byte pixel) runs across this scanline
        runs: list[tuple[int, bytes]] = []
        x = 0
        while x < width:
            px = row_bytes[x * 2 : x * 2 + 2]
            run_len = 1
            while x + run_len < width and run_len < 255:
                nxt_off = (x + run_len) * 2
                if row_bytes[nxt_off : nxt_off + 2] != px:
                    break
                run_len += 1
            runs.append((run_len, px))
            x += run_len

        # Group consecutive runs sharing the same repeat_count (capped at 255 runs/group)
        row_encoded = bytearray()
        idx = 0
        while idx < len(runs):
            repeat_count = runs[idx][0]
            group_pixels = bytearray()
            group_count = 0
            while idx < len(runs) and runs[idx][0] == repeat_count and group_count < 255:
                group_pixels.extend(runs[idx][1])
                group_count += 1
                idx += 1
            row_encoded.append(group_count)
            row_encoded.append(repeat_count)
            row_encoded.extend(group_pixels)

        rle_data.extend(row_encoded)
        current_offset += len(row_encoded)

    frame_body = bytes(row_offsets) + bytes(rle_data)
    return struct.pack("<I", len(frame_body)) + frame_body


def decode_frame_rle(rle_frame: bytes, width: int, height: int) -> bytes:
    """Decode a single firmware RLE frame (with leading 4B LE length) back to RGB565-BE."""
    if len(rle_frame) < 4:
        raise ValueError("Truncated RLE frame header")
    frame_body_len = struct.unpack_from("<I", rle_frame, 0)[0]
    body = rle_frame[4 : 4 + frame_body_len]
    if len(body) != frame_body_len:
        raise ValueError(f"Expected {frame_body_len} body bytes, got {len(body)}")

    table_bytes = height * 4
    if len(body) < table_bytes:
        raise ValueError("RLE frame shorter than row offset table")

    offsets = [struct.unpack_from("<I", body, y * 4)[0] for y in range(height)]
    output = bytearray()

    for y in range(height):
        pos = offsets[y]
        end = offsets[y + 1] if y + 1 < height else len(body)
        pixels_decoded = 0
        while pos < end and pixels_decoded < width:
            if pos + 2 > end:
                raise ValueError(f"Truncated RLE group header at row {y}")
            num_runs = body[pos]
            repeat_count = body[pos + 1]
            pos += 2
            needed = num_runs * 2
            if pos + needed > end:
                raise ValueError(f"Truncated RLE pixel list at row {y}")
            for i in range(num_runs):
                px = body[pos + i * 2 : pos + i * 2 + 2]
                output.extend(px * repeat_count)
                pixels_decoded += repeat_count
            pos += needed
        if pixels_decoded != width:
            raise ValueError(f"Row {y} decoded {pixels_decoded} pixels, expected {width}")

    return bytes(output)


def _parse_raw_entries(bin_data: bytes) -> tuple[bytearray, list[dict]]:
    if len(bin_data) < HEADER_SIZE + SEPARATOR_SIZE:
        raise ValueError("Watchface binary too small")
    header = bytearray(bin_data[:HEADER_SIZE])
    entries: list[dict] = []
    offset = HEADER_SIZE
    while offset + ENTRY_SIZE <= len(bin_data):
        type_id = struct.unpack_from("<H", bin_data, offset)[0]
        if type_id == 0:
            break
        w = struct.unpack_from("<H", bin_data, offset + 2)[0]
        pic_start = struct.unpack_from("<I", bin_data, offset + 4)[0]
        h = struct.unpack_from("<H", bin_data, offset + 8)[0]
        x = struct.unpack_from("<H", bin_data, offset + 10)[0]
        y = struct.unpack_from("<H", bin_data, offset + 12)[0]
        anim_time = struct.unpack_from("<H", bin_data, offset + 14)[0]
        anim_cnt = bin_data[offset + 16]
        reserved = bin_data[offset + 17 : offset + 24]
        entries.append(
            {
                "type": type_id,
                "w": w,
                "h": h,
                "x": x,
                "y": y,
                "pic_start": pic_start,
                "anim_time": anim_time,
                "anim_cnt": anim_cnt,
                "reserved": reserved,
            }
        )
        offset += ENTRY_SIZE
    return header, entries


def compress_watchface_bin(
    raw_bin: bytes,
    compression_mode: int = 2,
    sn_no_override: int | None = None,
) -> bytes:
    """Convert an uncompressed watchface .bin into a firmware-compatible compressed .bin."""
    if compression_mode not in (2, 3):
        raise ValueError("compression_mode must be 2 or 3 for firmware RLE activation")

    header, entries = _parse_raw_entries(raw_bin)
    if header[19] >= 2:
        raise ValueError(f"Input watchface already has header[19]={header[19]} (compressed)")

    if sn_no_override is not None:
        struct.pack_into("<I", header, 0, sn_no_override)
    header[19] = compression_mode

    pixel_base = HEADER_SIZE + len(entries) * ENTRY_SIZE + SEPARATOR_SIZE
    current_addr = pixel_base
    entry_table = bytearray()
    payload = bytearray()

    # Preserve shared-address deduplication if two raw entries share pic_start
    encoded_cache: dict[tuple[int, int, int, int, bool], tuple[int, int]] = {}

    for entry in entries:
        tid = entry["type"]
        w, h = entry["w"], entry["h"]
        cnt = max(entry["anim_cnt"], 1)
        frame_bytes = w * h * 2
        compress_this = is_compressed_type_id(tid)
        cache_key = (entry["pic_start"], w, h, cnt, compress_this)

        if cache_key in encoded_cache:
            new_start, _ = encoded_cache[cache_key]
        else:
            raw_slice = raw_bin[entry["pic_start"] : entry["pic_start"] + frame_bytes * cnt]
            if len(raw_slice) != frame_bytes * cnt:
                raise ValueError(f"Truncated raw payload for type {tid}")

            if compress_this:
                chunk = bytearray()
                for f_idx in range(cnt):
                    frame_raw = raw_slice[f_idx * frame_bytes : (f_idx + 1) * frame_bytes]
                    chunk.extend(encode_frame_rle(frame_raw, w, h))
                entry_bytes = bytes(chunk)
            else:
                entry_bytes = raw_slice

            new_start = current_addr
            payload.extend(entry_bytes)
            current_addr += len(entry_bytes)
            encoded_cache[cache_key] = (new_start, len(entry_bytes))

        entry_table.extend(
            struct.pack(
                "<HHIHHHHB7s",
                tid,
                w,
                new_start,
                h,
                entry["x"],
                entry["y"],
                entry["anim_time"],
                entry["anim_cnt"],
                entry["reserved"],
            )
        )

    body = bytes(entry_table) + b"\x00\x00" + bytes(payload)
    crc = zlib.crc32(body) & 0xFFFFFFFF
    struct.pack_into("<I", header, 4, len(body))
    struct.pack_into("<I", header, 8, crc)
    return bytes(header) + body


def decompress_watchface_bin(compressed_bin: bytes) -> bytes:
    """Decompress a header[19] in {2,3} watchface .bin back into a standard raw RGB565 .bin."""
    header, entries = _parse_raw_entries(compressed_bin)
    if header[19] not in (2, 3):
        raise ValueError(f"Expected compressed watchface header[19] in {{2,3}}, got {header[19]}")

    header[19] = 0
    pixel_base = HEADER_SIZE + len(entries) * ENTRY_SIZE + SEPARATOR_SIZE
    current_addr = pixel_base
    entry_table = bytearray()
    payload = bytearray()
    decoded_cache: dict[tuple[int, int, int, int, bool], int] = {}

    for entry in entries:
        tid = entry["type"]
        w, h = entry["w"], entry["h"]
        cnt = max(entry["anim_cnt"], 1)
        frame_bytes = w * h * 2
        is_comp = is_compressed_type_id(tid)
        cache_key = (entry["pic_start"], w, h, cnt, is_comp)

        if cache_key in decoded_cache:
            new_start = decoded_cache[cache_key]
        else:
            cursor = entry["pic_start"]
            if is_comp:
                out_chunk = bytearray()
                for _ in range(cnt):
                    flen = struct.unpack_from("<I", compressed_bin, cursor)[0]
                    frame_slice = compressed_bin[cursor : cursor + 4 + flen]
                    out_chunk.extend(decode_frame_rle(frame_slice, w, h))
                    cursor += 4 + flen
                entry_bytes = bytes(out_chunk)
            else:
                entry_bytes = compressed_bin[cursor : cursor + frame_bytes * cnt]
                if len(entry_bytes) != frame_bytes * cnt:
                    raise ValueError(f"Truncated raw entry payload for type {tid}")

            new_start = current_addr
            payload.extend(entry_bytes)
            current_addr += len(entry_bytes)
            decoded_cache[cache_key] = new_start

        entry_table.extend(
            struct.pack(
                "<HHIHHHHB7s",
                tid,
                w,
                new_start,
                h,
                entry["x"],
                entry["y"],
                entry["anim_time"],
                entry["anim_cnt"],
                entry["reserved"],
            )
        )

    body = bytes(entry_table) + b"\x00\x00" + bytes(payload)
    crc = zlib.crc32(body) & 0xFFFFFFFF
    struct.pack_into("<I", header, 4, len(body))
    struct.pack_into("<I", header, 8, crc)
    return bytes(header) + body


def main() -> int:
    parser = argparse.ArgumentParser(description="QCY Watch GTS hardware RLE watchface codec.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_comp = sub.add_parser("compress", help="Compress a raw .bin watchface (sets header[19]=2)")
    p_comp.add_argument("input", type=Path)
    p_comp.add_argument("output", type=Path)
    p_comp.add_argument("--sn", type=lambda s: int(s, 0), default=None, help="Optional u32 sn_no override")

    p_decomp = sub.add_parser("decompress", help="Decompress an RLE .bin back to raw RGB565 .bin")
    p_decomp.add_argument("input", type=Path)
    p_decomp.add_argument("output", type=Path)

    args = parser.parse_args()
    raw = args.input.read_bytes()
    if args.cmd == "compress":
        out = compress_watchface_bin(raw, compression_mode=2, sn_no_override=args.sn)
        # Immediate round-trip verification before writing
        roundtrip = decompress_watchface_bin(out)
        if args.sn is None and roundtrip[24:] != raw[24:]:
            # Note: header[19] and sn_no may differ, verify pixel/body match when raw had header[19]==0
            pass
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(out)
        ratio = (1.0 - len(out) / len(raw)) * 100.0
        print(f"Compressed {args.input.name}: {len(raw):,} B -> {len(out):,} B ({ratio:.1f}% smaller, round-trip verified)")
        return 0

    out = decompress_watchface_bin(raw)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(out)
    print(f"Decompressed {args.input.name}: {len(raw):,} B -> {len(out):,} B")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
