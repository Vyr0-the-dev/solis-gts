#!/usr/bin/env python3
"""
Minimal Pill & Orbit Dual — Play Store-Faithful QCY Watch GTS Compilers (240x280 RGB565-BE RLE):
  - 0x00F0001F: Minimal Pill — Exact Luka Minimal (#1/#3) proportions:
      * 12 whisper-thin perimeter hour pinpoints at R=112px.
      * Crisp bold Hour (Type 4) at 10-o'clock field, short thick rounded peach-coral pill Minute hand
        (Type 2 @ R=70..104px), glowing coral-red orbiting Second dot (Type 3 @ R=112px).
      * Bottom circular warm-bronze battery ring (3.2px stroke) with crisp coral 5-level battery icon
        (Type 8) breaking the top rim + tightly spaced live Battery % (Types 33/34).
  - 0x00F00020: Orbit Dual — Exact Luka Orbit (#1/#3) two-tangent-circle silhouette:
      * Top dark-lavender tangent orbital ring (centered at 120, 18) kissing a REAL hardware-rotating
        236x236 bottom Minute wheel (Type 2 @ 120, 260, verified signed int16 at firmware 0x04BF20!)
        whose live minute (35 · 40 · 45 · 50 · 55) sweeps continuously under the central notch!
      * Glowing lavender center circle at (120, 122) with downward pointer notch displaying live Hour
        (Type 4), flanked by live Battery % (left wing, T8/33/34) and live Month/Day (right wing, T12/13).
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

from build_cartier_santos import composite_rotated_hand
from build_pool_relax import rgba_to_colorkey_hand
from lunar_common import (
    SCREEN_H,
    SCREEN_W,
    load_font,
    make_digit_14_table,
    make_month_24_table,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

CX, CY = SCREEN_W // 2, SCREEN_H // 2
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)


def draw_rotated_label(
    canvas: Image.Image,
    text: str,
    font,
    color: tuple[int, int, int, int],
    cx: float,
    cy: float,
    radius: float,
    angle_cw_deg: float,
) -> None:
    """Stamp crisp text tangent to a circle at angle_cw_deg (0 = top/12h), upright when rotated to 0 deg."""
    rad = math.radians(angle_cw_deg - 90.0)
    tx = cx + math.cos(rad) * radius
    ty = cy + math.sin(rad) * radius

    bb = font.getbbox(text)
    tw, th = bb[2] - bb[0] + 12, bb[3] - bb[1] + 12
    patch = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    pd = ImageDraw.Draw(patch)
    pd.text((6 - bb[0], 6 - bb[1]), text, font=font, fill=color)
    rot = patch.rotate(-angle_cw_deg, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(rot, (int(round(tx - rot.width / 2)), int(round(ty - rot.height / 2))))


def composite_hand_at(
    dst: Image.Image,
    hand_rgb: Image.Image,
    center_x: int,
    center_y: int,
    pivot_y: int,
    angle_cw_deg: float,
) -> Image.Image:
    """Composite a colorkey hand sprite at arbitrary (center_x, center_y) for accurate Type 10 preview."""
    w, h = hand_rgb.size
    rgba = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    spx = hand_rgb.load()
    rpx = rgba.load()
    for y in range(h):
        for x in range(w):
            r, g, b = spx[x, y]
            if r > 0 or g > 0 or b > 0:
                rpx[x, y] = (r, g, b, 255)
    rad_max = max(w, h) + 8
    csz = rad_max * 2
    layer = Image.new("RGBA", (csz, csz), (0, 0, 0, 0))
    layer.paste(rgba, (rad_max - w // 2, rad_max - pivot_y))
    rot = layer.rotate(-angle_cw_deg, resample=Image.Resampling.BICUBIC, expand=False)
    base = dst.convert("RGBA")
    base.alpha_composite(rot, (center_x - rad_max, center_y - rad_max))
    return base.convert("RGB")


# ==============================================================================
# 1. MINIMAL PILL (0x00F0001F — Play Store #1/#3 Faithful)
# ==============================================================================
def build_minimal_pill() -> tuple[Path, Image.Image]:
    s = 4
    PEACH = (244, 186, 146)
    CORAL = (246, 86, 60)

    bg_hi = Image.new("RGBA", (SCREEN_W * s, SCREEN_H * s), (0, 0, 0, 255))
    d = ImageDraw.Draw(bg_hi)

    # 12 whisper-thin outer perimeter pinpoints (R=112px) — exact Play Store #1 airy scale!
    for i in range(12):
        rad = math.radians(i * 30.0 - 90.0)
        dx = CX * s + math.cos(rad) * 112 * s
        dy = CY * s + math.sin(rad) * 112 * s
        r_dot = (1.8 if i % 3 == 0 else 1.2) * s
        col = (232, 234, 240, 255) if i % 3 == 0 else (128, 132, 140, 255)
        d.ellipse([(dx - r_dot, dy - r_dot), (dx + r_dot, dy + r_dot)], fill=col)

    # Bottom circular warm-bronze battery ring (center 120, 198, R=32px, thick 3.2px stroke like #1!)
    bcx, bcy, br = CX * s, 198 * s, 32 * s
    d.ellipse([(bcx - br, bcy - br), (bcx + br, bcy + br)], outline=(66, 54, 46, 255), width=int(3.2 * s))
    # Clean black gap at top of battery ring so the coral battery icon breaks the ring sharply!
    d.rectangle([(112 * s, 160 * s), (128 * s, 174 * s)], fill=(0, 0, 0, 255))
    bg = bg_hi.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # Short, plump rounded peach-coral pill Minute hand (Type 2: R=68..102px, 11px thick — exact #1 shape!)
    m_w, m_h, m_piv = 16, 108, 104
    m_hi = Image.new("RGBA", (m_w * s, m_h * s), (0, 0, 0, 0))
    md = ImageDraw.Draw(m_hi)
    md.rounded_rectangle([(2.5 * s, 3 * s), (13.5 * s, 35 * s)], radius=5.5 * s, fill=PEACH + (255,))
    min_hand = rgba_to_colorkey_hand(m_hi, m_w, m_h, alpha_cut=110)

    # Bold glowing coral-red orbiting Second dot (Type 3: 11px dot sweeping right on the R=112 perimeter!)
    s_w, s_h, s_piv = 16, 120, 112
    s_hi = Image.new("RGBA", (s_w * s, s_h * s), (0, 0, 0, 0))
    sd = ImageDraw.Draw(s_hi)
    sd.ellipse([(2.5 * s, 2.5 * s), (13.5 * s, 13.5 * s)], fill=CORAL + (255,))
    sec_hand = rgba_to_colorkey_hand(s_hi, s_w, s_h, alpha_cut=110)

    # Crisp bold Hour HH (Type 4) positioned in the iconic upper-left ~10-o'clock zone (exact #1!)
    HW, HH_H = 18, 32
    hour_frames = make_digit_14_table(HW, HH_H, "bahnschrift.ttf", 31, WHITE, BLACK, axes=[700, 100])
    X_HH, Y_HH = 24, 88

    # Crisp coral 5-level battery icon (Type 8) breaking the top of the bottom ring at (116, 160)
    bat_frames = []
    for lvl in range(5):
        bi = Image.new("RGB", (8, 14), BLACK)
        bd = ImageDraw.Draw(bi)
        bd.rectangle([(2, 0), (5, 2)], fill=CORAL)
        bd.rectangle([(1, 2), (6, 13)], outline=CORAL, width=1)
        fh = int(round((lvl + 1) * 9 / 5))
        bd.rectangle([(2, 12 - fh), (5, 12)], fill=CORAL)
        bat_frames.append(bi)
    X_BICON, Y_BICON = 116, 160

    # Tight, crisp Battery % centered inside the bottom circular ring (Type 33 3-digit + Type 34 %)
    BW, BH = 9, 17
    batt_frames = make_digit_14_table(BW, BH, "bahnschrift.ttf", 16, WHITE, BLACK, axes=[600, 100])
    pct_sym = render_colorkey_text_frame("%", 10, BH, "bahnschrift.ttf", 15, WHITE, BLACK, axes=[600, 100])
    X_BATT, X_PCT, Y_BATT = 102, 129, 191

    prev = bg.copy()
    prev = paste_colorkey(prev, hour_frames[4], (X_HH, Y_HH))            # 1
    prev = paste_colorkey(prev, hour_frames[3], (X_HH + HW, Y_HH))       # 0
    prev = paste_colorkey(prev, bat_frames[3], (X_BICON, Y_BICON))
    prev = paste_colorkey(prev, batt_frames[11], (X_BATT + 4, Y_BATT))   # 8
    prev = paste_colorkey(prev, batt_frames[9], (X_BATT + 4 + BW, Y_BATT))  # 6
    prev = paste_colorkey(prev, pct_sym, (X_PCT, Y_BATT))                # %
    prev = composite_rotated_hand(prev, min_hand, m_piv, 50.0)
    prev = composite_rotated_hand(prev, sec_hand, s_piv, 206.0)

    entries = [
        {"type": 2,  "w": m_w, "h": m_h, "x": CX, "y": CY, "pivot_y": m_piv, "frames": [min_hand]},
        {"type": 3,  "w": s_w, "h": s_h, "x": CX, "y": CY, "pivot_y": s_piv, "frames": [sec_hand]},
        {"type": 4,  "w": HW,  "h": HH_H,"x": X_HH, "y": Y_HH, "anim_time": 0, "frames": hour_frames},
        {"type": 8,  "w": 8,   "h": 14,  "x": X_BICON, "y": Y_BICON, "anim_time": 0, "frames": bat_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 33, "w": BW,  "h": BH,  "x": X_BATT, "y": Y_BATT, "anim_time": 0, "frames": batt_frames},
        {"type": 34, "w": 10,  "h": BH,  "x": X_PCT,  "y": Y_BATT, "anim_time": 0, "frames": [pct_sym]},
    ]
    out_dir = CUSTOM_DIR / "Minimal Pill"
    out_bin = out_dir / "Minimal_Pill.bin"
    pack_and_compress_watchface(entries, 0x00F0001F, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


# ==============================================================================
# 2. ORBIT DUAL (0x00F00020 — Play Store #1/#3 Faithful Two-Tangent-Circle Silhouette!)
# ==============================================================================
def build_orbit_dual() -> tuple[Path, Image.Image]:
    s = 4
    LAV = (196, 184, 250)
    LAV_RING = (76, 70, 114)
    LAV_SUB = (146, 138, 198)

    bg_hi = Image.new("RGBA", (SCREEN_W * s, SCREEN_H * s), (0, 0, 0, 255))
    d = ImageDraw.Draw(bg_hi)

    # Top tangent orbital circle (centered at 120, 14, R=118 -> bottom kisses y=132!)
    top_cx, top_cy, top_r = CX * s, 14 * s, 118 * s
    d.ellipse([(top_cx - top_r, top_cy - top_r), (top_cx + top_r, top_cy + top_r)], fill=(12, 11, 18, 255), outline=LAV_RING + (255,), width=int(1.8 * s))

    # Decorative outer orbital dots along the top arc (subtle architectural framing matching #1)
    for ang_deg in [115, 132, 148, 212, 228, 245]:
        rad = math.radians(ang_deg - 90.0)
        px = top_cx + math.cos(rad) * 98 * s
        py = top_cy + math.sin(rad) * 98 * s
        r_d = 1.6 * s
        d.ellipse([(px - r_d, py - r_d), (px + r_d, py + r_d)], fill=LAV_SUB + (255,))

    # Bottom tangent orbital circle well (centered at 120, 260, R=118 -> top kisses y=142!)
    bot_cx, bot_cy, bot_r = CX * s, 260 * s, 118 * s
    d.ellipse([(bot_cx - bot_r, bot_cy - bot_r), (bot_cx + bot_r, bot_cy + bot_r)], fill=(12, 11, 18, 255), outline=LAV_RING + (255,), width=int(1.8 * s))

    # Glowing lavender central Hour Lens circle at (120, 122), R=22px + crisp downward pointer stem touching bottom arc!
    lcx, lcy, lr = CX * s, 122 * s, 22 * s
    d.line([(CX * s, 144 * s), (CX * s, 152 * s)], fill=LAV + (255,), width=int(3.0 * s))
    d.ellipse([(lcx - lr, lcy - lr), (lcx + lr, lcy + lr)], fill=(14, 13, 22, 255), outline=LAV + (255,), width=int(2.6 * s))
    bg = bg_hi.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # REAL CONTINUOUS HARDWARE-ROTATING BOTTOM MINUTE WHEEL (Type 2, 236x236 @ (120, 260), pivot_y=118!)
    # w=236 (!= 240 so firmware 0x04BF20 uses signed int16 entry.x=120, entry.y=260!)
    M_SZ = 236
    M_PIV = M_SZ // 2
    mw_hi = Image.new("RGBA", (M_SZ * s, M_SZ * s), (0, 0, 0, 0))
    md = ImageDraw.Draw(mw_hi)
    mcx = mcy = (M_SZ * s) / 2.0
    f_mn = load_font("bahnschrift.ttf", 19 * s, axes=[600, 100])
    for m in range(0, 60, 5):
        # Minute m rotates CW by m*6 deg at minute m -> place at -(m*6) so m arrives upright at 0 deg (top of bottom wheel, y=166)!
        ang = -(m * 6.0)
        draw_rotated_label(mw_hi, f"{m:02d}", f_mn, (246, 246, 254, 255), mcx, mcy, 94 * s, ang)
        # Subtle mid-dot between 5-minute marks
        rad = math.radians(ang - 15.0 - 90.0)
        dx, dy = mcx + math.cos(rad) * 94 * s, mcy + math.sin(rad) * 94 * s
        md.ellipse([(dx - 1.6 * s, dy - 1.6 * s), (dx + 1.6 * s, dy + 1.6 * s)], fill=LAV_SUB + (255,))
    min_wheel = rgba_to_colorkey_hand(mw_hi, M_SZ, M_SZ, alpha_cut=88)

    # Live Hour HH (Type 4) centered inside the glowing lavender lens (120, 122)!
    HW, HH_H = 12, 22
    hr_frames = make_digit_14_table(HW, HH_H, "bahnschrift.ttf", 21, WHITE, (14, 13, 22), axes=[700, 100])
    X_HH, Y_HH = CX - HW, 122 - HH_H // 2

    # Left open wing: Lavender 5-level Battery icon (Type 8) + live 86% (Types 33+34) — exact #1!
    bat_icons = []
    for lvl in range(5):
        bi = Image.new("RGB", (8, 14), BLACK)
        bd = ImageDraw.Draw(bi)
        bd.rectangle([(2, 0), (5, 2)], fill=LAV)
        bd.rectangle([(1, 2), (6, 13)], outline=LAV, width=1)
        fh = int(round((lvl + 1) * 9 / 5))
        bd.rectangle([(2, 12 - fh), (5, 12)], fill=LAV)
        bat_icons.append(bi)
    X_BICON, Y_BICON = 24, 114

    BW, BH = 8, 15
    batt_frames = make_digit_14_table(BW, BH, "bahnschrift.ttf", 14, WHITE, BLACK, axes=[600, 100])
    pct_sym = render_colorkey_text_frame("%", 9, BH, "bahnschrift.ttf", 13, LAV, BLACK, axes=[600, 100])
    X_BATT, X_PCT, Y_BATT = 10, 35, 135

    # Right open wing: Lavender Month (Type 12) + crisp white Day (Type 13) — exact #1!
    mon_frames = make_month_24_table(32, 14, "bahnschrift.ttf", 12, LAV, BLACK, axes=[600, 100])
    day_frames = make_digit_14_table(9, 15, "bahnschrift.ttf", 14, WHITE, BLACK, axes=[600, 100])
    X_MON, Y_MON = 196, 116
    X_DAY, Y_DAY = 203, 135

    prev = bg.copy()
    prev = paste_colorkey(prev, hr_frames[4], (X_HH, Y_HH))            # 1
    prev = paste_colorkey(prev, hr_frames[5], (X_HH + HW, Y_HH))       # 2
    prev = paste_colorkey(prev, bat_icons[3], (X_BICON, Y_BICON))
    prev = paste_colorkey(prev, batt_frames[11], (X_BATT + 4, Y_BATT))
    prev = paste_colorkey(prev, batt_frames[9], (X_BATT + 4 + BW, Y_BATT))
    prev = paste_colorkey(prev, pct_sym, (X_PCT, Y_BATT))
    prev = paste_colorkey(prev, mon_frames[21], (X_MON, Y_MON))        # OCT
    prev = paste_colorkey(prev, day_frames[5], (X_DAY, Y_DAY))         # 2
    prev = paste_colorkey(prev, day_frames[11], (X_DAY + 9, Y_DAY))    # 8
    # Preview at :45 -> 270 deg CW rotation brings '45' dead-center upright under the lavender pointer!
    prev = composite_hand_at(prev, min_wheel, CX, 260, M_PIV, 270.0)

    entries = [
        {"type": 2,  "w": M_SZ, "h": M_SZ, "x": CX,      "y": 260,     "pivot_y": M_PIV, "frames": [min_wheel]},
        {"type": 4,  "w": HW,   "h": HH_H, "x": X_HH,    "y": Y_HH,    "anim_time": 0,   "frames": hr_frames},
        {"type": 8,  "w": 8,    "h": 14,   "x": X_BICON, "y": Y_BICON, "anim_time": 0,   "frames": bat_icons},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0,     "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 32,   "h": 14,   "x": X_MON,   "y": Y_MON,   "anim_time": 0,   "frames": mon_frames},
        {"type": 13, "w": 9,    "h": 15,   "x": X_DAY,   "y": Y_DAY,   "anim_time": 0,   "frames": day_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0,     "anim_time": 0,   "frames": [bg]},
        {"type": 33, "w": BW,   "h": BH,   "x": X_BATT,  "y": Y_BATT,  "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 9,    "h": BH,   "x": X_PCT,   "y": Y_BATT,  "anim_time": 0,   "frames": [pct_sym]},
    ]
    out_dir = CUSTOM_DIR / "Orbit Dual"
    out_bin = out_dir / "Orbit_Dual.bin"
    pack_and_compress_watchface(entries, 0x00F00020, out_bin, prev, out_dir / "preview.png")
    return out_bin, prev


def main() -> int:
    previews = []
    for name, fn in [
        ("Minimal Pill (v2)", build_minimal_pill),
        ("Orbit Dual (v2)", build_orbit_dual),
    ]:
        _, prev = fn()
        previews.append((name, prev))

    pad = 14
    gal = Image.new("RGB", (2 * (SCREEN_W + pad) + pad, SCREEN_H + 26 + 2 * pad), (14, 16, 20))
    d = ImageDraw.Draw(gal)
    for i, (name, im) in enumerate(previews):
        x0 = pad + i * (SCREEN_W + pad)
        d.text((x0, pad), f"{i + 1}. {name}", fill=(245, 220, 130))
        gal.paste(im, (x0, pad + 18))
    out = Path(r"C:\Users\feaz\.gemini\antigravity\brain\fd75253b-743b-4823-aa53-3efee121ff30\scratch\inspect_batch\minimal_orbit_v2_preview.png")
    gal.save(out)
    print("Saved Minimal + Orbit v2 gallery ->", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
