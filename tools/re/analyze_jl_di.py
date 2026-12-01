"""
Inspect Jieli/HelloWatch `.di` watchface files.

This is a read-only reverse-engineering helper. It does not talk to a watch.

Observed layout from local samples:
- u16 count
- ASCII "JL"
- count records, 24 bytes each, starting at offset 0x04
- record 0 is global/canvas metadata
- record 1..N describe visual frames/layers with x/y/id/type/compression/w/h
  and data offset plus an unknown param field.
"""
from __future__ import annotations

import argparse
import json
import struct
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class JlDiRecord:
    index: int
    offset: int
    x: int
    y: int
    resource_id: int
    frame_type: int
    compression: int
    flags: int
    width: int
    height: int
    reserved: int
    data_offset: int
    blob_size: int
    data_param: int
    subframe_count: int
    data_in_bounds: bool
    repeated_data: bool


@dataclass
class JlDiSummary:
    path: str
    file_size: int
    magic: str
    record_count: int
    version: int
    canvas_width: int
    canvas_height: int
    data_start: int
    computed_data_start: int
    visual_record_count: int
    frame_types: dict[str, int]
    compressions: dict[str, int]
    records: list[JlDiRecord]


def parse_di(path: Path) -> JlDiSummary:
    data = path.read_bytes()
    if len(data) < 28:
        raise ValueError("file too small")

    count = struct.unpack_from("<H", data, 0)[0]
    magic = data[2:4]
    if magic != b"JL":
        raise ValueError(f"not a JL .di file; magic={magic!r}")

    computed_data_start = 4 + count * 24
    if computed_data_start > len(data):
        raise ValueError("record table extends past EOF")

    # Record 0 is a global metadata record in the samples.
    version = struct.unpack_from("<I", data, 4)[0]
    canvas_width = struct.unpack_from("<H", data, 14)[0]
    canvas_height = struct.unpack_from("<H", data, 16)[0]
    data_start = struct.unpack_from("<I", data, 20)[0]

    raw_records: list[dict[str, int]] = []
    frame_types: dict[str, int] = {}
    compressions: dict[str, int] = {}

    for i in range(1, count):
        off = 4 + i * 24
        x, y, resource_id = struct.unpack_from("<HHH", data, off)
        frame_type = data[off + 6]
        compression = data[off + 7]
        flags = struct.unpack_from("<H", data, off + 8)[0]
        width, height = struct.unpack_from("<HH", data, off + 10)
        reserved = struct.unpack_from("<H", data, off + 14)[0]
        data_offset = struct.unpack_from("<I", data, off + 16)[0]
        data_param = struct.unpack_from("<I", data, off + 20)[0]

        frame_types[str(frame_type)] = frame_types.get(str(frame_type), 0) + 1
        compressions[str(compression)] = compressions.get(str(compression), 0) + 1

        raw_records.append(
            {
                "index": i,
                "offset": off,
                "x": x,
                "y": y,
                "resource_id": resource_id,
                "frame_type": frame_type,
                "compression": compression,
                "flags": flags,
                "width": width,
                "height": height,
                "reserved": reserved,
                "data_offset": data_offset,
                "data_param": data_param,
            }
        )

    valid_offsets = sorted(
        {rec["data_offset"] for rec in raw_records if computed_data_start <= rec["data_offset"] < len(data)}
    )
    next_offset_by_offset: dict[int, int] = {}
    for idx, data_offset in enumerate(valid_offsets):
        next_offset_by_offset[data_offset] = valid_offsets[idx + 1] if idx + 1 < len(valid_offsets) else len(data)

    seen_offsets: set[int] = set()
    records: list[JlDiRecord] = []
    for rec in raw_records:
        data_offset = rec["data_offset"]
        next_offset = next_offset_by_offset.get(data_offset, data_offset)
        blob_size = max(0, next_offset - data_offset)
        in_bounds = computed_data_start <= data_offset < len(data) and data_offset + blob_size <= len(data)
        repeated = data_offset in seen_offsets
        seen_offsets.add(data_offset)
        subframe_count = 0
        if in_bounds and blob_size >= 8:
            table_size = struct.unpack_from("<I", data, data_offset)[0]
            if table_size >= 8 and table_size % 4 == 0 and table_size <= blob_size:
                subframe_count = (table_size - 4) // 4

        records.append(
            JlDiRecord(
                index=rec["index"],
                offset=rec["offset"],
                x=rec["x"],
                y=rec["y"],
                resource_id=rec["resource_id"],
                frame_type=rec["frame_type"],
                compression=rec["compression"],
                flags=rec["flags"],
                width=rec["width"],
                height=rec["height"],
                reserved=rec["reserved"],
                data_offset=data_offset,
                blob_size=blob_size,
                data_param=rec["data_param"],
                subframe_count=subframe_count,
                data_in_bounds=in_bounds,
                repeated_data=repeated,
            )
        )

    return JlDiSummary(
        path=str(path),
        file_size=len(data),
        magic=magic.decode("ascii"),
        record_count=count,
        version=version,
        canvas_width=canvas_width,
        canvas_height=canvas_height,
        data_start=data_start,
        computed_data_start=computed_data_start,
        visual_record_count=len(records),
        frame_types=frame_types,
        compressions=compressions,
        records=records,
    )


def emit_markdown(summary: JlDiSummary) -> str:
    lines: list[str] = []
    lines.append(f"# JL .di Analysis: {Path(summary.path).name}")
    lines.append("")
    lines.append(f"- File size: {summary.file_size:,} bytes")
    lines.append(f"- Magic: `{summary.magic}`")
    lines.append(f"- Version: `{summary.version}`")
    lines.append(f"- Records: {summary.record_count} total, {summary.visual_record_count} visual")
    lines.append(f"- Canvas: {summary.canvas_width} x {summary.canvas_height}")
    lines.append(f"- Data start: 0x{summary.data_start:X} (computed 0x{summary.computed_data_start:X})")
    lines.append(f"- Frame types: {summary.frame_types}")
    lines.append(f"- Compressions: {summary.compressions}")
    lines.append("")
    lines.append("| # | x | y | w | h | id | type | comp | frames | flags | data offset | blob bytes | param | repeated |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|")
    for rec in summary.records:
        repeated = "yes" if rec.repeated_data else ""
        bounds = "" if rec.data_in_bounds else " !"
        lines.append(
            f"| {rec.index} | {rec.x} | {rec.y} | {rec.width} | {rec.height} | "
            f"{rec.resource_id} | {rec.frame_type} | {rec.compression} | {rec.subframe_count} | {rec.flags} | "
            f"0x{rec.data_offset:X}{bounds} | {rec.blob_size} | {rec.data_param} | {repeated} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--out-dir", type=Path, help="write per-file Markdown reports")
    args = parser.parse_args()

    summaries = [parse_di(path) for path in args.paths]
    if args.json:
        print(json.dumps([asdict(summary) for summary in summaries], indent=2))
    else:
        for summary in summaries:
            text = emit_markdown(summary)
            print(text)
            if args.out_dir:
                args.out_dir.mkdir(parents=True, exist_ok=True)
                out = args.out_dir / (Path(summary.path).stem + ".jl-di-analysis.md")
                out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
