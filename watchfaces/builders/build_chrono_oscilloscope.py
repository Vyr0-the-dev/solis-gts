#!/usr/bin/env python3
"""
Chrono Oscilloscope Animated Watchface Compiler (sn_no=0x00F00011):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Dual-purpose EEM showcase & live hardware FPS benchmark:
  1. Pure #000000 AMOLED instrument chassis with recessed phosphor-CRT oscilloscope bay & polar radar bay.
  2. Crisp ice-white HH:MM (Types 4, 5) + live ticking vermilion Seconds (Type 6).
  3. Type 24 (200x74 @ 20,126): 20-frame seamless (2*pi*f/20) dual-trace harmonic oscilloscope wave
     (phosphor emerald + phase-shifted cyan + traveling trigger bead) @ anim_time=100ms.
  4. Type 29 (64x64 @ 20,208): 15-frame seamless 360-deg polar vector radar sweep @ anim_time=100ms
     (polyrhythmic LCM(20, 15) = 60 ticks cycle with Type 24).
  5. Dynamic Weekday/Day/Month (Types 15/13/12), Battery % (Types 33/34), Steps (Type 25), and HR (Type 19).
- Strict ascending entries: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 19 < 24 < 25 < 29 < 33 < 34.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lunar_common import (
    REPO_ROOT,
    SCREEN_H,
    SCREEN_W,
    make_digit_14_table,
    make_month_24_table,
    make_weekday_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

SN_NO = 0x00F00011
OUT_DIR = REPO_ROOT / "watchfaces" / "custom" / "Chrono Oscilloscope"

BG_BLACK = (0, 0, 0)
PILL_BG = (14, 16, 20)
PILL_RIM = (38, 44, 54)
CRT_BG = (6, 12, 10)
CRT_GRID = (16, 30, 24)
CRT_RIM = (34, 54, 46)

COL_ICE = (242, 246, 250)
COL_VERMILION = (255, 59, 31)
COL_EMERALD = (18, 246, 138)
COL_CYAN = (42, 204, 255)
COL_MUTED = (132, 142, 156)


def clamp_colorkey_rgb(r: float, g: float, b: float) -> tuple[int, int, int]:
    """Ensure visible sprite pixels never quantize to 0x0000 in RGB565-BE."""
    ri = max(0, min(255, int(round(r))))
    gi = max(0, min(255, int(round(g))))
    bi = max(0, min(255, int(round(b))))
    if (ri >> 3) == 0 and (gi >> 2) == 0 and (bi >> 3) == 0:
        gi = 8
    return (ri, gi, bi)


def build_background() -> Image.Image:
    """Render 4x supersampled AMOLED oscilloscope & telemetry chassis."""
    s = 4
    im = Image.new("RGB", (SCREEN_W * s, SCREEN_H * s), BG_BLACK)
    d = ImageDraw.Draw(im)

    # Outer subtle titanium bezel hairline
    d.rounded_rectangle(
        [(3 * s, 3 * s), ((SCREEN_W - 4) * s, (SCREEN_H - 4) * s)],
        radius=28 * s,
        outline=(26, 30, 38),
        width=s,
    )

    # Top header capsule (y=12..38): Weekday · Day Month | Batt %
    d.rounded_rectangle(
        [(14 * s, 12 * s), ((SCREEN_W - 14) * s, 38 * s)],
        radius=13 * s,
        fill=PILL_BG,
        outline=PILL_RIM,
        width=s,
    )
    d.ellipse([(61 * s, 24 * s), (63 * s, 26 * s)], fill=COL_MUTED)
    d.line([(164 * s, 17 * s), (164 * s, 33 * s)], fill=PILL_RIM, width=s)

    # Seconds side badge (x=176..226, y=54..108)
    d.rounded_rectangle(
        [(176 * s, 54 * s), (226 * s, 108 * s)],
        radius=11 * s,
        fill=PILL_BG,
        outline=(72, 28, 24),
        width=s,
    )

    # Main CRT Oscilloscope Bay (x=14..226, y=120..204 -> inner wave 200x72 @ 20,126)
    d.rounded_rectangle(
        [(14 * s, 120 * s), (226 * s, 204 * s)],
        radius=12 * s,
        fill=CRT_BG,
        outline=CRT_RIM,
        width=s,
    )
    # CRT oscilloscope graticule grid lines & center tick subdivisions
    for gx in range(20, 221, 25):
        col = (24, 46, 36) if gx == 120 else CRT_GRID
        d.line([(gx * s, 124 * s), (gx * s, 200 * s)], fill=col, width=s)
    for gy in (144, 162, 180):
        col = (24, 46, 36) if gy == 162 else CRT_GRID
        d.line([(18 * s, gy * s), (222 * s, gy * s)], fill=col, width=s)
    for tx in range(20, 221, 5):
        d.line([(tx * s, 160 * s), (tx * s, 164 * s)], fill=(30, 58, 46), width=s)

    # Bottom-left Polar Radar Scope Bay (x=16..88, y=208..272 -> inner 64x60 / 60x60 @ 22,210)
    cx, cy, rr = 52 * s, 240 * s, 30 * s
    d.ellipse([(cx - rr - 2 * s, cy - rr - 2 * s), (cx + rr + 2 * s, cy + rr + 2 * s)], fill=CRT_BG, outline=CRT_RIM, width=s)
    d.ellipse([(cx - int(rr * 0.55), cy - int(rr * 0.55)), (cx + int(rr * 0.55), cy + int(rr * 0.55))], outline=CRT_GRID, width=s)
    d.line([(cx - rr, cy), (cx + rr, cy)], fill=CRT_GRID, width=s)
    d.line([(cx, cy - rr), (cx, cy + rr)], fill=CRT_GRID, width=s)

    # Bottom-right Telemetry Capsules: Steps (y=210..238) & Heart Rate (y=244..272)
    d.rounded_rectangle([(96 * s, 210 * s), (226 * s, 238 * s)], radius=9 * s, fill=PILL_BG, outline=PILL_RIM, width=s)
    d.rounded_rectangle([(96 * s, 244 * s), (226 * s, 272 * s)], radius=9 * s, fill=PILL_BG, outline=PILL_RIM, width=s)

    # Crisp micro-labels inside telemetry pills & SEC badge
    bg = im.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    lbl_sec = render_colorkey_text_frame("SEC", 34, 12, "bahnschrift.ttf", 9, COL_MUTED, PILL_BG, axes=[600, 100])
    lbl_stp = render_colorkey_text_frame("STP", 28, 16, "bahnschrift.ttf", 10, COL_EMERALD, PILL_BG, axes=[600, 100])
    lbl_bpm = render_colorkey_text_frame("BPM", 30, 16, "bahnschrift.ttf", 10, COL_VERMILION, PILL_BG, axes=[600, 100])
    bg = paste_colorkey(bg, lbl_sec, (184, 58))
    bg = paste_colorkey(bg, lbl_stp, (104, 216))
    bg = paste_colorkey(bg, lbl_bpm, (104, 250))
    return bg


def make_oscilloscope_frames(w: int = 200, h: int = 72, num_frames: int = 20) -> list[Image.Image]:
    """
    Render 20 seamless RLE-friendly dual-trace harmonic wave frames on pure 0x0000 colorkey.
    Quantizing intensity into clean phosphor bands keeps scanline RLE compact & ultra-fast.
    """
    frames: list[Image.Image] = []
    mid_y = h / 2.0

    for f in range(num_frames):
        phase = (2.0 * math.pi * f) / num_frames
        im = Image.new("RGB", (w, h), BG_BLACK)
        px = im.load()

        # Precompute y positions for primary emerald, CRT persistence ghost (f-1), & secondary cyan traces
        prev_phase = (2.0 * math.pi * ((f - 1) % num_frames)) / num_frames
        y_main = []
        y_ghost = []
        y_sub = []
        for x in range(w):
            u = x / w
            env = math.sin(math.pi * u) ** 0.65
            v1 = math.sin(2.0 * math.pi * 2.0 * u - phase) * 0.72 + math.sin(2.0 * math.pi * 4.0 * u - 2.0 * phase) * 0.28
            vg = math.sin(2.0 * math.pi * 2.0 * u - prev_phase) * 0.72 + math.sin(2.0 * math.pi * 4.0 * u - 2.0 * prev_phase) * 0.28
            v2 = math.cos(2.0 * math.pi * 1.0 * u + phase) * 0.55 + math.sin(2.0 * math.pi * 3.0 * u - phase) * 0.25
            y_main.append(mid_y - v1 * env * (h * 0.39))
            y_ghost.append(mid_y - vg * env * (h * 0.39))
            y_sub.append(mid_y - v2 * env * (h * 0.30))

        # Draw subtle CRT phosphor persistence ghost of previous 500ms beat first!
        for x in range(w):
            yg = y_ghost[x]
            yg_next = y_ghost[min(w - 1, x + 1)]
            for y in range(max(0, int(min(yg, yg_next)) - 1), min(h, int(max(yg, yg_next)) + 2)):
                px[x, y] = clamp_colorkey_rgb(8, 56, 34)

        # Draw secondary cyan trace first (crisp 3-level anti-aliased phosphor)
        for x in range(w):
            ym = y_sub[x]
            ym_next = y_sub[min(w - 1, x + 1)]
            ylo = int(min(ym, ym_next)) - 2
            yhi = int(max(ym, ym_next)) + 2
            seg_len = math.hypot(1.0, ym_next - ym)
            for y in range(max(0, ylo), min(h, yhi + 1)):
                dist = abs(y - 0.5 * (ym + ym_next)) / max(1.0, 0.55 * seg_len)
                if dist < 0.70:
                    px[x, y] = clamp_colorkey_rgb(36, 188, 240)
                elif dist < 1.35:
                    px[x, y] = clamp_colorkey_rgb(14, 72, 96)

        # Draw primary emerald phosphor trace on top
        for x in range(w):
            ym = y_main[x]
            ym_next = y_main[min(w - 1, x + 1)]
            ylo = int(min(ym, ym_next)) - 3
            yhi = int(max(ym, ym_next)) + 3
            seg_len = math.hypot(1.0, ym_next - ym)
            for y in range(max(0, ylo), min(h, yhi + 1)):
                dist = abs(y - 0.5 * (ym + ym_next)) / max(1.0, 0.55 * seg_len)
                if dist < 0.65:
                    px[x, y] = COL_EMERALD
                elif dist < 1.25:
                    px[x, y] = clamp_colorkey_rgb(12, 132, 76)
                elif dist < 1.85 and px[x, y] == BG_BLACK:
                    px[x, y] = clamp_colorkey_rgb(8, 44, 28)

        # Traveling bright vermilion/white trigger node riding the wave
        bx = int(((f / num_frames) * (w - 16)) + 8)
        by = int(round(y_main[bx]))
        d = ImageDraw.Draw(im)
        d.ellipse([(bx - 4, by - 4), (bx + 4, by + 4)], fill=COL_VERMILION)
        d.ellipse([(bx - 2, by - 2), (bx + 2, by + 2)], fill=COL_ICE)
        frames.append(im)

    return frames


def make_polar_radar_frames(size: int = 56, num_frames: int = 15) -> list[Image.Image]:
    """Render 15 seamless polar radar sweep frames on pure 0x0000 colorkey."""
    frames: list[Image.Image] = []
    cx = (size - 1) / 2.0
    cy = (size - 1) / 2.0
    max_r = size / 2.0 - 2.0

    for f in range(num_frames):
        head_ang = (2.0 * math.pi * f) / num_frames - math.pi / 2.0
        im = Image.new("RGB", (size, size), BG_BLACK)
        px = im.load()

        for y in range(size):
            for x in range(size):
                dx = x - cx
                dy = y - cy
                r = math.hypot(dx, dy)
                if r > max_r or r < 2.0:
                    continue
                ang = math.atan2(dy, dx)
                # Angular distance behind head_ang in [0, 2*pi) — 80-deg phosphor persistence cone bridges 60-deg steps seamlessly!
                diff = (head_ang - ang) % (2.0 * math.pi)
                if diff < 0.22:
                    px[x, y] = COL_EMERALD
                elif diff < 0.72:
                    px[x, y] = clamp_colorkey_rgb(12, 134, 78)
                elif diff < 1.38:
                    px[x, y] = clamp_colorkey_rgb(8, 56, 36)

        # Crisp sweep needle & glowing target blip
        d = ImageDraw.Draw(im)
        nx = cx + math.cos(head_ang) * (max_r - 1)
        ny = cy + math.sin(head_ang) * (max_r - 1)
        d.line([(cx, cy), (nx, ny)], fill=COL_ICE, width=1)

        # Target blip at 45 deg pulsing when swept
        t_ang = -0.55
        t_diff = (head_ang - t_ang) % (2.0 * math.pi)
        tx = int(round(cx + math.cos(t_ang) * (max_r * 0.62)))
        ty = int(round(cy + math.sin(t_ang) * (max_r * 0.62)))
        blip_col = COL_VERMILION if t_diff < 1.6 else clamp_colorkey_rgb(92, 24, 18)
        d.ellipse([(tx - 2, ty - 2), (tx + 2, ty + 2)], fill=blip_col)
        d.ellipse([(int(cx) - 2, int(cy) - 2), (int(cx) + 2, int(cy) + 2)], fill=COL_VERMILION)
        frames.append(im)

    return frames


def build_chrono_oscilloscope() -> Path:
    print("Building Chrono Oscilloscope (20f Dual-Trace Wave + 15f Polar Radar + Live Seconds, RLE)...")
    bg = build_background()

    # Hero HH:MM (Types 4, 5) + Colon baked onto BG
    DIG_W, DIG_H = 34, 58
    hh_mm_frames = make_digit_14_table(DIG_W, DIG_H, "bahnschrift.ttf", 52, COL_ICE, BG_BLACK, axes=[650, 88])
    colon_im = render_colorkey_text_frame(":", 14, DIG_H, "bahnschrift.ttf", 50, COL_EMERALD, BG_BLACK, axes=[650, 88])
    X_HH, X_COLON, X_MM, Y_CLOCK = 14, 83, 98, 50
    bg = paste_colorkey(bg, colon_im, (X_COLON, Y_CLOCK - 2))

    # Live Seconds inside badge (Type 6: 2 digits x 18px = 36px at x=183..219, y=72..102)
    SEC_W, SEC_H = 18, 28
    sec_frames = make_digit_14_table(SEC_W, SEC_H, "bahnschrift.ttf", 24, COL_VERMILION, PILL_BG, axes=[650, 90])
    X_SEC, Y_SEC = 183, 73

    # Top bar: Weekday (x=24, w=34), Day (x=68, 2x9=18), Month (x=90, w=32), Battery (x=172, 3x9=27 + '%' @ 201)
    TOP_H = 16
    Y_TOP = 17
    week_frames = make_weekday_14_table(34, TOP_H, "bahnschrift.ttf", 11, COL_ICE, PILL_BG, axes=[600, 100])
    day_frames = make_digit_14_table(9, TOP_H, "bahnschrift.ttf", 12, COL_EMERALD, PILL_BG, axes=[650, 100])
    month_frames = make_month_24_table(32, TOP_H, "bahnschrift.ttf", 11, COL_MUTED, PILL_BG, axes=[600, 100])
    batt_frames = make_digit_14_table(9, TOP_H, "bahnschrift.ttf", 12, COL_ICE, PILL_BG, axes=[650, 100])
    pct_frame = render_colorkey_text_frame("%", 10, TOP_H, "bahnschrift.ttf", 11, COL_EMERALD, PILL_BG, axes=[650, 100])

    # Bottom telemetry: Steps (Type 25: 5 digits x 11px = 55px @ x=150, y=215) & HR (Type 19: 3 digits x 11px = 33px @ x=161, y=249)
    # Center-aligned boxes: Steps center = 150 + 27.5 = 177.5; HR center = 161 + 16.5 = 177.5!
    MET_W, MET_H = 11, 18
    step_frames = make_digit_14_table(MET_W, MET_H, "bahnschrift.ttf", 15, COL_ICE, PILL_BG, axes=[650, 95])
    hr_frames = make_digit_14_table(MET_W, MET_H, "bahnschrift.ttf", 15, COL_ICE, PILL_BG, axes=[650, 95])

    # Animated RLE layers tuned natively for hardware 500ms (2.00 Hz / 120 BPM) tick:
    # - 4-frame standing/traveling wave = brisk 2.0s period (90-deg phase jump + phosphor persistence ghost!)
    # - 6-frame polar radar = 3.0s full 360-deg sweep (60-deg step with 85-deg overlapping phosphor cone!)
    osc_frames = make_oscilloscope_frames(200, 72, num_frames=4)
    radar_frames = make_polar_radar_frames(56, num_frames=6)

    # Hardware-faithful Type 10 preview
    prev = bg.copy()
    prev = paste_colorkey(prev, week_frames[11], (24, Y_TOP))          # THU
    prev = paste_colorkey(prev, day_frames[5], (68, Y_TOP))            # 2
    prev = paste_colorkey(prev, day_frames[9], (77, Y_TOP))            # 6
    prev = paste_colorkey(prev, month_frames[22], (90, Y_TOP))         # NOV
    prev = paste_colorkey(prev, batt_frames[11], (172 + 4, Y_TOP))     # 8
    prev = paste_colorkey(prev, batt_frames[7], (172 + 13, Y_TOP))     # 4
    prev = paste_colorkey(prev, pct_frame, (201, Y_TOP))               # %
    prev = paste_colorkey(prev, hh_mm_frames[5], (X_HH, Y_CLOCK))      # 2
    prev = paste_colorkey(prev, hh_mm_frames[3], (X_HH + DIG_W, Y_CLOCK))  # 0
    prev = paste_colorkey(prev, hh_mm_frames[7], (X_MM, Y_CLOCK))      # 4
    prev = paste_colorkey(prev, hh_mm_frames[8], (X_MM + DIG_W, Y_CLOCK))  # 5
    prev = paste_colorkey(prev, sec_frames[6], (X_SEC, Y_SEC))         # 3
    prev = paste_colorkey(prev, sec_frames[10], (X_SEC + SEC_W, Y_SEC))# 7
    prev = paste_colorkey(prev, osc_frames[1], (20, 126))
    prev = paste_colorkey(prev, radar_frames[1], (24, 212))
    # Steps 8420 (4 digits in 5-digit box -> +5px) & HR 76 (2 digits in 3-digit box -> +5px)
    for idx, d_idx in enumerate([11, 7, 5, 3]):
        prev = paste_colorkey(prev, step_frames[d_idx], (150 + 5 + idx * MET_W, 215))
    for idx, d_idx in enumerate([10, 9]):
        prev = paste_colorkey(prev, hr_frames[d_idx], (161 + 5 + idx * MET_W, 249))

    entries_meta = [
        {"type": 4,  "w": DIG_W,    "h": DIG_H,    "x": X_HH, "y": Y_CLOCK, "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 5,  "w": DIG_W,    "h": DIG_H,    "x": X_MM, "y": Y_CLOCK, "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": X_SEC,"y": Y_SEC,   "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,       "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 32,       "h": TOP_H,    "x": 90,   "y": Y_TOP,   "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": 9,        "h": TOP_H,    "x": 68,   "y": Y_TOP,   "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 34,       "h": TOP_H,    "x": 24,   "y": Y_TOP,   "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,       "anim_time": 0,   "frames": [bg]},
        {"type": 19, "w": MET_W,    "h": MET_H,    "x": 161,  "y": 249,     "anim_time": 0,   "frames": hr_frames},
        {"type": 24, "w": 200,      "h": 72,       "x": 20,   "y": 126,     "anim_time": 100, "frames": osc_frames},
        {"type": 25, "w": MET_W,    "h": MET_H,    "x": 150,  "y": 215,     "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": 56,       "h": 56,       "x": 24,   "y": 212,     "anim_time": 100, "frames": radar_frames},
        {"type": 33, "w": 9,        "h": TOP_H,    "x": 172,  "y": Y_TOP,   "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 10,       "h": TOP_H,    "x": 201,  "y": Y_TOP,   "anim_time": 0,   "frames": [pct_frame]},
    ]

    out_bin = OUT_DIR / "Chrono_Oscilloscope.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, OUT_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_chrono_oscilloscope()
