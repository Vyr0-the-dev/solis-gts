#!/usr/bin/env python3
"""Shared image, glyph, colorkey, and RLE packing helpers for Lunar watchface builders."""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rle_codec import compress_watchface_bin

REPO_ROOT = Path(__file__).resolve().parents[2]
PAINTING_PATH = REPO_ROOT / "assets" / "images" / "lunar_crescent_painting.jpg"
WIN_FONTS = Path("C:/Windows/Fonts")

SCREEN_W = 240
SCREEN_H = 280
DIGIT_CHARS = ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]
WEEKDAYS = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"] * 2
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"] * 2


def load_font(name: str, size: int, axes: list[int] | None = None) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(WIN_FONTS / name), size)
    if axes:
        try:
            font.set_variation_by_axes(axes)
        except Exception:
            pass
    return font


def crop_to_aspect(
    im: Image.Image,
    target_w: int = SCREEN_W,
    target_h: int = SCREEN_H,
    shift_x_frac: float = 0.0,
    shift_y_frac: float = 0.0,
    zoom: float = 1.0,
) -> Image.Image:
    sw, sh = im.size
    ratio = target_w / target_h
    if sw / sh > ratio:
        crop_h = int(sh / zoom)
        crop_w = int(crop_h * ratio)
    else:
        crop_w = int(sw / zoom)
        crop_h = int(crop_w / ratio)
    crop_w = min(crop_w, sw)
    crop_h = min(crop_h, sh)
    cx = sw * (0.5 + shift_x_frac)
    cy = sh * (0.5 + shift_y_frac)
    x0 = max(0, min(sw - crop_w, int(cx - crop_w / 2)))
    y0 = max(0, min(sh - crop_h, int(cy - crop_h / 2)))
    return im.crop((x0, y0, x0 + crop_w, y0 + crop_h)).resize((target_w, target_h), Image.Resampling.LANCZOS)


def apply_vertical_vignette(
    img: Image.Image,
    top_alpha: int = 130,
    top_end: float = 0.30,
    bot_alpha: int = 190,
    bot_start: float = 0.70,
) -> Image.Image:
    base = img.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    px = overlay.load()
    w, h = base.size
    for y in range(h):
        yf = y / max(1, h - 1)
        alpha = 0
        if yf < top_end and top_alpha > 0:
            t = 1.0 - (yf / top_end)
            alpha = int(top_alpha * (t ** 1.4))
        elif yf > bot_start and bot_alpha > 0:
            t = (yf - bot_start) / max(1e-6, 1.0 - bot_start)
            alpha = int(bot_alpha * (t ** 1.3))
        if alpha > 0:
            for x in range(w):
                px[x, y] = (4, 8, 22, alpha)
    return Image.alpha_composite(base, overlay).convert("RGB")


def extract_moon_mask(bg_240: Image.Image) -> Image.Image:
    """Return a clean single-component L-mode mask for the central crescent moon."""
    w, h = bg_240.size
    rgb = bg_240.load()
    cand = [[False] * w for _ in range(h)]
    for y in range(60, 215):
        for x in range(60, 185):
            r, g, b = rgb[x, y]
            if r > 112 and g > 148 and b > 205 and (b - r) > 45:
                cand[y][x] = True

    visited = [[False] * w for _ in range(h)]
    best_comp: list[tuple[int, int]] = []
    for y in range(60, 215):
        for x in range(60, 185):
            if cand[y][x] and not visited[y][x]:
                stack = [(x, y)]
                visited[y][x] = True
                comp: list[tuple[int, int]] = []
                while stack:
                    cx, cy = stack.pop()
                    comp.append((cx, cy))
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if 0 <= nx < w and 0 <= ny < h and cand[ny][nx] and not visited[ny][nx]:
                            visited[ny][nx] = True
                            stack.append((nx, ny))
                if len(comp) > len(best_comp):
                    best_comp = comp

    mask = Image.new("L", (w, h), 0)
    mpx = mask.load()
    for x, y in best_comp:
        mpx[x, y] = 255
    return mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))


def render_colorkey_text_frame(
    text: str,
    w: int,
    h: int,
    font_name: str,
    font_size: int,
    fg_color: tuple[int, int, int],
    matte_bg: tuple[int, int, int],
    axes: list[int] | None = None,
    alpha_cutoff: int = 72,
    baseline_ref: str = "0",
) -> Image.Image:
    """Render a crisp glyph/label on 0x0000 colorkey canvas with anti-aliased edges matted to local bg.

    RTL8763E treats only RGB565 0x0000 as transparent; matting edge pixels against the local
    background color eliminates dark halos around serif and rounded strokes on real hardware.
    """
    ss = 2
    sw, sh = w * ss, h * ss
    fnt = load_font(font_name, font_size * ss, axes=axes)

    alpha_img = Image.new("L", (sw, sh), 0)
    d = ImageDraw.Draw(alpha_img)

    ref_box = fnt.getbbox(baseline_ref)
    cur_box = fnt.getbbox(text)
    if cur_box and ref_box:
        bw = cur_box[2] - cur_box[0]
        ref_h = ref_box[3] - ref_box[1]
        tx = (sw - bw) // 2 - cur_box[0]
        ty = (sh - ref_h) // 2 - ref_box[1]
        d.text((tx, ty), text, font=fnt, fill=255)
    elif cur_box:
        bw = cur_box[2] - cur_box[0]
        bh = cur_box[3] - cur_box[1]
        d.text(((sw - bw) // 2 - cur_box[0], (sh - bh) // 2 - cur_box[1]), text, font=fnt, fill=255)

    alpha_1x = alpha_img.resize((w, h), Image.Resampling.LANCZOS)
    a_bytes = alpha_1x.tobytes()
    out = bytearray(w * h * 3)
    fr, fg, fb = fg_color
    br, bg, bb = matte_bg

    for i, a in enumerate(a_bytes):
        if a < alpha_cutoff:
            continue
        t = a / 255.0
        r = int(round(br + (fr - br) * t))
        g = int(round(bg + (fg - bg) * t))
        b = int(round(bb + (fb - bb) * t))
        # Ensure non-transparent pixel never quantizes to RGB565 0x0000
        if (r >> 3) == 0 and (g >> 2) == 0 and (b >> 3) == 0:
            b = 8
        o = i * 3
        out[o] = r
        out[o + 1] = g
        out[o + 2] = b

    return Image.frombytes("RGB", (w, h), bytes(out))


def make_digit_14_table(
    w: int,
    h: int,
    font_name: str,
    font_size: int,
    fg_color: tuple[int, int, int],
    matte_bg: tuple[int, int, int],
    axes: list[int] | None = None,
) -> list[Image.Image]:
    return [
        render_colorkey_text_frame(ch, w, h, font_name, font_size, fg_color, matte_bg, axes=axes, baseline_ref="0")
        for ch in DIGIT_CHARS
    ]


def make_weekday_14_table(
    w: int,
    h: int,
    font_name: str,
    font_size: int,
    fg_color: tuple[int, int, int],
    matte_bg: tuple[int, int, int],
    axes: list[int] | None = None,
) -> list[Image.Image]:
    return [
        render_colorkey_text_frame(day, w, h, font_name, font_size, fg_color, matte_bg, axes=axes, baseline_ref="SUN")
        for day in WEEKDAYS
    ]


def make_month_24_table(
    w: int,
    h: int,
    font_name: str,
    font_size: int,
    fg_color: tuple[int, int, int],
    matte_bg: tuple[int, int, int],
    axes: list[int] | None = None,
) -> list[Image.Image]:
    return [
        render_colorkey_text_frame(mon, w, h, font_name, font_size, fg_color, matte_bg, axes=axes, baseline_ref="NOV")
        for mon in MONTHS
    ]


def rgb_to_rgb565_be(img: Image.Image) -> bytes:
    raw = img.convert("RGB").tobytes()
    buf = bytearray((len(raw) // 3) * 2)
    out = 0
    for i in range(0, len(raw), 3):
        val = ((raw[i] & 0xF8) << 8) | ((raw[i + 1] & 0xFC) << 3) | (raw[i + 2] >> 3)
        buf[out] = (val >> 8) & 0xFF
        buf[out + 1] = val & 0xFF
        out += 2
    return bytes(buf)


def paste_colorkey(dst: Image.Image, src: Image.Image, pos: tuple[int, int]) -> Image.Image:
    """Paste src onto dst simulating exact watch hardware RGB565 0x0000 colorkey."""
    r, g, b = src.convert("RGB").split()
    mask = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda p: 255 if p > 0 else 0)
    out = dst.copy()
    out.paste(src, pos, mask)
    return out


def pack_and_compress_watchface(entries_meta: list[dict], sn_no: int, out_bin: Path, preview: Image.Image, out_preview: Path) -> bytes:
    """Pack strictly ascending entries into raw container, then compress to hardware RLE (header[19]=2)."""
    type_ids = [e["type"] for e in entries_meta]
    assert type_ids == sorted(type_ids), f"Entries must be strictly ascending: {type_ids}"

    header_len = 24
    entry_len = 24
    sep_len = 2
    current_addr = header_len + len(entries_meta) * entry_len + sep_len

    entry_records: list[bytes] = []
    pixel_bytes = bytearray()

    for entry in entries_meta:
        frames_pix = bytearray()
        for f in entry["frames"]:
            frames_pix.extend(rgb_to_rgb565_be(f))

        if entry["type"] in (1, 2, 3):
            rec = struct.pack(
                "<HHIHHHHB4sBBB",
                entry["type"],
                entry["w"],
                current_addr,
                entry["h"],
                entry["x"],
                entry["y"],
                entry.get("anim_time", 0),
                len(entry["frames"]),
                b"\x00" * 4,
                entry["h"],
                entry["pivot_y"],
                entry["w"],
            )
        else:
            rec = struct.pack(
                "<HHIHHHHB7s",
                entry["type"],
                entry["w"],
                current_addr,
                entry["h"],
                entry["x"],
                entry["y"],
                entry.get("anim_time", 0),
                len(entry["frames"]),
                b"\x00" * 7,
            )
        assert len(rec) == 24
        entry_records.append(rec)
        pixel_bytes.extend(frames_pix)
        current_addr += len(frames_pix)

    body = b"".join(entry_records) + b"\x00\x00" + bytes(pixel_bytes)
    crc = zlib.crc32(body) & 0xFFFFFFFF
    header = struct.pack(
        "<IIIHHBBB5s",
        sn_no,
        len(body),
        crc,
        SCREEN_W,
        SCREEN_H,
        1,
        1,
        255,
        bytes.fromhex("00ffffffff"),
    )
    raw_bin = header + body
    rle_bin = compress_watchface_bin(raw_bin, compression_mode=2, sn_no_override=sn_no)
    rle_crc = struct.unpack_from("<I", rle_bin, 8)[0]

    out_bin.parent.mkdir(parents=True, exist_ok=True)
    out_bin.write_bytes(rle_bin)
    preview.save(out_preview)

    saving = (1.0 - len(rle_bin) / len(raw_bin)) * 100.0
    print(
        f"Compiled {out_bin.name}: {len(raw_bin):,} B -> {len(rle_bin):,} B RLE "
        f"({saving:.1f}% smaller, sn_no=0x{sn_no:08X}, CRC=0x{rle_crc:08x})"
    )
    return rle_bin
