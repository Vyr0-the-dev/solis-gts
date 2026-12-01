#!/usr/bin/env python3
"""
Open-Heart Tourbillon Animated Watchface Compiler (sn_no=0x00F00012):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Haute Horlogerie 4-layer mechanical depth architecture:
  1. Type 17 (240x280 static RLE): Brushed dark-titanium 8-screw bezel, vertical Cotes de Geneve
     anthracite dial plate, applied rhodium/lume baton indices, and recessed 6-o'clock open-heart well.
  2. Type 24 (88x88 @ 76,150, 16 frames @ 100ms RLE): Sinusoidally oscillating 18k rose-gold balance
     wheel (theta = 44 deg * sin(2*pi*f/16)) with timing screws + breathing blued Breguet hairspring.
  3. Type 29 (88x88 @ 76,150, 12 frames @ 100ms RLE — draws OVER Type 24): Stepping 12-tooth blued
     escapement wheel + fixed satin-steel tourbillon bridge & central ruby jewel chaton.
  4. Types 1, 2, 3 (Pass 3 RAW): Rotating faceted rhodium sword Hour/Minute hands + vermilion sweep
     Second hand gliding smoothly over the animated tourbillon cage.
  5. Dynamic 9-o'clock Weekday/Day (Types 15, 13) & 3-o'clock Battery % (Types 33, 34).
- Strict ascending entries: 1 < 2 < 3 < 10 < 13 < 15 < 17 < 24 < 29 < 33 < 34.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_cartier_santos import composite_rotated_hand, draw_screw, render_hand_sprite
from lunar_common import (
    REPO_ROOT,
    SCREEN_H,
    SCREEN_W,
    make_digit_14_table,
    make_weekday_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

SN_NO = 0x00F00012
OUT_DIR = REPO_ROOT / "watchfaces" / "custom" / "Open Heart Tourbillon"

CENTER_X = 120
CENTER_Y = 140
CAGE_X = 76
CAGE_Y = 150
CAGE_SZ = 88
CAGE_CX = CAGE_X + CAGE_SZ // 2   # 120
CAGE_CY = CAGE_Y + CAGE_SZ // 2   # 194

DIAL_DARK = (18, 20, 25)
WELL_BG = (8, 9, 12)
BOX_BG = (14, 16, 20)
COL_ICE = (238, 242, 248)
COL_GOLD = (232, 182, 106)
COL_GOLD_DARK = (148, 104, 48)
COL_RUBY = (238, 28, 78)
COL_STEEL = (196, 202, 212)
COL_VERMILION = (255, 59, 31)


def rgba_to_colorkey_rgb(rgba: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Downsample 4x RGBA sprite to RGB with crisp alpha cutoff and non-zero RGB565 colorkey clamp."""
    down = rgba.resize((target_w, target_h), Image.Resampling.LANCZOS)
    out = Image.new("RGB", (target_w, target_h), (0, 0, 0))
    dpx = down.load()
    opx = out.load()
    for y in range(target_h):
        for x in range(target_w):
            r, g, b, a = dpx[x, y]
            if a >= 118:
                scale = 255.0 / max(a, 1)
                rr = min(255, int(r * scale * 0.92))
                gg = min(255, int(g * scale * 0.92))
                bb = min(255, int(b * scale * 0.92))
                if (rr >> 3) == 0 and (gg >> 2) == 0 and (bb >> 3) == 0:
                    bb = 12
                opx[x, y] = (rr, gg, bb)
    return out


def build_background() -> Image.Image:
    """Render 4x supersampled brushed dark-titanium skeleton watch chassis."""
    s = 4
    sw, sh = SCREEN_W * s, SCREEN_H * s
    im = Image.new("RGBA", (sw, sh), (44, 48, 56, 255))
    d = ImageDraw.Draw(im)

    # Brushed titanium outer bezel gradient
    for y in range(sh):
        t = y / sh
        v = int(66 - 18 * math.sin(t * math.pi) + 8 * math.cos(t * math.pi * 2.0))
        d.line([(0, y), (sw, y)], fill=(v, v + 3, v + 8, 255))

    rng = random.Random(42)
    px = im.load()
    col_grain = [rng.randint(-3, 3) for _ in range(sw)]
    for y in range(sh):
        for x in range(sw):
            r, g, b, _ = px[x, y]
            g_off = col_grain[x]
            px[x, y] = (max(0, min(255, r + g_off)), max(0, min(255, g + g_off)), max(0, min(255, b + g_off)), 255)

    d = ImageDraw.Draw(im)
    d.rounded_rectangle([(2 * s, 2 * s), (sw - 2 * s, sh - 2 * s)], radius=24 * s, outline=(112, 118, 130, 255), width=s)
    d.rounded_rectangle([(13 * s, 13 * s), (sw - 13 * s, sh - 13 * s)], radius=16 * s, fill=(10, 11, 14, 255))

    # Inner dial plate with vertical Cotes de Geneve ribs
    dx0, dy0, dx1, dy1 = 16 * s, 16 * s, sw - 16 * s, sh - 16 * s
    d.rounded_rectangle([(dx0, dy0), (dx1, dy1)], radius=14 * s, fill=DIAL_DARK + (255,))
    stripe_w = 14 * s
    for sx in range(dx0, dx1, stripe_w):
        for i in range(stripe_w):
            u = i / max(1, stripe_w - 1)
            shade = int(17 + 7 * math.sin(u * math.pi))
            x_cur = sx + i
            if x_cur < dx1:
                d.line([(x_cur, dy0 + 2 * s), (x_cur, dy1 - 2 * s)], fill=(shade, shade + 2, shade + 6, 255))

    # 8 titanium bezel screws
    for sx, sy, sdeg in [
        (52 * s, 7 * s, 30), (sw - 52 * s, 7 * s, -30),
        (52 * s, sh - 7 * s, -45), (sw - 52 * s, sh - 7 * s, 25),
        (7 * s, 62 * s, 15), (7 * s, sh - 62 * s, -50),
        (sw - 7 * s, 62 * s, -20), (sw - 7 * s, sh - 62 * s, 40),
    ]:
        draw_screw(d, sx, sy, 3.0 * s, sdeg)

    # Minute ticks & 12 applied luminous baton hour markers (skipping 6 o'clock where tourbillon sits)
    cx, cy = CENTER_X * s, CENTER_Y * s
    for m in range(60):
        ang = math.radians(m * 6.0 - 90.0)
        r_out = 104 * s
        r_in = (97 * s) if (m % 5 == 0) else (100 * s)
        # Keep clear of tourbillon rim at 6 o'clock
        if 25 <= m <= 35:
            continue
        col = (160, 168, 180, 255) if (m % 5 == 0) else (76, 82, 94, 255)
        w_ln = 2 * s if (m % 5 == 0) else s
        d.line(
            [(cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in),
             (cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out)],
            fill=col,
            width=w_ln,
        )

    for hr in range(12):
        if hr in (3, 6, 9):
            continue
        ang = math.radians(hr * 30.0 - 90.0)
        ux, uy = math.cos(ang), math.sin(ang)
        px_n, py_n = -uy, ux
        r1, r2 = 84 * s, 95 * s
        hw = 2.6 * s if hr == 0 else 2.0 * s
        poly = [
            (cx + ux * r1 - px_n * hw, cy + uy * r1 - py_n * hw),
            (cx + ux * r2 - px_n * hw, cy + uy * r2 - py_n * hw),
            (cx + ux * r2 + px_n * hw, cy + uy * r2 + py_n * hw),
            (cx + ux * r1 + px_n * hw, cy + uy * r1 + py_n * hw),
        ]
        d.polygon(poly, fill=(224, 230, 240, 255), outline=(70, 76, 88, 255))

    # 9-o'clock Date Frame (x=24..80, y=130..150) & 3-o'clock Battery Frame (x=160..216, y=130..150)
    d.rounded_rectangle([(24 * s, 129 * s), (82 * s, 151 * s)], radius=5 * s, fill=BOX_BG + (255,), outline=(86, 94, 108, 255), width=s)
    d.rounded_rectangle([(158 * s, 129 * s), (216 * s, 151 * s)], radius=5 * s, fill=BOX_BG + (255,), outline=(86, 94, 108, 255), width=s)

    # 6-o'clock Recessed Open-Heart Tourbillon Well (center 120,194, radius 43)
    tcx, tcy, tr = CAGE_CX * s, CAGE_CY * s, 43 * s
    d.ellipse([(tcx - tr - 4 * s, tcy - tr - 4 * s), (tcx + tr + 4 * s, tcy + tr + 4 * s)], fill=(68, 74, 86, 255))
    d.ellipse([(tcx - tr - 2 * s, tcy - tr - 2 * s), (tcx + tr + 2 * s, tcy + tr + 2 * s)], fill=(176, 182, 194, 255))
    d.ellipse([(tcx - tr, tcy - tr), (tcx + tr, tcy + tr)], fill=WELL_BG + (255,))
    # Subtle perlage circles inside movement baseplate
    for pr in (14, 26, 36):
        d.ellipse([(tcx - pr * s, tcy - pr * s), (tcx + pr * s, tcy + pr * s)], outline=(20, 23, 30, 255), width=s)

    bg = im.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    brand = render_colorkey_text_frame("SOLIS", 56, 16, "georgiab.ttf", 12, COL_ICE, DIAL_DARK)
    sub = render_colorkey_text_frame("TOURBILLON", 78, 13, "bahnschrift.ttf", 9, COL_GOLD, DIAL_DARK, axes=[600, 100])
    bg = paste_colorkey(bg, brand, (92, 66))
    bg = paste_colorkey(bg, sub, (81, 83))
    return bg


def make_balance_wheel_frames() -> list[Image.Image]:
    """
    Type 24 (88x88, 4 frames @ 500ms = 2.0s cycle, tuned natively for hardware 2.00 Hz GUI tick!):
      - Frame 0 (-42 deg) & Frame 2 (+42 deg): Zero angular velocity turnaround extremes -> razor-sharp spokes & screws!
      - Frame 1 (0 deg -> +) & Frame 3 (0 deg -> -): Peak velocity impulse through dead-center -> 180-deg shutter motion-blur arcs!
    """
    s = 4
    sz = CAGE_SZ * s
    cx = sz / 2.0
    cy = sz / 2.0
    frames: list[Image.Image] = []

    # (center_theta_deg, is_whipping_blur_dir, spring_scale)
    states = [
        (-42.0, 0,  0.89),   # Tick 0: Sharp extreme left, hairspring coiled tight
        (  0.0, +1, 1.00),   # Tick 1: High-speed whip rightward through 0 deg (shutter blur!)
        (+42.0, 0,  1.11),   # Tick 2: Sharp extreme right, hairspring expanded
        (  0.0, -1, 1.00),   # Tick 3: High-speed whip leftward through 0 deg (shutter blur!)
    ]

    r_outer = 33.0 * s
    r_inner = 27.5 * s

    for theta_deg, blur_dir, spring_scale in states:
        rgba = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        d = ImageDraw.Draw(rgba)

        if blur_dir != 0:
            # Render 7-sample motion-blur trail across [-22..+12 deg] along velocity vector!
            samples = [-22.0, -16.0, -10.0, -5.0, 0.0, +5.0, +10.0]
            alphas  = [  55,    85,   120,  165, 235,  160,  100]
            for off_deg, a_val in zip(samples, alphas):
                ang_base = theta_deg + off_deg * blur_dir
                for k in range(3):
                    ang = math.radians(ang_base + k * 120.0)
                    ux, uy = math.cos(ang), math.sin(ang)
                    nx, ny = -uy * 2.1 * s, ux * 2.1 * s
                    spoke = [
                        (cx + ux * 6 * s - nx, cy + uy * 6 * s - ny),
                        (cx + ux * r_inner - nx * 0.7, cy + uy * r_inner - ny * 0.7),
                        (cx + ux * r_inner + nx * 0.7, cy + uy * r_inner + ny * 0.7),
                        (cx + ux * 6 * s + nx, cy + uy * 6 * s + ny),
                    ]
                    d.polygon(spoke, fill=COL_GOLD + (a_val,))
                for m in range(8):
                    ang = math.radians(ang_base + m * 45.0 + 22.5)
                    sx = cx + math.cos(ang) * (r_outer + 2.2 * s)
                    sy = cy + math.sin(ang) * (r_outer + 2.2 * s)
                    d.ellipse([(sx - 2.2 * s, sy - 2.2 * s), (sx + 2.2 * s, sy + 2.2 * s)], fill=COL_GOLD + (int(a_val * 0.8),))
        else:
            # Crisp stationary turnaround extreme
            for k in range(3):
                ang = math.radians(theta_deg + k * 120.0)
                ux, uy = math.cos(ang), math.sin(ang)
                nx, ny = -uy * 2.2 * s, ux * 2.2 * s
                spoke = [
                    (cx + ux * 6 * s - nx, cy + uy * 6 * s - ny),
                    (cx + ux * r_inner - nx * 0.7, cy + uy * r_inner - ny * 0.7),
                    (cx + ux * r_inner + nx * 0.7, cy + uy * r_inner + ny * 0.7),
                    (cx + ux * 6 * s + nx, cy + uy * 6 * s + ny),
                ]
                d.polygon(spoke, fill=COL_GOLD + (255,))
            for m in range(8):
                ang = math.radians(theta_deg + m * 45.0 + 22.5)
                sx = cx + math.cos(ang) * (r_outer + 2.2 * s)
                sy = cy + math.sin(ang) * (r_outer + 2.2 * s)
                d.ellipse([(sx - 2.4 * s, sy - 2.4 * s), (sx + 2.4 * s, sy + 2.4 * s)], fill=COL_GOLD + (255,), outline=COL_GOLD_DARK + (255,), width=max(1, s // 2))

        # Balance wheel gold rim (always gleaming continuous ring)
        d.ellipse([(cx - r_outer, cy - r_outer), (cx + r_outer, cy + r_outer)], outline=COL_GOLD + (255,), width=int(5.2 * s))
        d.ellipse([(cx - r_outer + 1.5 * s, cy - r_outer + 1.5 * s), (cx + r_outer - 1.5 * s, cy + r_outer - 1.5 * s)], outline=(255, 218, 152, 255), width=int(1.6 * s))

        # Breathing blued-steel Breguet hairspring spiral
        pts = []
        turns = 3.2
        steps = 90
        for st in range(steps + 1):
            u = st / steps
            a = u * turns * 2.0 * math.pi + math.radians(theta_deg * 0.45)
            rr = (5.0 + 13.8 * u * spring_scale) * s
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        d.line(pts, fill=(78, 180, 255, 255), width=int(1.6 * s))

        frames.append(rgba_to_colorkey_rgb(rgba, CAGE_SZ, CAGE_SZ))

    return frames


def make_bridge_and_escapement_frames() -> list[Image.Image]:
    """
    Type 29 (88x88, 8 frames @ 500ms, phase-locked to Type 24's 4 frames!):
      - Even ticks (0, 2, 4, 6): Balance is at turnaround extreme -> escapement wheel locked stationary!
      - Odd ticks  (1, 3, 5, 7): Balance whips through 0 deg -> escapement wheel snaps +15 deg with impulse glint!
    """
    s = 4
    sz = CAGE_SZ * s
    cx = sz / 2.0
    cy = sz / 2.0
    frames: list[Image.Image] = []

    ecx = cx + 19.0 * s
    ecy = cy - 17.0 * s
    er = 12.8 * s

    for f in range(8):
        step_idx = (f + 1) // 2
        esc_deg = step_idx * 15.0   # 12-tooth symmetry: 4 steps x 7.5 / 15 deg wraps seamlessly mod 30 deg!
        is_impulse = (f % 2) == 1

        rgba = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        d = ImageDraw.Draw(rgba)

        # 12-tooth blued-steel escapement star wheel (with motion glint on odd impulse ticks)
        for t in range(12):
            if is_impulse:
                a_trail = math.radians(esc_deg - 8.0 + t * 30.0)
                d.line(
                    [(ecx + math.cos(a_trail) * 6.0 * s, ecy + math.sin(a_trail) * 6.0 * s),
                     (ecx + math.cos(a_trail) * er, ecy + math.sin(a_trail) * er)],
                    fill=(38, 96, 176, 160),
                    width=int(1.5 * s),
                )
            a1 = math.radians(esc_deg + t * 30.0)
            a2 = math.radians(esc_deg + t * 30.0 + 11.0)
            tooth = [
                (ecx + math.cos(a1) * 5.0 * s, ecy + math.sin(a1) * 5.0 * s),
                (ecx + math.cos(a1 + 0.08) * er, ecy + math.sin(a1 + 0.08) * er),
                (ecx + math.cos(a2) * 7.5 * s, ecy + math.sin(a2) * 7.5 * s),
            ]
            d.polygon(tooth, fill=(68, 158, 250, 255) if is_impulse else (54, 138, 228, 255))

        d.ellipse([(ecx - 6.0 * s, ecy - 6.0 * s), (ecx + 6.0 * s, ecy + 6.0 * s)], outline=(104, 188, 255, 255), width=int(1.6 * s))
        d.ellipse([(ecx - 2.5 * s, ecy - 2.5 * s), (ecx + 2.5 * s, ecy + 2.5 * s)], fill=(255, 64, 112, 255) if is_impulse else COL_RUBY + (255,))

        # Fixed horizontal satin-brushed steel Tourbillon Bridge spanning across center
        d.polygon([
            (cx - 41 * s, cy - 3.2 * s),
            (cx - 11 * s, cy - 4.8 * s),
            (cx + 11 * s, cy + -4.8 * s),
            (cx + 41 * s, cy - 3.2 * s),
            (cx + 41 * s, cy + 3.2 * s),
            (cx + 11 * s, cy + 4.8 * s),
            (cx - 11 * s, cy + 4.8 * s),
            (cx - 41 * s, cy + 3.2 * s),
        ], fill=COL_STEEL + (255,), outline=(82, 88, 100, 255))
        d.line([(cx - 38 * s, cy - 1.2 * s), (cx + 38 * s, cy - 1.2 * s)], fill=(238, 242, 248, 255), width=s)

        draw_screw(d, cx - 35 * s, cy, 2.4 * s, 25)
        draw_screw(d, cx + 35 * s, cy, 2.4 * s, -25)
        d.ellipse([(cx - 7.2 * s, cy - 7.2 * s), (cx + 7.2 * s, cy + 7.2 * s)], fill=COL_GOLD + (255,), outline=COL_GOLD_DARK + (255,), width=s)
        d.ellipse([(cx - 4.4 * s, cy - 4.4 * s), (cx + 4.4 * s, cy + 4.4 * s)], fill=COL_RUBY + (255,))
        glint_r = 2.4 * s if is_impulse else 1.7 * s
        d.ellipse([(cx - glint_r, cy - glint_r), (cx - 0.2 * s, cy - 0.2 * s)], fill=(255, 196, 214, 255))

        frames.append(rgba_to_colorkey_rgb(rgba, CAGE_SZ, CAGE_SZ))

    return frames


def build_open_heart_tourbillon() -> Path:
    print("Building Open-Heart Tourbillon (16f Balance Wheel + 12f Escapement/Bridge + Analog Hands, RLE)...")
    bg = build_background()

    # Analog hands (Pass 3 RAW — glide smoothly over the open-heart tourbillon!)
    h_w, h_h, h_pivot = 16, 68, 54
    hour_hand = render_hand_sprite(
        h_w, h_h, h_pivot,
        left_poly=[(0, 12), (-5.0, 2), (-5.2, -34), (0, -52)],
        right_poly=[(0, 12), (5.0, 2), (5.2, -34), (0, -52)],
        col_light=(238, 242, 248),
        col_dark=(138, 146, 160),
    )

    m_w, m_h, m_pivot = 14, 96, 80
    min_hand = render_hand_sprite(
        m_w, m_h, m_pivot,
        left_poly=[(0, 14), (-3.8, 2), (-4.0, -58), (0, -78)],
        right_poly=[(0, 14), (3.8, 2), (4.0, -58), (0, -78)],
        col_light=(242, 246, 252),
        col_dark=(144, 152, 166),
    )

    s_w, s_h, s_pivot = 12, 112, 90
    sec_hand = render_hand_sprite(
        s_w, s_h, s_pivot,
        left_poly=[(0, 20), (-1.3, 20), (-0.9, -84), (0, -88)],
        right_poly=[(0, 20), (1.3, 20), (0.9, -84), (0, -88)],
        col_light=(255, 86, 58),
        col_dark=(196, 32, 18),
        with_pinion=False,
    )
    sd = ImageDraw.Draw(sec_hand)
    sd.ellipse([(3, s_pivot - 3), (9, s_pivot + 3)], fill=COL_GOLD, outline=COL_GOLD_DARK)
    sd.ellipse([(5, s_pivot - 1), (7, s_pivot + 1)], fill=COL_RUBY)

    # 9-o'clock Weekday + Day (x=28..58 THU, x=60..78 26, y=133)
    BOX_H = 14
    Y_BOX = 133
    week_frames = make_weekday_14_table(30, BOX_H, "bahnschrift.ttf", 10, COL_GOLD, BOX_BG, axes=[600, 100])
    day_frames = make_digit_14_table(9, BOX_H, "bahnschrift.ttf", 11, COL_ICE, BOX_BG, axes=[650, 100])

    # 3-o'clock Battery % (x=166..193 3x9=27, '%' @ 195, y=133)
    batt_frames = make_digit_14_table(9, BOX_H, "bahnschrift.ttf", 11, COL_ICE, BOX_BG, axes=[650, 100])
    pct_frame = render_colorkey_text_frame("%", 10, BOX_H, "bahnschrift.ttf", 10, COL_GOLD, BOX_BG, axes=[650, 100])

    bal_frames = make_balance_wheel_frames()
    esc_frames = make_bridge_and_escapement_frames()

    # Type 10 preview (10:10:36 pose showing unobstructed tourbillon)
    prev = bg.copy()
    prev = paste_colorkey(prev, week_frames[11], (28, Y_BOX))
    prev = paste_colorkey(prev, day_frames[5], (60, Y_BOX))
    prev = paste_colorkey(prev, day_frames[9], (69, Y_BOX))
    prev = paste_colorkey(prev, batt_frames[11], (166 + 4, Y_BOX))
    prev = paste_colorkey(prev, batt_frames[7], (166 + 13, Y_BOX))
    prev = paste_colorkey(prev, pct_frame, (195, Y_BOX))
    prev = paste_colorkey(prev, bal_frames[0], (CAGE_X, CAGE_Y))
    prev = paste_colorkey(prev, esc_frames[1], (CAGE_X, CAGE_Y))
    prev = composite_rotated_hand(prev, hour_hand, h_pivot, 305.0)
    prev = composite_rotated_hand(prev, min_hand, m_pivot, 60.0)
    prev = composite_rotated_hand(prev, sec_hand, s_pivot, 218.0)

    entries_meta = [
        {"type": 1,  "w": h_w,      "h": h_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": h_pivot, "frames": [hour_hand]},
        {"type": 2,  "w": m_w,      "h": m_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": m_pivot, "frames": [min_hand]},
        {"type": 3,  "w": s_w,      "h": s_h,      "x": CENTER_X, "y": CENTER_Y, "pivot_y": s_pivot, "frames": [sec_hand]},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,        "y": 0,        "anim_time": 0,     "frames": [prev]},
        {"type": 13, "w": 9,        "h": BOX_H,    "x": 60,       "y": Y_BOX,    "anim_time": 0,     "frames": day_frames},
        {"type": 15, "w": 30,       "h": BOX_H,    "x": 28,       "y": Y_BOX,    "anim_time": 0,     "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,        "y": 0,        "anim_time": 0,     "frames": [bg]},
        {"type": 24, "w": CAGE_SZ,  "h": CAGE_SZ,  "x": CAGE_X,   "y": CAGE_Y,   "anim_time": 100,   "frames": bal_frames},
        {"type": 29, "w": CAGE_SZ,  "h": CAGE_SZ,  "x": CAGE_X,   "y": CAGE_Y,   "anim_time": 100,   "frames": esc_frames},
        {"type": 33, "w": 9,        "h": BOX_H,    "x": 166,      "y": Y_BOX,    "anim_time": 0,     "frames": batt_frames},
        {"type": 34, "w": 10,       "h": BOX_H,    "x": 195,      "y": Y_BOX,    "anim_time": 0,     "frames": [pct_frame]},
    ]

    out_bin = OUT_DIR / "Open_Heart_Tourbillon.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, OUT_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_open_heart_tourbillon()
