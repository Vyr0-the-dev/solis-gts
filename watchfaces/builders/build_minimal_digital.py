#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minimal Digital Watchface - Rock-solid fallback matching proven firmware types:
Type 4 (HH), Type 5 (MM), Type 8 (Battery), Type 10 (Preview), Type 17 (BG), Type 49 (:)
Uses the exact same ultra-clean 'Minimal' aesthetic from the reference photo.
"""

import json
import struct
import zlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_DIR = ROOT_DIR / "watchfaces" / "projects" / "Minimal_Digital"
ASSETS_DIR = PROJECT_DIR / "assets"
WATCHFACES_DIR = ROOT_DIR / "watchfaces"

PROJECT_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

SCREEN_W = 240
SCREEN_H = 280

def get_font(size):
    for p in ["C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]:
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

def build_digital():
    print("Building Minimal Digital Watchface...")
    
    # 1. Background (240x280)
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (0, 0, 0))
    bdraw = ImageDraw.Draw(bg)
    font_date = get_font(22)
    text = "MON 28"
    bbox = bdraw.textbbox((0, 0), text, font=font_date)
    tw = bbox[2] - bbox[0]
    bdraw.text(((SCREEN_W - tw) // 2, 38), text, font=font_date, fill=(255, 255, 255))
    bg.save(ASSETS_DIR / "bg.png")
    
    # 2. Time digits (HH & MM): 14 frames each (- . / 0-9 :)
    # Size: 48x68 per digit cell
    dw, dh = 48, 68
    fnt_time = get_font(56)
    chars = ["-", ".", "/"] + [str(d) for d in range(10)] + [":"]
    
    h_frames = []
    m_frames = []
    for i, ch in enumerate(chars):
        # Hour frame
        can = Image.new("RGB", (dw, dh), (0, 0, 0))
        dr = ImageDraw.Draw(can)
        bb = dr.textbbox((0, 0), ch, font=fnt_time)
        cw, ch_h = bb[2] - bb[0], bb[3] - bb[1]
        dr.text(((dw - cw) // 2 - bb[0], (dh - ch_h) // 2 - bb[1]), ch, font=fnt_time, fill=(255, 255, 255))
        f_h = ASSETS_DIR / f"hour_f{i:02d}.png"
        can.save(f_h)
        h_frames.append(can)
        m_frames.append(can)
    
    # 3. Colon (Type 49): 20x68
    colon_can = Image.new("RGB", (20, dh), (0, 0, 0))
    cdr = ImageDraw.Draw(colon_can)
    # two clean dots
    cdr.ellipse([(6, 20), (14, 28)], fill=(255, 255, 255))
    cdr.ellipse([(6, 40), (14, 48)], fill=(255, 255, 255))
    colon_can.save(ASSETS_DIR / "colon.png")
    
    # 4. Battery dot indicator (Type 8): 20x20
    # 5 frames: 0-20% (red), 21-40% (orange), 41-60% (yellow), 61-100% (white)
    bat_frames = []
    for bi in range(5):
        bcan = Image.new("RGB", (20, 20), (0, 0, 0))
        bdr = ImageDraw.Draw(bcan)
        col = (255, 255, 255) if bi >= 2 else ((255, 140, 40) if bi == 1 else (255, 60, 60))
        bdr.ellipse([(2, 2), (18, 18)], fill=col)
        bcan.save(ASSETS_DIR / f"battery_f{bi}.png")
        bat_frames.append(bcan)
    
    # 5. Preview (240x280)
    prev = bg.copy()
    pdr = ImageDraw.Draw(prev)
    # Draw 10:09
    pdr.text((22, 110), "10", font=fnt_time, fill=(255, 255, 255))
    pdr.ellipse([(116, 130), (124, 138)], fill=(255, 255, 255))
    pdr.ellipse([(116, 150), (124, 158)], fill=(255, 255, 255))
    pdr.text((130, 110), "09", font=fnt_time, fill=(255, 255, 255))
    pdr.ellipse([(110, 230), (130, 250)], fill=(255, 255, 255))
    prev.save(ASSETS_DIR / "preview.png")
    
    # Position:
    # Hour digits: pos_x = 20, pos_y = 110, width = 48, height = 68
    # Colon: pos_x = 110, pos_y = 110, width = 20, height = 68
    # Minute digits: pos_x = 126, pos_y = 110, width = 48, height = 68
    # Battery dot: pos_x = 110, pos_y = 230, width = 20, height = 20
    entries_meta = [
        {"type": 4, "w": dw, "h": dh, "x": 20, "y": 110, "frames": h_frames},
        {"type": 5, "w": dw, "h": dh, "x": 126, "y": 110, "frames": m_frames},
        {"type": 8, "w": 20, "h": 20, "x": 110, "y": 230, "frames": bat_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "frames": [bg]},
        {"type": 49, "w": 20, "h": dh, "x": 108, "y": 110, "frames": [colon_can]},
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
            type_id, w, current_addr, h, x, y, 0, len(frames), b'\x00'*7
        )
        entry_records.append(rec)
        pixel_bytes.extend(frames_pix)
        current_addr += len(frames_pix)
    
    body = b"".join(entry_records) + b"\x00\x00" + bytes(pixel_bytes)
    payload_size = len(body)
    crc = zlib.crc32(body)
    
    header = struct.pack('<4sIIHHBBB5s',
        b'\x00'*4, payload_size, crc, SCREEN_W, SCREEN_H, 1, 1, 255, bytes.fromhex('00ffffffff')
    )
    full_bin = header + body
    out_path = WATCHFACES_DIR / "Minimal_Digital.bin"
    out_path.write_bytes(full_bin)
    print(f"Generated {out_path} ({len(full_bin)} bytes, CRC=0x{crc:08x})")

if __name__ == "__main__":
    build_digital()
