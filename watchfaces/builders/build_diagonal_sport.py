#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Diagonal Sport / SLASH Watchface Compiler for QCY Watch GTS (WA22GTSA)
- Target: 240x280 RGB565 display, RTL8763E Real-M300 SoC.
- Themes:
  1. Orange & Black (Version 5): Matte charcoal background, cream ribbon, vibrant coral orange digits.
  2. Green & Yellow (Version 1): Deep slate green background, golden mustard ribbon, light sage digits.
- Styles:
  - 'diagonal': True -25° diagonal ribbon and angled chubby bubble digits (matching Google Play / Reddit promotional art).
  - 'vertical': Upright vertical ribbon with bold bubble digits (matching unrotated reference image).
- Types used:
  - Type 10: Composite Preview (240x280)
  - Type 17: Active Background (240x280)
  - Type 33: Battery Tens/Ones (10x16, 14 frames, Bahnschrift)
  - Type 34: Battery Percent '%' (10x16, 1 frame, Bahnschrift)
  - Type 13: Day (10x16, 14 frames, Bahnschrift)
  - Type 15: Weekday (34x16, 14 frames, Bahnschrift)
  - Type 57: Hour Tens (80x88, 14 frames)
  - Type 58: Hour Ones (80x88, 14 frames)
  - Type 59: Minute Tens (80x88, 14 frames)
  - Type 60: Minute Ones (80x88, 14 frames)
"""

import sys
import struct
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CUSTOM_ROOT = REPO_ROOT / "watchfaces" / "custom"

FONT_TITAN = REPO_ROOT / "assets" / "fonts" / "TitanOne-Regular.ttf"
FONT_BAHN = Path("C:/Windows/Fonts/bahnschrift.ttf")

SCREEN_W = 240
SCREEN_H = 280

TIME_W = 72
TIME_H = 80

SUB_DIGIT_W = 10
SUB_DIGIT_H = 16
WEEK_W = 34
WEEK_H = 16

THEMES = {
    "orange": {
        "dir_name": "Diagonal Sport Orange",
        "bin_name": "Diagonal_Sport_Orange.bin",
        "display_name": "Diagonal Sport Orange (Version 5)",
        "bg_col": (30, 30, 34),
        "ribbon_col": (236, 229, 218),
        "digit_col": (252, 98, 44),
        "stroke_col": (30, 30, 34),
        "side_text": (252, 98, 44),
        "ribbon_text": (30, 30, 34),
    },
    "green": {
        "dir_name": "Diagonal Sport Green",
        "bin_name": "Diagonal_Sport_Green.bin",
        "display_name": "Diagonal Sport Green (Version 1)",
        "bg_col": (45, 68, 70),
        "ribbon_col": (176, 146, 102),
        "digit_col": (165, 172, 165),
        "stroke_col": (45, 68, 70),
        "side_text": (165, 172, 165),
        "ribbon_text": (45, 68, 70),
    },
}

def rgb_to_rgb565(img: Image.Image) -> bytes:
    if img.mode != "RGB":
        img = img.convert("RGB")
    buf = bytearray()
    for r, g, b in img.getdata():
        val = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        buf.extend(struct.pack("<H", val))
    return bytes(buf)

def paste_colorkey(dst: Image.Image, src: Image.Image, pos: tuple) -> Image.Image:
    src_rgba = src.convert("RGBA")
    r, g, b, a = src_rgba.split()
    # Mask out black (colorkey #000000)
    colorkey_mask = Image.eval(src.convert("L"), lambda p: 255 if p > 5 else 0)
    final_mask = Image.composite(a, Image.new("L", a.size, 0), colorkey_mask)
    dst.paste(src_rgba, pos, final_mask)
    return dst

def render_digit(ch: str, w: int, h: int, digit_col: tuple, stroke_col: tuple, rot_angle: float = 0.0) -> Image.Image:
    S = 4
    canv = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(canv)

    if ch == "1":
        # Custom geometric wide-beaked 1 matching official design
        poly = [
            (int(w * S * 0.12), int(h * S * 0.42)),
            (int(w * S * 0.12), int(h * S * 0.33)),
            (int(w * S * 0.48), int(h * S * 0.12)),
            (int(w * S * 0.82), int(h * S * 0.12)),
            (int(w * S * 0.82), int(h * S * 0.92)),
            (int(w * S * 0.48), int(h * S * 0.92)),
            (int(w * S * 0.48), int(h * S * 0.42)),
        ]
        d.polygon(poly, fill=digit_col + (255,))
    else:
        fnt = ImageFont.truetype(str(FONT_TITAN), int(h * S * 0.95))
        raw = Image.new("RGBA", (w * S * 2, h * S * 2), (0, 0, 0, 0))
        d_raw = ImageDraw.Draw(raw)
        d_raw.text((w * S, h * S), ch, font=fnt, fill=digit_col + (255,), anchor="mm")
        bbox = raw.getbbox()
        if not bbox:
            return Image.new("RGB", (w, h), (0, 0, 0))
        cropped = raw.crop(bbox)
        sw = int(cropped.width * 1.15)
        sh = int(cropped.height * 1.02)
        stretched = cropped.resize((sw, sw * cropped.height // cropped.width), Image.Resampling.LANCZOS)
        cx = (w * S - stretched.width) // 2
        cy = (h * S - stretched.height) // 2
        canv.paste(stretched, (cx, cy), stretched)

    if rot_angle != 0.0:
        canv = canv.rotate(rot_angle, resample=Image.Resampling.BICUBIC, expand=False)

    alpha = canv.split()[3]
    stroke_mask = alpha.filter(ImageFilter.MaxFilter(17)) # ~4px outer stroke at 1x
    stroke_solid = Image.new("RGBA", canv.size, stroke_col + (255,))
    canv_stroke = Image.new("RGBA", canv.size, (0, 0, 0, 0))
    canv_stroke.paste(stroke_solid, (0, 0), stroke_mask)
    canv_stroke.paste(canv, (0, 0), canv)

    return canv_stroke.resize((w, h), Image.Resampling.LANCZOS).convert("RGB")

def generate_time_14_table(w: int, h: int, digit_col: tuple, stroke_col: tuple, rot_angle: float = 0.0) -> list:
    char_list = ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]
    frames = []
    for ch in char_list:
        if ch.isdigit():
            frames.append(render_digit(ch, w, h, digit_col, stroke_col, rot_angle))
        else:
            frames.append(Image.new("RGB", (w, h), (0, 0, 0)))
    return frames

def generate_ribbon_14_table(w: int, h: int, text_col: tuple, ribbon_col: tuple, font_size: int = 14) -> list:
    fnt_2x = ImageFont.truetype(str(FONT_BAHN), font_size * 2)
    char_list = ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]
    frames = []
    W2, H2 = w * 2, h * 2

    for ch in char_list:
        canv = Image.new("RGBA", (W2, H2), ribbon_col + (255,))
        d = ImageDraw.Draw(canv)
        bbox = fnt_2x.getbbox(ch)
        if bbox:
            bw = bbox[2] - bbox[0]
            bh = bbox[3] - bbox[1]
            tx = (W2 - bw) // 2 - bbox[0]
            ty = (H2 - bh) // 2 - bbox[1]
            d.text((tx, ty), ch, font=fnt_2x, fill=text_col + (255,))
        frames.append(canv.resize((w, h), Image.Resampling.LANCZOS).convert("RGB"))
    return frames

def generate_weekday_ribbon_frames(w: int, h: int, text_col: tuple, ribbon_col: tuple, font_size: int = 14) -> list:
    week_names = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
    fnt_2x = ImageFont.truetype(str(FONT_BAHN), font_size * 2)
    frames = []
    W2, H2 = w * 2, h * 2

    for i in range(14):
        name = week_names[i % 7]
        canv = Image.new("RGBA", (W2, H2), ribbon_col + (255,))
        d = ImageDraw.Draw(canv)
        bbox = fnt_2x.getbbox(name)
        if bbox:
            bw = bbox[2] - bbox[0]
            bh = bbox[3] - bbox[1]
            tx = (W2 - bw) // 2 - bbox[0]
            ty = (H2 - bh) // 2 - bbox[1]
            d.text((tx, ty), name, font=fnt_2x, fill=text_col + (255,))
        frames.append(canv.resize((w, h), Image.Resampling.LANCZOS).convert("RGB"))
    return frames

def generate_percent_ribbon_frame(w: int, h: int, text_col: tuple, ribbon_col: tuple, font_size: int = 14) -> Image.Image:
    fnt_2x = ImageFont.truetype(str(FONT_BAHN), font_size * 2)
    W2, H2 = w * 2, h * 2
    canv = Image.new("RGBA", (W2, H2), ribbon_col + (255,))
    d = ImageDraw.Draw(canv)
    bbox = fnt_2x.getbbox("%")
    if bbox:
        bw = bbox[2] - bbox[0]
        bh = bbox[3] - bbox[1]
        tx = (W2 - bw) // 2 - bbox[0]
        ty = (H2 - bh) // 2 - bbox[1]
        d.text((tx, ty), "%", font=fnt_2x, fill=text_col + (255,))
    return canv.resize((w, h), Image.Resampling.LANCZOS).convert("RGB")

def build_watchface_theme(theme_key: str, style: str = "diagonal"):
    cfg = THEMES[theme_key]
    custom_dir = CUSTOM_ROOT / cfg["dir_name"]
    custom_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n==================================================")
    print(f"Building: {cfg['display_name']} [Style: {style}]")
    print(f"Destination: {custom_dir}")
    print(f"==================================================")

    # 1. Background (Type 17)
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), cfg["bg_col"])
    d_bg = ImageDraw.Draw(bg)

    fnt_sub = ImageFont.truetype(str(FONT_BAHN), 14)
    fnt_sec = ImageFont.truetype(str(FONT_BAHN), 18)

    if style == "diagonal":
        # 25° diagonal ribbon
        poly = [(34, 0), (110, 0), (206, SCREEN_H), (130, SCREEN_H)]
        d_bg.polygon(poly, fill=cfg["ribbon_col"])
        d_bg.text((26, 175), "AM", font=fnt_sub, fill=cfg["side_text"], anchor="mm")
        d_bg.text((214, 105), "36", font=fnt_sec, fill=cfg["side_text"], anchor="mm")
        pos_batt = (58, 20)
        pos_date = (170, 256)
        rot_angle = -25.0
        # Digit coordinates along diagonal
        coords_digits = {
            57: (26, 48),    # Hour Tens
            58: (96, 78),    # Hour Ones
            59: (62, 124),   # Minute Tens
            60: (132, 154),  # Minute Ones
        }
    else:
        # Vertical ribbon
        d_bg.rectangle([(82, 0), (157, SCREEN_H)], fill=cfg["ribbon_col"])
        d_bg.text((22, 140), "AM", font=fnt_sub, fill=cfg["side_text"], anchor="mm")
        d_bg.text((218, 140), "36", font=fnt_sec, fill=cfg["side_text"], anchor="mm")
        pos_batt = (108, 24)
        pos_date = (120, 252)
        rot_angle = 0.0
        coords_digits = {
            57: (40, 44),    # Hour Tens
            58: (120, 44),   # Hour Ones
            59: (40, 124),   # Minute Tens
            60: (120, 124),  # Minute Ones
        }

    # 2. Dynamic Tables
    print("Generating Hour & Minute digit tables (Types 57, 58, 59, 60)...")
    digit_tables = {
        57: generate_time_14_table(TIME_W, TIME_H, cfg["digit_col"], cfg["stroke_col"], rot_angle),
        58: generate_time_14_table(TIME_W, TIME_H, cfg["digit_col"], cfg["stroke_col"], rot_angle),
        59: generate_time_14_table(TIME_W, TIME_H, cfg["digit_col"], cfg["stroke_col"], rot_angle),
        60: generate_time_14_table(TIME_W, TIME_H, cfg["digit_col"], cfg["stroke_col"], rot_angle),
    }

    print("Generating Battery and Date ribbon tables...")
    batt_frames = generate_ribbon_14_table(SUB_DIGIT_W, SUB_DIGIT_H, cfg["ribbon_text"], cfg["ribbon_col"])
    pct_frame = generate_percent_ribbon_frame(SUB_DIGIT_W, SUB_DIGIT_H, cfg["ribbon_text"], cfg["ribbon_col"])
    day_frames = generate_ribbon_14_table(SUB_DIGIT_W, SUB_DIGIT_H, cfg["ribbon_text"], cfg["ribbon_col"])
    week_frames = generate_weekday_ribbon_frames(WEEK_W, WEEK_H, cfg["ribbon_text"], cfg["ribbon_col"])

    # 3. Composite Preview (Type 10)
    print("Generating composite preview...")
    prev = bg.copy()
    d_prev = ImageDraw.Draw(prev)

    if style == "diagonal":
        d_prev.text((pos_batt[0] + 12, pos_batt[1]), "⚡ 86%", font=fnt_sub, fill=cfg["ribbon_text"], anchor="mm")
        d_prev.text((pos_date[0], pos_date[1]), "10/18 FRI", font=fnt_sub, fill=cfg["ribbon_text"], anchor="mm")
    else:
        prev.paste(batt_frames[11], (pos_batt[0], pos_batt[1] - 8))
        prev.paste(batt_frames[9], (pos_batt[0] + SUB_DIGIT_W, pos_batt[1] - 8))
        prev.paste(pct_frame, (pos_batt[0] + SUB_DIGIT_W * 2, pos_batt[1] - 8))
        d_prev.text((pos_date[0], pos_date[1]), "10/18 FRI", font=fnt_sub, fill=cfg["ribbon_text"], anchor="mm")

    # Paste simulated 10:08
    prev = paste_colorkey(prev, digit_tables[57][4], coords_digits[57])  # '1'
    prev = paste_colorkey(prev, digit_tables[58][3], coords_digits[58])  # '0'
    prev = paste_colorkey(prev, digit_tables[59][3], coords_digits[59])  # '0'
    prev = paste_colorkey(prev, digit_tables[60][11], coords_digits[60]) # '8'

    preview_path = custom_dir / "preview.png"
    prev.save(preview_path)
    print(f"Saved preview: {preview_path}")

    # 4. Strict Ascending Entries
    # 10 (Preview) < 13 (Day) < 15 (Weekday) < 17 (Background) < 33 (Battery) < 34 (Percent) < 57 < 58 < 59 < 60
    entries_meta = [
        {"type": 10, "w": SCREEN_W,     "h": SCREEN_H,     "x": 0, "y": 0, "frames": [prev]},
        {"type": 13, "w": SUB_DIGIT_W,  "h": SUB_DIGIT_H,  "x": pos_date[0] - 24, "y": pos_date[1] - 8, "frames": day_frames},
        {"type": 15, "w": WEEK_W,       "h": WEEK_H,       "x": pos_date[0] - 2,  "y": pos_date[1] - 8, "frames": week_frames},
        {"type": 17, "w": SCREEN_W,     "h": SCREEN_H,     "x": 0, "y": 0, "frames": [bg]},
        {"type": 33, "w": SUB_DIGIT_W,  "h": SUB_DIGIT_H,  "x": pos_batt[0], "y": pos_batt[1] - 8, "frames": batt_frames},
        {"type": 34, "w": SUB_DIGIT_W,  "h": SUB_DIGIT_H,  "x": pos_batt[0] + SUB_DIGIT_W * 2, "y": pos_batt[1] - 8, "frames": [pct_frame]},
        {"type": 57, "w": TIME_W,       "h": TIME_H,       "x": coords_digits[57][0], "y": coords_digits[57][1], "frames": digit_tables[57]},
        {"type": 58, "w": TIME_W,       "h": TIME_H,       "x": coords_digits[58][0], "y": coords_digits[58][1], "frames": digit_tables[58]},
        {"type": 59, "w": TIME_W,       "h": TIME_H,       "x": coords_digits[59][0], "y": coords_digits[59][1], "frames": digit_tables[59]},
        {"type": 60, "w": TIME_W,       "h": TIME_H,       "x": coords_digits[60][0], "y": coords_digits[60][1], "frames": digit_tables[60]},
    ]

    # 5. Pack Binary
    header_len = 24
    entry_len = 24
    sep_len = 2
    current_addr = header_len + len(entries_meta) * entry_len + sep_len

    entries_headers = bytearray()
    payload_data = bytearray()

    for entry in entries_meta:
        t_id = entry["type"]
        w = entry["w"]
        h = entry["h"]
        x = entry["x"]
        y = entry["y"]
        f_list = entry["frames"]
        anim_cnt = len(f_list)
        anim_time = 0

        entry_raw = bytearray()
        for f in f_list:
            entry_raw.extend(rgb_to_rgb565(f))

        start_addr = current_addr
        current_addr += len(entry_raw)
        payload_data.extend(entry_raw)

        rec = struct.pack(
            "<HHIHHHHB7s",
            t_id, w, start_addr, h, x, y, anim_time, anim_cnt, b"\x00" * 7
        )
        entries_headers.extend(rec)

    body = bytes(entries_headers) + b"\x00\x00" + bytes(payload_data)
    payload_size = len(body)
    import zlib
    calculated_crc = zlib.crc32(body) & 0xFFFFFFFF

    file_header = struct.pack(
        "<4sIIHHBBB5s",
        b"\x00" * 4,
        payload_size,
        calculated_crc,
        SCREEN_W,
        SCREEN_H,
        1,
        1,
        255,
        bytes.fromhex("00ffffffff"),
    )
    assert len(file_header) == 24

    bin_path = custom_dir / cfg["bin_name"]
    with open(bin_path, "wb") as f:
        f.write(file_header)
        f.write(body)

    print(f"Generated {cfg['bin_name']}: {bin_path.stat().st_size:,} bytes, CRC: {calculated_crc:#010x}")
    return bin_path

def main():
    parser = argparse.ArgumentParser(description="Build Diagonal Sport / SLASH watchfaces")
    parser.add_argument("--theme", choices=["orange", "green", "all"], default="all")
    parser.add_argument("--style", choices=["diagonal", "vertical"], default="diagonal")
    args = parser.parse_args()

    targets = ["orange", "green"] if args.theme == "all" else [args.theme]
    for th in targets:
        build_watchface_theme(th, style=args.style)

if __name__ == "__main__":
    main()
