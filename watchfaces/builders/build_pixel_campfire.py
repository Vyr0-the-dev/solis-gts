#!/usr/bin/env python3
"""
Midnight Campfire — 16-Bit Pixel-Art Animated Watchface (sn_no=0x00F00014):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Authored on an exact 120x140 virtual pixel-art grid integer-scaled 2x -> 240x280 (ZERO blurry anti-aliasing!).
- Native 2.00 Hz (500ms) pixel-art animation choreography:
  1. Type 17 (240x280 static RLE): Bayer-dithered indigo night sky, hand-pixeled crescent moon & clouds,
     snow-dusted mountain range, spruce pine silhouettes, midnight lake, cliffside hooded traveler & cat,
     and beveled 16-bit SNES RPG status window at bottom.
  2. Types 4, 5, 6 (Shaded 16-bit Pixel Numerals): Beveled frost-to-gold pixel HH:MM + live pixel Seconds.
  3. Type 24 (68x76 @ 84,136, 4 frames @ 100ms RLE): Crackling pixel campfire tongues, rising embers,
     puffing plum smoke, and warm flickering rim-light on the hooded traveler, log, and sleeping cat!
  4. Type 29 (68x32 @ 160,168, 6 frames @ 100ms RLE): Shimmering moonlight & firelight pixel ripples on lake.
  5. Type 51 (164x28 @ 12,64, 7 frames @ 100ms RLE): Coprime twinkling pixel stars above the peaks.
  6. RPG Status Window (Pure 2x pixel bitmap font): THU 26 NOV (15/13/12), BATT% (33/34), HR (19), Steps (25).
- Strict ascending entries: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 19 < 24 < 25 < 29 < 33 < 34 < 51.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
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

SN_NO = 0x00F00014
OUT_DIR = REPO_ROOT / "watchfaces" / "custom" / "Midnight Campfire"

GW, GH, SCALE = 120, 140, 2

# Hue-shifted 16-bit nocturnal & warm-ember palette (all non-transparent colors safe from RGB565 0x0000!)
C_TRANSPARENT = (0, 0, 0)
C_SKY_0 = (4, 6, 16)
C_SKY_1 = (9, 15, 32)
C_SKY_2 = (16, 26, 52)
C_SKY_3 = (25, 40, 74)
C_SKY_4 = (36, 56, 98)

C_MOON_CORE = (252, 248, 226)
C_MOON_MID = (224, 218, 184)
C_MOON_SHAD = (158, 166, 188)
C_CLOUD_HI = (68, 92, 138)
C_CLOUD_LO = (34, 50, 86)

C_MTN_DARK = (14, 22, 42)
C_MTN_LIT = (30, 46, 78)
C_MTN_SNOW = (132, 162, 206)

C_PINE_DARK = (8, 14, 26)
C_PINE_MID = (15, 28, 44)
C_PINE_RIM = (42, 68, 96)

C_LAKE_0 = (8, 14, 30)
C_LAKE_1 = (14, 24, 48)
C_CLIFF_DARK = (12, 14, 26)
C_CLIFF_MID = (26, 28, 46)
C_CLIFF_WARM = (68, 42, 46)
C_GRASS_DARK = (18, 34, 42)
C_GRASS_WARM = (76, 62, 42)

C_LOG_DARK = (46, 26, 24)
C_LOG_MID = (86, 48, 34)
C_LOG_LIT = (142, 82, 46)

C_CLOAK_DARK = (74, 22, 38)
C_CLOAK_MID = (136, 36, 52)
C_CLOAK_LIT = (212, 76, 58)
C_SKIN_LIT = (242, 186, 142)

C_CAT_DARK = (118, 56, 32)
C_CAT_MID = (198, 104, 46)
C_CAT_LIT = (246, 168, 84)
C_CAT_WHITE = (238, 232, 222)

C_FIRE_WHITE = (255, 248, 214)
C_FIRE_YEL = (255, 210, 68)
C_FIRE_ORG = (255, 124, 36)
C_FIRE_RED = (216, 48, 38)
C_SMOKE_1 = (68, 46, 68)
C_SMOKE_2 = (44, 34, 56)

C_RPG_BG = (10, 14, 26)
C_RPG_OUT = (58, 76, 112)
C_RPG_HI = (214, 226, 246)
C_RPG_IN = (28, 38, 64)

# Crisp 4x6 pixel font for RPG HUD (scaled 2x -> 8x12 inside 10x14 cells)
FONT_4X6: dict[str, list[str]] = {
    "0": ["0110", "1001", "1011", "1101", "1001", "0110"],
    "1": ["0010", "0110", "0010", "0010", "0010", "0111"],
    "2": ["0110", "1001", "0001", "0110", "1000", "1111"],
    "3": ["1110", "0001", "0110", "0001", "0001", "1110"],
    "4": ["1001", "1001", "1111", "0001", "0001", "0001"],
    "5": ["1111", "1000", "1110", "0001", "0001", "1110"],
    "6": ["0111", "1000", "1110", "1001", "1001", "0110"],
    "7": ["1111", "0001", "0010", "0100", "0100", "0100"],
    "8": ["0110", "1001", "0110", "1001", "1001", "0110"],
    "9": ["0110", "1001", "1001", "0111", "0001", "1110"],
    "-": ["0000", "0000", "1111", "0000", "0000", "0000"],
    ".": ["0000", "0000", "0000", "0000", "0110", "0110"],
    "/": ["0001", "0001", "0010", "0100", "1000", "1000"],
    ":": ["0000", "0110", "0110", "0000", "0110", "0110"],
    "%": ["1001", "0010", "0100", "0100", "1001", "0000"],
    "A": ["0110", "1001", "1111", "1001", "1001", "1001"],
    "B": ["1110", "1001", "1110", "1001", "1001", "1110"],
    "C": ["0111", "1000", "1000", "1000", "1000", "0111"],
    "D": ["1110", "1001", "1001", "1001", "1001", "1110"],
    "E": ["1111", "1000", "1110", "1000", "1000", "1111"],
    "F": ["1111", "1000", "1110", "1000", "1000", "1000"],
    "G": ["0111", "1000", "1011", "1001", "1001", "0111"],
    "H": ["1001", "1001", "1111", "1001", "1001", "1001"],
    "I": ["0111", "0010", "0010", "0010", "0010", "0111"],
    "J": ["0011", "0001", "0001", "0001", "1001", "0110"],
    "L": ["1000", "1000", "1000", "1000", "1000", "1111"],
    "M": ["1001", "1111", "1111", "1001", "1001", "1001"],
    "N": ["1001", "1101", "1111", "1011", "1001", "1001"],
    "O": ["0110", "1001", "1001", "1001", "1001", "0110"],
    "P": ["1110", "1001", "1110", "1000", "1000", "1000"],
    "R": ["1110", "1001", "1110", "1010", "1001", "1001"],
    "S": ["0111", "1000", "0110", "0001", "0001", "1110"],
    "T": ["1111", "0110", "0110", "0110", "0110", "0110"],
    "U": ["1001", "1001", "1001", "1001", "1001", "0110"],
    "V": ["1001", "1001", "1001", "1001", "0110", "0110"],
    "W": ["1001", "1001", "1001", "1111", "1111", "1001"],
    "Y": ["1001", "1001", "0110", "0010", "0010", "0010"],
}

# Bold 9x15 16-bit JRPG Hero Clock Numerals (scaled 2x -> 18x30 + 2px pixel outline/shadow inside 28x42!)
HERO_9X15: dict[str, list[str]] = {
    "0": [
        "001111100",
        "011111110",
        "111000111",
        "111000111",
        "111001111",
        "111011111",
        "111110111",
        "111100111",
        "111000111",
        "111000111",
        "111000111",
        "111000111",
        "111000111",
        "011111110",
        "001111100",
    ],
    "1": [
        "000111000",
        "001111000",
        "011111000",
        "000111000",
        "000111000",
        "000111000",
        "000111000",
        "000111000",
        "000111000",
        "000111000",
        "000111000",
        "000111000",
        "000111000",
        "011111110",
        "011111110",
    ],
    "2": [
        "001111100",
        "011111110",
        "111000111",
        "000000111",
        "000000111",
        "000001110",
        "000111100",
        "001111000",
        "011100000",
        "111000000",
        "111000000",
        "111000000",
        "111000111",
        "111111111",
        "111111111",
    ],
    "3": [
        "011111100",
        "111111110",
        "000000111",
        "000000111",
        "000000111",
        "000001110",
        "001111100",
        "001111110",
        "000000111",
        "000000111",
        "000000111",
        "000000111",
        "111000111",
        "011111110",
        "001111100",
    ],
    "4": [
        "000011110",
        "000111110",
        "001111110",
        "011101110",
        "111001110",
        "111001110",
        "111001110",
        "111111111",
        "111111111",
        "000001110",
        "000001110",
        "000001110",
        "000001110",
        "000001110",
        "000001110",
    ],
    "5": [
        "111111111",
        "111111111",
        "111000000",
        "111000000",
        "111000000",
        "111111100",
        "111111110",
        "000000111",
        "000000111",
        "000000111",
        "000000111",
        "000000111",
        "111000111",
        "011111110",
        "001111100",
    ],
    "6": [
        "001111100",
        "011111110",
        "111000000",
        "111000000",
        "111000000",
        "111111100",
        "111111110",
        "111000111",
        "111000111",
        "111000111",
        "111000111",
        "111000111",
        "111000111",
        "011111110",
        "001111100",
    ],
    "7": [
        "111111111",
        "111111111",
        "111000111",
        "000000111",
        "000001110",
        "000011100",
        "000011100",
        "000111000",
        "000111000",
        "001110000",
        "001110000",
        "001110000",
        "001110000",
        "001110000",
        "001110000",
    ],
    "8": [
        "001111100",
        "011111110",
        "111000111",
        "111000111",
        "111000111",
        "011101110",
        "001111100",
        "011101110",
        "111000111",
        "111000111",
        "111000111",
        "111000111",
        "111000111",
        "011111110",
        "001111100",
    ],
    "9": [
        "001111100",
        "011111110",
        "111000111",
        "111000111",
        "111000111",
        "111000111",
        "111000111",
        "011111111",
        "001111111",
        "000000111",
        "000000111",
        "000000111",
        "000000111",
        "011111110",
        "001111100",
    ],
    "-": ["000000000"] * 6 + ["011111110", "011111110"] + ["000000000"] * 7,
    ".": ["000000000"] * 12 + ["000111000", "000111000", "000000000"],
    "/": ["000000110"] * 3 + ["000001100"] * 3 + ["000011000"] * 3 + ["000110000"] * 3 + ["001100000"] * 3,
    ":": ["000000000"] * 3 + ["000111000", "000111000", "000111000"] + ["000000000"] * 3 + ["000111000", "000111000", "000111000"] + ["000000000"] * 3,
}


def upscale_nearest(grid_im: Image.Image) -> Image.Image:
    return grid_im.resize((grid_im.width * SCALE, grid_im.height * SCALE), Image.Resampling.NEAREST)


def make_pixel_hud_text(text: str, cell_gw: int, cell_gh: int, fg: tuple[int, int, int], shadow: tuple[int, int, int] = (4, 6, 14)) -> Image.Image:
    """Render crisp 4x6 pixel text onto a 0x0000 colorkey grid with 1px drop shadow, scaled 2x."""
    im = Image.new("RGB", (cell_gw, cell_gh), C_TRANSPARENT)
    px = im.load()
    total_w = len(text) * 5 - 1
    ox = max(0, (cell_gw - total_w) // 2)
    oy = max(0, (cell_gh - 7) // 2)

    for ci, ch in enumerate(text):
        glyph = FONT_4X6.get(ch.upper(), FONT_4X6["-"])
        gx0 = ox + ci * 5
        for ry, row in enumerate(glyph):
            for rx, bit in enumerate(row):
                if bit == "1":
                    if 0 <= gx0 + rx + 1 < cell_gw and 0 <= oy + ry + 1 < cell_gh:
                        px[gx0 + rx + 1, oy + ry + 1] = shadow
        for ry, row in enumerate(glyph):
            for rx, bit in enumerate(row):
                if bit == "1" and 0 <= gx0 + rx < cell_gw and 0 <= oy + ry < cell_gh:
                    px[gx0 + rx, oy + ry] = fg
    return upscale_nearest(im)


def make_hero_pixel_digit_table() -> list[Image.Image]:
    """Render 14 beveled 16-bit JRPG clock digits (13x19 virtual -> 26x38 physical)."""
    gw, gh = 13, 19
    frames: list[Image.Image] = []
    outline = (6, 8, 20)
    for ch in DIGIT_CHARS:
        im = Image.new("RGB", (gw, gh), C_TRANSPARENT)
        px = im.load()
        bmp = HERO_9X15[ch]
        ox, oy = 2, 2
        # 1px pixel outline + 2px bottom shadow
        for ry in range(15):
            for rx in range(9):
                if bmp[ry][rx] == "1":
                    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (0, 2), (1, 2)):
                        nx, ny = ox + rx + dx, oy + ry + dy
                        if 0 <= nx < gw and 0 <= ny < gh:
                            px[nx, ny] = outline
        # Shaded 16-bit vertical bevel fill (frost cream -> sky silver -> warm amber bottom kiss!)
        for ry in range(15):
            if ry < 3:
                col = (255, 252, 240)
            elif ry < 9:
                col = (228, 238, 252)
            elif ry < 13:
                col = (196, 214, 244)
            else:
                col = (250, 204, 132)
            for rx in range(9):
                if bmp[ry][rx] == "1":
                    px[ox + rx, oy + ry] = col
        frames.append(upscale_nearest(im))
    return frames


def draw_spruce(px, cx: int, base_y: int, height: int, col_body, col_rim_left=None, col_rim_right=None) -> None:
    """Draw a jagged pixel-art spruce pine tree."""
    for dy in range(height):
        y = base_y - height + 1 + dy
        if not (0 <= y < GH):
            continue
        tier = (dy * 3) // max(1, height)
        half_w = int((dy * 0.42) - tier * 1.1) + (1 if dy > 2 else 0)
        half_w = max(0, half_w)
        # Bough锯齿 notch every 4 rows
        if dy % 4 == 3 and half_w > 1:
            half_w -= 1
        for x in range(cx - half_w, cx + half_w + 1):
            if 0 <= x < GW:
                c = col_body
                if col_rim_left and x == cx - half_w and dy > 2:
                    c = col_rim_left
                elif col_rim_right and x == cx + half_w and dy > 2:
                    c = col_rim_right
                px[x, y] = c


def build_background() -> Image.Image:
    """Paint the 120x140 master pixel-art nocturnal campfire scene and upscale 2x."""
    im = Image.new("RGB", (GW, GH), C_SKY_0)
    px = im.load()

    # 1. Bayer 2x2 Ordered-Dithered Night Sky (gy=0..82)
    bayer2 = ((0.0, 0.5), (0.75, 0.25))
    sky_ramp = [C_SKY_0, C_SKY_1, C_SKY_2, C_SKY_3, C_SKY_4]
    for y in range(84):
        pos = (y / 83.0) * (len(sky_ramp) - 1.01)
        idx = int(pos)
        frac = pos - idx
        for x in range(GW):
            use_hi = frac > bayer2[y & 1][x & 1]
            px[x, y] = sky_ramp[min(len(sky_ramp) - 1, idx + (1 if use_hi else 0))]

    # 2. Hand-Pixeled Crescent Moon & Dithered Moonlit Clouds (top-right gx=92..114, gy=8..28)
    mcx, mcy, mr = 103, 17, 7.5
    for y in range(8, 28):
        for x in range(92, 115):
            d_outer = math.hypot(x - mcx, y - mcy)
            d_cut = math.hypot(x - (mcx - 3.6), y - (mcy - 2.2))
            if d_outer <= mr and d_cut > mr * 0.78:
                if d_outer > mr - 1.1:
                    px[x, y] = C_MOON_CORE
                elif (x + y) % 5 == 0:
                    px[x, y] = C_MOON_SHAD
                else:
                    px[x, y] = C_MOON_MID
            elif mr < d_outer <= mr + 3.2 and ((x + y) & 1) == 0:
                px[x, y] = C_SKY_3

    # Subtle pixel cloud wisps drifting below the moon (gy=26..31)
    for cx0, cy0, cw in [(88, 27, 14), (97, 29, 17)]:
        for x in range(cx0, min(GW, cx0 + cw)):
            px[x, cy0] = C_CLOUD_HI if cx0 + 2 <= x <= cx0 + cw - 3 else C_CLOUD_LO
            if cy0 + 1 < GH:
                px[x, cy0 + 1] = C_CLOUD_LO

    # 3. Distant Pixel-Art Snow-Capped Mountains (gy=48..80) with jagged diagonal ridge facets!
    peaks = [(30.0, 22.0, 22.0), (78.0, 27.0, 24.0), (109.0, 16.0, 16.0)]
    for x in range(GW):
        heights = [h * math.exp(-((x - px0) / w0) ** 2) for px0, h, w0 in peaks]
        best_i = max(range(len(peaks)), key=lambda idx: heights[idx])
        px0, _, _ = peaks[best_i]
        top_y = int(round(78.0 - heights[best_i]))
        for y in range(top_y, 81):
            depth = y - top_y
            # Jagged diagonal ridge spine meandering downward from peak center
            spine_x = px0 + depth * 0.22 + (1.6 if ((y // 2) & 1) else -1.2)
            is_lit_face = x >= spine_x
            if depth <= 3 and is_lit_face:
                px[x, y] = C_MTN_SNOW
            elif depth <= 7 and is_lit_face and ((x + y) & 1 == 0):
                px[x, y] = C_MTN_SNOW if depth <= 4 else C_MTN_LIT
            elif is_lit_face:
                px[x, y] = C_MTN_LIT if depth < 14 else C_MTN_DARK
            elif abs(x - spine_x) < 1.3 and depth < 10:
                px[x, y] = C_MTN_LIT
            else:
                px[x, y] = C_MTN_DARK

    # 4. Far Shoreline Pine Forest Silhouette (gy=62..81)
    for tx, th in [(6, 18), (13, 14), (20, 19), (28, 12), (62, 11), (70, 15), (90, 14), (98, 17), (107, 19), (115, 16)]:
        draw_spruce(px, tx, 80, th, C_PINE_MID if tx > 85 else C_PINE_DARK, col_rim_right=C_PINE_RIM if tx > 80 else None)

    # 5. Midnight Lake (gy=81..102)
    for y in range(81, 103):
        c = C_LAKE_1 if y < 88 else C_LAKE_0
        for x in range(GW):
            px[x, y] = c
    # Distant shore waterline highlight
    for x in range(GW):
        if x % 3 != 0:
            px[x, 81] = (28, 46, 82)

    # 6. Foreground Left/Center Cliff Peninsula (gx=0..82, gy=88..109)
    for y in range(88, 110):
        max_x = int(78 + 5 * math.sin((y - 88) * 0.25) - max(0, (y - 98) * 0.8))
        for x in range(0, min(GW, max_x)):
            if y == 88 or (y == 89 and x < max_x - 3):
                # Grassy top edge (warm near campfire gx=46..72!)
                px[x, y] = C_GRASS_WARM if 42 <= x <= 72 else C_GRASS_DARK
            elif x >= max_x - 3:
                px[x, y] = C_CLIFF_MID
            else:
                px[x, y] = C_CLIFF_DARK

    # Big framing foreground pine tree on far left (gx=9, base=104, h=38) with warm campfire rim on right!
    draw_spruce(px, 8, 104, 36, C_PINE_DARK, col_rim_right=(82, 54, 44))
    draw_spruce(px, 18, 96, 24, C_PINE_DARK, col_rim_right=(98, 62, 46))

    # 7. Wooden Seat Log & Hooded Pixel Traveler + Curled-up Cat (gx=26..48, gy=76..94)
    # Horizontal mossy log (gx=25..40, gy=87..90)
    for x in range(25, 41):
        px[x, 87] = C_LOG_LIT if x > 33 else C_LOG_MID
        px[x, 88] = C_LOG_MID
        px[x, 89] = C_LOG_DARK
    # Seated hooded traveler facing right toward the fire (gx=31..39, gy=76..88)
    hood_rows = [
        (33, 36, C_CLOAK_MID, C_CLOAK_LIT),   # 76 hood top
        (32, 37, C_CLOAK_DARK, C_CLOAK_LIT),  # 77 hood
        (32, 37, C_CLOAK_DARK, C_SKIN_LIT),   # 78 face profile lit by fire!
        (32, 37, C_CLOAK_MID, C_SKIN_LIT),    # 79 chin/scarf
        (31, 38, C_CLOAK_DARK, C_CLOAK_LIT),  # 80 shoulders
        (30, 39, C_CLOAK_DARK, C_CLOAK_MID),  # 81 cloak back + arm
        (30, 40, C_CLOAK_DARK, C_SKIN_LIT),   # 82 outstretched hands warming by fire!
        (30, 38, C_CLOAK_DARK, C_CLOAK_LIT),  # 83 cloak body
        (31, 38, C_CLOAK_DARK, C_CLOAK_MID),  # 84 knees
        (31, 39, C_CLOAK_DARK, C_LOG_LIT),    # 85 boots
        (36, 39, C_LOG_DARK, C_LOG_MID),      # 86 boots on ground
    ]
    for dy, (x0, x1, c_body, c_front) in enumerate(hood_rows):
        yy = 76 + dy
        for x in range(x0, x1 + 1):
            px[x, yy] = c_front if x >= x1 - 1 else c_body

    # 8. Bottom 16-Bit SNES / Chrono Trigger Beveled RPG Status Window (gx=4..115, gy=109..137)
    wx0, wy0, wx1, wy1 = 4, 109, 115, 137
    for y in range(wy0, wy1 + 1):
        for x in range(wx0, wx1 + 1):
            if y in (wy0, wy1) or x in (wx0, wx1):
                px[x, y] = C_RPG_OUT
            elif y in (wy0 + 1, wy1 - 1) or x in (wx0 + 1, wx1 - 1):
                px[x, y] = C_RPG_HI if (y == wy0 + 1 or x == wx0 + 1) else C_RPG_IN
            else:
                px[x, y] = C_RPG_BG
    # Corner rivets & subtle horizontal/vertical dividers inside RPG box
    for rx, ry in [(wx0, wy0), (wx1, wy0), (wx0, wy1), (wx1, wy1)]:
        px[rx, ry] = C_SKY_0
    for rx, ry in [(wx0 + 1, wy0 + 1), (wx1 - 1, wy0 + 1), (wx0 + 1, wy1 - 1), (wx1 - 1, wy1 - 1)]:
        px[rx, ry] = C_FIRE_YEL
    for x in range(wx0 + 3, wx1 - 2):
        px[x, 123] = C_RPG_IN
    for y in range(112, 122):
        px[72, y] = C_RPG_IN
    for y in range(125, 135):
        px[57, y] = C_RPG_IN

    # Pixel icons inside RPG Window:
    # Bolt/Battery icon at (76, 113..119)
    bolt = ["00110", "01100", "11111", "00110", "01100", "10000"]
    for ry, row in enumerate(bolt):
        for rx, b in enumerate(row):
            if b == "1":
                px[76 + rx, 114 + ry] = C_FIRE_YEL

    # Pixel Red Heart icon at (10, 127..132)
    heart = ["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"]
    for ry, row in enumerate(heart):
        for rx, b in enumerate(row):
            if b == "1":
                px[10 + rx, 127 + ry] = C_FIRE_WHITE if (rx == 2 and ry == 1) else C_FIRE_RED

    # Pixel Winged Boot icon at (62, 127..132)
    boot = ["011100", "011100", "011100", "011111", "111111", "111111"]
    for ry, row in enumerate(boot):
        for rx, b in enumerate(row):
            if b == "1":
                px[62 + rx, 127 + ry] = C_CAT_LIT if ry < 4 else C_LOG_LIT

    # Hero Pixel Colon ':' at (gx=38..40, gy=12..22)
    for dy in (12, 13, 19, 20):
        for dx in (38, 39):
            px[dx, dy] = C_FIRE_YEL
            px[dx + 1, dy + 1] = (6, 8, 20)

    return upscale_nearest(im)


def make_campfire_frames() -> list[Image.Image]:
    """
    Type 24 (38x38 grid -> 76x76 physical @ x=72, y=136, 4 frames @ 500ms RLE):
    Larger 16-bit crackling campfire + rising embers/smoke + warm firelight pulse on traveler's
    hands + cozy sleeping orange pixel cat breathing/flicking its tail between traveler and fire!
    """
    gw, gh = 38, 38
    # 4 lush 13x14 pixel-art flame frames (fire center at local x=23, base at y=29)
    flame_shapes = [
        [
            "0000001000000",
            "0000012100000",
            "0000122210000",
            "0001223210100",
            "0011233321200",
            "0122334332210",
            "0123344433210",
            "1223444443320",
            "1234444444321",
            "1234444444321",
            "0134444444320",
            "0123444443210",
        ],
        [
            "0000000100000",
            "0000101210000",
            "0000112221000",
            "0001223322100",
            "0012233432100",
            "0122344433210",
            "1223444443210",
            "1233444444320",
            "0134444444321",
            "1234444444321",
            "0134444444310",
            "0123444443210",
        ],
        [
            "0000010000000",
            "0000121010000",
            "0001221121000",
            "0012332222100",
            "0122343332200",
            "1223444433210",
            "1234444443310",
            "0134444444321",
            "1234444444320",
            "1234444444321",
            "0134444444310",
            "0123444443210",
        ],
        [
            "0000001000000",
            "0000011100000",
            "0001012210100",
            "0001123321100",
            "0012234432210",
            "0123344443210",
            "1233444444310",
            "1234444444321",
            "1234444444321",
            "0134444444320",
            "0134444444310",
            "0123444443210",
        ],
    ]
    f_pal = {"1": C_FIRE_RED, "2": C_FIRE_ORG, "3": C_FIRE_YEL, "4": C_FIRE_WHITE}

    embers_per_frame = [
        [(22, 13, C_FIRE_YEL), (26, 9, C_FIRE_ORG), (20, 5, C_FIRE_RED), (25, 2, C_SMOKE_1)],
        [(21, 11, C_FIRE_WHITE), (27, 7, C_FIRE_ORG), (21, 3, C_SMOKE_1), (24, 1, C_SMOKE_2)],
        [(23, 12, C_FIRE_YEL), (20, 8, C_FIRE_ORG), (27, 4, C_FIRE_RED), (22, 2, C_SMOKE_2)],
        [(24, 10, C_FIRE_YEL), (19, 6, C_FIRE_RED), (26, 2, C_SMOKE_1), (19, 3, C_SMOKE_2)],
    ]

    frames: list[Image.Image] = []
    for f in range(4):
        im = Image.new("RGB", (gw, gh), C_TRANSPARENT)
        px = im.load()

        # Flickering warm ground glow ring around the firepit (local cx=23, gy=28..34)
        glow_rad = 12 + (f % 2) * 2
        for y in range(27, 35):
            for x in range(max(0, 23 - glow_rad), min(gw, 23 + glow_rad + 1)):
                dist = math.hypot((x - 23) * 0.82, (y - 30) * 2.0)
                if dist < 7.2:
                    px[x, y] = (118, 56, 42)
                elif dist < 11.2 and ((x + y + f) & 1 == 0):
                    px[x, y] = C_CLIFF_WARM

        # Cozy sleeping orange-and-white pixel cat curled in the warm glow (local x=6..12, y=22..25 -> global gx=42..48, gy=90..93)!
        cat_breath = 1 if f in (1, 2) else 0
        for cx in range(7, 12):
            px[cx, 23] = C_CAT_LIT if cx >= 10 else C_CAT_MID
            px[cx, 24] = C_CAT_DARK
        if cat_breath:
            px[9, 22] = C_CAT_MID      # gentle breathing back rise!
        px[11, 22] = C_CAT_LIT         # right ear lit by fire
        px[9, 22] = C_CAT_LIT if not cat_breath else C_CAT_LIT
        px[12, 23] = C_CAT_WHITE       # sleeping white muzzle facing fire
        # Tail tip gently flicks up on frame 3!
        if f == 3:
            px[6, 23] = C_CAT_LIT
            px[5, 22] = C_CAT_WHITE
        else:
            px[6, 24] = C_CAT_LIT
            px[5, 24] = C_CAT_WHITE

        # Crossed firewood logs & stones at base (local x=16..30, gy=29..32)
        for x in range(16, 31):
            px[x, 29] = C_LOG_LIT if 19 <= x <= 27 else C_LOG_MID
            px[x, 30] = C_LOG_DARK
        for sx in (15, 19, 23, 27, 31):
            px[sx, 30] = (98, 90, 102)
            px[sx, 31] = (46, 42, 54)

        # Draw 4-tone 13x12 pixel flame
        shape = flame_shapes[f]
        for ry, row in enumerate(shape):
            for rx, ch in enumerate(row):
                if ch in f_pal:
                    px[17 + rx, 17 + ry] = f_pal[ch]

        # Rising pixel embers & smoke puffs
        for ex, ey, ecol in embers_per_frame[f]:
            px[ex, ey] = ecol
            if ecol in (C_SMOKE_1, C_SMOKE_2) and ex + 1 < gw:
                px[ex + 1, ey] = C_SMOKE_2

        # Flickering firelight rim on traveler's hood & outstretched hands (local x=1..4, y=10..15 -> global gx=37..40, gy=78..83)!
        if f in (0, 2):
            px[4, 14] = C_FIRE_YEL
            px[1, 10] = C_SKIN_LIT
        else:
            px[4, 14] = C_SKIN_LIT

        frames.append(upscale_nearest(im))

    return frames


def make_lake_ripple_frames() -> list[Image.Image]:
    """Type 29 (34x16 grid -> 68x32 physical @ x=160, y=166, 6 frames @ 500ms RLE): Lake reflections."""
    gw, gh = 34, 16
    frames: list[Image.Image] = []
    for f in range(6):
        im = Image.new("RGB", (gw, gh), C_TRANSPARENT)
        px = im.load()
        # Moon reflection column around x=23, plus warm fire glint on left x=4..11
        for ry in range(1, gh - 1, 2):
            shift = int(round(1.8 * math.sin((2.0 * math.pi * f) / 6.0 + ry * 0.7)))
            half_w = max(1, 6 - ry // 3)
            cx = 22 + shift
            for x in range(max(0, cx - half_w), min(gw, cx + half_w + 1)):
                px[x, ry] = C_MOON_MID if abs(x - cx) <= 1 and ry < 7 else (64, 96, 148)
            # Warm amber firelight reflection near left bank
            if ry < 11:
                fx = 5 + ((f + ry) % 4)
                px[fx, ry] = C_FIRE_ORG if ry < 5 else (138, 68, 44)
                px[fx + 1, ry] = (138, 68, 44)
        frames.append(upscale_nearest(im))
    return frames


def make_star_twinkle_frames() -> list[Image.Image]:
    """Type 51 (42x24 grid -> 84x48 physical @ x=8, y=62, 7 frames @ 500ms RLE): Coprime pixel stars."""
    gw, gh = 42, 24
    stars = [(6, 5, 0), (16, 12, 2), (26, 4, 4), (36, 10, 1), (11, 19, 5), (31, 17, 3)]
    frames: list[Image.Image] = []
    for f in range(7):
        im = Image.new("RGB", (gw, gh), C_TRANSPARENT)
        px = im.load()
        for sx, sy, phase in stars:
            st = (f + phase) % 7
            if st == 0:
                px[sx, sy] = C_FIRE_WHITE
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    px[sx + dx, sy + dy] = (148, 186, 242)
            elif st in (1, 6):
                px[sx, sy] = (196, 218, 250)
            else:
                px[sx, sy] = (76, 106, 158)
        frames.append(upscale_nearest(im))
    return frames


def build_pixel_campfire() -> Path:
    print("Building Midnight Campfire (16-Bit Pure 2x2 Pixel-Art Scene + 4f Fire + 6f Lake + 7f Stars, RLE)...")
    bg = build_background()

    # Hero 16-bit Pixel Clock: HH (Type 4 @ x=20, y=14), MM (Type 5 @ x=86, y=14), SS (Type 6 @ x=146, y=34)
    DIG_W, DIG_H = 26, 38
    hh_mm_frames = make_hero_pixel_digit_table()
    sec_frames = [make_pixel_hud_text(ch, 6, 9, C_FIRE_YEL) for ch in DIGIT_CHARS]  # 12x18 physical

    # RPG Window Row 1 (y=226, h=14): THU (x=18, w=32), 26 (x=54, 2x10=20), NOV (x=78, w=32) | BATT (x=166, 3x10=30) + % (x=198)
    week_frames = [make_pixel_hud_text(d, 16, 7, C_FIRE_YEL) for d in WEEKDAYS]     # 32x14
    day_frames = [make_pixel_hud_text(c, 5, 7, C_RPG_HI) for c in DIGIT_CHARS]      # 10x14
    month_frames = [make_pixel_hud_text(m, 16, 7, C_MOON_SHAD) for m in MONTHS]     # 32x14
    batt_frames = [make_pixel_hud_text(c, 5, 7, C_RPG_HI) for c in DIGIT_CHARS]     # 10x14
    pct_frame = make_pixel_hud_text("%", 5, 7, C_FIRE_YEL)                          # 10x14

    # RPG Window Row 2 (y=252, h=14): HR (Type 19: 3x10=30 @ x=48) | Steps (Type 25: 5x10=50 @ x=148)
    hr_frames = [make_pixel_hud_text(c, 5, 7, (255, 132, 132)) for c in DIGIT_CHARS]
    step_frames = [make_pixel_hud_text(c, 5, 7, C_MOON_CORE) for c in DIGIT_CHARS]

    fire_frames = make_campfire_frames()       # 76x76 @ (72, 136)
    lake_frames = make_lake_ripple_frames()    # 68x32 @ (160, 166)
    star_frames = make_star_twinkle_frames()   # 84x48 @ (8, 60)

    # Hardware-faithful Type 10 preview
    prev = bg.copy()
    prev = paste_colorkey(prev, hh_mm_frames[5], (20, 14))             # 2
    prev = paste_colorkey(prev, hh_mm_frames[6], (20 + DIG_W, 14))     # 3
    prev = paste_colorkey(prev, hh_mm_frames[7], (86, 14))             # 4
    prev = paste_colorkey(prev, hh_mm_frames[11], (86 + DIG_W, 14))    # 8
    prev = paste_colorkey(prev, sec_frames[4], (146, 34))              # 1
    prev = paste_colorkey(prev, sec_frames[12], (146 + 12, 34))        # 9
    prev = paste_colorkey(prev, week_frames[11], (18, 226))            # THU
    prev = paste_colorkey(prev, day_frames[5], (54, 226))              # 2
    prev = paste_colorkey(prev, day_frames[9], (64, 226))              # 6
    prev = paste_colorkey(prev, month_frames[22], (78, 226))           # NOV
    prev = paste_colorkey(prev, batt_frames[12], (166 + 5, 226))       # 9
    prev = paste_colorkey(prev, batt_frames[11], (166 + 15, 226))      # 8
    prev = paste_colorkey(prev, pct_frame, (198, 226))                 # %
    prev = paste_colorkey(prev, hr_frames[10], (48 + 5, 252))          # 7
    prev = paste_colorkey(prev, hr_frames[7], (48 + 15, 252))          # 4
    for idx, d_idx in enumerate([11, 9, 7, 3]):
        prev = paste_colorkey(prev, step_frames[d_idx], (148 + 5 + idx * 10, 252))
    prev = paste_colorkey(prev, fire_frames[3], (72, 136))
    prev = paste_colorkey(prev, lake_frames[1], (160, 166))
    prev = paste_colorkey(prev, star_frames[0], (8, 60))

    entries_meta = [
        {"type": 4,  "w": DIG_W,    "h": DIG_H,    "x": 20,  "y": 14,  "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 5,  "w": DIG_W,    "h": DIG_H,    "x": 86,  "y": 14,  "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 6,  "w": 12,       "h": 18,       "x": 146, "y": 34,  "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,   "y": 0,   "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 32,       "h": 14,       "x": 78,  "y": 226, "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": 10,       "h": 14,       "x": 54,  "y": 226, "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 32,       "h": 14,       "x": 18,  "y": 226, "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,   "y": 0,   "anim_time": 0,   "frames": [bg]},
        {"type": 19, "w": 10,       "h": 14,       "x": 48,  "y": 252, "anim_time": 0,   "frames": hr_frames},
        {"type": 24, "w": 76,       "h": 76,       "x": 72,  "y": 136, "anim_time": 100, "frames": fire_frames},
        {"type": 25, "w": 10,       "h": 14,       "x": 148, "y": 252, "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": 68,       "h": 32,       "x": 160, "y": 166, "anim_time": 100, "frames": lake_frames},
        {"type": 33, "w": 10,       "h": 14,       "x": 166, "y": 226, "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 10,       "h": 14,       "x": 198, "y": 226, "anim_time": 0,   "frames": [pct_frame]},
        {"type": 51, "w": 84,       "h": 48,       "x": 8,   "y": 60,  "anim_time": 100, "frames": star_frames},
    ]

    out_bin = OUT_DIR / "Midnight_Campfire.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, OUT_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    build_pixel_campfire()
