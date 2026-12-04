#!/usr/bin/env python3
"""SOLIS AI Curated v2 — 8 Original Store-Inspired QCY Watch GTS Watchfaces (Staging Showcase).

Crafted from the aesthetic DNA of feaz's 203-watchface store with ZERO duplicates:
  1. OP-1 Field Synth        — Teenage Engineering brushed aluminum + 4 encoders + live OLED synth HUD
  2. Solari Udine Split-Flap — 4x supersampled Italian mechanical split-flap departure clock (Types 57..60)
  3. Torii Mist Depth        — Ukiyo-e twilight Torii gate with REAL Type 49 hardware depth occlusion
  4. Bauhaus Zurich 68       — Archival bone-ivory Swiss modernist geometric poster + asymmetric type
  5. Gibeon Meteorite Dress  — Etched Widmanstatten meteorite dial + 4x faceted rose-gold Dauphine hands
  6. Dot-Matrix Pocket 89    — Vintage olive-pea reflective LCD handheld bezel + glowing red battery LED
  7. Cyber Bento HUD         — Pure #000000 AMOLED acid-lime & dark-graphite daily-driver bento grid
  8. Midnight Owl OLED       — High-contrast symmetrical geometric white barn owl & amber eyes on pure black

Compiles all 8 to REAL hardware-verified QCY Watch GTS RLE .bin files (<= 850 KB) inside:
    research/ai_curated_v2/
and renders a crisp 1:1 4x2 showcase sheet (`showcase_ai_8.jpg`) for user review BEFORE app integration.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(r"C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS")
BUILDERS = ROOT / "watchfaces" / "builders"
sys.path.insert(0, str(BUILDERS))

from build_batch_v2_62 import (
    BLACK,
    CX,
    CY,
    DAYS_7,
    DIGITS_14,
    WHITE,
    load_font,
    make_en_weekdays_14,
    make_hand_entry,
    render_preview_from_entries,
    sample_matte,
)
from lunar_common import (
    SCREEN_H,
    SCREEN_W,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

ART_DIR = Path(r"C:\Users\feaz\.gemini\antigravity\brain\dabedd47-e3a1-4151-94a6-09a08b7068b4")
OUT_DIR = ROOT / "research" / "ai_curated_v2"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def make_text_digits_14(
    tw: int,
    th: int,
    fg: tuple[int, int, int],
    bg: Image.Image,
    x: int,
    y: int,
    font_name: str,
    fs: int,
    axes: list[int] | None = None,
    matte_override: tuple[int, int, int] | None = None,
) -> list[Image.Image]:
    matte = matte_override if matte_override is not None else sample_matte(bg, x, y, tw * 2, th)
    return [render_colorkey_text_frame(ch, tw, th, font_name, fs, fg, matte, axes=axes) for ch in DIGITS_14]


def _win_font(name: str, size: int, axes: list[int] | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(Path(r"C:\Windows\Fonts") / name), size)
    if axes:
        try:
            f.set_variation_by_axes(axes)
        except Exception:
            pass
    return f


def _draw_heart(dr: ImageDraw.ImageDraw, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    dr.ellipse([cx - r, cy - r, cx, cy], fill=col)
    dr.ellipse([cx, cy - r, cx + r, cy], fill=col)
    dr.polygon([(cx - r, cy - r // 3), (cx + r, cy - r // 3), (cx, cy + int(r * 1.15))], fill=col)


# ---------------------------------------------------------------------------
# 1. OP-1 FIELD SYNTH — Teenage Engineering Hardware + Live OLED Telemetry
# ---------------------------------------------------------------------------
def build_01_op1_field() -> tuple[Image.Image, list[dict[str, Any]]]:
    bg = ImageOps.fit(
        Image.open(ART_DIR / "op1_faceplate_portrait_1796406480075.jpg").convert("RGB"),
        (SCREEN_W, SCREEN_H),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.52),
    )
    # Clean pure-black OLED interior (x=32..208, y=62..180) so AMOLED contrast pops
    dr = ImageDraw.Draw(bg)
    dr.rounded_rectangle([32, 62, 208, 180], radius=10, fill=(4, 5, 7))
    # Subtle synth oscilloscope hairline divider inside OLED
    dr.line([(40, 90), (200, 90)], fill=(26, 30, 38), width=1)
    dr.line([(40, 150), (200, 150)], fill=(26, 30, 38), width=1)
    # Tiny crisp synth waveform icon at bottom-center of OLED
    pts = [(108, 165), (112, 165), (115, 158), (119, 172), (123, 160), (127, 169), (130, 165), (134, 165)]
    dr.line(pts, fill=(76, 168, 255), width=1)

    oled_bg = (4, 5, 7)
    # Colon & tiny label dots matching the 4 TE knob colors (blue, ochre, white, orange)
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 10, 44, "consolab.ttf", 36, (255, 108, 32), oled_bg), (95, 98))
    dr = ImageDraw.Draw(bg)
    dr.ellipse([42, 162, 47, 167], fill=(235, 178, 52))   # ochre BPM dot
    dr.ellipse([142, 162, 147, 167], fill=(76, 168, 255)) # blue STEPS dot

    # Live 6-stage Type 32 TE multicolor LED synth battery meter (top-right inside OLED)
    te_cols = [(76, 168, 255), (76, 168, 255), (235, 178, 52), (218, 222, 228), (255, 108, 32)]
    bat_frames: list[Image.Image] = []
    for st in range(6):
        bf = Image.new("RGB", (54, 14), oled_bg)
        bdr = ImageDraw.Draw(bf)
        for bi in range(5):
            col = te_cols[bi] if bi < st else (28, 32, 40)
            bdr.rounded_rectangle([bi * 11 + 1, 2, bi * 11 + 8, 12], radius=2, fill=col)
        bat_frames.append(bf)

    entries = [
        {"type_id": 15, "x": 40,  "y": 70,  "frames": make_en_weekdays_14(34, 15, (76, 168, 255), bg, 40, 70, "consolab.ttf", 13)},
        {"type_id": 13, "x": 78,  "y": 70,  "frames": make_text_digits_14(10, 15, (232, 236, 242), bg, 78, 70, "consolab.ttf", 13, matte_override=oled_bg)},
        {"type_id": 32, "x": 146, "y": 70,  "frames": bat_frames},
        {"type_id": 4,  "x": 41,  "y": 98,  "frames": make_text_digits_14(27, 44, (246, 248, 252), bg, 41, 98, "bahnschrift.ttf", 40, axes=[700, 92], matte_override=oled_bg)},
        {"type_id": 5,  "x": 106, "y": 98,  "frames": make_text_digits_14(27, 44, (246, 248, 252), bg, 106, 98, "bahnschrift.ttf", 40, axes=[700, 92], matte_override=oled_bg)},
        {"type_id": 6,  "x": 166, "y": 116, "frames": make_text_digits_14(16, 24, (255, 108, 32), bg, 166, 116, "consolab.ttf", 21, matte_override=oled_bg)},
        {"type_id": 19, "x": 52,  "y": 157, "frames": make_text_digits_14(10, 15, (235, 178, 52), bg, 52, 157, "consolab.ttf", 13, matte_override=oled_bg)},
        {"type_id": 25, "x": 151, "y": 157, "frames": make_text_digits_14(10, 15, (218, 224, 232), bg, 151, 157, "consolab.ttf", 13, matte_override=oled_bg)},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 2. SOLARI UDINE SPLIT-FLAP — 4x Supersampled Italian Mechanical Flip-Clock
# ---------------------------------------------------------------------------
def build_02_solari_flap() -> tuple[Image.Image, list[dict[str, Any]]]:
    S = 4
    W, H = SCREEN_W * S, SCREEN_H * S
    # Brushed dark anodized gunmetal housing with subtle horizontal micro-grain
    rng = np.random.default_rng(42)
    base = np.zeros((H, W, 3), dtype=np.float32)
    y_grad = np.linspace(26, 14, H)[:, None]
    grain = rng.normal(0, 1.4, (H, 1))
    for c, off in enumerate((0, 2, 5)):
        base[:, :, c] = np.clip(y_grad + off + grain, 8, 40)
    bg_hi = Image.fromarray(base.astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(bg_hi)

    # Subtle outer chamfer frame & 4 recessed micro corner screws
    dr.rounded_rectangle([6 * S, 6 * S, (SCREEN_W - 6) * S, (SCREEN_H - 6) * S], radius=16 * S, outline=(46, 50, 58), width=2)
    for sx_p, sy_p in [(16, 16), (224, 16), (16, 264), (224, 264)]:
        dr.ellipse([(sx_p - 4) * S, (sy_p - 4) * S, (sx_p + 4) * S, (sy_p + 4) * S], fill=(10, 12, 15), outline=(58, 62, 72), width=2)
        dr.line([(sx_p - 2) * S, sy_p * S, (sx_p + 2) * S, sy_p * S], fill=(42, 46, 54), width=2)

    # Top header mini-flaps housing (crimson THU flap + dark 08 flap + Solari amber badge)
    dr.rounded_rectangle([26 * S, 16 * S, 96 * S, 38 * S], radius=4 * S, fill=(184, 38, 32), outline=(10, 10, 12), width=3)
    dr.line([26 * S, 27 * S, 96 * S, 27 * S], fill=(95, 18, 16), width=3)
    dr.rounded_rectangle([104 * S, 16 * S, 152 * S, 38 * S], radius=4 * S, fill=(32, 35, 42), outline=(10, 10, 12), width=3)
    dr.line([104 * S, 27 * S, 152 * S, 27 * S], fill=(10, 12, 15), width=3)
    # Amber "UDINE" departure dot + tiny tag right-aligned
    dr.ellipse([168 * S, 24 * S, 174 * S, 30 * S], fill=(248, 176, 36))
    f_hdr = _win_font("bahnschrift.ttf", 10 * S, axes=[700, 95])
    dr.text((180 * S, 21 * S), "SOLARI", font=f_hdr, fill=(154, 160, 172))

    # Recessed bays for the 4 mechanical split-flaps (2x2)
    flaps = [(20, 48), (124, 48), (20, 144), (124, 144)]
    fw, fh = 96, 88
    for fx, fy in flaps:
        dr.rounded_rectangle([(fx - 3) * S, (fy - 3) * S, (fx + fw + 3) * S, (fy + fh + 3) * S], radius=9 * S, fill=(6, 7, 9), outline=(44, 48, 56), width=2)

    # Bottom status bar divider
    dr.line([22 * S, 242 * S, 218 * S, 242 * S], fill=(38, 42, 50), width=2)
    f_lbl = _win_font("consolab.ttf", 9 * S)
    dr.text((130 * S, 252 * S), "STP", font=f_lbl, fill=(120, 126, 138))

    bg = bg_hi.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # Build 10 realistic 4x-supersampled split-flap digit tiles (opaque full mechanical flap!)
    flap_digits: list[Image.Image] = []
    f_big = _win_font("bahnschrift.ttf", 72 * S, axes=[700, 82])
    for d in range(10):
        tile_hi = Image.new("RGB", (fw * S, fh * S), (8, 9, 12))
        tdr = ImageDraw.Draw(tile_hi)
        # Upper flap slightly brighter matte charcoal, lower flap slightly deeper charcoal
        tdr.rounded_rectangle([0, 0, fw * S - 1, (fh // 2 - 1) * S], radius=7 * S, fill=(36, 39, 46), outline=(56, 60, 70), width=2)
        tdr.rounded_rectangle([0, (fh // 2 + 1) * S, fw * S - 1, fh * S - 1], radius=7 * S, fill=(28, 30, 36), outline=(48, 52, 60), width=2)
        # Crisp warm-ivory numeral centered across both halves
        ch = str(d)
        bb = tdr.textbbox((0, 0), ch, font=f_big)
        tw_c, th_c = bb[2] - bb[0], bb[3] - bb[1]
        tx = (fw * S - tw_c) // 2 - bb[0]
        ty = (fh * S - th_c) // 2 - bb[1]
        tdr.text((tx, ty), ch, font=f_big, fill=(246, 241, 228))
        # Physical mechanical split line across the exact center + metallic side hinges
        mid_y = (fh * S) // 2
        tdr.rectangle([0, mid_y - 3, fw * S, mid_y + 3], fill=(8, 9, 12))
        tdr.line([0, mid_y + 4, fw * S, mid_y + 4], fill=(48, 52, 62), width=2)
        tdr.rectangle([0, mid_y - 10, 6 * S, mid_y + 10], fill=(92, 98, 110))
        tdr.rectangle([(fw - 6) * S, mid_y - 10, fw * S, mid_y + 10], fill=(92, 98, 110))
        flap_digits.append(tile_hi.resize((fw, fh), Image.Resampling.LANCZOS))

    # Live 6-stage amber mechanical flip-segment battery bar (bottom-left)
    bat_frames: list[Image.Image] = []
    for st in range(6):
        bf = bg.crop((24, 248, 108, 266)).copy()
        bdr = ImageDraw.Draw(bf)
        for bi in range(5):
            col = (248, 176, 36) if bi < st else (34, 37, 44)
            bdr.rounded_rectangle([bi * 16 + 1, 2, bi * 16 + 13, 15], radius=2, fill=col)
            bdr.line([bi * 16 + 1, 8, bi * 16 + 13, 8], fill=(16, 18, 22), width=1)
        bat_frames.append(bf)

    entries = [
        {"type_id": 15, "x": 38,  "y": 19,  "frames": make_en_weekdays_14(46, 16, (252, 246, 238), bg, 38, 19, "bahnschrift.ttf", 15)},
        {"type_id": 13, "x": 115, "y": 19,  "frames": make_text_digits_14(13, 16, (246, 241, 228), bg, 115, 19, "bahnschrift.ttf", 15, axes=[700, 90])},
        {"type_id": 57, "x": 20,  "y": 48,  "frames": flap_digits},
        {"type_id": 58, "x": 124, "y": 48,  "frames": flap_digits},
        {"type_id": 59, "x": 20,  "y": 144, "frames": flap_digits},
        {"type_id": 60, "x": 124, "y": 144, "frames": flap_digits},
        {"type_id": 32, "x": 24,  "y": 248, "frames": bat_frames},
        {"type_id": 25, "x": 156, "y": 249, "frames": make_text_digits_14(11, 15, (230, 234, 242), bg, 156, 249, "consolab.ttf", 13)},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 3. TORII MIST DEPTH — Real Hardware Type 49 Depth Occlusion behind Torii Gate
# ---------------------------------------------------------------------------
def build_03_torii_depth() -> tuple[Image.Image, list[dict[str, Any]]]:
    bg = ImageOps.fit(
        Image.open(ART_DIR / "torii_ukiyoe_watchface_1796406611307.jpg").convert("RGB"),
        (SCREEN_W, SCREEN_H),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.48),
    )
    arr = np.array(bg)
    # Build pixel-accurate Type 49 depth foreground mask of the Torii kasagi roof + vermilion beams!
    # In the region x=52..188, y=150..215, the Torii consists of:
    #  - dark charcoal kasagi curved roof (lum < 48 in y=150..176, x=52..188)
    #  - vivid vermilion beams/pillars (R > 130 and R - B > 55 in y=158..215)
    fg_y0, fg_y1 = 152, 206
    fg_x0, fg_x1 = 50, 190
    patch = arr[fg_y0:fg_y1, fg_x0:fg_x1].copy()
    lum = patch.mean(axis=2)
    is_red = (patch[:, :, 0] > 120) & ((patch[:, :, 0].astype(int) - patch[:, :, 2].astype(int)) > 48)
    # Kasagi roof: dark silhouette strictly above/around the red top beam
    yy = np.arange(fg_y0, fg_y1)[:, None]
    is_kasagi = (yy <= 174) & (lum < 52)
    mask = is_red | is_kasagi
    # Clean transparent black key (RGB 0,0,0) outside the Torii silhouette; lift any dark kasagi pixels to >= (8,8,10) so RGB565 != 0x0000!
    fg_tile = np.zeros_like(patch)
    fg_tile[mask] = np.maximum(patch[mask], np.array([10, 12, 16], dtype=np.uint8))
    depth_img = Image.fromarray(fg_tile, "RGB")

    # Warm moon-cream editorial time centered so bottom ~22% plunges dramatically BEHIND the Torii kasagi roof (Type 49!)
    moon_cream = (248, 240, 222)
    sky_matte = sample_matte(bg, 40, 114, 160, 50)
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 16, 82, "georgiab.ttf", 68, moon_cream, sky_matte), (112, 114))
    bg = paste_colorkey(bg, render_colorkey_text_frame("%", 9, 14, "bahnschrift.ttf", 12, (205, 212, 224), sample_matte(bg, 196, 48, 12, 14)), (199, 48))

    entries = [
        {"type_id": 15, "x": 140, "y": 28,  "frames": make_en_weekdays_14(38, 16, moon_cream, bg, 140, 28, "bahnschrift.ttf", 14)},
        {"type_id": 13, "x": 182, "y": 28,  "frames": make_text_digits_14(12, 16, (242, 108, 86), bg, 182, 28, "bahnschrift.ttf", 14, axes=[700, 95])},
        {"type_id": 33, "x": 176, "y": 48,  "frames": make_text_digits_14(11, 14, (205, 212, 224), bg, 176, 48, "bahnschrift.ttf", 13, axes=[500, 95])},
        {"type_id": 4,  "x": 16,  "y": 114, "frames": make_text_digits_14(48, 84, moon_cream, bg, 16, 114, "georgiab.ttf", 74, matte_override=sky_matte)},
        {"type_id": 5,  "x": 128, "y": 114, "frames": make_text_digits_14(48, 84, moon_cream, bg, 128, 114, "georgiab.ttf", 74, matte_override=sky_matte)},
        # Type 49 MUST be rendered above time by QCY GTS firmware!
        {"type_id": 49, "x": fg_x0, "y": fg_y0, "frames": [depth_img]},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 4. BAUHAUS ZURICH 68 — Archival Swiss Modernist Poster Composition
# ---------------------------------------------------------------------------
def build_04_bauhaus_zurich() -> tuple[Image.Image, list[dict[str, Any]]]:
    S = 4
    W, H = SCREEN_W * S, SCREEN_H * S
    paper = (242, 236, 224)
    ink = (22, 24, 28)
    cobalt = (26, 78, 168)
    vermilion = (226, 62, 42)
    ochre = (232, 168, 36)

    # Subtle archival paper grain
    rng = np.random.default_rng(68)
    arr = np.full((H, W, 3), paper, dtype=np.float32) + rng.normal(0, 1.5, (H, W, 3))
    bg_hi = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(bg_hi)

    # Iconic Bauhaus geometric fields (zero clutter, asymmetric grid balance)
    # Top-right cobalt quarter-circle arc
    dr.pieslice([138 * S, -52 * S, 292 * S, 102 * S], start=90, end=180, fill=cobalt)
    # Mid-left signal vermilion circle behind/beside MM
    dr.ellipse([18 * S, 128 * S, 78 * S, 188 * S], fill=vermilion)
    # Vertical ochre accent bar on right margin
    dr.rectangle([212 * S, 114 * S, 224 * S, 206 * S], fill=ochre)
    # Crisp Swiss architectural hairline grid rules
    dr.line([16 * S, 110 * S, 224 * S, 110 * S], fill=ink, width=2 * S)
    dr.line([16 * S, 218 * S, 224 * S, 218 * S], fill=ink, width=2 * S)
    dr.line([112 * S, 218 * S, 112 * S, 266 * S], fill=ink, width=2 * S)

    # Subtle Swiss micro-typography metadata
    f_micro = _win_font("bahnschrift.ttf", 9 * S, axes=[700, 95])
    dr.text((16 * S, 12 * S), "ZURICH · 68", font=f_micro, fill=(92, 88, 82))
    dr.text((122 * S, 224 * S), "STEPS", font=f_micro, fill=(92, 88, 82))

    bg = bg_hi.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    bg = paste_colorkey(bg, render_colorkey_text_frame("/", 8, 16, "bahnschrift.ttf", 14, vermilion, paper, axes=[700, 95]), (54, 246))

    # Live 6-stage Bauhaus primary-color battery bar (bottom-right)
    b_cols = [vermilion, vermilion, ochre, ochre, cobalt]
    bat_frames: list[Image.Image] = []
    for st in range(6):
        bf = Image.new("RGB", (98, 10), paper)
        bdr = ImageDraw.Draw(bf)
        for bi in range(5):
            col = b_cols[bi] if bi < st else (210, 204, 192)
            bdr.rectangle([bi * 20, 1, bi * 20 + 16, 9], fill=col)
        bat_frames.append(bf)

    entries = [
        # Asymmetric monumental Bauhaus stacked numerals
        {"type_id": 4,  "x": 16,  "y": 24,  "frames": make_text_digits_14(52, 82, ink, bg, 16, 24, "bahnschrift.ttf", 76, axes=[700, 88], matte_override=paper)},
        {"type_id": 5,  "x": 92,  "y": 118, "frames": make_text_digits_14(56, 90, ink, bg, 92, 118, "bahnschrift.ttf", 84, axes=[700, 88], matte_override=paper)},
        # Bottom-left Swiss date stack
        {"type_id": 15, "x": 16,  "y": 224, "frames": make_en_weekdays_14(42, 17, ink, bg, 16, 224, "bahnschrift.ttf", 16)},
        {"type_id": 13, "x": 16,  "y": 246, "frames": make_text_digits_14(14, 18, ink, bg, 16, 246, "bahnschrift.ttf", 16, axes=[700, 95], matte_override=paper)},
        {"type_id": 11, "x": 64,  "y": 246, "frames": make_text_digits_14(14, 18, ink, bg, 64, 246, "bahnschrift.ttf", 16, axes=[700, 95], matte_override=paper)},
        # Bottom-right steps + Bauhaus battery bar
        {"type_id": 25, "x": 122, "y": 236, "frames": make_text_digits_14(12, 16, ink, bg, 122, 236, "bahnschrift.ttf", 15, axes=[700, 95], matte_override=paper)},
        {"type_id": 32, "x": 122, "y": 256, "frames": bat_frames},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 5. GIBEON METEORITE DRESS — Etched Meteorite + 4x Faceted Rose-Gold Hands
# ---------------------------------------------------------------------------
def _make_dauphine_hand(
    length_up: int,
    tail_down: int,
    half_w: int,
    light_col: tuple[int, int, int],
    dark_col: tuple[int, int, int],
    tip_col: tuple[int, int, int] = (255, 240, 226),
) -> tuple[Image.Image, int]:
    """Synthesize a razor-sharp 4x supersampled 3D-faceted Dauphine sword hand pointing UP."""
    S = 4
    w = max(14, half_w * 2 + 8)
    h = length_up + tail_down + 8
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    cx = (w * S) // 2
    py = (length_up + 4) * S
    tip_y = 4 * S
    tail_y = (length_up + tail_down + 4) * S
    base_y = py + int(tail_down * 0.15 * S)
    hw = half_w * S
    tw = max(2 * S, int(half_w * 0.42 * S))

    # Subtle drop shadow
    dr.polygon([(cx + 3, tip_y + 4), (cx + hw + 4, py + 4), (cx + tw + 3, tail_y + 4), (cx - tw + 2, tail_y + 4), (cx - hw + 2, py + 4)], fill=(0, 0, 0, 110))
    # Left bright facet (catching studio key light)
    dr.polygon([(cx, tip_y), (cx - hw, py), (cx - tw, tail_y), (cx, tail_y)], fill=light_col + (255,))
    # Right shaded facet (3D metallic ridge!)
    dr.polygon([(cx, tip_y), (cx + hw, py), (cx + tw, tail_y), (cx, tail_y)], fill=dark_col + (255,))
    # Crisp center specular ridge
    dr.line([(cx, tip_y + 4), (cx, base_y)], fill=tip_col + (255,), width=2)
    # Faceted hub collar
    r_hub = max(4 * S, int(hw * 0.85))
    dr.ellipse([cx - r_hub, py - r_hub, cx + r_hub, py + r_hub], fill=light_col + (255,), outline=dark_col + (255,), width=3)
    dr.ellipse([cx - r_hub // 2, py - r_hub // 2, cx + r_hub // 2, py + r_hub // 2], fill=(42, 36, 34, 255))
    return im.resize((w, h), Image.Resampling.LANCZOS), length_up + 4


def _make_needle_second_hand(length_up: int, tail_down: int, col: tuple[int, int, int]) -> tuple[Image.Image, int]:
    S = 4
    w = 12
    h = length_up + tail_down + 8
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    cx = (w * S) // 2
    py = (length_up + 4) * S
    dr.line([(cx, 4 * S), (cx, (length_up + tail_down + 4) * S)], fill=col + (255,), width=int(1.6 * S))
    # Counterpoise diamond at tail
    ty = (length_up + tail_down) * S
    dr.polygon([(cx, ty - 6 * S), (cx + 2 * S, ty), (cx, ty + 4 * S), (cx - 2 * S, ty)], fill=col + (255,))
    # Center pinion cap
    dr.ellipse([cx - 4 * S, py - 4 * S, cx + 4 * S, py + 4 * S], fill=col + (255,), outline=(60, 42, 34, 255), width=2)
    dr.ellipse([cx - 1.5 * S, py - 1.5 * S, cx + 1.5 * S, py + 1.5 * S], fill=(255, 245, 234, 255))
    return im.resize((w, h), Image.Resampling.LANCZOS), length_up + 4


def build_05_meteorite_dress() -> tuple[Image.Image, list[dict[str, Any]]]:
    bg = ImageOps.fit(
        Image.open(ART_DIR / "gibeon_meteorite_watch_dial_v2_1796406508059.jpg").convert("RGB"),
        (SCREEN_W, SCREEN_H),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    )
    # Clean dark slate interior inside the 6 o'clock recessed square date window (x=108..132, y=224..245)
    dr = ImageDraw.Draw(bg)
    date_bg = (22, 24, 28)
    dr.rectangle([108, 224, 132, 245], fill=date_bg)

    # Subtle rose-gold "GIBEON" dial signature below 12 o'clock double baton
    f_sig = load_font("bahn", 9)
    bg = paste_colorkey(bg, render_colorkey_text_frame("GIBEON", 52, 12, "bahnschrift.ttf", 9, (222, 180, 152), sample_matte(bg, 94, 58, 52, 12), axes=[500, 100]), (94, 58))

    hr_im, hr_piv = _make_dauphine_hand(66, 16, 7, (244, 204, 178), (156, 104, 82))
    mn_im, mn_piv = _make_dauphine_hand(96, 18, 6, (248, 214, 190), (164, 110, 86))
    sc_im, sc_piv = _make_needle_second_hand(104, 24, (238, 192, 164))
    m_center = sample_matte(bg, CX - 16, CY - 16, 32, 32)

    entries = [
        {"type_id": 13, "x": 110, "y": 227, "frames": make_text_digits_14(10, 16, (244, 232, 218), bg, 110, 227, "bahnschrift.ttf", 14, axes=[600, 92], matte_override=date_bg)},
        make_hand_entry(1, hr_im, 1.0, 1.0, pivot_y_src=hr_piv, matte=m_center),
        make_hand_entry(2, mn_im, 1.0, 1.0, pivot_y_src=mn_piv, matte=m_center),
        make_hand_entry(3, sc_im, 1.0, 1.0, pivot_y_src=sc_piv, matte=m_center),
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 6. DOT-MATRIX POCKET 89 — Vintage Reflective Olive-Pea Handheld LCD
# ---------------------------------------------------------------------------
def build_06_pocket_89() -> tuple[Image.Image, list[dict[str, Any]]]:
    S = 4
    W, H = SCREEN_W * S, SCREEN_H * S
    bezel = (130, 134, 142)     # classic DMG dark cool-grey inner lens surround
    shell = (212, 208, 198)     # iconic warm-grey Game Boy plastic body
    lcd_bg = (146, 162, 92)     # iconic reflective olive-pea LCD screen
    lcd_grid = (138, 154, 86)
    lcd_ink = (26, 40, 18)
    lcd_ghost = (128, 144, 78)

    bg_hi = Image.new("RGB", (W, H), shell)
    dr = ImageDraw.Draw(bg_hi)

    # Outer molded shell bevel + dark grey screen lens bezel (bottom-right signature corner chamfer!)
    dr.rounded_rectangle([8 * S, 10 * S, 232 * S, 250 * S], radius=12 * S, fill=bezel, outline=(90, 94, 102), width=3)
    # Twin magenta + navy top header stripes
    dr.line([20 * S, 20 * S, 220 * S, 20 * S], fill=(148, 34, 88), width=3 * S)
    dr.line([20 * S, 26 * S, 220 * S, 26 * S], fill=(38, 48, 118), width=3 * S)
    # Center lens title pill cutting stripes
    dr.rectangle([58 * S, 16 * S, 182 * S, 30 * S], fill=bezel)
    f_dm = _win_font("bahnschrift.ttf", 8 * S, axes=[700, 95])
    dr.text((64 * S, 18 * S), "DOT MATRIX · 1989", font=f_dm, fill=(212, 216, 222))

    # Glowing crimson BATTERY LED dot on left bezel
    dr.ellipse([12 * S, 104 * S, 24 * S, 116 * S], fill=(160, 26, 24))
    dr.ellipse([14 * S, 106 * S, 22 * S, 114 * S], fill=(255, 58, 42))
    dr.ellipse([16 * S, 108 * S, 19 * S, 111 * S], fill=(255, 196, 178))
    f_bat = _win_font("bahnschrift.ttf", 6 * S, axes=[700, 90])
    dr.text((10 * S, 120 * S), "BAT", font=f_bat, fill=(200, 204, 212))

    # Recessed olive-pea LCD display (x=30..220, y=38..236) with inner top-left drop shadow
    dr.rectangle([28 * S, 36 * S, 222 * S, 238 * S], fill=(64, 72, 46))
    dr.rectangle([30 * S, 38 * S, 220 * S, 236 * S], fill=lcd_bg)
    # Subtle pixel-matrix grid lines inside LCD
    for gx in range(30 * S, 220 * S, 4 * S):
        dr.line([(gx, 38 * S), (gx, 236 * S)], fill=lcd_grid, width=1)
    for gy in range(38 * S, 236 * S, 4 * S):
        dr.line([(30 * S, gy), (220 * S, gy)], fill=lcd_grid, width=1)
    # Subtle top-left inner recess shadow inside LCD
    dr.rectangle([30 * S, 38 * S, 220 * S, 41 * S], fill=(116, 130, 72))
    dr.rectangle([30 * S, 38 * S, 33 * S, 236 * S], fill=(116, 130, 72))

    # Crisp dark-olive LCD rule lines + pixel heart & pixel boot icons
    dr.line([36 * S, 68 * S, 214 * S, 68 * S], fill=lcd_ink, width=2 * S)
    dr.line([36 * S, 196 * S, 214 * S, 196 * S], fill=lcd_ink, width=2 * S)
    # Subtle framed LCD inner tick marks above/below time
    for tx_p in range(44, 208, 16):
        dr.rectangle([tx_p * S, 76 * S, (tx_p + 6) * S, 78 * S], fill=lcd_ghost)
        dr.rectangle([tx_p * S, 186 * S, (tx_p + 6) * S, 188 * S], fill=lcd_ghost)
    # Pixel heart at bottom-left (x=40, y=208)
    px_h = ["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"]
    for ry, row in enumerate(px_h):
        for rx, ch in enumerate(row):
            if ch == "1":
                dr.rectangle([(40 + rx * 2) * S, (208 + ry * 2) * S, (42 + rx * 2) * S - 2, (210 + ry * 2) * S - 2], fill=lcd_ink)
    # Pixel runner/step bars at bottom-right (x=114, y=208)
    px_s = ["001100", "011100", "011110", "111111", "111111"]
    for ry, row in enumerate(px_s):
        for rx, ch in enumerate(row):
            if ch == "1":
                dr.rectangle([(114 + rx * 2) * S, (209 + ry * 2) * S, (116 + rx * 2) * S - 2, (211 + ry * 2) * S - 2], fill=lcd_ink)

    # Bottom classic embossed "SOLIS POCKET" centered on warm-grey plastic shell
    f_emb = _win_font("bahnschrift.ttf", 12 * S, axes=[700, 100])
    dr.text((54 * S, 256 * S), "SOLIS", font=f_emb, fill=(52, 62, 128))
    f_emb2 = _win_font("georgiab.ttf", 12 * S)
    dr.text((104 * S, 255 * S), "POCKET", font=f_emb2, fill=(52, 62, 128))

    bg = bg_hi.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 12, 48, "consolab.ttf", 42, lcd_ink, lcd_bg), (94, 106))
    bg = paste_colorkey(bg, render_colorkey_text_frame("-", 8, 16, "consolab.ttf", 14, lcd_ink, lcd_bg), (102, 46))

    # Live 6-stage pixel battery icon inside top-right of LCD
    bat_frames: list[Image.Image] = []
    for st in range(6):
        bf = Image.new("RGB", (44, 16), lcd_bg)
        bdr = ImageDraw.Draw(bf)
        bdr.rectangle([1, 2, 38, 13], outline=lcd_ink, width=2)
        bdr.rectangle([39, 5, 42, 10], fill=lcd_ink)
        for bi in range(5):
            col = lcd_ink if bi < st else lcd_ghost
            bdr.rectangle([5 + bi * 6, 5, 9 + bi * 6, 10], fill=col)
        bat_frames.append(bf)

    entries = [
        {"type_id": 15, "x": 38,  "y": 46,  "frames": make_en_weekdays_14(34, 16, lcd_ink, bg, 38, 46, "consolab.ttf", 14)},
        {"type_id": 13, "x": 78,  "y": 46,  "frames": make_text_digits_14(11, 16, lcd_ink, bg, 78, 46, "consolab.ttf", 14, matte_override=lcd_bg)},
        {"type_id": 11, "x": 112, "y": 46,  "frames": make_text_digits_14(11, 16, lcd_ink, bg, 112, 46, "consolab.ttf", 14, matte_override=lcd_bg)},
        {"type_id": 32, "x": 168, "y": 46,  "frames": bat_frames},
        {"type_id": 4,  "x": 38,  "y": 104, "frames": make_text_digits_14(28, 52, lcd_ink, bg, 38, 104, "consolab.ttf", 46, matte_override=lcd_bg)},
        {"type_id": 5,  "x": 106, "y": 104, "frames": make_text_digits_14(28, 52, lcd_ink, bg, 106, 104, "consolab.ttf", 46, matte_override=lcd_bg)},
        {"type_id": 6,  "x": 172, "y": 130, "frames": make_text_digits_14(16, 26, lcd_ink, bg, 172, 130, "consolab.ttf", 24, matte_override=lcd_bg)},
        {"type_id": 19, "x": 58,  "y": 206, "frames": make_text_digits_14(11, 16, lcd_ink, bg, 58, 206, "consolab.ttf", 15, matte_override=lcd_bg)},
        {"type_id": 25, "x": 132, "y": 206, "frames": make_text_digits_14(12, 16, lcd_ink, bg, 132, 206, "consolab.ttf", 15, matte_override=lcd_bg)},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 7. CYBER BENTO HUD — Pure #000000 AMOLED Acid-Lime Modular Daily Driver
# ---------------------------------------------------------------------------
def build_07_cyber_bento() -> tuple[Image.Image, list[dict[str, Any]]]:
    S = 4
    W, H = SCREEN_W * S, SCREEN_H * S
    lime = (214, 255, 42)
    card = (22, 25, 32)
    border = (44, 50, 62)
    coral = (255, 82, 92)
    cyan = (52, 214, 255)
    obsidian = (12, 14, 18)

    bg_hi = Image.new("RGB", (W, H), BLACK)
    dr = ImageDraw.Draw(bg_hi)

    # Top hero acid-lime bento card (x=10..230, y=10..108)
    dr.rounded_rectangle([10 * S, 10 * S, 230 * S, 108 * S], radius=16 * S, fill=lime)
    # Mid-left dark card: Date & Weekday (x=10..117, y=116..186)
    dr.rounded_rectangle([10 * S, 116 * S, 117 * S, 186 * S], radius=14 * S, fill=card, outline=border, width=2)
    # Mid-right dark card: Live Battery Bar & % (x=123..230, y=116..186)
    dr.rounded_rectangle([123 * S, 116 * S, 230 * S, 186 * S], radius=14 * S, fill=card, outline=border, width=2)
    # Bottom-left dark card: Live Heart Rate (x=10..104, y=194..270)
    dr.rounded_rectangle([10 * S, 194 * S, 104 * S, 270 * S], radius=14 * S, fill=card, outline=border, width=2)
    # Bottom-right dark card: Live Steps (x=110..230, y=194..270)
    dr.rounded_rectangle([110 * S, 194 * S, 230 * S, 270 * S], radius=14 * S, fill=card, outline=border, width=2)

    # Micro labels & crisp geometric icons inside each card
    f_tag = _win_font("bahnschrift.ttf", 9 * S, axes=[700, 95])
    dr.text((22 * S, 19 * S), "SOLIS // LIVE", font=f_tag, fill=(58, 72, 14))
    dr.text((135 * S, 125 * S), "POWER", font=f_tag, fill=(134, 144, 162))
    dr.text((40 * S, 205 * S), "BPM", font=f_tag, fill=(134, 144, 162))
    dr.text((140 * S, 205 * S), "STEPS", font=f_tag, fill=(134, 144, 162))

    # Crisp coral heart icon in bottom-left card
    _draw_heart(dr, 27 * S, 209 * S, 6 * S, coral)
    # Crisp cyan dual-chevron stride icon in bottom-right card
    for dx in (0, 6):
        dr.line([(122 + dx) * S, 204 * S, (127 + dx) * S, 209 * S, (122 + dx) * S, 214 * S], fill=cyan, width=2 * S)

    bg = bg_hi.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 12, 54, "bahnschrift.ttf", 48, obsidian, lime, axes=[700, 92]), (89, 36))
    bg = paste_colorkey(bg, render_colorkey_text_frame(".", 8, 22, "bahnschrift.ttf", 20, lime, card, axes=[700, 95]), (55, 152))
    bg = paste_colorkey(bg, render_colorkey_text_frame("%", 11, 20, "bahnschrift.ttf", 17, (176, 186, 204), card, axes=[700, 95]), (179, 140))

    # Live 6-stage segmented cyan-to-lime battery gauge inside mid-right card
    seg_cols = [coral, (255, 174, 42), cyan, cyan, lime]
    bat_frames: list[Image.Image] = []
    for st in range(6):
        bf = Image.new("RGB", (84, 12), card)
        bdr = ImageDraw.Draw(bf)
        for bi in range(5):
            col = seg_cols[bi] if bi < st else (38, 42, 54)
            bdr.rounded_rectangle([bi * 17, 1, bi * 17 + 13, 10], radius=3, fill=col)
        bat_frames.append(bf)

    entries = [
        # Hero acid-lime time card
        {"type_id": 4,  "x": 20,  "y": 36,  "frames": make_text_digits_14(32, 58, obsidian, bg, 20, 36, "bahnschrift.ttf", 54, axes=[700, 88], matte_override=lime)},
        {"type_id": 5,  "x": 103, "y": 36,  "frames": make_text_digits_14(32, 58, obsidian, bg, 103, 36, "bahnschrift.ttf", 54, axes=[700, 88], matte_override=lime)},
        {"type_id": 6,  "x": 176, "y": 58,  "frames": make_text_digits_14(19, 32, (46, 56, 12), bg, 176, 58, "bahnschrift.ttf", 30, axes=[700, 88], matte_override=lime)},
        # Mid-left date card
        {"type_id": 15, "x": 22,  "y": 126, "frames": make_en_weekdays_14(46, 18, lime, bg, 22, 126, "bahnschrift.ttf", 16)},
        {"type_id": 13, "x": 22,  "y": 150, "frames": make_text_digits_14(15, 24, WHITE, bg, 22, 150, "bahnschrift.ttf", 22, axes=[700, 92], matte_override=card)},
        {"type_id": 11, "x": 65,  "y": 150, "frames": make_text_digits_14(15, 24, (176, 186, 204), bg, 65, 150, "bahnschrift.ttf", 22, axes=[700, 92], matte_override=card)},
        # Mid-right battery card
        {"type_id": 33, "x": 141, "y": 138, "frames": make_text_digits_14(17, 24, WHITE, bg, 141, 138, "bahnschrift.ttf", 22, axes=[700, 92], matte_override=card)},
        {"type_id": 32, "x": 135, "y": 168, "frames": bat_frames},
        # Bottom-left HR card
        {"type_id": 19, "x": 36,  "y": 226, "frames": make_text_digits_14(18, 30, WHITE, bg, 36, 226, "bahnschrift.ttf", 28, axes=[700, 90], matte_override=card)},
        # Bottom-right Steps card
        {"type_id": 25, "x": 125, "y": 228, "frames": make_text_digits_14(18, 28, WHITE, bg, 125, 228, "bahnschrift.ttf", 26, axes=[700, 85], matte_override=card)},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 8. MIDNIGHT OWL OLED — Pure #000000 AMOLED Minimalist Barn Owl Silhouette
# ---------------------------------------------------------------------------
def build_08_midnight_owl() -> tuple[Image.Image, list[dict[str, Any]]]:
    raw = ImageOps.fit(
        Image.open(ART_DIR / "amoled_barn_owl_watchface_1796406473286.jpg").convert("RGB"),
        (SCREEN_W, SCREEN_H),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.25),
    )
    # Clamp JPEG dark noise (<18) to absolute #000000 pure AMOLED black!
    arr = np.array(raw)
    arr[arr.max(axis=2) < 18] = 0
    bg = Image.fromarray(arr, "RGB")

    amber = (255, 178, 36)
    silver = (168, 174, 186)
    # Crisp amber colon & tiny amber divider dot below time
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 14, 52, "bahnschrift.ttf", 46, amber, BLACK, axes=[600, 100]), (113, 174))
    bg = paste_colorkey(bg, render_colorkey_text_frame("%", 10, 16, "bahnschrift.ttf", 14, silver, BLACK, axes=[600, 95]), (178, 238))
    dr = ImageDraw.Draw(bg)
    dr.ellipse([134, 244, 138, 248], fill=amber)

    entries = [
        {"type_id": 4,  "x": 42,  "y": 174, "frames": make_text_digits_14(34, 54, WHITE, bg, 42, 174, "bahnschrift.ttf", 52, axes=[600, 95], matte_override=BLACK)},
        {"type_id": 5,  "x": 130, "y": 174, "frames": make_text_digits_14(34, 54, WHITE, bg, 130, 174, "bahnschrift.ttf", 52, axes=[600, 95], matte_override=BLACK)},
        {"type_id": 15, "x": 54,  "y": 238, "frames": make_en_weekdays_14(40, 16, amber, bg, 54, 238, "bahnschrift.ttf", 15)},
        {"type_id": 13, "x": 100, "y": 238, "frames": make_text_digits_14(12, 16, WHITE, bg, 100, 238, "bahnschrift.ttf", 15, axes=[600, 95], matte_override=BLACK)},
        {"type_id": 33, "x": 150, "y": 238, "frames": make_text_digits_14(12, 16, silver, bg, 150, 238, "bahnschrift.ttf", 15, axes=[600, 95], matte_override=BLACK)},
    ]
    return bg, entries


def main() -> None:
    install_mode = "--install-selected" in sys.argv
    selected_uids = {"AI2-01", "AI2-02", "AI2-04", "AI2-05"}

    all_specs = [
        ("AI2-01", "OP-1 Field Synth",        "Hardware · Live OLED",      build_01_op1_field),
        ("AI2-02", "Solari Udine Split-Flap", "Mechanical · Types 57-60",  build_02_solari_flap),
        ("AI2-03", "Torii Mist Depth",        "Ukiyo-e · Real Type 49",    build_03_torii_depth),
        ("AI2-04", "Bauhaus Zurich 68",       "Swiss Poster · Light Mode", build_04_bauhaus_zurich),
        ("AI2-05", "Gibeon Meteorite Dress",  "Horology · Rose Dauphine",  build_05_meteorite_dress),
        ("AI2-06", "Dot-Matrix Pocket 89",    "Retro LCD · Live Gauge",    build_06_pocket_89),
        ("AI2-07", "Cyber Bento HUD",         "AMOLED · Acid-Lime Daily",  build_07_cyber_bento),
        ("AI2-08", "Midnight Owl OLED",       "AMOLED · Minimal Silhouette", build_08_midnight_owl),
    ]
    specs = [s for s in all_specs if s[0] in selected_uids] if install_mode else all_specs
    target_root = (ROOT / "watchfaces" / "custom") if install_mode else OUT_DIR

    start_sn = 0x00F000D0
    compiled: list[dict[str, Any]] = []

    for idx, (uid, title, subtitle, fn) in enumerate(specs):
        sn = start_sn + idx
        bg, entries = fn()
        preview = render_preview_from_entries(bg, entries)

        full_entries = [
            {"type_id": 10, "x": 0, "y": 0, "frames": [preview]},
            {"type_id": 17, "x": 0, "y": 0, "frames": [bg]},
            *entries,
        ]
        dedup = {e["type_id"]: e for e in full_entries}
        entries_meta = []
        for k in sorted(dedup):
            e = dedup[k]
            f0 = e["frames"][0]
            meta: dict[str, Any] = {
                "type": k,
                "w": f0.width,
                "h": f0.height,
                "x": max(0, min(SCREEN_W - 1, int(e["x"]))),
                "y": max(0, min(SCREEN_H - 1, int(e["y"]))),
                "frames": e["frames"],
            }
            if k in (1, 2, 3):
                meta["pivot_y"] = int(e["pivot_y"])
            entries_meta.append(meta)

        face_dir = target_root / title
        face_dir.mkdir(parents=True, exist_ok=True)
        bin_name = title.replace(" ", "_").replace("-", "_") + ".bin"
        bin_path = face_dir / bin_name
        prev_path = face_dir / "preview.png"

        bin_bytes = pack_and_compress_watchface(entries_meta, sn, bin_path, preview, prev_path)
        rle_sz = len(bin_bytes)
        assert rle_sz <= 850_000, f"{title} too big: {rle_sz}B"

        compiled.append({
            "uid": uid,
            "snNo": sn,
            "snNoHex": f"0x{sn:08X}",
            "name": title,
            "subtitle": subtitle,
            "file": f"{title}/{bin_name}" if install_mode else str(bin_path),
            "preview": f"{title}/preview.png" if install_mode else str(prev_path),
            "builder": "watchfaces/builders/build_ai_curated_v2_8.py",
            "sizeBytes": rle_sz,
        })
        print(f"[{idx + 1}/{len(specs)}] {uid} -> {title:26s} {sn:#010x}  {rle_sz / 1024:6.1f} KB")

    if install_mode:
        cat_path = ROOT / "watchfaces" / "custom" / "catalog.json"
        cat = json.loads(cat_path.read_text(encoding="utf-8"))
        existing = [w for w in cat["watchfaces"] if w.get("name") not in {c["name"] for c in compiled}]
        for c in compiled:
            existing.append({
                "snNo": c["snNo"],
                "snNoHex": c["snNoHex"],
                "name": c["name"],
                "file": c["file"],
                "preview": c["preview"],
                "builder": c["builder"],
            })
        cat["watchfaces"] = existing
        cat_path.write_text(json.dumps(cat, indent=2) + "\n", encoding="utf-8")
        print(f"\nInstalled {len(compiled)} selected watchfaces into catalog.json (total: {len(existing)})!")
        return

    (OUT_DIR / "compiled_ai_v2_8.json").write_text(json.dumps(compiled, indent=2), encoding="utf-8")

    # Render crisp FULL 1:1 240x280 4x2 showcase sheet so every single pixel is clearly legible!
    cols, rows = 4, 2
    pad_x, pad_y = 28, 24
    cell_w = SCREEN_W + pad_x * 2
    cell_h = SCREEN_H + 66
    hdr_h = 54
    sheet = Image.new("RGB", (cols * cell_w, hdr_h + rows * cell_h + 16), (12, 13, 17))
    dr = ImageDraw.Draw(sheet)
    f_hdr = load_font("bold", 20)
    f_title = load_font("bold", 15)
    f_sub = load_font("mono", 12)

    dr.text((pad_x, 16), "SOLIS AI CURATED v2  ·  8 ORIGINAL QCY WATCH GTS DESIGNS (1:1 HARDWARE RENDER)", font=f_hdr, fill=(238, 242, 250))

    for i, item in enumerate(compiled):
        r, c = divmod(i, cols)
        ox = c * cell_w + pad_x
        oy = hdr_h + r * cell_h + 10
        im = Image.open(item["preview"]).convert("RGB")
        # Subtle watch-screen rounded bezel mask frame
        sheet.paste(im, (ox, oy))
        dr.rectangle([ox - 1, oy - 1, ox + SCREEN_W, oy + SCREEN_H], outline=(68, 74, 90), width=1)
        dr.text((ox, oy + SCREEN_H + 8), f"{i + 1}. {item['name']}", font=f_title, fill=(244, 246, 252))
        dr.text((ox, oy + SCREEN_H + 28), f"{item['subtitle']}  ·  {item['sizeBytes'] // 1024}KB", font=f_sub, fill=(116, 218, 190))

    out_jpg = OUT_DIR / "showcase_ai_8.jpg"
    sheet.save(out_jpg, quality=94)
    print("\nSaved 1:1 Showcase Sheet:", out_jpg)


if __name__ == "__main__":
    main()
