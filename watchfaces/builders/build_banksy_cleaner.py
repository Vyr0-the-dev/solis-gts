#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Banksy Window Cleaner Custom Watchface Compiler (Depth Effect):
- Target: QCY Watch GTS (WA22GTSA), 240x280 RGB565.
- Background (Type 17): Pristine 240x280 mural with inpainted wall/window and razor-sharp mullions.
- Dynamic Hour (Type 4): 14 frames, 38x88 at (28, 16), rounded pill Bahnschrift cream (#FCEFD7).
- Dynamic Minute (Type 5): 14 frames, 38x88 at (126, 16), rounded pill Bahnschrift cream (#FCEFD7).
- Gallery Preview (Type 10): 240x280 composite preview showing 10:09 and 100% battery with depth effect.
- Dynamic Battery (Type 33): 14 frames, 11x22 at (104, 258), cream color.
- Percent Symbol (Type 34): 1 frame, 11x22 at (128, 258), cream color.
- Depth Overlay & Colon (Type 49): 1 frame, 96x115 at (28, 0). Contains painter's rope, head, arm,
  squeegee, and colon dots, with 0x0000 transparent colorkey elsewhere, creating hardware depth effect.
- Strict ascending entries: 4 < 5 < 10 < 17 < 33 < 34 < 49.
- Digital header tail: '00ffffffff'.
"""

import struct
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None
    np = None

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rle_codec import compress_watchface_bin

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_DIR = ROOT_DIR / "watchfaces" / "projects" / "BanksyCleaner"
ASSETS_DIR = PROJECT_DIR / "assets"
CUSTOM_DIR = ROOT_DIR / "watchfaces" / "custom" / "Banksy Cleaner"
SN_NO = 0x00F00001

SCREEN_W = 240
SCREEN_H = 280

# Source image from brain upload directory
SRC_IMG = Path(r"C:\Users\feaz\.gemini\antigravity-cli\brain\174ab2ba-808b-4db9-9829-aa5c2462cfec\.user_uploaded\uploaded_media_1794155528313.jpg")

# Colors
COLOR_CREAM = (252, 239, 215)  # #FCEFD7 Apple Watch cream/vanilla
COLOR_BLACK = (0, 0, 0)        # RGB565 0x0000 colorkey

# Widget Geometry
DIGIT_W = 38
DIGIT_H = 88
POS_Y_TIME = 16

POS_X_HOUR = 28        # 2 digits: 28..103 (width 76)
POS_X_MIN = 126        # 2 digits: 126..201 (width 76)

# Foreground Overlay (Type 49): covers painter rope, head, arm, squeegee, and colon
OV_X = 28
OV_Y = 0
OV_W = 96
OV_H = 115

# Battery Geometry at bottom (centered for up to 3 digits "100" + "%" = 44px on 240px)
BATT_W = 11
BATT_H = 22
POS_Y_BATT = 258
POS_X_BATT = 98        # 98..130 (3 digits: 98, 109, 120)
POS_X_PCT = 132        # 132..142 (%, zero overlap at 100%)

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

def prepare_background_and_overlay():
    """
    1. Loads cached pristine bg.png/overlay.png if OpenCV or original source photo is absent.
    2. Otherwise crops source image, inpaints static 10:09 and 100%, and builds Type 49 overlay.
    """
    cached_bg = ASSETS_DIR / "bg.png"
    cached_ov = ASSETS_DIR / "overlay.png"
    if cv2 is None or np is None or not SRC_IMG.exists():
        if cached_bg.exists() and cached_ov.exists():
            return Image.open(cached_bg).convert("RGB"), Image.open(cached_ov).convert("RGB")
        raise FileNotFoundError(
            f"Cannot build Banksy Cleaner: neither cached assets ({cached_bg}, {cached_ov}) "
            f"nor OpenCV + source image ({SRC_IMG}) are available."
        )
    bgr = cv2.imread(str(SRC_IMG))
    crop = bgr[32:534, 28:458]
    res_bgr = cv2.resize(crop, (SCREEN_W, SCREEN_H), interpolation=cv2.INTER_AREA)
    rgb = cv2.cvtColor(res_bgr, cv2.COLOR_BGR2RGB)

    r, g, b = rgb[:,:,0].astype(int), rgb[:,:,1].astype(int), rgb[:,:,2].astype(int)

    # Detect original cream digits
    is_cream = (r > 195) & (g > 175) & (b > 135) & (r - b > 12) & (r - b < 70) & (np.arange(SCREEN_H)[:, None] >= 14) & (np.arange(SCREEN_H)[:, None] <= 110)

    k = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
    dil = cv2.dilate(is_cream.astype(np.uint8), k, iterations=1)

    # Inpaint background with Navier-Stokes preserving graffiti color gradients
    inpaint_ns = cv2.inpaint(res_bgr, dil, inpaintRadius=2, flags=cv2.INPAINT_NS)

    # Re-stamp clean white mullions
    cv2.line(inpaint_ns, (157, 14), (157, 160), (200, 205, 200), 2)
    cv2.line(inpaint_ns, (108, 62), (194, 62), (195, 200, 195), 2)

    # Seamless wall clone for battery area
    inpaint_ns[264:280, 93:146] = res_bgr[248:264, 93:146]

    # Precise painter contour
    pts = [
        (60, 52), (64, 54), (68, 62), (68, 67),
        (64, 72), (70, 75), (82, 68), (96, 58),
        (105, 50), (110, 42), (115, 32), (122, 36), (120, 50), (110, 48),
        (104, 56), (92, 68), (82, 78), (72, 86), (68, 115),
        (31, 115), (31, 102), (36, 92), (40, 82), (42, 73), (38, 66), (43, 62), (45, 54), (55, 52)
    ]
    poly_mask = np.zeros((SCREEN_H, SCREEN_W), dtype=np.uint8)
    cv2.fillPoly(poly_mask, [np.array(pts, dtype=np.int32)], 255)

    painter_mask = (poly_mask == 255) & (~is_cream)
    for y in range(0, 53):
        painter_mask[y, 60:63] = True

    # Restore painter on background image to original razor-sharp texture
    inpaint_ns[painter_mask] = res_bgr[painter_mask]
    clean_bg = Image.fromarray(cv2.cvtColor(inpaint_ns, cv2.COLOR_BGR2RGB))

    # Type 49 overlay frame: (OV_W x OV_H) at (OV_X, OV_Y)
    overlay_arr = np.zeros((OV_H, OV_W, 3), dtype=np.uint8)
    sub_p = painter_mask[OV_Y:OV_Y+OV_H, OV_X:OV_X+OV_W]
    sub_rgb = rgb[OV_Y:OV_Y+OV_H, OV_X:OV_X+OV_W]
    overlay_arr[sub_p] = sub_rgb[sub_p]

    # Draw colon dots inside overlay
    ov_img = Image.fromarray(overlay_arr)
    ov_draw = ImageDraw.Draw(ov_img)
    dot_r = 3
    cx_rel = 110 - OV_X
    ov_draw.ellipse((cx_rel - dot_r, 44, cx_rel + dot_r, 50), fill=COLOR_CREAM)
    ov_draw.ellipse((cx_rel - dot_r, 72, cx_rel + dot_r, 78), fill=COLOR_CREAM)

    # Re-stamp squeegee and painter over colon dots for realistic wipe effect
    ov_arr_final = np.array(ov_img)
    ov_arr_final[sub_p] = sub_rgb[sub_p]
    overlay_frame = Image.fromarray(ov_arr_final)

    return clean_bg, overlay_frame

def generate_pill_digit_table(cell_w=38, cell_h=88):
    """
    Standard 14-frame UTE character table:
    0:'-', 1:'.', 2:'/', 3:'0', 4:'1', 5:'2', 6:'3', 7:'4', 8:'5', 9:'6', 10:'7', 11:'8', 12:'9', 13:':'
    Rendered with stadium-rounded pill contours matching Apple Watch SF Compact Rounded.
    """
    chars = ['-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':']
    frames = []

    fnt_2x = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 210)
    try:
        fnt_2x.set_variation_by_axes([550, 80])
    except Exception:
        pass

    tmp_w, tmp_h = cell_w * 2, cell_h * 2

    for ch in chars:
        tmp = Image.new("L", (tmp_w, tmp_h), 0)
        d = ImageDraw.Draw(tmp)

        bbox = fnt_2x.getbbox(ch)
        bw = max(1, bbox[2] - bbox[0])
        bh = max(1, bbox[3] - bbox[1])
        x_off = (tmp_w - bw) // 2 - bbox[0]
        y_off = (tmp_h - bh) // 2 - bbox[1]

        d.text((x_off, y_off), ch, font=fnt_2x, fill=255)

        if cv2 is not None and np is not None:
            arr = np.array(tmp)
            k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            dil = cv2.dilate(arr, k)
            blur = cv2.GaussianBlur(dil, (5, 5), 1.5)
            rounded = np.where(blur > 100, 255, 0).astype(np.uint8)
            smooth = cv2.GaussianBlur(rounded, (3, 3), 1.0)
            resized_img = Image.fromarray(
                cv2.resize(smooth, (cell_w, cell_h), interpolation=cv2.INTER_AREA), "L"
            )
        else:
            dil_img = tmp.filter(ImageFilter.MaxFilter(5))
            blur_img = dil_img.filter(ImageFilter.GaussianBlur(radius=1.5))
            rounded_img = blur_img.point(lambda p: 255 if p > 100 else 0)
            smooth_img = rounded_img.filter(ImageFilter.GaussianBlur(radius=1.0))
            resized_img = smooth_img.resize((cell_w, cell_h), Image.Resampling.BOX)

        alpha_bytes = resized_img.tobytes()
        rgb_buf = bytearray(cell_w * cell_h * 3)
        for i, a_u8 in enumerate(alpha_bytes):
            a = a_u8 / 255.0
            if a > 0.12:
                o = i * 3
                rgb_buf[o] = int(COLOR_CREAM[0] * a)
                rgb_buf[o + 1] = int(COLOR_CREAM[1] * a)
                rgb_buf[o + 2] = int(COLOR_CREAM[2] * a)

        frames.append(Image.frombytes("RGB", (cell_w, cell_h), bytes(rgb_buf)))

    return frames

def _render_outlined_batt_glyph(ch: str, cell_w: int, cell_h: int) -> Image.Image:
    """2x supersampled cream glyph with crisp dark stencil outline (high contrast on concrete wall)."""
    S = 2
    W2, H2 = cell_w * S, cell_h * S
    fnt = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 16 * S)
    try:
        fnt.set_variation_by_axes([600, 88])
    except Exception:
        pass
    tmp = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    bbox = fnt.getbbox(ch)
    bw = bbox[2] - bbox[0]
    bh = bbox[3] - bbox[1]
    x_off = (W2 - bw) // 2 - bbox[0]
    y_off = (H2 - bh) // 2 - bbox[1]
    # Crisp dark charcoal outline (non-zero RGB565 so never treated as colorkey)
    d.text((x_off, y_off), ch, font=fnt, fill=COLOR_CREAM + (255,), stroke_width=3, stroke_fill=(24, 22, 20, 255))
    sm = tmp.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
    raw = sm.tobytes()
    out = bytearray(cell_w * cell_h * 3)
    for i in range(0, len(raw), 4):
        r, g, b, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
        if a < 88:
            continue
        if (r >> 3) == 0 and (g >> 2) == 0 and (b >> 3) == 0:
            r, g, b = 24, 22, 20
        o = (i // 4) * 3
        out[o], out[o + 1], out[o + 2] = r, g, b
    return Image.frombytes("RGB", (cell_w, cell_h), bytes(out))


def generate_battery_digit_table(cell_w=11, cell_h=22):
    """14 frames for live battery percentage (Type 33)."""
    chars = ['-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':']
    return [_render_outlined_batt_glyph(ch, cell_w, cell_h) for ch in chars]

def build_banksy_cleaner():
    print("Building Banksy Window Cleaner (Depth Effect) Custom Watchface...")
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    CUSTOM_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Background (Type 17) & Overlay (Type 49)
    clean_bg, overlay_frame = prepare_background_and_overlay()
    clean_bg.save(ASSETS_DIR / "bg.png")
    overlay_frame.save(ASSETS_DIR / "overlay.png")

    # 2. Dynamic Hour (Type 4): 14 frames, 38x88
    hour_frames = generate_pill_digit_table(DIGIT_W, DIGIT_H)

    # 3. Dynamic Minute (Type 5): 14 frames, 38x88
    minute_frames = generate_pill_digit_table(DIGIT_W, DIGIT_H)

    # 4. Dynamic Battery (Type 33 + Type 34): 11x22 matching cream
    batt_frames = generate_battery_digit_table(BATT_W, BATT_H)

    # Percent symbol (Type 34): 1 frame with matching dark stencil outline
    pct_img = _render_outlined_batt_glyph("%", BATT_W, BATT_H)

    # 5. Composite Preview (Type 10): 240x280 showing 10:09 with 100% battery and painter depth
    prev = clean_bg.copy()
    # Paste digits: Hour 10 (idx 4, 3) at POS_X_HOUR (28, 66)
    prev.paste(hour_frames[4], (POS_X_HOUR, POS_Y_TIME), hour_frames[4].convert("L"))
    prev.paste(hour_frames[3], (POS_X_HOUR + DIGIT_W, POS_Y_TIME), hour_frames[3].convert("L"))
    # Paste digits: Minute 09 (idx 3, 12) at POS_X_MIN (126, 164)
    prev.paste(minute_frames[3], (POS_X_MIN, POS_Y_TIME), minute_frames[3].convert("L"))
    prev.paste(minute_frames[12], (POS_X_MIN + DIGIT_W, POS_Y_TIME), minute_frames[12].convert("L"))

    # Stamp Type 49 overlay over digits (simulating watch hardware 0x0000 colorkey)
    ov_r, ov_g, ov_b = overlay_frame.convert("RGB").split()
    ov_mask = ImageChops.lighter(ImageChops.lighter(ov_r, ov_g), ov_b).point(lambda p: 255 if p > 0 else 0)
    prev.paste(overlay_frame, (OV_X, OV_Y), ov_mask)

    # Battery 100% preview: 1 0 0 % (aligned to POS_X_BATT=98, POS_X_PCT=132, exact 0x0000 colorkey)
    def _ck_mask(im):
        r, g, b = im.convert("RGB").split()
        return ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda p: 255 if p > 0 else 0)
    prev.paste(batt_frames[4], (POS_X_BATT, POS_Y_BATT), _ck_mask(batt_frames[4]))
    prev.paste(batt_frames[3], (POS_X_BATT + BATT_W, POS_Y_BATT), _ck_mask(batt_frames[3]))
    prev.paste(batt_frames[3], (POS_X_BATT + 2 * BATT_W, POS_Y_BATT), _ck_mask(batt_frames[3]))
    prev.paste(pct_img, (POS_X_PCT, POS_Y_BATT), _ck_mask(pct_img))

    prev.save(ASSETS_DIR / "preview.png")

    # Entries in strict ascending order:
    # 4 (Hour) < 5 (Minute) < 10 (Preview) < 17 (Background) < 33 (Battery %) < 34 (% symbol) < 49 (Depth Overlay)
    entries_meta = [
        {"type": 4,  "w": DIGIT_W,  "h": DIGIT_H,  "x": POS_X_HOUR,  "y": POS_Y_TIME, "frames": hour_frames},
        {"type": 5,  "w": DIGIT_W,  "h": DIGIT_H,  "x": POS_X_MIN,   "y": POS_Y_TIME, "frames": minute_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,           "y": 0,          "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,           "y": 0,          "frames": [clean_bg]},
        {"type": 33, "w": BATT_W,   "h": BATT_H,   "x": POS_X_BATT,  "y": POS_Y_BATT, "frames": batt_frames},
        {"type": 34, "w": BATT_W,   "h": BATT_H,   "x": POS_X_PCT,   "y": POS_Y_BATT, "frames": [pct_img]},
        {"type": 49, "w": OV_W,     "h": OV_H,     "x": OV_X,        "y": OV_Y,       "frames": [overlay_frame]},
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

    custom_dest = CUSTOM_DIR / "Banksy_Cleaner.bin"
    custom_dest.write_bytes(rle_bin)
    prev.save(CUSTOM_DIR / "preview.png")
    saving = (1.0 - len(rle_bin) / len(raw_bin)) * 100.0
    print(f"Banksy Cleaner compiled: {custom_dest} ({len(raw_bin):,} B -> {len(rle_bin):,} B RLE, {saving:.1f}% smaller, sn_no=0x{SN_NO:08X}, CRC=0x{rle_crc:08x})")

if __name__ == "__main__":
    build_banksy_cleaner()
