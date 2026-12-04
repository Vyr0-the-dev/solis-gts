#!/usr/bin/env python3
"""
Pool Relax Ported Watchface Compiler (sn_no=0x00F00016):
- Reverse-engineered from JieLi/HelloWatch `Pool Relax.di` (410x502, comp=2/8 + raw hands)
  and ported faithfully to QCY Watch GTS (WA22GTSA / RH303LDV002985, 240x280 RGB565-BE RLE).
- Features preserved 1:1 from decoded `.di` artwork:
  * Type 17 (240x280 RLE): Edge-to-edge illustrated wavy blue pool & white ceramic pool rim.
  * Types 4/49/5 (RLE): Original semi-transparent digital HH:MM digits pre-blended over local
    pool-water blue so they retain the authentic translucent pool-floor look on 0x0000 colorkey.
  * Types 15/13 (RLE): Original bottom MON..SUN (reordered to QCY 14-slot SUN..SAT) + Day DD.
  * Types 1/2 (Pass 3 RAW): Real hardware-rotating Swimmer in yellow floatie (Hour hand, 64x80,
    pivot_y=71) and orbiting Yellow Rubber Duck (Minute hand, 26x106, pivot_y=101) around (120,140),
    with dark comic ink outlines preserved above RGB565 0x0000 colorkey.
- Strict ascending entries: 1 < 2 < 4 < 5 < 10 < 13 < 15 < 17 < 49.
"""

from __future__ import annotations

import sys
from pathlib import Path
from PIL import Image, ImageFilter

BUILDERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUILDERS_DIR.parents[1]
sys.path.insert(0, str(BUILDERS_DIR))
sys.path.insert(0, str(REPO_ROOT / "tools" / "re"))

from build_cartier_santos import composite_rotated_hand
from lunar_common import (
    SCREEN_H,
    SCREEN_W,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)
from unpack_jl_di import load_di

SN_NO = 0x00F00016
OUT_DIR = REPO_ROOT / "watchfaces" / "custom" / "Pool Relax"
CENTER_X = SCREEN_W // 2
CENTER_Y = SCREEN_H // 2

POOL_WATER_TOP = (136, 214, 255)
POOL_WATER_BOT = (118, 204, 252)


def resolve_di_path() -> Path:
    candidates = [
        REPO_ROOT / "watchfaces" / "reference" / "dials" / "Pool Relax.di",
        Path(r"C:\Users\feaz\Downloads\Pool Relax.di"),
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError("Pool Relax.di not found in reference/dials or Downloads")


def rgba_to_colorkey_hand(rgba: Image.Image, target_w: int, target_h: int, alpha_cut: int = 96) -> Image.Image:
    """Scale RGBA sprite to colorkey RGB, preserving black comic ink outlines cleanly."""
    down = rgba.resize((target_w, target_h), Image.Resampling.LANCZOS)
    out = Image.new("RGB", (target_w, target_h), (0, 0, 0))
    spx = down.load()
    opx = out.load()
    for y in range(target_h):
        for x in range(target_w):
            r, g, b, a = spx[x, y]
            if a >= alpha_cut:
                # Preserve dark comic outlines by clamping away from RGB565 0x0000
                if (r >> 3) == 0 and (g >> 2) == 0 and (b >> 3) == 0:
                    r, g, b = 8, 8, 8
                opx[x, y] = (r, g, b)
    return out


def rgba_matted_colorkey(
    rgba: Image.Image,
    target_w: int,
    target_h: int,
    matte_bg: tuple[int, int, int],
    alpha_cut: int = 32,
) -> Image.Image:
    """Blend semi-transparent glyph over local matte_bg so translucent pool digits stay natural."""
    down = rgba.resize((target_w, target_h), Image.Resampling.LANCZOS)
    out = Image.new("RGB", (target_w, target_h), (0, 0, 0))
    spx = down.load()
    opx = out.load()
    br, bg, bb = matte_bg
    for y in range(target_h):
        for x in range(target_w):
            r, g, b, a = spx[x, y]
            if a >= alpha_cut:
                t = a / 255.0
                rr = int(round(br + (r - br) * t))
                gg = int(round(bg + (g - bg) * t))
                bb_c = int(round(bb + (b - bb) * t))
                if (rr >> 3) == 0 and (gg >> 2) == 0 and (bb_c >> 3) == 0:
                    bb_c = 8
                opx[x, y] = (rr, gg, bb_c)
    return out


def build_digit_14_from_di(
    digits_0_to_9: list[Image.Image],
    target_w: int,
    target_h: int,
    matte_bg: tuple[int, int, int],
    fallback_fg: tuple[int, int, int],
    alpha_cut: int = 32,
) -> list[Image.Image]:
    """Pack decoded 0..9 images into QCY's mandatory 14-slot table (- . / 0..9 :)."""
    font_sz = max(10, int(target_h * 0.72))
    dash = render_colorkey_text_frame("-", target_w, target_h, "arialbd.ttf", font_sz, fallback_fg, matte_bg)
    dot = render_colorkey_text_frame(".", target_w, target_h, "arialbd.ttf", font_sz, fallback_fg, matte_bg)
    slash = render_colorkey_text_frame("/", target_w, target_h, "arialbd.ttf", font_sz, fallback_fg, matte_bg)
    colon = render_colorkey_text_frame(":", target_w, target_h, "arialbd.ttf", font_sz, fallback_fg, matte_bg)
    converted = [rgba_matted_colorkey(im, target_w, target_h, matte_bg, alpha_cut=alpha_cut) for im in digits_0_to_9]
    return [dash, dot, slash, *converted, colon]


def rgba_outlined_colorkey(
    rgba: Image.Image,
    target_w: int,
    target_h: int,
    fill_rgb: tuple[int, int, int] = (255, 255, 255),
    outline_rgb: tuple[int, int, int] = (16, 42, 74),
    matte_bg: tuple[int, int, int] = POOL_WATER_TOP,
    outline_px: int = 2,
    alpha_cut: int = 36,
) -> Image.Image:
    """Turn a low-contrast translucent glyph into a crisp comic-ink outlined white glyph matching the pool artwork."""
    # Upsample 2x before dilation so the dark navy outline stays razor smooth at 240x280
    ss = 2
    sw, sh = target_w * ss, target_h * ss
    # Add inner margin inside cell so dilated outline never clips at edges
    pad = outline_px * ss
    iw, ih = max(4, sw - pad * 2), max(4, sh - pad * 2)
    src_scaled = rgba.convert("RGBA").resize((iw, ih), Image.Resampling.LANCZOS)
    alpha_raw = src_scaled.split()[3]
    # Boost semi-transparent pool digits to solid core mask
    core = alpha_raw.point(lambda a: 255 if a >= alpha_cut else 0)
    mask_full = Image.new("L", (sw, sh), 0)
    mask_full.paste(core, (pad, pad))

    ksize = max(3, (outline_px * ss) * 2 + 1)
    dilated = mask_full.filter(ImageFilter.MaxFilter(ksize))

    comp = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    outline_layer = Image.new("RGBA", (sw, sh), (*outline_rgb, 255))
    fill_layer = Image.new("RGBA", (sw, sh), (*fill_rgb, 255))
    comp.paste(outline_layer, (0, 0), dilated)
    comp.paste(fill_layer, (0, 0), mask_full)
    return rgba_matted_colorkey(comp, target_w, target_h, matte_bg, alpha_cut=48)


def build_digit_14_outlined(
    digits_0_to_9: list[Image.Image],
    target_w: int,
    target_h: int,
    matte_bg: tuple[int, int, int],
    outline_px: int = 2,
    alpha_cut: int = 32,
) -> list[Image.Image]:
    """Pack decoded 0..9 images as crisp high-contrast outlined white glyphs."""
    font_sz = max(10, int(target_h * 0.72))
    dash = render_colorkey_text_frame("-", target_w, target_h, "arialbd.ttf", font_sz, (255, 255, 255), matte_bg)
    dot = render_colorkey_text_frame(".", target_w, target_h, "arialbd.ttf", font_sz, (255, 255, 255), matte_bg)
    slash = render_colorkey_text_frame("/", target_w, target_h, "arialbd.ttf", font_sz, (255, 255, 255), matte_bg)
    colon = render_colorkey_text_frame(":", target_w, target_h, "arialbd.ttf", font_sz, (255, 255, 255), matte_bg)
    converted = [
        rgba_outlined_colorkey(im, target_w, target_h, matte_bg=matte_bg, outline_px=outline_px, alpha_cut=alpha_cut)
        for im in digits_0_to_9
    ]
    return [dash, dot, slash, *converted, colon]


def build_pool_relax() -> Path:
    di_path = resolve_di_path()
    wf = load_di(di_path)
    print(f"Building Pool Relax from {di_path.name} ({wf.canvas_w}x{wf.canvas_h}) -> 240x280 QCY GTS...")

    # 1. Background (Type 17): full edge-to-edge pool with ceramic rim
    bg_raw = wf.get_frames(wf.records[0])[0].convert("RGB")
    bg = bg_raw.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # 2. High-Contrast Comic-Outlined Digital Time (Types 4, 49, 5)
    # Crisp pure white fill + deep pool-navy (#102A4A) outline matches the swimmer/duck ink style
    TIME_W, TIME_H = 34, 46
    COLON_W = 20
    rec_hh = wf.find_record(50)
    time_frames = build_digit_14_outlined(
        wf.get_frames(rec_hh),
        TIME_W,
        TIME_H,
        POOL_WATER_TOP,
        outline_px=2,
        alpha_cut=26,
    )
    # Crop original colon tightly, center inside 20x46, and apply identical navy ink outline
    colon_src = wf.get_frames(wf.find_record(1, index=2))[0]
    cbbox = colon_src.getbbox()
    colon_crop = colon_src.crop((cbbox[0], 0, cbbox[2], colon_src.height)) if cbbox else colon_src
    cw_scaled = max(6, int(round(colon_crop.width * (TIME_H / colon_crop.height))))
    colon_canvas = Image.new("RGBA", (COLON_W, TIME_H), (0, 0, 0, 0))
    colon_scaled = colon_crop.resize((min(COLON_W - 4, cw_scaled), TIME_H - 4), Image.Resampling.LANCZOS)
    colon_canvas.alpha_composite(colon_scaled, ((COLON_W - colon_scaled.width) // 2, 2))
    colon_frame = rgba_outlined_colorkey(colon_canvas, COLON_W, TIME_H, matte_bg=POOL_WATER_TOP, outline_px=2, alpha_cut=26)

    X_HH, X_COLON, X_MM, Y_TIME = 42, 110, 130, 54

    # 3. Bottom Weekday (Type 15: 14 frames SUN..SAT x2) & Day (Type 13: 14 frames)
    # Crisp white fill + 2px deep navy ink outline for high readability over light pool tiles
    WEEK_W, WEEK_H = 46, 17
    DAY_W, DAY_H = 14, 17
    di_week = wf.get_frames(wf.find_record(100))
    reordered_week = [di_week[6], di_week[0], di_week[1], di_week[2], di_week[3], di_week[4], di_week[5]] * 2
    week_frames = [
        rgba_outlined_colorkey(im, WEEK_W, WEEK_H, matte_bg=POOL_WATER_BOT, outline_px=2, alpha_cut=48)
        for im in reordered_week
    ]
    day_frames = build_digit_14_outlined(
        wf.get_frames(wf.find_record(53)),
        DAY_W,
        DAY_H,
        POOL_WATER_BOT,
        outline_px=2,
        alpha_cut=48,
    )
    X_WEEK, X_DAY, Y_DATE = 80, 132, 248

    # 4. Rotating Swimmer (Type 1, Hour hand) & Orbiting Duck (Type 2, Minute hand)
    # Uniform scale = 280 / 502 = 0.55777 so floatie & duck stay perfectly circular!
    scale_u = SCREEN_H / wf.canvas_h

    rec_swimmer = wf.find_record(54)
    swimmer_src = wf.get_frames(rec_swimmer)[0]
    sw_piv_x = rec_swimmer.param & 0xFFFF
    sw_piv_y = (rec_swimmer.param >> 16) & 0xFFFF
    # Center pivot horizontally on exact w//2
    sw_half = max(sw_piv_x, swimmer_src.width - sw_piv_x)
    sw_centered = Image.new("RGBA", (sw_half * 2, swimmer_src.height), (0, 0, 0, 0))
    sw_centered.alpha_composite(swimmer_src, (sw_half - sw_piv_x, 0))
    h_w = (int(round(sw_centered.width * scale_u)) // 2) * 2
    h_h = int(round(sw_centered.height * scale_u))
    h_pivot = int(round(sw_piv_y * scale_u))
    hour_hand = rgba_to_colorkey_hand(sw_centered, h_w, h_h, alpha_cut=100)

    rec_duck = wf.find_record(55)
    duck_src = wf.get_frames(rec_duck)[0]
    dk_piv_x = rec_duck.param & 0xFFFF
    dk_piv_y = (rec_duck.param >> 16) & 0xFFFF
    dk_half = max(dk_piv_x, duck_src.width - dk_piv_x)
    dk_centered = Image.new("RGBA", (dk_half * 2, duck_src.height), (0, 0, 0, 0))
    dk_centered.alpha_composite(duck_src, (dk_half - dk_piv_x, 0))
    m_w = (int(round(dk_centered.width * scale_u)) // 2) * 2
    m_h = int(round(dk_centered.height * scale_u))
    m_pivot = int(round(dk_piv_y * scale_u))
    min_hand = rgba_to_colorkey_hand(dk_centered, m_w, m_h, alpha_cut=100)

    # 5. Hardware-faithful Type 10 Preview (10:08, MON 25 — digital & analog hands synced!)
    prev = bg.copy()
    prev = paste_colorkey(prev, time_frames[4], (X_HH, Y_TIME))           # 1
    prev = paste_colorkey(prev, time_frames[3], (X_HH + TIME_W, Y_TIME))  # 0
    prev = paste_colorkey(prev, colon_frame, (X_COLON, Y_TIME))           # :
    prev = paste_colorkey(prev, time_frames[3], (X_MM, Y_TIME))           # 0
    prev = paste_colorkey(prev, time_frames[11], (X_MM + TIME_W, Y_TIME)) # 8
    prev = paste_colorkey(prev, week_frames[8], (X_WEEK, Y_DATE))         # MON
    prev = paste_colorkey(prev, day_frames[5], (X_DAY, Y_DATE))           # 2
    prev = paste_colorkey(prev, day_frames[8], (X_DAY + DAY_W, Y_DATE))   # 5
    # Pass 3 hands: 10:08 -> Hour = 304 deg, Minute = 48 deg
    prev = composite_rotated_hand(prev, hour_hand, h_pivot, 304.0)
    prev = composite_rotated_hand(prev, min_hand, m_pivot, 48.0)

    # 6. Strictly ascending entry table: 1 < 2 < 4 < 5 < 10 < 13 < 15 < 17 < 49
    entries_meta = [
        {"type": 1,  "w": h_w,      "h": h_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": h_pivot, "frames": [hour_hand]},
        {"type": 2,  "w": m_w,      "h": m_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": m_pivot, "frames": [min_hand]},
        {"type": 4,  "w": TIME_W,   "h": TIME_H,   "x": X_HH,     "y": Y_TIME,   "anim_time": 0,     "frames": time_frames},
        {"type": 5,  "w": TIME_W,   "h": TIME_H,   "x": X_MM,     "y": Y_TIME,   "anim_time": 0,     "frames": time_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,        "y": 0,        "anim_time": 0,     "frames": [prev]},
        {"type": 13, "w": DAY_W,    "h": DAY_H,    "x": X_DAY,    "y": Y_DATE,   "anim_time": 0,     "frames": day_frames},
        {"type": 15, "w": WEEK_W,   "h": WEEK_H,   "x": X_WEEK,   "y": Y_DATE,   "anim_time": 0,     "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,        "y": 0,        "anim_time": 0,     "frames": [bg]},
        {"type": 49, "w": COLON_W,  "h": TIME_H,   "x": X_COLON,  "y": Y_TIME,   "anim_time": 0,     "frames": [colon_frame]},
    ]

    out_bin = OUT_DIR / "Pool_Relax.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, OUT_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_pool_relax()
