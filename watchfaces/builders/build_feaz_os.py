#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FeazOS Terminal Watchface Compiler (V3.1):
- Authentic Linux terminal interface customized with 'feaz@os:~ $ now'
- Clean Consolas Bold 20px typography filling 240x280 display
- Dynamic live digital time with seconds: Type 4 (HH), Type 49 (:), Type 5 (MM), Type 6 (SS)
- Dynamic full date: Type 15 (Weekday) + Type 13 (Day) + Type 12 (24-frame Month JAN..DEC)
- Real dynamic battery: Type 33 (Battery %) + Type 34 (% symbol)
- Correct APK/firmware fitness IDs: Type 25 (Steps) + Type 19 (Heart Rate BPM),
  center-axis aligned with Type 33 at x=120.5px (matching firmware 0x032514 align=1)
- Seconds-synced blinking prompt cursor '_': Type 29 (2 frames ON/OFF, anim_time=500ms)
- Hardware RLE compression (header[19]=2) + unique sn_no (0x00F00003)
- Strict ascending entry layout (4, 5, 6, 10, 12, 13, 15, 17, 19, 25, 29, 33, 34, 49)
"""

import struct
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rle_codec import compress_watchface_bin

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_DIR = ROOT_DIR / "watchfaces" / "projects" / "FeazOS"
ASSETS_DIR = PROJECT_DIR / "assets"
CUSTOM_DIR = ROOT_DIR / "watchfaces" / "custom" / "FeazOS"
SN_NO = 0x00F00003

SCREEN_W = 240
SCREEN_H = 280

START_X = 16
START_Y = 38
LINE_PITCH = 30
CELL_W = 11
CHAR_H = 22

# Terminal Palette
COLOR_CYAN = (56, 189, 248)    # feaz / STEP
COLOR_GREEN = (74, 222, 128)   # @os: / BATT / cursor
COLOR_WHITE = (255, 255, 255)  # $ now / prompt
COLOR_GREY = (148, 163, 184)   # [TAG]
COLOR_ORANGE = (251, 146, 60)  # TIME / DATE
COLOR_RED = (244, 63, 94)      # HR

def get_font(size=20):
    for p in ["C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/cascadiacode.ttf"]:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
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

def generate_14_char_table(fnt, color, cell_w=11, cell_h=22):
    """
    Standard UTE 14-slot character table:
    0:'-', 1:'.', 2:'/', 3:'0', 4:'1', 5:'2', 6:'3', 7:'4', 8:'5', 9:'6', 10:'7', 11:'8', 12:'9', 13:':'
    """
    chars = ['-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':']
    frames = []
    for ch in chars:
        img = Image.new("RGB", (cell_w, cell_h), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        ch_len = fnt.getlength(ch)
        x_off = (cell_w - ch_len) / 2
        bbox = fnt.getbbox(ch)
        text_h = bbox[3] - bbox[1] if bbox else 16
        y_off = max(0, (cell_h - text_h) // 2 - (bbox[1] if bbox else 0))
        draw.text((x_off, y_off), ch, font=fnt, fill=color)
        frames.append(img)
    return frames

def generate_weekday_frames(fnt, color, cell_w=33, cell_h=22):
    """
    14 frames for Weekday (Type 15):
    0..6: Chinese / Default (SUN..SAT)
    7..13: English (SUN..SAT)
    """
    days = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT",
            "SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
    frames = []
    char_w = cell_w // 3  # 11px per char
    for day in days:
        img = Image.new("RGB", (cell_w, cell_h), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        for i, ch in enumerate(day):
            x = i * char_w
            ch_len = fnt.getlength(ch)
            x_off = (char_w - ch_len) / 2
            bbox = fnt.getbbox(ch)
            text_h = bbox[3] - bbox[1] if bbox else 16
            y_off = max(0, (cell_h - text_h) // 2 - (bbox[1] if bbox else 0))
            draw.text((x + x_off, y_off), ch, font=fnt, fill=color)
        frames.append(img)
    return frames

def generate_month_frames(fnt, color, cell_w=33, cell_h=22):
    """
    24 frames for Month label (Type 12, firmware 0x04ADBE):
    0..11: Chinese/default slot (JAN..DEC), 12..23: English/non-CN slot (JAN..DEC).
    """
    months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
              "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"] * 2
    frames = []
    char_w = cell_w // 3
    for mon in months:
        img = Image.new("RGB", (cell_w, cell_h), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        for i, ch in enumerate(mon):
            x = i * char_w
            ch_len = fnt.getlength(ch)
            x_off = (char_w - ch_len) / 2
            bbox = fnt.getbbox(ch)
            text_h = bbox[3] - bbox[1] if bbox else 16
            y_off = max(0, (cell_h - text_h) // 2 - (bbox[1] if bbox else 0))
            draw.text((x + x_off, y_off), ch, font=fnt, fill=color)
        frames.append(img)
    return frames


def generate_cursor_frames(fnt, color, cell_w=11, cell_h=22):
    """2 frames for blinking terminal prompt cursor '_': [ON, OFF]."""
    on_img = Image.new("RGB", (cell_w, cell_h), (0, 0, 0))
    draw = ImageDraw.Draw(on_img)
    ch_len = fnt.getlength("_")
    x_off = (cell_w - ch_len) / 2
    bbox = fnt.getbbox("_")
    text_h = bbox[3] - bbox[1] if bbox else 16
    y_off = max(0, (cell_h - text_h) // 2 - (bbox[1] if bbox else 0))
    draw.text((x_off, y_off), "_", font=fnt, fill=color)
    off_img = Image.new("RGB", (cell_w, cell_h), (0, 0, 0))
    return [on_img, off_img]


def draw_grid_text(draw, fnt, line_idx, text, color, start_col=0):
    y = START_Y + line_idx * LINE_PITCH
    for i, ch in enumerate(text):
        x = START_X + (start_col + i) * CELL_W
        ch_len = fnt.getlength(ch)
        x_off = (CELL_W - ch_len) / 2
        bbox = fnt.getbbox(ch)
        text_h = bbox[3] - bbox[1] if bbox else 16
        y_off = max(0, (CHAR_H - text_h) // 2 - (bbox[1] if bbox else 0))
        draw.text((x + x_off, y + y_off), ch, font=fnt, fill=color)

def make_bg_canvas(fnt):
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (0, 0, 0))
    b_draw = ImageDraw.Draw(bg)

    # Line 0: feaz@os:~ $ now
    draw_grid_text(b_draw, fnt, 0, "feaz", COLOR_CYAN, 0)
    draw_grid_text(b_draw, fnt, 0, "@os:", COLOR_GREEN, 4)
    draw_grid_text(b_draw, fnt, 0, "~ $ now", COLOR_WHITE, 8)

    # Line 1: [TIME]  HH:MM:SS (Col 10 colon is Type 49; Col 13 colon is static in bg)
    draw_grid_text(b_draw, fnt, 1, "[TIME]  ", COLOR_GREY, 0)
    draw_grid_text(b_draw, fnt, 1, ":", COLOR_ORANGE, 13)

    # Line 2: [DATE]  ... (Weekday Col 8..10, Day Col 12..13, Month Type 12 Col 15..17)
    draw_grid_text(b_draw, fnt, 2, "[DATE]  ", COLOR_GREY, 0)

    # Line 3: [BATT]  ...
    draw_grid_text(b_draw, fnt, 3, "[BATT]  ", COLOR_GREY, 0)

    # Line 4: [STEP]  ... (Type 25: up to 5 digits Col 8..12)
    draw_grid_text(b_draw, fnt, 4, "[STEP]  ", COLOR_GREY, 0)

    # Line 5: [ HR ]  ... BPM (Type 19: up to 3 digits Col 8..10, space Col 11, BPM Col 12..14)
    draw_grid_text(b_draw, fnt, 5, "[ HR ]  ", COLOR_GREY, 0)
    draw_grid_text(b_draw, fnt, 5, "BPM", COLOR_RED, 12)

    # Line 6: feaz@os:~ $   (blinking '_' rendered dynamically by Type 29 at Col 12)
    draw_grid_text(b_draw, fnt, 6, "feaz", COLOR_CYAN, 0)
    draw_grid_text(b_draw, fnt, 6, "@os:", COLOR_GREEN, 4)
    draw_grid_text(b_draw, fnt, 6, "~ $ ", COLOR_WHITE, 8)

    return bg

def build_feaz_os():
    print("Building FeazOS Terminal Watchface V3.1 (RLE + live HH:MM:SS + blinking cursor + aligned metrics)...")
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    CUSTOM_DIR.mkdir(parents=True, exist_ok=True)

    fnt = get_font(20)

    # 1. Background (Type 17): Single static frame (SRAM safe, no reboots)
    bg = make_bg_canvas(fnt)
    bg.save(ASSETS_DIR / "bg.png")

    # 2. Dynamic Hour (Type 4): 14 frames, 11x22, warm orange
    hour_frames = generate_14_char_table(fnt, COLOR_ORANGE, CELL_W, CHAR_H)

    # 3. Dynamic Minute (Type 5): 14 frames, 11x22, warm orange
    minute_frames = generate_14_char_table(fnt, COLOR_ORANGE, CELL_W, CHAR_H)

    # 3b. Dynamic Live Seconds (Type 6): 14 frames, 11x22, warm orange
    second_frames = generate_14_char_table(fnt, COLOR_ORANGE, CELL_W, CHAR_H)

    # 4. Colon (Type 49): 1 frame, 11x22, warm orange
    colon_img = Image.new("RGB", (CELL_W, CHAR_H), (0, 0, 0))
    c_draw = ImageDraw.Draw(colon_img)
    ch_len = fnt.getlength(":")
    x_off = (CELL_W - ch_len) / 2
    bbox = fnt.getbbox(":")
    text_h = bbox[3] - bbox[1] if bbox else 16
    y_off = max(0, (CHAR_H - text_h) // 2 - (bbox[1] if bbox else 0))
    c_draw.text((x_off, y_off), ":", font=fnt, fill=COLOR_ORANGE)
    colon_frames = [colon_img]

    # 5. Dynamic Weekday (Type 15): 14 frames, 33x22, warm orange
    weekday_frames = generate_weekday_frames(fnt, COLOR_ORANGE, 33, CHAR_H)

    # 5b. Dynamic Month (Type 12): 24 frames (JAN..DEC x2), 33x22, warm orange
    month_frames = generate_month_frames(fnt, COLOR_ORANGE, 33, CHAR_H)

    # 6. Dynamic Day of Month (Type 13): 14 frames, 11x22, warm orange
    day_frames = generate_14_char_table(fnt, COLOR_ORANGE, CELL_W, CHAR_H)

    # 7. Dynamic Heart Rate (Type 19): 14 frames, 11x22, coral red
    hr_frames = generate_14_char_table(fnt, COLOR_RED, CELL_W, CHAR_H)

    # 8. Dynamic Steps (Type 25): 14 frames, 11x22, cyan
    step_frames = generate_14_char_table(fnt, COLOR_CYAN, CELL_W, CHAR_H)

    # 8b. Blinking Terminal Cursor '_' (Type 29): 2 frames [ON, OFF], 11x22, anim_time=500ms
    cursor_frames = generate_cursor_frames(fnt, COLOR_GREEN, CELL_W, CHAR_H)

    # 9. Dynamic Battery Percentage (Type 33): 14 frames, 11x22, neon green
    batt_frames = generate_14_char_table(fnt, COLOR_GREEN, CELL_W, CHAR_H)

    # 10. Percent Symbol (Type 34): 1 frame, 11x22, neon green
    pct_img = Image.new("RGB", (CELL_W, CHAR_H), (0, 0, 0))
    pct_draw = ImageDraw.Draw(pct_img)
    ch_len = fnt.getlength("%")
    x_off = (CELL_W - ch_len) / 2
    bbox = fnt.getbbox("%")
    text_h = bbox[3] - bbox[1] if bbox else 16
    y_off = max(0, (CHAR_H - text_h) // 2 - (bbox[1] if bbox else 0))
    pct_draw.text((x_off, y_off), "%", font=fnt, fill=COLOR_GREEN)
    pct_frames = [pct_img]

    # 11. Preview (Type 10): 240x280 composite preview showing simulated metrics
    prev = bg.copy()
    p_draw = ImageDraw.Draw(prev)

    # Simulate: 20:45:32 (24h), SUN 22 NOV, 86 %, 3457 steps, 78 BPM, blinking '_'
    draw_grid_text(p_draw, fnt, 1, "20", COLOR_ORANGE, 8)
    draw_grid_text(p_draw, fnt, 1, ":", COLOR_ORANGE, 10)
    draw_grid_text(p_draw, fnt, 1, "45", COLOR_ORANGE, 11)
    draw_grid_text(p_draw, fnt, 1, "32", COLOR_ORANGE, 14)
    draw_grid_text(p_draw, fnt, 2, "SUN", COLOR_ORANGE, 8)
    draw_grid_text(p_draw, fnt, 2, " 22 NOV", COLOR_ORANGE, 11)
    draw_grid_text(p_draw, fnt, 3, "86 %", COLOR_GREEN, 8)
    draw_grid_text(p_draw, fnt, 4, "3457", COLOR_CYAN, 8)
    draw_grid_text(p_draw, fnt, 5, "78", COLOR_RED, 8)
    draw_grid_text(p_draw, fnt, 6, "_", COLOR_GREEN, 12)
    prev.save(ASSETS_DIR / "preview.png")

    # Precise Widget Coordinates:
    # Col 8 reference: x = START_X + 8 * CELL_W = 16 + 88 = 104
    x_common = START_X + 8 * CELL_W  # 104

    # Line 1: [TIME]  HH:MM:SS
    y_time = START_Y + 1 * LINE_PITCH  # 38 + 30 = 68
    x_hour = x_common                  # Col 8 (104)
    x_colon = START_X + 10 * CELL_W    # Col 10 (126)
    x_minute = START_X + 11 * CELL_W   # Col 11 (137)
    x_second = START_X + 14 * CELL_W   # Col 14 (170, after static ':' at Col 13)

    # Line 2: [DATE]  WWW DD MMM
    y_date = START_Y + 2 * LINE_PITCH  # 38 + 60 = 98
    x_week = x_common                  # Col 8 (104, w=33)
    x_day = START_X + 12 * CELL_W      # Col 12 (148, 2 digits)
    x_month = START_X + 15 * CELL_W    # Col 15 (181, w=33)

    # Line 3: [BATT]  (Type 33 is 3-digit center-aligned in firmware 0x032514: center = 104 + 16.5 = 120.5)
    y_batt = START_Y + 3 * LINE_PITCH  # 38 + 90 = 128
    x_batt = x_common                  # Col 8 (104, up to 3 digits: 100)
    x_pct = START_X + 11 * CELL_W      # Col 11 (137)

    # Line 4: [STEP]  (Type 25 is 5-digit center-aligned in firmware 0x032514:
    # starting at Col 7 = 93 gives center = 93 + 27.5 = 120.5, aligning 2/3-digit steps identically with BATT & HR
    # while keeping a full space after '[STEP]' even at 5 digits 99999)
    y_step = START_Y + 4 * LINE_PITCH  # 38 + 120 = 158
    x_step = START_X + 7 * CELL_W      # Col 7 (93)

    # Line 5: [ HR ]  (Type 19 is 3-digit center-aligned in firmware 0x032514: center = 104 + 16.5 = 120.5)
    y_hr = START_Y + 5 * LINE_PITCH    # 38 + 150 = 188
    x_hr = x_common                    # Col 8 (104)

    # Line 6: feaz@os:~ $ _ (Type 29 = blinking cursor at Col 12)
    y_cursor = START_Y + 6 * LINE_PITCH  # 38 + 180 = 218
    x_cursor = START_X + 12 * CELL_W     # Col 12 (148)

    # Entries in strict ascending order:
    # 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 19 < 25 < 29 < 33 < 34 < 49
    entries_meta = [
        {"type": 4,  "w": CELL_W,   "h": CHAR_H,   "x": x_hour,   "y": y_time,   "anim_time": 0,   "frames": hour_frames},
        {"type": 5,  "w": CELL_W,   "h": CHAR_H,   "x": x_minute, "y": y_time,   "anim_time": 0,   "frames": minute_frames},
        {"type": 6,  "w": CELL_W,   "h": CHAR_H,   "x": x_second, "y": y_time,   "anim_time": 0,   "frames": second_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,        "y": 0,        "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 33,       "h": CHAR_H,   "x": x_month,  "y": y_date,   "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": CELL_W,   "h": CHAR_H,   "x": x_day,    "y": y_date,   "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 33,       "h": CHAR_H,   "x": x_week,   "y": y_date,   "anim_time": 0,   "frames": weekday_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,        "y": 0,        "anim_time": 0,   "frames": [bg]},
        {"type": 19, "w": CELL_W,   "h": CHAR_H,   "x": x_hr,     "y": y_hr,     "anim_time": 0,   "frames": hr_frames},
        {"type": 25, "w": CELL_W,   "h": CHAR_H,   "x": x_step,   "y": y_step,   "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": CELL_W,   "h": CHAR_H,   "x": x_cursor, "y": y_cursor, "anim_time": 500, "frames": cursor_frames},
        {"type": 33, "w": CELL_W,   "h": CHAR_H,   "x": x_batt,   "y": y_batt,   "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": CELL_W,   "h": CHAR_H,   "x": x_pct,    "y": y_batt,   "anim_time": 0,   "frames": pct_frames},
        {"type": 49, "w": CELL_W,   "h": CHAR_H,   "x": x_colon,  "y": y_time,   "anim_time": 0,   "frames": colon_frames},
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
        anim_time = e["anim_time"]
        frames = e["frames"]

        frames_pix = bytearray()
        for f in frames:
            frames_pix.extend(rgb888_to_rgb565_be(f))

        rec = struct.pack('<HHIHHHHB7s',
            type_id, w, current_addr, h, x, y, anim_time, len(frames),
            b'\x00'*7
        )
        assert len(rec) == 24, f"Entry record must be 24 bytes, got {len(rec)}"

        entry_records.append(rec)
        pixel_bytes.extend(frames_pix)
        current_addr += len(frames_pix)

    body = b"".join(entry_records) + b"\x00\x00" + bytes(pixel_bytes)
    payload_size = len(body)
    crc = zlib.crc32(body) & 0xFFFFFFFF

    # Pack raw container then apply live-verified hardware RLE compression (header[19]=2)
    header = struct.pack('<IIIHHBBB5s',
        SN_NO, payload_size, crc, SCREEN_W, SCREEN_H, 1, 1, 255, bytes.fromhex('00ffffffff')
    )
    assert len(header) == 24

    raw_bin = header + body
    rle_bin = compress_watchface_bin(raw_bin, compression_mode=2, sn_no_override=SN_NO)
    rle_crc = struct.unpack_from('<I', rle_bin, 8)[0]

    custom_dest = CUSTOM_DIR / "FeazOS.bin"
    custom_dest.write_bytes(rle_bin)
    prev.save(CUSTOM_DIR / "preview.png")
    saving = (1.0 - len(rle_bin) / len(raw_bin)) * 100.0
    print(f"FeazOS V3.0 compiled: {custom_dest} ({len(raw_bin):,} B -> {len(rle_bin):,} B RLE, {saving:.1f}% smaller, sn_no=0x{SN_NO:08X}, CRC=0x{rle_crc:08x})")

if __name__ == "__main__":
    build_feaz_os()
