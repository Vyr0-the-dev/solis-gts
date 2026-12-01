#!/usr/bin/env python3
"""
Ronin Sakura — Rounded-Square 16-Bit Pixel-Art Animated Watchface (sn_no=0x00F00015):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Engineered specifically for the watch's physical ROUNDED-SQUARE bezel (safe corner radius R=40px / gr=20):
  * Concentric Japanese crimson-lacquer inner border curving smoothly around all 4 rounded corners
    with pure #000000 outside so the canvas melts seamlessly into the curved glass bezel.
  * Bottom rounded-pill lacquer scroll HUD (x=22..218, y=220..266, R=16px) — zero corner clipping!
- 4-Layer Polyrhythmic 16-Bit Pixel-Art Scene (120x140 grid integer-scaled 2x -> 240x280):
  1. Type 17 (240x280 static RLE): Crimson-indigo Bayer-dithered twilight sky, giant blush harvest moon,
     overhanging sakura blossom branch, distant Mt. Fuji & vermilion Torii silhouette, cliff & pond.
  2. Type 24 (88x96 @ 54,116, 4 frames @ 100ms RLE): Lone Ronin Samurai in bamboo kasa hat & tattered
     crimson haori cloak — cloak, hachimaki ribbons, & silver susuki grass billow in the night wind while
     a moonlight glint slides along the curved katana blade!
  3. Type 29 (68x28 @ 144,178, 6 frames @ 100ms RLE): Shimmering moon & blossom reflection on dark water.
  4. Type 51 (196x140 @ 22,64, 7 frames @ 100ms RLE — TOPMOST LAYER!): Tumbling 2-tone pink sakura petals
     drifting diagonally IN FRONT OF the moon, sky, and Samurai (coprime LCM(4,6,7) = 84 beats = 42s!).
- Strict ascending entries: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 19 < 24 < 25 < 29 < 33 < 34 < 51.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_pixel_campfire import FONT_4X6, HERO_9X15, make_pixel_hud_text, upscale_nearest
from lunar_common import (
    DIGIT_CHARS,
    MONTHS,
    REPO_ROOT,
    SCREEN_H,
    SCREEN_W,
    WEEKDAYS,
    pack_and_compress_watchface,
    paste_colorkey,
)

SN_NO = 0x00F00015
OUT_DIR = REPO_ROOT / "watchfaces" / "custom" / "Ronin Sakura"

GW, GH, SCALE = 120, 140, 2
CORNER_GR = 19  # 19 * 2 = 38px rounded-square bezel curve!

# Hue-shifted Feudal Twilight & Sakura Palette (all non-transparent colors safe from 0x0000!)
C_TRANS = (0, 0, 0)
C_SKY_0 = (7, 6, 16)
C_SKY_1 = (16, 11, 28)
C_SKY_2 = (30, 16, 38)
C_SKY_3 = (52, 22, 48)
C_SKY_4 = (78, 30, 56)

C_FRAME_OUT = (46, 20, 34)
C_FRAME_IN = (92, 34, 52)

C_MOON_HI = (255, 246, 236)
C_MOON_MID = (248, 218, 210)
C_MOON_LO = (218, 164, 172)

C_SAKURA_HI = (255, 222, 234)
C_SAKURA_MID = (246, 132, 168)
C_SAKURA_DARK = (168, 52, 92)
C_BRANCH = (24, 14, 24)
C_BRANCH_LIT = (58, 32, 44)

C_FUJI_DARK = (20, 14, 32)
C_FUJI_SNOW = (188, 172, 198)
C_TORII = (156, 34, 48)

C_WATER_0 = (10, 10, 24)
C_WATER_1 = (20, 16, 36)

C_CLIFF_0 = (10, 8, 18)
C_CLIFF_1 = (24, 18, 32)
C_CLIFF_RIM = (74, 42, 60)
C_GRASS_DARK = (58, 46, 68)
C_GRASS_PLUME = (196, 178, 198)

# Samurai palette
C_KASA_HI = (216, 178, 118)
C_KASA_MID = (152, 114, 68)
C_KASA_DARK = (78, 54, 38)
C_ARMOR_DARK = (18, 20, 34)
C_ARMOR_MID = (42, 48, 72)
C_ARMOR_HI = (96, 112, 148)
C_CLOAK_DARK = (92, 18, 36)
C_CLOAK_MID = (168, 28, 52)
C_CLOAK_HI = (232, 58, 78)
C_STEEL_MID = (168, 188, 214)
C_STEEL_HI = (248, 252, 255)
C_GOLD = (238, 188, 88)

# Bottom rounded lacquer scroll HUD
C_HUD_BG = (12, 9, 20)
C_HUD_OUT = (86, 34, 52)
C_HUD_GOLD = (218, 168, 86)
C_HUD_IN = (38, 20, 36)


def rounded_rect_sdf(x: float, y: float, x0: float, y0: float, x1: float, y1: float, r: float) -> float:
    """Signed distance to rounded rectangle [x0, x1] x [y0, y1] with corner radius r (<0 inside)."""
    cx = (x0 + x1) * 0.5
    cy = (y0 + y1) * 0.5
    hx = (x1 - x0) * 0.5 - r
    hy = (y1 - y0) * 0.5 - r
    dx = max(abs(x - cx) - hx, 0.0)
    dy = max(abs(y - cy) - hy, 0.0)
    return math.hypot(dx, dy) + min(max(abs(x - cx) - hx, abs(y - cy) - hy), 0.0) - r


def make_katana_digit_table() -> list[Image.Image]:
    """Render 14 katana-steel & crimson-lacquer 16-bit pixel digits (12x18 grid -> 24x36 physical)."""
    gw, gh = 12, 18
    frames: list[Image.Image] = []
    outline = (8, 6, 16)
    for ch in DIGIT_CHARS:
        im = Image.new("RGB", (gw, gh), C_TRANS)
        px = im.load()
        bmp = HERO_9X15[ch]
        ox, oy = 1, 1
        for ry in range(15):
            for rx in range(9):
                if bmp[ry][rx] == "1":
                    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)):
                        nx, ny = ox + rx + dx, oy + ry + dy
                        if 0 <= nx < gw and 0 <= ny < gh:
                            px[nx, ny] = outline
        for ry in range(15):
            if ry < 3:
                col = (255, 250, 248)
            elif ry < 8:
                col = (228, 234, 248)
            elif ry < 13:
                col = (182, 194, 222)
            else:
                col = C_SAKURA_MID
            for rx in range(9):
                if bmp[ry][rx] == "1":
                    px[ox + rx, oy + ry] = col
        frames.append(upscale_nearest(im))
    return frames


def draw_blossom_cluster(px, cx: int, cy: int, rad: int) -> None:
    for y in range(cy - rad, cy + rad + 1):
        for x in range(cx - rad, cx + rad + 1):
            if 0 <= x < GW and 0 <= y < GH:
                d = math.hypot(x - cx, y - cy)
                if d <= rad:
                    if y < cy - rad * 0.25 or (x + y) % 3 == 0:
                        px[x, y] = C_SAKURA_HI
                    elif y > cy + rad * 0.35:
                        px[x, y] = C_SAKURA_DARK
                    else:
                        px[x, y] = C_SAKURA_MID


def build_background() -> Image.Image:
    """Paint the 120x140 rounded-square Samurai twilight scene and upscale 2x -> 240x280."""
    im = Image.new("RGB", (GW, GH), C_TRANS)
    px = im.load()

    # 1. Bayer 2x2 Twilight Crimson-Indigo Sky (gy=0..85) & Deep Midnight Water Base (gy=85..139)
    bayer2 = ((0.0, 0.5), (0.75, 0.25))
    sky_ramp = [C_SKY_0, C_SKY_1, C_SKY_2, C_SKY_3, C_SKY_4]
    for y in range(86):
        pos = (y / 85.0) * (len(sky_ramp) - 1.01)
        idx = int(pos)
        frac = pos - idx
        for x in range(GW):
            c = sky_ramp[min(len(sky_ramp) - 1, idx + (1 if frac > bayer2[y & 1][x & 1] else 0))]
            px[x, y] = c
    for y in range(86, GH):
        for x in range(GW):
            px[x, y] = C_WATER_0

    # 2. Giant Blush Harvest Moon (gx=88, gy=30, r=13.5 -> organic Bayer-dithered lunar sea shading!)
    mcx, mcy, mr = 88.0, 30.0, 13.5
    for y in range(13, 48):
        for x in range(71, 106):
            d = math.hypot(x - mcx, y - mcy)
            if d <= mr:
                # Smooth crescent-like lunar maria shading on lower-left hemisphere (no square polka dots!)
                d_lit = math.hypot(x - (mcx + 3.8), y - (mcy - 3.5))
                if d > mr - 1.2:
                    px[x, y] = C_MOON_HI
                elif d_lit < mr * 0.78:
                    px[x, y] = C_MOON_HI if ((x + y) & 1 == 0) else C_MOON_MID
                elif d_lit > mr * 1.12 and ((x + y) & 1 == 0):
                    px[x, y] = C_MOON_LO
                else:
                    px[x, y] = C_MOON_MID
            elif mr < d <= mr + 3.5 and ((x + y) & 1 == 0):
                px[x, y] = C_SKY_4

    # 3. Overhanging Gnarled Sakura Branch entering at gy=26 (100% inside top-right R=38 rounded corner!)
    branch_pts = [(116, 27), (109, 24), (102, 21), (95, 22), (88, 25), (81, 24)]
    for i in range(len(branch_pts) - 1):
        x0, y0 = branch_pts[i]
        x1, y1 = branch_pts[i + 1]
        for st in range(12):
            u = st / 11.0
            bx = int(round(x0 + (x1 - x0) * u))
            by = int(round(y0 + (y1 - y0) * u))
            if 0 <= bx < GW and 0 <= by < GH:
                px[bx, by] = C_BRANCH
                if by + 1 < GH:
                    px[bx, by + 1] = C_BRANCH_LIT

    for bcx, bcy, brad in [(110, 23, 3), (103, 19, 4), (96, 21, 4), (89, 24, 3), (81, 23, 3), (106, 28, 3)]:
        draw_blossom_cluster(px, bcx, bcy, brad)

    # 4. Authentic Concave Hokusai Mt. Fuji Silhouette (gx=4..62, flat crater at gx=27..33, gy=58..85)
    for x in range(4, 62):
        dist_crest = max(0.0, abs(x - 30.0) - 2.8)
        if dist_crest < 27.0:
            u = 1.0 - (dist_crest / 27.0)
            top_y = int(round(85.0 - 26.5 * (u ** 1.65)))
            for y in range(top_y, 86):
                depth = y - top_y
                snow_lim = 4 + ((x * 5) % 3)
                if depth <= snow_lim and 21 <= x <= 39:
                    px[x, y] = C_FUJI_SNOW
                else:
                    px[x, y] = C_FUJI_DARK

    # Tiny distant Vermilion Torii Gate on misty left shore (gx=13..23, gy=76..85)
    for x in range(13, 24):
        px[x, 76] = C_TORII
        if 14 <= x <= 22:
            px[x, 78] = C_TORII
    for y in range(76, 86):
        px[15, y] = C_TORII
        px[21, y] = C_TORII

    # 5. Mirror-Still Twilight Pond (gy=85..108)
    for y in range(85, 112):
        c = C_WATER_1 if y < 92 else C_WATER_0
        for x in range(GW):
            px[x, y] = c
    for x in range(GW):
        if x % 3 != 0:
            px[x, 85] = (62, 30, 52)

    # 6. Foreground Rocky Cliff Promontory on Left/Center (gx=0..78, gy=94..112)
    for y in range(94, 114):
        edge_x = int(74 + 4 * math.sin((y - 94) * 0.3) - max(0, (y - 102) * 0.9))
        for x in range(0, min(GW, edge_x)):
            if y == 94:
                px[x, y] = C_CLIFF_RIM if x > 24 else C_CLIFF_1
            elif x >= edge_x - 3:
                px[x, y] = C_CLIFF_1
            else:
                px[x, y] = C_CLIFF_0

    # Static background grass tufts on far left cliff (gx=12..26, gy=88..94)
    for gx0 in (13, 17, 21, 25):
        for dy in range(5):
            px[gx0 - (dy // 3), 93 - dy] = C_GRASS_DARK if dy < 3 else C_GRASS_PLUME

    # Crimson diamond ':' separator between HH and MM (gx=38, gy=14 & 20)
    for gy_dot in (13, 19):
        px[38, gy_dot] = C_SAKURA_HI
        px[37, gy_dot] = C_SAKURA_MID
        px[39, gy_dot] = C_SAKURA_MID
        px[38, gy_dot + 1] = C_SAKURA_DARK

    # 7. Bottom Rounded-Pill Lacquer Scroll HUD (gx=11..108, gy=110..133, corner r=7 -> physical x=22..218, y=220..268, R=14px!)
    hx0, hy0, hx1, hy1, hr = 11, 110, 108, 133, 6.5
    for y in range(hy0, hy1 + 1):
        for x in range(hx0, hx1 + 1):
            d = rounded_rect_sdf(x, y, hx0, hy0, hx1, hy1, hr)
            if d <= 0.4:
                if d > -0.9:
                    px[x, y] = C_HUD_GOLD if y <= hy0 + 2 else C_HUD_OUT
                elif d > -1.9:
                    px[x, y] = C_HUD_IN
                else:
                    px[x, y] = C_HUD_BG

    # Subtle internal dividers & pixel icons inside rounded HUD
    for x in range(hx0 + 5, hx1 - 4):
        px[x, 121] = C_HUD_IN
    for y in range(113, 120):
        px[72, y] = C_HUD_IN
    for y in range(123, 131):
        px[57, y] = C_HUD_IN

    # Gold Shuriken/Spark icon for Battery at (75, 113..118)
    shuriken = ["00100", "01110", "11011", "01110", "00100"]
    for ry, row in enumerate(shuriken):
        for rx, b in enumerate(row):
            if b == "1":
                px[75 + rx, 114 + ry] = C_HUD_GOLD

    # Pixel Crimson Heart at (17, 124..129)
    heart = ["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"]
    for ry, row in enumerate(heart):
        for rx, b in enumerate(row):
            if b == "1":
                px[17 + rx, 124 + ry] = C_SAKURA_HI if (rx == 2 and ry == 1) else C_CLOAK_HI

    # Pixel Crossed Katana / Step emblem at (61, 124..129)
    step_ico = ["000011", "000110", "001100", "101000", "011000", "100100"]
    for ry, row in enumerate(step_ico):
        for rx, b in enumerate(row):
            if b == "1":
                px[61 + rx, 124 + ry] = C_STEEL_HI if ry < 3 else C_HUD_GOLD

    # 8. Concentric Rounded-Square Bezel Frame & Exterior Mask (r=19 -> R=38px!)
    # Ensures ZERO sharp corners and melts seamlessly into the rounded watch glass!
    for y in range(GH):
        for x in range(GW):
            d = rounded_rect_sdf(x, y, 1.0, 1.0, GW - 2.0, GH - 2.0, CORNER_GR)
            if d > 0.3:
                px[x, y] = C_TRANS
            elif -0.8 <= d <= 0.3:
                px[x, y] = C_FRAME_OUT
            elif -1.7 <= d < -0.8 and y < 108:
                px[x, y] = C_FRAME_IN if (x + y) % 2 == 0 else C_FRAME_OUT

    return upscale_nearest(im)


def make_samurai_wind_frames() -> list[Image.Image]:
    """
    Type 24 (44x46 grid -> 88x92 physical @ x=52, y=118, 4 frames @ 500ms RLE):
    Lone Ronin Samurai on the cliff edge:
      - Conical bamboo kasa hat + wind-whipped crimson headband ribbons,
      - Billowing crimson haori cape (4-frame wind wave!),
      - Curved katana blade catching a sliding moonlight glint across frames 0..3,
      - Foreground silver susuki grass plumes swaying in unison with the wind!
    """
    gw, gh = 44, 46
    frames: list[Image.Image] = []

    for f in range(4):
        im = Image.new("RGB", (gw, gh), C_TRANS)
        px = im.load()

        # 1. Flowing Hachimaki (crimson headband tails blowing left behind hat: x=8..19, y=10..15)
        for dx in range(10):
            hx = 18 - dx
            hy = 11 + int(round(math.sin(dx * 0.65 - f * (math.pi / 2.0)) * 1.4))
            px[hx, hy] = C_CLOAK_HI if dx < 6 else C_CLOAK_MID
            if dx % 3 == 0:
                px[hx, hy + 1] = C_CLOAK_DARK

        # 2. Billowing Tattered Crimson Haori Cape (blowing left: x=7..22, y=16..31)
        for ry in range(15):
            y = 16 + ry
            wave = int(round(math.sin(ry * 0.45 - f * (math.pi / 2.0)) * 1.8))
            left_edge = max(5, 17 - int(ry * 0.68) + wave)
            right_edge = 22
            for x in range(left_edge, right_edge + 1):
                if x <= left_edge + 1:
                    px[x, y] = C_CLOAK_HI if ry < 11 else C_CLOAK_DARK
                elif x >= right_edge - 1:
                    px[x, y] = C_CLOAK_HI  # Moonlit right shoulder edge!
                else:
                    px[x, y] = C_CLOAK_MID if (x + ry) % 4 != 0 else C_CLOAK_DARK

        # 3. Samurai Torso, Shoulder Armor (Sode), Hakama Trousers & Boots (x=18..27, y=14..35)
        # Dark hakama legs planted firmly on the cliff (y=26..35)
        for y in range(26, 35):
            spread = (y - 26) // 3
            for x in range(18 - spread, 22):
                px[x, y] = C_ARMOR_DARK if x < 20 else C_ARMOR_MID
            for x in range(23, 26 + spread):
                px[x, y] = C_ARMOR_MID if x < 25 + spread else C_ARMOR_HI
        # Sandals / waraji on cliff rock (y=35)
        for x in range(16, 20):
            px[x, 35] = C_KASA_MID
        for x in range(24, 29):
            px[x, 35] = C_KASA_HI

        # Armored chest & layered right shoulder sode (x=19..26, y=15..25)
        for y in range(15, 26):
            for x in range(19, 26):
                if y in (17, 19, 21) and x >= 22:
                    px[x, y] = C_ARMOR_HI  # Moonlit lamellar armor plates!
                elif y == 24:
                    px[x, y] = C_GOLD      # Gold obi sash!
                else:
                    px[x, y] = C_ARMOR_MID if x >= 22 else C_ARMOR_DARK

        # 4. Conical Bamboo Kasa Hat (center x=22, y=6..13, wide brim x=13..31!)
        kasa_rows = [
            (21, 23, C_KASA_HI),
            (19, 25, C_KASA_HI),
            (17, 27, C_KASA_MID),
            (15, 29, C_KASA_MID),
            (13, 31, C_KASA_DARK),
        ]
        for ry, (kx0, kx1, kcol) in enumerate(kasa_rows):
            yy = 7 + ry
            for x in range(kx0, kx1 + 1):
                # Right side facing harvest moon gets bright golden straw highlight!
                px[x, yy] = C_KASA_HI if x >= 24 else (kcol if x >= 18 else C_KASA_DARK)
        # Shadowed jawline + single gleaming eye slit beneath the kasa brim!
        for x in range(20, 25):
            px[x, 12] = (14, 10, 20)
        px[24, 12] = C_MOON_HI

        # 5. Curved Drawn Katana Extending Forward-Right Toward the Moon (x=21..41, y=19..26)!
        # Scabbard (saya) angling back-left (x=13..21, y=24..28)
        for i in range(9):
            px[21 - i, 24 + (i // 2)] = (28, 16, 28)
        # Gold tsuba handguard & hilt at (24..26, 23..24)
        px[25, 23] = C_GOLD
        px[25, 24] = C_GOLD
        px[24, 24] = C_CLOAK_HI

        # Curved steel blade sweeping from (26, 23) out to (41, 16) with sliding moonlight glint!
        glint_pos = f * 4 + 2
        for i in range(16):
            bx = 26 + i
            by = int(round(23.2 - i * 0.32 - (i * i) * 0.012))
            is_glint = abs(i - glint_pos) <= 1
            px[bx, by] = C_STEEL_HI if is_glint else C_STEEL_MID
            if by + 1 < gh and i < 13:
                px[bx, by + 1] = C_STEEL_HI if i == glint_pos else (84, 102, 136)
        # Star-cross sparkle right at the traveling blade glint!
        gx_sp = 26 + glint_pos
        gy_sp = int(round(23.2 - glint_pos * 0.32 - (glint_pos * glint_pos) * 0.012))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if 0 <= gx_sp + dx < gw and 0 <= gy_sp + dy < gh:
                px[gx_sp + dx, gy_sp + dy] = C_MOON_HI

        # 6. Swaying Foreground Silver Susuki (Pampas) Grass Stalks (y=30..36)
        bend = [0, -1, -2, -1][f]
        for sx_base in (6, 10, 31, 35, 39):
            for dy in range(6):
                gx_s = sx_base + (bend if dy >= 3 else 0)
                gy_s = 35 - dy
                if 0 <= gx_s < gw:
                    px[gx_s, gy_s] = C_GRASS_PLUME if dy >= 3 else C_GRASS_DARK

        frames.append(upscale_nearest(im))

    return frames


def make_pond_reflection_frames() -> list[Image.Image]:
    """Type 29 (34x14 grid -> 68x28 physical @ x=144, y=176, 6 frames @ 500ms RLE): Blush moon ripples."""
    gw, gh = 34, 14
    frames: list[Image.Image] = []
    for f in range(6):
        im = Image.new("RGB", (gw, gh), C_TRANS)
        px = im.load()
        for ry in range(1, gh - 1, 2):
            shift = int(round(1.8 * math.sin((2.0 * math.pi * f) / 6.0 + ry * 0.8)))
            half_w = max(1, 7 - ry // 2)
            cx = 17 + shift
            for x in range(max(0, cx - half_w), min(gw, cx + half_w + 1)):
                px[x, ry] = C_MOON_HI if abs(x - cx) <= 2 and ry < 6 else C_MOON_LO
        # Floating sakura petal bobbing on water
        px_pet = (6 + f * 2) % 28
        px[px_pet, 8] = C_SAKURA_HI
        px[px_pet + 1, 8] = C_SAKURA_MID
        frames.append(upscale_nearest(im))
    return frames


def make_falling_sakura_frames() -> list[Image.Image]:
    """
    Type 51 (98x70 grid -> 196x140 physical @ x=22, y=64, 7 frames @ 500ms RLE):
    Tumbling 2-tone pink sakura petals drifting diagonally IN FRONT OF the Samurai & Harvest Moon!
    """
    gw, gh = 98, 70
    # (base_x, base_y, speed_x, speed_y) designed so 7 steps wrap modulo (gw, gh) seamlessly!
    # Wait: wrap modularly over a 98x70 torus with exact step (dx=-14, dy=+10) -> 7 * (-14) = -98 == 0 mod 98,
    # and 7 * (+10) = +70 == 0 mod 70!! EVERY PETAL HANDS OFF TO ITS EXACT NEIGHBOR SEAMLESSLY!!
    seeds = [
        (88,  4), (62, 12), (34,  8), (14, 22),
        (78, 26), (48, 34), (20, 44), (92, 48),
        (64, 56), (38, 62),
    ]
    frames: list[Image.Image] = []
    for f in range(7):
        im = Image.new("RGB", (gw, gh), C_TRANS)
        px = im.load()
        for idx, (sx, sy) in enumerate(seeds):
            # Exact toroidal handoff: after 7 frames (-14*7=-98, +10*7=+70), pattern is 100% continuous!
            x = (sx - f * 8 + (idx % 2) * 2) % gw
            y = (sy + f * 10) % gh
            # Wait: for exact 7-frame periodicity: (-14 * f) % 98 and (+10 * f) % 70!
            x = (sx - f * 14) % gw
            y = (sy + f * 10) % gh
            if 1 <= x < gw - 2 and 1 <= y < gh - 2:
                tumble = (f + idx) % 3
                if tumble == 0:
                    px[x, y] = C_SAKURA_HI
                    px[x + 1, y] = C_SAKURA_MID
                    px[x, y + 1] = C_SAKURA_MID
                elif tumble == 1:
                    px[x, y] = C_SAKURA_HI
                    px[x + 1, y + 1] = C_SAKURA_DARK
                else:
                    px[x, y] = C_SAKURA_MID
                    px[x - 1, y] = C_SAKURA_HI
        frames.append(upscale_nearest(im))
    return frames


def build_pixel_samurai() -> Path:
    print("Building Ronin Sakura (Rounded-Square 16-Bit Pixel Samurai + Falling Sakura, RLE)...")
    bg = build_background()

    # Hero Katana-Steel Pixel Clock tucked safely inside top-left rounded corner (x=24..148, y=18..54)
    DIG_W, DIG_H = 24, 36
    hh_mm_frames = make_katana_digit_table()
    sec_frames = [make_pixel_hud_text(ch, 5, 8, C_SAKURA_HI) for ch in DIGIT_CHARS]  # 10x16 physical

    # Rounded Bottom Lacquer HUD (x=22..218, y=220..266):
    # Row 1 (y=226, h=14): THU (x=32, w=32), 26 (x=66, 2x10=20), NOV (x=90, w=32) | BATT (x=162, 3x10=30) + % (x=194)
    week_frames = [make_pixel_hud_text(d, 16, 7, C_HUD_GOLD) for d in WEEKDAYS]
    day_frames = [make_pixel_hud_text(c, 5, 7, C_MOON_HI) for c in DIGIT_CHARS]
    month_frames = [make_pixel_hud_text(m, 16, 7, C_SAKURA_MID) for m in MONTHS]
    batt_frames = [make_pixel_hud_text(c, 5, 7, C_MOON_HI) for c in DIGIT_CHARS]
    pct_frame = make_pixel_hud_text("%", 5, 7, C_HUD_GOLD)

    # Row 2 (y=248, h=14): HR (Type 19: 3x10=30 @ x=58) | Steps (Type 25: 5x10=50 @ x=142)
    hr_frames = [make_pixel_hud_text(c, 5, 7, C_SAKURA_HI) for c in DIGIT_CHARS]
    step_frames = [make_pixel_hud_text(c, 5, 7, C_MOON_HI) for c in DIGIT_CHARS]

    samurai_frames = make_samurai_wind_frames()   # 88x92 @ (52, 118)
    pond_frames = make_pond_reflection_frames()   # 68x28 @ (144, 176)
    sakura_frames = make_falling_sakura_frames()  # 196x140 @ (22, 64)

    # Hardware-faithful Type 10 preview
    prev = bg.copy()
    prev = paste_colorkey(prev, hh_mm_frames[5], (24, 18))              # 2
    prev = paste_colorkey(prev, hh_mm_frames[6], (24 + DIG_W, 18))      # 3
    prev = paste_colorkey(prev, hh_mm_frames[8], (82, 18))              # 5
    prev = paste_colorkey(prev, hh_mm_frames[7], (82 + DIG_W, 18))      # 4
    prev = paste_colorkey(prev, sec_frames[7], (134, 34))               # 4
    prev = paste_colorkey(prev, sec_frames[5], (134 + 10, 34))          # 2
    prev = paste_colorkey(prev, week_frames[11], (32, 226))             # THU
    prev = paste_colorkey(prev, day_frames[5], (66, 226))               # 2
    prev = paste_colorkey(prev, day_frames[9], (76, 226))               # 6
    prev = paste_colorkey(prev, month_frames[22], (90, 226))            # NOV
    prev = paste_colorkey(prev, batt_frames[12], (162 + 5, 226))        # 9
    prev = paste_colorkey(prev, batt_frames[11], (162 + 15, 226))       # 8
    prev = paste_colorkey(prev, pct_frame, (194, 226))                  # %
    prev = paste_colorkey(prev, hr_frames[10], (58 + 5, 248))           # 7
    prev = paste_colorkey(prev, hr_frames[9], (58 + 15, 248))           # 6
    for idx, d_idx in enumerate([11, 9, 7, 3]):
        prev = paste_colorkey(prev, step_frames[d_idx], (142 + 5 + idx * 10, 248))
    prev = paste_colorkey(prev, samurai_frames[1], (52, 118))
    prev = paste_colorkey(prev, pond_frames[2], (144, 176))
    prev = paste_colorkey(prev, sakura_frames[2], (22, 64))

    entries_meta = [
        {"type": 4,  "w": DIG_W,    "h": DIG_H,    "x": 24,  "y": 18,  "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 5,  "w": DIG_W,    "h": DIG_H,    "x": 82,  "y": 18,  "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 6,  "w": 10,       "h": 16,       "x": 134, "y": 34,  "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,   "y": 0,   "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 32,       "h": 14,       "x": 90,  "y": 226, "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": 10,       "h": 14,       "x": 66,  "y": 226, "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 32,       "h": 14,       "x": 32,  "y": 226, "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,   "y": 0,   "anim_time": 0,   "frames": [bg]},
        {"type": 19, "w": 10,       "h": 14,       "x": 58,  "y": 248, "anim_time": 0,   "frames": hr_frames},
        {"type": 24, "w": 88,       "h": 92,       "x": 52,  "y": 118, "anim_time": 100, "frames": samurai_frames},
        {"type": 25, "w": 10,       "h": 14,       "x": 142, "y": 248, "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": 68,       "h": 28,       "x": 144, "y": 176, "anim_time": 100, "frames": pond_frames},
        {"type": 33, "w": 10,       "h": 14,       "x": 162, "y": 226, "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 10,       "h": 14,       "x": 194, "y": 226, "anim_time": 0,   "frames": [pct_frame]},
        {"type": 51, "w": 196,      "h": 140,      "x": 22,  "y": 64,  "anim_time": 100, "frames": sakura_frames},
    ]

    out_bin = OUT_DIR / "Ronin_Sakura.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, OUT_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_pixel_samurai()
