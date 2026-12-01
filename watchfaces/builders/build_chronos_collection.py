#!/usr/bin/env python3
"""
Chronos Kinetic Horology Collection for QCY Watch GTS (WA22GTSA / 240x280 RGB565-BE RLE):
True magnified R=340px gentle-arc Chronos design faithfully matching the Play Store showcase
(Classic #10, Gold #11, Mint #8) without cramped small wheels:
  - Uses the silicon-verified Apple Flux architecture (0x02DA5A clip + Pass 2 ascending order):
      * Type 17 (BG, RLE): Pure #000000 AMOLED canvas with wide, gentle R=340px magnified tick arc
        (only 2 bold hour bars + 5 sparse delicate sub-ticks — calm, ultra-spacious negative space).
      * Type 4 (HH, RLE): Huge 48-54px editorial serif/grotesk Hour readout matching exact Play Store framing.
      * Type 5 (w=240, h=280 @ 0,0, RLE): 6-position sweeping diagonal Chronos hairline needle (:00..:50)
        gliding cleanly across the magnified arc (Digit 1 at x=240 clipped cleanly on line 1 per 0x02DA5A).
      * Types 59 & 60 (M1, M2, RAW drawn AFTER Type 5): Exact live minute readout (e.g. gold circle '(38)'
        or crisp '24') staying razor-sharp on top of the sweeping needle!

  1. 0x00F0001E — Chronos Arc (Classic #10): Huge Georgia serif HH + gentle top arc + diagonal vermilion needle
  2. 0x00F00021 — Chronos Gold (#11): Huge right-arc Grotesk HH + diagonal gold needle + glowing gold '(38)' pill
  3. 0x00F00023 — Chronos Mint (#8): Huge Grotesk HH + diagonal mint needle + glowing mint '(♥ 68)' HR ring + '24'
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw

BUILDERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUILDERS_DIR.parents[1]
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom"

sys.path.insert(0, str(BUILDERS_DIR))

from build_pool_relax import rgba_to_colorkey_hand
from lunar_common import (
    DIGIT_CHARS,
    SCREEN_H,
    SCREEN_W,
    make_digit_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
)

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)


def draw_aa_line_colorkey(
    p0: tuple[float, float],
    p1: tuple[float, float],
    color: tuple[int, int, int],
    width_px: float = 2.0,
    cutout_circle: tuple[float, float, float] | None = None,
) -> Image.Image:
    """Render a crisp 4x-supersampled diagonal hairline on pure 0x0000 colorkey canvas."""
    s = 4
    hi = Image.new("RGBA", (SCREEN_W * s, SCREEN_H * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    d.line([(p0[0] * s, p0[1] * s), (p1[0] * s, p1[1] * s)], fill=color + (255,), width=int(round(width_px * s)))
    if cutout_circle is not None:
        cx, cy, r = cutout_circle
        d.ellipse(
            [((cx - r) * s, (cy - r) * s), ((cx + r) * s, (cy + r) * s)],
            fill=(0, 0, 0, 0),
        )
    return rgba_to_colorkey_hand(hi, SCREEN_W, SCREEN_H, alpha_cut=84)


def build_sweeping_needle_14_frames(
    positions_6: list[tuple[tuple[float, float], tuple[float, float]]],
    color: tuple[int, int, int],
    width_px: float = 2.0,
    cutout_circle: tuple[float, float, float] | None = None,
) -> list[Image.Image]:
    """Pack 6 full-screen 240x280 needle positions into Type 5's 14-slot table (indices 3..8 = '0'..'5')."""
    blank = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    needle_imgs = [
        draw_aa_line_colorkey(p0, p1, color, width_px=width_px, cutout_circle=cutout_circle)
        for p0, p1 in positions_6
    ]
    frames: list[Image.Image] = []
    for ch in DIGIT_CHARS:
        if ch in ("0", "1", "2", "3", "4", "5"):
            frames.append(needle_imgs[int(ch)])
        else:
            frames.append(blank)
    return frames


def radial_pt(cx: float, cy: float, radius: float, angle_cw_deg: float) -> tuple[float, float]:
    rad = math.radians(angle_cw_deg - 90.0)
    return cx + math.cos(rad) * radius, cy + math.sin(rad) * radius


# ==============================================================================
# 1. CHRONOS CLASSIC (0x00F0001E — Exact Play Store #10 Aesthetic!)
# ==============================================================================
def build_chronos_classic() -> tuple[Path, Image.Image]:
    # Huge R=340px gentle top arc centered far below at (132, 418) -> subtle natural slope like #10!
    ARC_CX, ARC_CY = 132.0, 418.0
    R_OUTER = 340.0
    VERMILION = (238, 102, 44)

    s = 4
    bg_hi = Image.new("RGBA", (SCREEN_W * s, SCREEN_H * s), (0, 0, 0, 255))
    d = ImageDraw.Draw(bg_hi)

    # Sparse, crisp Play Store #10 ticks spanning -24 deg .. +24 deg (only 2 bold hour bars + subtle ticks!)
    # Left bold hour bar at -17 deg, right bold hour bar at +13 deg, plus 4 delicate ticks between & 2 outer hints
    tick_specs = [
        (-22.0, 8,  1.6, (170, 174, 182)),
        (-17.0, 24, 3.0, (252, 252, 255)),  # Left major hour bar (above left numeral)
        (-11.0, 8,  1.6, (190, 194, 202)),
        (-5.0,  7,  1.5, (175, 178, 186)),
        (1.0,   7,  1.5, (175, 178, 186)),
        (7.0,   8,  1.6, (190, 194, 202)),
        (13.0,  24, 3.0, (252, 252, 255)),  # Right major hour bar (above right numeral)
        (19.0,  8,  1.6, (170, 174, 182)),
    ]
    for ang, length, wid, col in tick_specs:
        p0 = radial_pt(ARC_CX, ARC_CY, R_OUTER - length, ang)
        p1 = radial_pt(ARC_CX, ARC_CY, R_OUTER, ang)
        d.line([(p0[0] * s, p0[1] * s), (p1[0] * s, p1[1] * s)], fill=col + (255,), width=int(round(wid * s)))
    bg = bg_hi.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # Sweeping vermilion radial needle (Type 5, 6 positions from -17 deg at :00 to +11 deg at :50!)
    # Each line passes cleanly through (ARC_CX, ARC_CY) from far above the screen to bottom edge -> exact #10 angle!
    angles_6 = [-16.0, -11.0, -5.5, 0.0, 5.5, 11.0]
    needle_pos = [
        (radial_pt(ARC_CX, ARC_CY, 460.0, a), radial_pt(ARC_CX, ARC_CY, 120.0, a))
        for a in angles_6
    ]
    needle_frames = build_sweeping_needle_14_frames(needle_pos, VERMILION, width_px=2.2)

    # Huge lining-serif Hour (Type 4) on the left + Huge lining-serif Minute (Types 59/60) on right
    HW, HH = 26, 48
    hr_frames = make_digit_14_table(HW, HH, "times.ttf", 46, WHITE, BLACK)
    mn_frames = make_digit_14_table(HW, HH, "times.ttf", 46, (232, 234, 240), BLACK)
    X_HH, Y_HH = 28, 134              # 2 digits -> x=28..80, cleanly beneath left major bar!
    X_M1, X_M2, Y_MM = 156, 182, 118  # 2 digits -> x=156..208, cleanly beneath right major bar!

    prev = bg.copy()
    prev = paste_colorkey(prev, hr_frames[4], (X_HH, Y_HH))            # 1
    prev = paste_colorkey(prev, hr_frames[4], (X_HH + HW, Y_HH))       # 1
    prev = paste_colorkey(prev, needle_frames[5], (0, 0))              # :25 diagonal vermilion needle!
    prev = paste_colorkey(prev, mn_frames[5], (X_M1, Y_MM))            # 2
    prev = paste_colorkey(prev, mn_frames[8], (X_M2, Y_MM))            # 5

    entries = [
        {"type": 4,  "w": HW,       "h": HH,       "x": X_HH, "y": Y_HH, "anim_time": 0, "frames": hr_frames},
        {"type": 5,  "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,    "anim_time": 0, "frames": needle_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,    "anim_time": 0, "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,    "anim_time": 0, "frames": [bg]},
        {"type": 59, "w": HW,       "h": HH,       "x": X_M1, "y": Y_MM, "anim_time": 0, "frames": mn_frames},
        {"type": 60, "w": HW,       "h": HH,       "x": X_M2, "y": Y_MM, "anim_time": 0, "frames": mn_frames},
    ]
    out_dir = CUSTOM_DIR / "Chronos Arc"
    out_bin = out_dir / "Chronos_Arc.bin"
    pack_and_compress_watchface(entries, 0x00F0001E, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


# ==============================================================================
# 2. CHRONOS GOLD (0x00F00021 — Play Store #11 + Live HH Top, Live MM Bottom, Live SS in Gold Pill!)
# ==============================================================================
def build_chronos_gold() -> tuple[Path, Image.Image]:
    # Gentle curved tick ladder on the right (R=350px centered far left at (-150, 144)) — exact #11 curvature!
    ARC_CX, ARC_CY = -150.0, 144.0
    R_OUTER = 350.0
    GOLD = (244, 198, 66)
    PILL_CX, PILL_CY, PILL_R = 170, 148, 21

    s = 4
    bg_hi = Image.new("RGBA", (SCREEN_W * s, SCREEN_H * s), (0, 0, 0, 255))
    d = ImageDraw.Draw(bg_hi)

    # Sparse horizontal/radial ticks on the right curve (bold top bar = Hour, bold bottom bar = Minute, 5 thin ticks between!)
    tick_specs = [
        (72.0,  16, 1.3, (124, 128, 136)),
        (76.5,  24, 3.0, (244, 246, 250)),  # Top bold bar (beside huge live Hour HH)
        (81.5,  18, 1.3, (140, 144, 152)),
        (86.5,  18, 1.3, (140, 144, 152)),
        (91.5,  20, 1.4, (150, 154, 162)),
        (96.5,  18, 1.3, (140, 144, 152)),
        (101.5, 18, 1.3, (140, 144, 152)),
        (106.5, 24, 3.0, (244, 246, 250)),  # Bottom bold bar (beside huge live Minute MM)
        (111.5, 16, 1.3, (124, 128, 136)),
        (116.0, 14, 1.2, (100, 104, 112)),
    ]
    for ang, length, wid, col in tick_specs:
        p0 = radial_pt(ARC_CX, ARC_CY, R_OUTER - length, ang)
        p1 = radial_pt(ARC_CX, ARC_CY, R_OUTER, ang)
        d.line([(p0[0] * s, p0[1] * s), (p1[0] * s, p1[1] * s)], fill=col + (255,), width=int(round(wid * s)))
    bg = bg_hi.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # Sweeping diagonal golden needle (Type 5, 6 positions for :00..:50) + glowing gold circle at (170, 148)!
    angles_6 = [78.0, 83.0, 88.0, 91.5, 97.5, 103.5]
    blank = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    needle_imgs = []
    for a in angles_6:
        hi = Image.new("RGBA", (SCREEN_W * s, SCREEN_H * s), (0, 0, 0, 0))
        nd = ImageDraw.Draw(hi)
        p0 = radial_pt(ARC_CX, ARC_CY, 120.0, a)
        p1 = radial_pt(ARC_CX, ARC_CY, 440.0, a)
        nd.line([(p0[0] * s, p0[1] * s), (p1[0] * s, p1[1] * s)], fill=GOLD + (255,), width=int(2.2 * s))
        # Black-filled glowing gold circle at (PILL_CX, PILL_CY) so Type 6 live seconds stay razor-sharp inside!
        nd.ellipse(
            [((PILL_CX - PILL_R) * s, (PILL_CY - PILL_R) * s), ((PILL_CX + PILL_R) * s, (PILL_CY + PILL_R) * s)],
            fill=(8, 8, 10, 255),
            outline=GOLD + (255,),
            width=int(2.2 * s),
        )
        needle_imgs.append(rgba_to_colorkey_hand(hi, SCREEN_W, SCREEN_H, alpha_cut=84))

    needle_frames = [needle_imgs[int(ch)] if ch in ("0", "1", "2", "3", "4", "5") else blank for ch in DIGIT_CHARS]

    # Top: Huge live Hour HH (Type 4) beside top bold bar
    HW, HH = 30, 52
    hr_frames = make_digit_14_table(HW, HH, "bahnschrift.ttf", 50, WHITE, BLACK, axes=[500, 100])
    X_HH, Y_HH = 96, 36

    # Center Gold Pill: LIVE TICKING SECONDS SS (Type 6, drawn right AFTER Type 5!)
    SW, SH = 11, 20
    sec_frames = make_digit_14_table(SW, SH, "bahnschrift.ttf", 19, WHITE, (8, 8, 10), axes=[600, 100])
    X_SS, Y_SS = PILL_CX - SW, PILL_CY - SH // 2

    # Tiny 2x2 subtle breathing trigger (Type 29 @ 100ms) so firmware redraws Type 6 live every second!
    trig_f0 = Image.new("RGB", (2, 2), (8, 8, 10))
    trig_f1 = Image.new("RGB", (2, 2), (16, 12, 8))

    # Bottom: Huge live Minute MM (Types 59 & 60, drawn AFTER Type 5!) beside bottom bold bar
    mn_frames = make_digit_14_table(HW, HH, "bahnschrift.ttf", 50, (220, 224, 232), BLACK, axes=[500, 100])
    X_M1, X_M2, Y_MM = 96, 96 + HW, 196

    prev = bg.copy()
    prev = paste_colorkey(prev, hr_frames[3], (X_HH, Y_HH))            # 0
    prev = paste_colorkey(prev, hr_frames[6], (X_HH + HW, Y_HH))       # 3
    prev = paste_colorkey(prev, needle_frames[6], (0, 0))              # :3x diagonal gold needle + pill!
    prev = paste_colorkey(prev, sec_frames[6], (X_SS, Y_SS))           # 3 (live seconds!)
    prev = paste_colorkey(prev, sec_frames[11], (X_SS + SW, Y_SS))     # 8 (live seconds!)
    prev = paste_colorkey(prev, mn_frames[7], (X_M1, Y_MM))            # 4 (live minute!)
    prev = paste_colorkey(prev, mn_frames[8], (X_M2, Y_MM))            # 5 (live minute!)

    # Strictly ascending entries: 4 < 5 < 6 < 10 < 17 < 29 < 59 < 60
    entries = [
        {"type": 4,  "w": HW,       "h": HH,       "x": X_HH, "y": Y_HH, "anim_time": 0,   "frames": hr_frames},
        {"type": 5,  "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,    "anim_time": 0,   "frames": needle_frames},
        {"type": 6,  "w": SW,       "h": SH,       "x": X_SS, "y": Y_SS, "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,    "anim_time": 0,   "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,    "anim_time": 0,   "frames": [bg]},
        {"type": 29, "w": 2,        "h": 2,        "x": 2,    "y": 2,    "anim_time": 100, "frames": [trig_f0, trig_f1]},
        {"type": 59, "w": HW,       "h": HH,       "x": X_M1, "y": Y_MM, "anim_time": 0,   "frames": mn_frames},
        {"type": 60, "w": HW,       "h": HH,       "x": X_M2, "y": Y_MM, "anim_time": 0,   "frames": mn_frames},
    ]
    out_dir = CUSTOM_DIR / "Chronos Gold"
    out_bin = out_dir / "Chronos_Gold.bin"
    pack_and_compress_watchface(entries, 0x00F00021, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


# ==============================================================================
# 3. CHRONOS MINT HR (0x00F00023 — Exact Play Store #8 Aesthetic!)
# ==============================================================================
def build_chronos_mint() -> tuple[Path, Image.Image]:
    # Gentle curved tick arc on the left (R=350px centered far right at (390, 148)) — exact #8 composition!
    ARC_CX, ARC_CY = 390.0, 148.0
    R_OUTER = 350.0
    MINT = (82, 224, 134)
    HR_CX, HR_CY, HR_R = 172, 136, 22

    s = 4
    bg_hi = Image.new("RGBA", (SCREEN_W * s, SCREEN_H * s), (0, 0, 0, 255))
    d = ImageDraw.Draw(bg_hi)

    # Sparse crisp white ticks along the left curve (exact #8 look: bold dash beside '21', delicate dot/ticks below!)
    tick_specs = [
        (284.0, 22, 2.8, (244, 246, 250)),  # Top bold horizontal bar (left of huge HH!)
        (277.0, 8,  1.6, (170, 174, 182)),
        (270.0, 8,  1.6, (170, 174, 182)),
        (263.0, 8,  1.6, (170, 174, 182)),
        (256.0, 22, 2.8, (244, 246, 250)),  # Bottom bold bar
        (249.0, 7,  1.5, (140, 144, 152)),
        (242.0, 7,  1.5, (120, 124, 132)),
    ]
    for ang, length, wid, col in tick_specs:
        p0 = radial_pt(ARC_CX, ARC_CY, R_OUTER - length, ang)
        p1 = radial_pt(ARC_CX, ARC_CY, R_OUTER, ang)
        d.line([(p0[0] * s, p0[1] * s), (p1[0] * s, p1[1] * s)], fill=col + (255,), width=int(round(wid * s)))
    bg = bg_hi.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # Sweeping diagonal electric mint hairline (Type 5) + glowing mint HR circle at (HR_CX, HR_CY)!
    angles_6 = [282.0, 277.0, 272.0, 267.0, 262.0, 257.0]
    blank = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    needle_imgs = []
    for a in angles_6:
        hi = Image.new("RGBA", (SCREEN_W * s, SCREEN_H * s), (0, 0, 0, 0))
        nd = ImageDraw.Draw(hi)
        p0 = radial_pt(ARC_CX, ARC_CY, 120.0, a)
        p1 = radial_pt(ARC_CX, ARC_CY, 440.0, a)
        nd.line([(p0[0] * s, p0[1] * s), (p1[0] * s, p1[1] * s)], fill=MINT + (255,), width=int(2.2 * s))
        nd.ellipse(
            [((HR_CX - HR_R) * s, (HR_CY - HR_R) * s), ((HR_CX + HR_R) * s, (HR_CY + HR_R) * s)],
            fill=(6, 12, 8, 255),
            outline=MINT + (255,),
            width=int(2.2 * s),
        )
        needle_imgs.append(rgba_to_colorkey_hand(hi, SCREEN_W, SCREEN_H, alpha_cut=84))
    needle_frames = [needle_imgs[int(ch)] if ch in ("0", "1", "2", "3", "4", "5") else blank for ch in DIGIT_CHARS]

    # Huge clean Grotesk Hour (Type 4) at top-center (exact #8 '— 21' position!)
    HW, HH = 28, 46
    hr_frames = make_digit_14_table(HW, HH, "bahnschrift.ttf", 44, WHITE, BLACK, axes=[500, 100])
    X_HH, Y_HH = 90, 44

    # Live Mint Heart icon (Type 18) + live Heart Rate BPM (Type 19) inside glowing mint circle!
    heart_frames = []
    for sf in [1.0, 0.85]:
        hi = Image.new("RGBA", (12 * s, 10 * s), (0, 0, 0, 0))
        hd = ImageDraw.Draw(hi)
        cx_h, cy_h = 6 * s, 4.5 * s
        r_h = 2.8 * s * sf
        hd.ellipse([(cx_h - r_h * 1.65, cy_h - r_h), (cx_h + r_h * 0.15, cy_h + r_h * 0.8)], fill=MINT + (255,))
        hd.ellipse([(cx_h - r_h * 0.15, cy_h - r_h), (cx_h + r_h * 1.65, cy_h + r_h * 0.8)], fill=MINT + (255,))
        hd.polygon([(cx_h - r_h * 1.55, cy_h + r_h * 0.25), (cx_h + r_h * 1.55, cy_h + r_h * 0.25), (cx_h, cy_h + r_h * 1.85)], fill=MINT + (255,))
        heart_frames.append(rgba_to_colorkey_hand(hi, 12, 10, alpha_cut=92))
    X_HICON, Y_HICON = HR_CX - 6, HR_CY - 14

    HRW, HRH = 8, 13
    hr_num_frames = make_digit_14_table(HRW, HRH, "bahnschrift.ttf", 13, WHITE, (6, 12, 8), axes=[600, 100])
    X_HR, Y_HR = HR_CX - (HRW * 3) // 2, HR_CY + 1

    # Crisp live Minute (Types 59 & 60) cleanly placed on the left side (clears ticks!)
    MW, MH = 13, 22
    mn_frames = make_digit_14_table(MW, MH, "bahnschrift.ttf", 20, WHITE, BLACK, axes=[600, 100])
    X_M1, X_M2, Y_MM = 18, 31, 158

    prev = bg.copy()
    prev = paste_colorkey(prev, hr_frames[5], (X_HH, Y_HH))            # 2
    prev = paste_colorkey(prev, hr_frames[4], (X_HH + HW, Y_HH))       # 1
    prev = paste_colorkey(prev, needle_frames[5], (0, 0))              # :24 diagonal mint needle + HR ring!
    prev = paste_colorkey(prev, heart_frames[0], (X_HICON, Y_HICON))
    prev = paste_colorkey(prev, hr_num_frames[9], (X_HR + 4, Y_HR))    # 6
    prev = paste_colorkey(prev, hr_num_frames[11], (X_HR + 4 + HRW, Y_HR))  # 8
    prev = paste_colorkey(prev, mn_frames[5], (X_M1, Y_MM))            # 2
    prev = paste_colorkey(prev, mn_frames[7], (X_M2, Y_MM))            # 4

    entries = [
        {"type": 4,  "w": HW,       "h": HH,       "x": X_HH,    "y": Y_HH,    "anim_time": 0,   "frames": hr_frames},
        {"type": 5,  "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,       "anim_time": 0,   "frames": needle_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,       "anim_time": 0,   "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,       "y": 0,       "anim_time": 0,   "frames": [bg]},
        {"type": 18, "w": 12,       "h": 10,       "x": X_HICON, "y": Y_HICON, "anim_time": 100, "frames": heart_frames},
        {"type": 19, "w": HRW,      "h": HRH,      "x": X_HR,    "y": Y_HR,    "anim_time": 0,   "frames": hr_num_frames},
        {"type": 59, "w": MW,       "h": MH,       "x": X_M1,    "y": Y_MM,    "anim_time": 0,   "frames": mn_frames},
        {"type": 60, "w": MW,       "h": MH,       "x": X_M2,    "y": Y_MM,    "anim_time": 0,   "frames": mn_frames},
    ]
    out_dir = CUSTOM_DIR / "Chronos Mint"
    out_bin = out_dir / "Chronos_Mint.bin"
    pack_and_compress_watchface(entries, 0x00F00023, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


def main() -> int:
    previews = []
    for name, fn in [
        ("Chronos Classic (#10)", build_chronos_classic),
        ("Chronos Gold (#11)", build_chronos_gold),
        ("Chronos Mint (#8)", build_chronos_mint),
    ]:
        _, prev = fn()
        previews.append((name, prev))

    pad = 14
    gal = Image.new("RGB", (3 * (SCREEN_W + pad) + pad, SCREEN_H + 26 + 2 * pad), (14, 16, 20))
    d = ImageDraw.Draw(gal)
    for i, (name, im) in enumerate(previews):
        x0 = pad + i * (SCREEN_W + pad)
        d.text((x0, pad), f"{i + 1}. {name}", fill=(245, 220, 130))
        gal.paste(im, (x0, pad + 18))
    out = Path(r"C:\Users\feaz\.gemini\antigravity\brain\fd75253b-743b-4823-aa53-3efee121ff30\scratch\inspect_batch\chronos_3_faithful_preview.png")
    gal.save(out)
    print("Saved 3-up faithful Chronos gallery ->", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
