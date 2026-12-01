"""
Probe JL `.di` subframes as ETC2/ETC2A8 textures.

This is an experimental reverse-engineering helper. It writes candidate PNG
decodes for visual inspection; it does not talk to the watch.
"""
from __future__ import annotations

import argparse
import math
import struct
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw
import texture2ddecoder

from analyze_jl_di import parse_di


@dataclass
class Candidate:
    codec: str
    skip: int
    width: int
    height: int
    blocks_x: int
    blocks_y: int
    data: bytes


def subframes(file_data: bytes, data_offset: int, blob_size: int) -> list[bytes]:
    blob = file_data[data_offset : data_offset + blob_size]
    if len(blob) < 8:
        return []
    table_size = struct.unpack_from("<I", blob, 0)[0]
    if table_size < 8 or table_size % 4 or table_size > len(blob):
        return []
    offsets = [struct.unpack_from("<I", blob, 4 + i * 4)[0] for i in range((table_size - 4) // 4)]
    frames: list[bytes] = []
    start = table_size
    for end in offsets:
        if end < start or end > len(blob):
            break
        frames.append(blob[start:end])
        start = end
    return frames


def factor_pairs(n: int) -> list[tuple[int, int]]:
    pairs: list[tuple[int, int]] = []
    for a in range(1, int(math.sqrt(n)) + 1):
        if n % a == 0:
            pairs.append((a, n // a))
            if a != n // a:
                pairs.append((n // a, a))
    return pairs


def make_candidates(chunk: bytes, max_width: int, max_height: int) -> list[Candidate]:
    out: list[Candidate] = []
    for skip in (0, 4, 8, 12, 16):
        payload = chunk[skip:]
        for codec, block_size in (("etc2", 8), ("etc2a1", 8), ("etc2a8", 16)):
            if len(payload) <= 0 or len(payload) % block_size:
                continue
            block_count = len(payload) // block_size
            for bx, by in factor_pairs(block_count):
                width = bx * 4
                height = by * 4
                if width <= max_width + 8 and height <= max_height + 8:
                    out.append(Candidate(codec, skip, width, height, bx, by, payload))
    return out


def decode_candidate(candidate: Candidate) -> Image.Image | None:
    try:
        if candidate.codec == "etc2":
            raw = texture2ddecoder.decode_etc2(candidate.data, candidate.width, candidate.height)
        elif candidate.codec == "etc2a1":
            raw = texture2ddecoder.decode_etc2a1(candidate.data, candidate.width, candidate.height)
        else:
            raw = texture2ddecoder.decode_etc2a8(candidate.data, candidate.width, candidate.height)
    except Exception:
        return None
    return Image.frombytes("RGBA", (candidate.width, candidate.height), raw)


def score_image(img: Image.Image) -> float:
    pixels = list(img.getdata())
    if not pixels:
        return 0.0
    non_zero_alpha = sum(1 for *_, a in pixels if a)
    non_black = sum(1 for r, g, b, a in pixels if a and (r or g or b))
    unique = len(set(pixels[: min(len(pixels), 5000)]))
    alpha_ratio = non_zero_alpha / len(pixels)
    color_ratio = non_black / len(pixels)
    return alpha_ratio * 2 + color_ratio + min(unique / 256, 1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--record", type=int, required=True)
    parser.add_argument("--frame", type=int, default=0)
    parser.add_argument("--out-dir", type=Path, default=Path("test_output/jl_etc2_probe"))
    parser.add_argument("--limit", type=int, default=40)
    args = parser.parse_args()

    summary = parse_di(args.path)
    record = next((item for item in summary.records if item.index == args.record), None)
    if record is None:
        raise SystemExit(f"record {args.record} not found")

    file_data = args.path.read_bytes()
    frames = subframes(file_data, record.data_offset, record.blob_size)
    if not frames:
        raise SystemExit("no subframes found")
    chunk = frames[args.frame]
    candidates = make_candidates(chunk, record.width, record.height)

    decoded: list[tuple[float, Candidate, Image.Image]] = []
    for candidate in candidates:
        img = decode_candidate(candidate)
        if img is not None:
            decoded.append((score_image(img), candidate, img))
    decoded.sort(key=lambda item: item[0], reverse=True)
    decoded = decoded[: args.limit]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    thumbs: list[Image.Image] = []
    for idx, (score, candidate, img) in enumerate(decoded):
        path = args.out_dir / (
            f"{args.path.stem}_r{record.index:02d}_f{args.frame:02d}_{idx:02d}_"
            f"{candidate.codec}_skip{candidate.skip}_{candidate.width}x{candidate.height}_s{score:.2f}.png"
        )
        img.save(path)
        thumb = Image.new("RGBA", (160, 190), (20, 20, 20, 255))
        preview = img.copy()
        preview.thumbnail((150, 150), Image.Resampling.NEAREST)
        thumb.alpha_composite(preview, ((160 - preview.width) // 2, 4))
        draw = ImageDraw.Draw(thumb)
        draw.text((5, 158), f"{idx} {candidate.codec} skip {candidate.skip}", fill=(255, 255, 255, 255))
        draw.text((5, 174), f"{candidate.width}x{candidate.height} s={score:.2f}", fill=(180, 220, 255, 255))
        thumbs.append(thumb)

    if thumbs:
        cols = min(5, len(thumbs))
        rows = math.ceil(len(thumbs) / cols)
        sheet = Image.new("RGBA", (cols * 160, rows * 190), (8, 8, 8, 255))
        for idx, thumb in enumerate(thumbs):
            sheet.alpha_composite(thumb, ((idx % cols) * 160, (idx // cols) * 190))
        sheet_path = args.out_dir / f"{args.path.stem}_r{record.index:02d}_f{args.frame:02d}_sheet.png"
        sheet.save(sheet_path)
        print(sheet_path)
    print(f"decoded {len(decoded)} candidates from {len(candidates)} candidates")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

