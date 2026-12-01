#!/usr/bin/env python3
"""Build Step-2 experimental watchfaces for controlled live verification:

1. exp_rle_compressed_feazos.bin:
   Lossless RLE-compressed (header[19]=2) build of FeazOS.bin with sn_no=0x00F000F2.
   Tests hardware decompression (0x04A78C + 0x024B8A) on RH303LDV002985.

2. exp_type6_live_sec_tick.bin:
   Minimal high-contrast digital test dial with Hour (4), Min (5), Seconds (6),
   Colon (49), and a tiny 2-frame 2x2 Type 18 animated heartbeat dot (animation_time=100ms)
   to test whether an active per-tick animated layer drives live Type 6 seconds redraw.
"""

from __future__ import annotations

import importlib.util
import struct
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = REPO_ROOT / "watchfaces" / "experimental"
FEAZOS_BIN = REPO_ROOT / "watchfaces" / "custom" / "FeazOS" / "FeazOS.bin"
CODEC_PATH = REPO_ROOT / "watchfaces" / "builders" / "rle_codec.py"
FONT_BAHN = Path("C:/Windows/Fonts/bahnschrift.ttf")

SCREEN_W = 240
SCREEN_H = 280


def _load_rle_codec():
    spec = importlib.util.spec_from_file_location("rle_codec", CODEC_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def rgb_to_rgb565_be(img: Image.Image) -> bytes:
    raw_rgb = img.convert("RGB").tobytes()
    buf = bytearray((len(raw_rgb) // 3) * 2)
    out_idx = 0
    for i in range(0, len(raw_rgb), 3):
        val = ((raw_rgb[i] & 0xF8) << 8) | ((raw_rgb[i + 1] & 0xFC) << 3) | (raw_rgb[i + 2] >> 3)
        buf[out_idx] = (val >> 8) & 0xFF
        buf[out_idx + 1] = val & 0xFF
        out_idx += 2
    return bytes(buf)


def make_digit_14_table(w: int, h: int, color: tuple[int, int, int], font_size: int) -> list[Image.Image]:
    chars = ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]
    fnt = ImageFont.truetype(str(FONT_BAHN), font_size)
    frames: list[Image.Image] = []
    for ch in chars:
        img = Image.new("RGB", (w, h), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        bbox = fnt.getbbox(ch)
        if bbox:
            bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text(((w - bw) // 2 - bbox[0], (h - bh) // 2 - bbox[1]), ch, font=fnt, fill=color)
        frames.append(img)
    return frames


def build_type6_tick_experiment(out_path: Path) -> Path:
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (8, 12, 18))
    draw = ImageDraw.Draw(bg)
    lbl_font = ImageFont.truetype(str(FONT_BAHN), 16)
    draw.text((120, 26), "TYPE 6 TICK TEST", font=lbl_font, fill=(0, 220, 255), anchor="mm")
    draw.text((120, 152), "LIVE SECONDS (TYPE 6)", font=lbl_font, fill=(180, 255, 120), anchor="mm")
    draw.text((120, 252), "T18 2f @100ms TRIGGER", font=lbl_font, fill=(140, 160, 180), anchor="mm")

    hour_frames = make_digit_14_table(32, 56, (240, 248, 255), 48)
    min_frames = make_digit_14_table(32, 56, (240, 248, 255), 48)
    sec_frames = make_digit_14_table(32, 56, (80, 255, 120), 48)

    colon = Image.new("RGB", (14, 56), (0, 0, 0))
    cd = ImageDraw.Draw(colon)
    cd.rectangle([(4, 14), (10, 20)], fill=(0, 220, 255))
    cd.rectangle([(4, 36), (10, 42)], fill=(0, 220, 255))

    # 2-frame 8x8 Type 18 indicator with animation_time=100ms (>=100ms = fastest 1 frame/tick)
    dot0 = Image.new("RGB", (8, 8), (0, 0, 0))
    ImageDraw.Draw(dot0).ellipse([(1, 1), (6, 6)], fill=(255, 60, 60))
    dot1 = Image.new("RGB", (8, 8), (0, 0, 0))
    ImageDraw.Draw(dot1).ellipse([(1, 1), (6, 6)], fill=(60, 255, 120))

    prev = bg.copy()
    prev.paste(hour_frames[4], (46, 68))
    prev.paste(hour_frames[5], (78, 68))
    prev.paste(colon, (113, 68))
    prev.paste(min_frames[6], (130, 68))
    prev.paste(min_frames[7], (162, 68))
    prev.paste(sec_frames[7], (88, 174))
    prev.paste(sec_frames[8], (120, 174))

    entries = [
        {"type": 4, "w": 32, "h": 56, "x": 46, "y": 68, "anim_time": 0, "frames": hour_frames},
        {"type": 5, "w": 32, "h": 56, "x": 130, "y": 68, "anim_time": 0, "frames": min_frames},
        {"type": 6, "w": 32, "h": 56, "x": 88, "y": 174, "anim_time": 0, "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 18, "w": 8, "h": 8, "x": 116, "y": 230, "anim_time": 100, "frames": [dot0, dot1]},
        {"type": 49, "w": 14, "h": 56, "x": 113, "y": 68, "anim_time": 0, "frames": [colon]},
    ]

    addr = 24 + len(entries) * 24 + 2
    table = bytearray()
    payload = bytearray()
    for ent in entries:
        raw_entry = b"".join(rgb_to_rgb565_be(f) for f in ent["frames"])
        table.extend(
            struct.pack(
                "<HHIHHHHB7s",
                ent["type"],
                ent["w"],
                addr,
                ent["h"],
                ent["x"],
                ent["y"],
                ent["anim_time"],
                len(ent["frames"]),
                b"\x00" * 7,
            )
        )
        payload.extend(raw_entry)
        addr += len(raw_entry)

    body = bytes(table) + b"\x00\x00" + bytes(payload)
    crc = zlib.crc32(body) & 0xFFFFFFFF
    header = struct.pack(
        "<IIIHHBBB5s",
        0x00F000F6,  # unique experiment sn_no
        len(body),
        crc,
        SCREEN_W,
        SCREEN_H,
        1,
        1,
        255,
        bytes.fromhex("00ffffffff"),
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(header + body)
    return out_path


def main() -> int:
    codec = _load_rle_codec()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Compressed FeazOS experiment
    raw_feazos = FEAZOS_BIN.read_bytes()
    comp_feazos = codec.compress_watchface_bin(raw_feazos, compression_mode=2, sn_no_override=0x00F000F2)
    comp_path = OUT_DIR / "exp_rle_compressed_feazos.bin"
    comp_path.write_bytes(comp_feazos)
    saving = (1.0 - len(comp_feazos) / len(raw_feazos)) * 100.0
    print(f"Built {comp_path.name}: {len(raw_feazos):,} B -> {len(comp_feazos):,} B ({saving:.1f}% smaller, sn_no=0x00F000F2)")

    # 2. Type 6 tick trigger experiment
    t6_path = build_type6_tick_experiment(OUT_DIR / "exp_type6_live_sec_tick.bin")
    t6_raw = t6_path.read_bytes()
    t6_comp = codec.compress_watchface_bin(t6_raw, compression_mode=2, sn_no_override=0x00F000F7)
    t6_comp_path = OUT_DIR / "exp_type6_live_sec_tick_rle.bin"
    t6_comp_path.write_bytes(t6_comp)
    print(f"Built {t6_path.name}: {len(t6_raw):,} B (raw, sn_no=0x00F000F6)")
    print(f"Built {t6_comp_path.name}: {len(t6_comp):,} B (RLE compressed, sn_no=0x00F000F7)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
