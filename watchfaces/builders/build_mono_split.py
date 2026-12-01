#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mono Split Watchface Compiler (Enlarged & Refined):
- High-contrast minimalist split design inspired by modern Scandinavian & Bauhaus horology
- Top half: Clean white pill extending from top edge (y=0) to vertical center (y=140) with rounded bottom corners (r=10)
- Pill enlarged from 60px to 86px wide for bold wrist presence and readability
- Hour (Type 4): Deep black bold condensed digits (Bahnschrift 75px) on crisp white pill (cell 38x78)
- Minute (Type 5): Pure white bold condensed digits (Bahnschrift 75px) on deep AMOLED black (cell 38x78)
- Symmetrical vertical balance: 56px margin top, 56px margin bottom, 6px margin to center split line
- Single-frame rock-solid Type 17 background (prevents MCU SRAM exhaustion)
- Strictly sorted entries (Type 4 < 5 < 10 < 17)
- Digital header tail '00ffffffff'
"""

import struct
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rle_codec import compress_watchface_bin

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_DIR = ROOT_DIR / "watchfaces" / "projects" / "MonoSplit"
ASSETS_DIR = PROJECT_DIR / "assets"
CUSTOM_DIR = ROOT_DIR / "watchfaces" / "custom" / "Mono Split"
SN_NO = 0x00F00006

SCREEN_W = 240
SCREEN_H = 280

# Enlarged White pill geometry:
# Center is x = 120. Pill is 86px wide (x = 77..163).
# Extends from y=0 to vertical center y=140.
# Bottom corners rounded with r=10.
PILL_W = 86
PILL_X0 = (SCREEN_W - PILL_W) // 2  # 77
PILL_X1 = PILL_X0 + PILL_W          # 163
PILL_Y0 = 0
PILL_Y1 = 140
PILL_R = 10

# Enlarged Digit geometry:
# Each digit frame is 38px wide, 78px tall.
# 2 digits span 76px (x = 82..158), centered in 86px pill with 5px left/right margins.
DIGIT_W = 38
DIGIT_H = 78
TARGET_GLYPH_H = 75
WIDTH_SCALE = 23.0 / 30.0  # Proportional horizontal condensed scale matching reference

HOUR_Y = 56   # 56px space from top, 6px space to split line (140 - (56+78) = 6)
MIN_Y = 146   # 6px space from split line, 56px space to bottom (280 - (146+78) = 56)
X_HOUR = (SCREEN_W - 2 * DIGIT_W) // 2  # 82
X_MIN = X_HOUR                          # 82

# Colors
COLOR_WHITE = (255, 255, 255)
COLOR_BLACK = (8, 8, 8)       # Opaque deep black for RGB565 (0x0841, avoids 0x0000 colorkey hole)
COLOR_PURE_BLACK = (0, 0, 0)  # Colorkey black for RGB565 (0x0000)

def get_font(size=100):
    for p in ["C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/ARIALNB.TTF", "C:/Windows/Fonts/impact.ttf"]:
        if Path(p).exists():
            fnt = ImageFont.truetype(p, size)
            try:
                fnt.set_variation_by_axes([700, 75])  # Bahnschrift Bold Condensed
            except Exception:
                pass
            return fnt
    return ImageFont.load_default()

def rgb888_to_rgb565_be(img):
    w, h = img.size
    res = bytearray()
    for y in range(h):
        for x in range(w):
            r, g, b = img.getpixel((x, y))[:3]
            val = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            res.append(val >> 8)
            res.append(val & 0xFF)
    return bytes(res)

def generate_14_char_table(fnt, fg_color, bg_color, cell_w=38, cell_h=78):
    """
    Standard UTE 14-slot character table:
    0:'-', 1:'.', 2:'/', 3:'0', 4:'1', 5:'2', 6:'3', 7:'4', 8:'5', 9:'6', 10:'7', 11:'8', 12:'9', 13:':'
    All glyphs are rendered with high-res anti-aliasing and scaled to fit the cell proportionally.
    """
    chars = ['-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':']
    frames = []
    for ch in chars:
        bbox = fnt.getbbox(ch)
        bw = max(1, bbox[2] - bbox[0])
        bh = max(1, bbox[3] - bbox[1])

        # Render glyph on transparent scratchpad
        tmp = Image.new("RGBA", (bw + 30, bh + 30), (0, 0, 0, 0))
        td = ImageDraw.Draw(tmp)
        td.text((15 - bbox[0], 15 - bbox[1]), ch, font=fnt, fill=fg_color + (255,))
        cropped = tmp.crop((15, 15, 15 + bw, 15 + bh))

        # Proportional scale
        if ch in '0123456789':
            new_h = TARGET_GLYPH_H
            new_w = max(4, int(round(bw * WIDTH_SCALE * (new_h / bh))))
            resized = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)
        elif ch in ['-', '.', ':', '/']:
            scale_factor = TARGET_GLYPH_H / 78.0
            new_w = max(2, int(round(bw * scale_factor)))
            new_h = max(2, int(round(bh * scale_factor)))
            resized = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)
        else:
            resized = cropped

        cell = Image.new("RGB", (cell_w, cell_h), bg_color)
        x_off = (cell_w - resized.width) // 2
        y_off = (cell_h - resized.height) // 2
        cell.paste(resized, (x_off, y_off), resized)
        frames.append(cell)
    return frames

def build_mono_split():
    print("Building Enlarged Mono Split Minimal Watchface...")
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    CUSTOM_DIR.mkdir(parents=True, exist_ok=True)

    fnt = get_font(100)

    # 1. Background (Type 17): 240x280 AMOLED pure black with top white rounded pill (86px wide)
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (0, 0, 0))
    d = ImageDraw.Draw(bg)
    # Rounded rectangle from y=0 to y=140 with radius 10
    d.rounded_rectangle((PILL_X0, PILL_Y0, PILL_X1 - 1, PILL_Y1 - 1), radius=PILL_R, fill=COLOR_WHITE)
    # Square top corners so pill is flush with screen top
    d.rectangle((PILL_X0, PILL_Y0, PILL_X1 - 1, PILL_R), fill=COLOR_WHITE)
    bg.save(ASSETS_DIR / "bg.png")

    # 2. Dynamic Hour (Type 4): Black on White solid boxes (38x78)
    hour_frames = generate_14_char_table(fnt, COLOR_BLACK, COLOR_WHITE, DIGIT_W, DIGIT_H)

    # 3. Dynamic Minute (Type 5): White on Black solid boxes (38x78)
    minute_frames = generate_14_char_table(fnt, COLOR_WHITE, COLOR_PURE_BLACK, DIGIT_W, DIGIT_H)

    # 4. Composite Preview (Type 10): 240x280 preview showing 10:08 (or 24h sample)
    prev = bg.copy()
    # Paste Hour "10": 1 is index 4, 0 is index 3
    prev.paste(hour_frames[4], (X_HOUR, HOUR_Y))
    prev.paste(hour_frames[3], (X_HOUR + DIGIT_W, HOUR_Y))

    # Paste Minute "08": 0 is index 3, 8 is index 11
    min_0 = minute_frames[3]
    min_8 = minute_frames[11]
    prev.paste(min_0, (X_MIN, MIN_Y))
    prev.paste(min_8, (X_MIN + DIGIT_W, MIN_Y))

    prev.save(ASSETS_DIR / "preview.png")

    # Entries in strict ascending order:
    # 4 (Hour) < 5 (Minute) < 10 (Preview) < 17 (Background)
    entries_meta = [
        {"type": 4,  "w": DIGIT_W,  "h": DIGIT_H,  "x": X_HOUR, "y": HOUR_Y, "frames": hour_frames},
        {"type": 5,  "w": DIGIT_W,  "h": DIGIT_H,  "x": X_MIN,  "y": MIN_Y,  "frames": minute_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,      "y": 0,       "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,      "y": 0,       "frames": [bg]},
    ]

    header_len = 24
    entry_len = 24
    sep_len = 2
    current_addr = header_len + len(entries_meta) * entry_len + sep_len

    entry_records = []
    pixel_bytes = bytearray()

    for e in entries_meta:
        type_id = e["type"]
        w = e["w"]
        h = e["h"]
        x = e["x"]
        y = e["y"]
        frames = e["frames"]

        frames_pix = bytearray()
        for f in frames:
            frames_pix.extend(rgb888_to_rgb565_be(f))

        rec = struct.pack('<HHIHHHHB7s',
            type_id, w, current_addr, h, x, y, 0, len(frames),
            b'\x00'*7
        )
        assert len(rec) == 24, f"Entry record must be 24 bytes, got {len(rec)}"

        entry_records.append(rec)
        pixel_bytes.extend(frames_pix)
        current_addr += len(frames_pix)

    body = b"".join(entry_records) + b"\x00\x00" + bytes(pixel_bytes)
    payload_size = len(body)
    crc = zlib.crc32(body) & 0xFFFFFFFF

    header = struct.pack('<IIIHHBBB5s',
        SN_NO, payload_size, crc, SCREEN_W, SCREEN_H, 1, 1, 255, bytes.fromhex('00ffffffff')
    )
    assert len(header) == 24

    raw_bin = header + body
    rle_bin = compress_watchface_bin(raw_bin, compression_mode=2, sn_no_override=SN_NO)
    rle_crc = struct.unpack_from('<I', rle_bin, 8)[0]

    custom_dest = CUSTOM_DIR / "Mono_Split.bin"
    custom_dest.write_bytes(rle_bin)
    prev.save(CUSTOM_DIR / "preview.png")
    saving = (1.0 - len(rle_bin) / len(raw_bin)) * 100.0
    print(f"Mono Split compiled: {custom_dest} ({len(raw_bin):,} B -> {len(rle_bin):,} B RLE, {saving:.1f}% smaller, sn_no=0x{SN_NO:08X}, CRC=0x{rle_crc:08x})")

if __name__ == "__main__":
    build_mono_split()
