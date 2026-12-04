#!/usr/bin/env python3
"""SOLIS AI Animated v5 — 4 Avant-Garde Hardware-Animated & Depth Watchfaces for QCY Watch GTS.

All 4 dials are tuned natively for QCY Watch GTS (WA22GTSA / RTL8763E, 240x280 RGB565-BE, RLE cm=2,
hardware 2.00 Hz / 500ms GUI tick, <= 850 KB) with bespoke 3D-shaded typography, real multi-layer depth,
live ticking Type 6 seconds, and coprime/seamless animated loops:

  1. Gargantua Eclipse Depth    (0x00F000D7) — Swirling relativistic black-hole accretion disk (Type 17 8f)
                                               + 3D chiseled gold-platinum numerals behind opaque Type 49
                                               Event Horizon + blazing front plasma stream (Type 51 8f).
  2. Koi Pond Ripple Depth      (0x00F000D8) — Two sinuous animated Kohaku & Ogon koi fish (Type 17 8f)
                                               swimming beneath carved ivory numerals & Type 49 lily pads /
                                               blooming lotus + coprime raindrop water ripples (Type 51 5f).
  3. Bioluminescent Abyss Depth (0x00F000D9) — Pure AMOLED obsidian ocean + monumental 3D refractive ice-glass
                                               stacked numerals + pulsing neon jellyfish swimming IN FRONT OF
                                               time (Type 24 8f) + rising coprime plankton (Type 51 5f).
  4. Ferrofluid Pulse 3D        (0x00F000DA) — Machined obsidian-titanium gallery dial + 3D normal-mapped HDR
                                               iridescent liquid-chrome ferrofluid spikes morphing live
                                               (Type 24 8f) + plasma flux reticle (Type 29 4f) + matching
                                               3D inflated liquid-mercury chrome numerals.

Stages compiled .bin files, animated GIFs, 4x1 showcase (`showcase_ai_anim_4.jpg`), 4x1 animated GIF
(`showcase_ai_anim_4.gif`), and 4x4 frame filmstrip (`filmstrip_ai_anim_4.jpg`) under
`research/ai_animated_v5/` for user review before optional app integration.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

ROOT = Path(r"C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS")
BUILDERS = ROOT / "watchfaces" / "builders"
sys.path.insert(0, str(BUILDERS))

from build_ai_curated_v2_8 import _win_font
from build_batch_v2_62 import BLACK, DIGITS_14, WHITE
from lunar_common import (
    SCREEN_H,
    SCREEN_W,
    make_digit_14_table,
    make_month_24_table,
    make_weekday_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

OUT_DIR = ROOT / "research" / "ai_animated_v5"
OUT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# COLORKEY & SHARED 3D GLYPH SHADERS
# ---------------------------------------------------------------------------
def _safe_opaque(rgb: np.ndarray, mask: np.ndarray, floor: tuple[int, int, int] = (8, 8, 12)) -> np.ndarray:
    """Guarantee every visible pixel avoids RGB565 0x0000 colorkey while background stays (0,0,0)."""
    out = np.zeros_like(rgb, dtype=np.uint8)
    vis = mask.astype(bool)
    clipped = np.clip(rgb, 0, 255).astype(np.uint8)
    # Any visible pixel whose RGB565 would be 0x0000 gets lifted to safe near-black floor
    too_dark = vis & ((clipped[:, :, 0] >> 3) == 0) & ((clipped[:, :, 1] >> 2) == 0) & ((clipped[:, :, 2] >> 3) == 0)
    out[vis] = clipped[vis]
    out[too_dark] = np.array(floor, dtype=np.uint8)
    return out


def _glyph_alpha_hi(ch: str, w: int, h: int, font_name: str, fs: int, scale: int = 4, axes: list[int] | None = None) -> np.ndarray:
    """Supersampled crisp glyph alpha mask in [0, 1] centered cleanly on baseline."""
    W, H = w * scale, h * scale
    im = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(im)
    f = _win_font(font_name, fs * scale, axes=axes)
    ref = dr.textbbox((0, 0), "0", font=f)
    bb = dr.textbbox((0, 0), ch, font=f)
    tw = bb[2] - bb[0]
    ref_h = ref[3] - ref[1]
    tx = (W - tw) // 2 - bb[0]
    ty = (H - ref_h) // 2 - ref[1]
    dr.text((tx, ty), ch, font=f, fill=255)
    return np.asarray(im, dtype=np.float32) / 255.0


def _shade_celestial_gold_glyph(
    ch: str, w: int, h: int, font_name: str, fs: int, matte_rgb: tuple[int, int, int] = (12, 8, 6)
) -> Image.Image:
    """3D chiseled platinum-gold monumental serif digit lit from below by warm Gargantua plasma."""
    S = 4
    alpha = _glyph_alpha_hi(ch, w, h, font_name, fs, scale=S)
    inside = alpha > 0.35
    if not inside.any():
        return Image.new("RGB", (w, h), BLACK)

    dist = ndimage.distance_transform_edt(inside)
    bevel_r = max(3.5, float(dist.max()) * 0.44)
    z = np.clip(dist / bevel_r, 0.0, 1.0)
    z = np.sqrt(np.clip(2.0 * z - z * z, 0.0, 1.0))
    z = ndimage.gaussian_filter(z, sigma=1.0)

    gy, gx = np.gradient(z)
    nx, ny, nz = -gx * 2.8, -gy * 2.8, np.ones_like(z) * 0.72
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    H_hi, W_hi = alpha.shape
    yy, xx = np.mgrid[0:H_hi, 0:W_hi].astype(np.float32)
    yn = yy / max(1.0, H_hi - 1)  # 0=top (cool platinum), 1=bottom (warm molten gold from black hole)

    l_top = np.clip(nx * -0.45 + ny * -0.72 + nz * 0.52, 0.0, 1.0)
    l_bot = np.clip(nx * 0.12 + ny * 0.85 + nz * 0.52, 0.0, 1.0)
    spec = np.power(l_top, 6.0) * 0.90
    warm_bounce = (0.35 + 0.65 * yn) * (0.45 + 0.55 * l_bot)
    sheen = 0.5 + 0.5 * np.sin((xx / W_hi * 2.5 + yn * 3.8) * np.pi)

    r = 148 + 72 * l_top + 64 * warm_bounce + 22 * sheen + 70 * spec
    g = 128 + 68 * l_top + 38 * warm_bounce + 20 * sheen + 66 * spec
    b = 104 + 66 * l_top - 26 * warm_bounce + 18 * sheen + 62 * spec
    rgb = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1)

    bg = np.full_like(rgb, matte_rgb, dtype=np.float32)
    comp = rgb * alpha[:, :, None] + bg * (1.0 - alpha[:, :, None])
    im_s = Image.fromarray(comp.astype(np.uint8), "RGB").resize((w, h), Image.Resampling.LANCZOS)
    a_s = Image.fromarray((alpha * 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.LANCZOS)
    return Image.fromarray(_safe_opaque(np.asarray(im_s), np.asarray(a_s) >= 72, floor=(14, 10, 8)), "RGB")


def _shade_carved_ivory_glyph(
    ch: str, w: int, h: int, font_name: str, fs: int, matte_rgb: tuple[int, int, int] = (10, 34, 38)
) -> Image.Image:
    """3D carved luminous porcelain-ivory digit with delicate jade-gold bevel for Koi Pond."""
    S = 4
    alpha = _glyph_alpha_hi(ch, w, h, font_name, fs, scale=S)
    inside = alpha > 0.35
    if not inside.any():
        return Image.new("RGB", (w, h), BLACK)

    dist = ndimage.distance_transform_edt(inside)
    bevel_r = max(3.5, float(dist.max()) * 0.48)
    z = np.clip(dist / bevel_r, 0.0, 1.0)
    z = np.power(z, 0.65)
    z = ndimage.gaussian_filter(z, sigma=1.1)

    gy, gx = np.gradient(z)
    nx, ny, nz = -gx * 2.5, -gy * 2.5, np.ones_like(z) * 0.80
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    l_key = np.clip(nx * -0.52 + ny * -0.68 + nz * 0.52, 0.0, 1.0)
    l_rim = np.clip(nx * 0.45 + ny * 0.60 + nz * 0.65, 0.0, 1.0)
    spec = np.power(l_key, 5.0) * 0.55

    # Warm porcelain-ivory core with subtle jade ambient bounce in shadows
    r = 166 + 76 * l_key + 16 * l_rim + 40 * spec
    g = 172 + 70 * l_key + 18 * l_rim + 38 * spec
    b = 152 + 64 * l_key + 14 * l_rim + 32 * spec
    rgb = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1)

    bg = np.full_like(rgb, matte_rgb, dtype=np.float32)
    comp = rgb * alpha[:, :, None] + bg * (1.0 - alpha[:, :, None])
    im_s = Image.fromarray(comp.astype(np.uint8), "RGB").resize((w, h), Image.Resampling.LANCZOS)
    a_s = Image.fromarray((alpha * 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.LANCZOS)
    return Image.fromarray(_safe_opaque(np.asarray(im_s), np.asarray(a_s) >= 72, floor=(14, 24, 24)), "RGB")


def _shade_abyss_glass_glyph(
    ch: str, w: int, h: int, font_name: str, fs: int, tint_mode: str = "cyan"
) -> Image.Image:
    """3D refractive frosted abyssal-glass glyph with glowing Fresnel cyan/violet rim on pure OLED black."""
    S = 4
    alpha = _glyph_alpha_hi(ch, w, h, font_name, fs, scale=S)
    alpha_soft = ndimage.gaussian_filter(alpha, sigma=1.4)
    inside = alpha_soft > 0.36
    if not inside.any():
        return Image.new("RGB", (w, h), BLACK)

    dist = ndimage.distance_transform_edt(inside)
    dmax = max(1.0, float(dist.max()))
    dn = np.clip(dist / dmax, 0.0, 1.0)

    # Glass slab heightfield with crisp chamfered edges & hollow luminous refractive core
    z = np.power(np.clip(1.0 - np.power(1.0 - dn, 2.2), 0.0, 1.0), 0.55)
    z = ndimage.gaussian_filter(z, sigma=1.6) * inside

    gy, gx = np.gradient(z)
    nx, ny, nz = -gx * 10.0, -gy * 10.0, np.ones_like(z) * 0.85
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    H_hi, W_hi = alpha.shape
    yy, xx = np.mgrid[0:H_hi, 0:W_hi].astype(np.float32)
    xn, yn = xx / max(1.0, W_hi - 1), yy / max(1.0, H_hi - 1)

    fresnel = np.power(np.clip(1.0 - nz, 0.0, 1.0), 1.45)
    rim_band = np.exp(-np.power((dn - 0.14) / 0.11, 2.0))
    l_key = np.clip(nx * -0.45 + ny * -0.75 + nz * 0.48, 0.0, 1.0)
    caustic = 0.5 + 0.5 * np.sin((xn * 4.5 + yn * 5.2 + nx * 1.4) * np.pi)
    spec = np.power(l_key, 7.0) * 0.95

    if tint_mode == "cyan":
        r = 16 + 42 * fresnel + 95 * rim_band + 165 * spec + 18 * caustic * (1.0 - dn * 0.4)
        g = 62 + 128 * fresnel + 135 * rim_band + 150 * spec + 36 * caustic
        b = 128 + 115 * fresnel + 115 * rim_band + 125 * spec + 44 * caustic
    else:
        # Deep bioluminescent sapphire-violet for minutes
        r = 56 + 118 * fresnel + 118 * rim_band + 155 * spec + 26 * caustic
        g = 48 + 94 * fresnel + 108 * rim_band + 145 * spec + 34 * caustic
        b = 148 + 105 * fresnel + 110 * rim_band + 120 * spec + 42 * caustic

    rgb = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1)
    comp = rgb * alpha[:, :, None]
    im_s = Image.fromarray(comp.astype(np.uint8), "RGB").resize((w, h), Image.Resampling.LANCZOS)
    a_s = Image.fromarray((alpha * 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.LANCZOS)
    return Image.fromarray(_safe_opaque(np.asarray(im_s), np.asarray(a_s) >= 68, floor=(8, 16, 28)), "RGB")


def _shade_liquid_chrome_iridescent_glyph(ch: str, w: int, h: int, font_name: str = "ariblk.ttf", fs: int = 64) -> Image.Image:
    """3D inflated liquid-mercury chrome glyph with subtle cyan/copper thin-film iridescence."""
    S = 4
    alpha = _glyph_alpha_hi(ch, w, h, font_name, fs, scale=S)
    alpha_soft = ndimage.gaussian_filter(alpha, sigma=1.9)
    inside = alpha_soft > 0.36
    if not inside.any():
        return Image.new("RGB", (w, h), BLACK)

    dist = ndimage.distance_transform_edt(inside)
    dmax = max(1.0, float(dist.max()))
    dn = np.clip(dist / dmax, 0.0, 1.0)
    z = np.power(np.clip(1.0 - np.power(1.0 - dn, 2.3), 0.0, 1.0), 0.52)
    z = ndimage.gaussian_filter(z, sigma=2.0) * inside

    gy, gx = np.gradient(z)
    nx, ny, nz = -gx * 15.0, -gy * 15.0, np.ones_like(z) * 0.85
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    rx, ry = 2.0 * nz * nx, 2.0 * nz * ny
    ry_t = ry * 0.85 + rx * 0.35
    sky = np.power(np.clip((-ry_t - 0.04) / 0.55, 0.0, 1.0), 0.62)
    horizon = np.exp(-np.power((ry_t - 0.04) / 0.14, 2.0))
    ground = np.clip((ry_t - 0.15) / 0.55, 0.0, 1.0)
    spec1 = np.exp(-np.power((ry_t + 0.46) / 0.15, 2.0)) * np.exp(-np.power((rx + 0.15) / 0.52, 2.0))
    spec2 = np.exp(-np.power((ry_t - 0.36) / 0.18, 2.0)) * np.exp(-np.power((rx - 0.22) / 0.46, 2.0))
    fresnel = np.power(np.clip(1.0 - nz, 0.0, 1.0), 1.8)

    base = 112 + 128 * sky - 62 * horizon + 66 * ground + 96 * spec1 + 52 * spec2
    # Thin-film cyan-top / copper-bottom edge iridescence linking digits to ferrofluid core
    irid_phase = fresnel * 3.14159 + ry * 1.4
    r = base + fresnel * (52 * np.cos(irid_phase - 0.4) + 26)
    g = base + fresnel * (36 * np.cos(irid_phase + 1.6) + 18)
    b = base + fresnel * (62 * np.cos(irid_phase + 3.0) + 28)
    rgb = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1)

    bg = np.full_like(rgb, (10, 12, 16), dtype=np.float32)
    comp = rgb * alpha[:, :, None] + bg * (1.0 - alpha[:, :, None])
    im_s = Image.fromarray(comp.astype(np.uint8), "RGB").resize((w, h), Image.Resampling.LANCZOS)
    a_s = Image.fromarray((alpha * 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.LANCZOS)
    return Image.fromarray(_safe_opaque(np.asarray(im_s), np.asarray(a_s) >= 68, floor=(16, 18, 22)), "RGB")


# ---------------------------------------------------------------------------
# WATCHFACE 1: GARGANTUA ECLIPSE DEPTH (0x00F000D7)
# ---------------------------------------------------------------------------
def build_gargantua_eclipse_depth() -> dict[str, Any]:
    print("Building 1/4: Gargantua Eclipse Depth (8f Relativistic Accretion + Type 49 Event Horizon + 8f Front Stream)...")
    S = 2
    W, H = SCREEN_W * S, SCREEN_H * S
    cx, cy = 120.0 * S, 168.0 * S
    R_bh = 43.0 * S
    tilt = math.radians(-8.5)
    ct, st = math.cos(tilt), math.sin(tilt)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = xx - cx
    dy = yy - cy
    r = np.sqrt(dx * dx + dy * dy) + 1e-5
    ang = np.arctan2(dy, dx)

    # Tilted accretion-disk coordinates
    tx = dx * ct + dy * st
    ty = -dx * st + dy * ct
    # Elliptical disk distance (compressed vertically into relativistic plane)
    disk_r = np.sqrt((tx / (118.0 * S)) ** 2 + (ty / (19.0 * S)) ** 2)
    disk_ang = np.arctan2(ty / (19.0 * S), tx / (118.0 * S))

    # Static starfield in upper sky (clean sparse pinpoints -> RLE friendly!)
    rng = np.random.default_rng(42)
    stars = np.zeros((H, W, 3), dtype=np.float32)
    for _ in range(44):
        sx = int(rng.integers(10 * S, (SCREEN_W - 10) * S))
        sy = int(rng.integers(8 * S, 118 * S))
        br = float(rng.uniform(0.45, 0.95))
        col = np.array([255, 240, 214], dtype=np.float32) * br if rng.random() > 0.35 else np.array([205, 228, 255], dtype=np.float32) * br
        stars[max(0, sy - 1):min(H, sy + 2), max(0, sx - 1):min(W, sx + 2)] += col * 0.45
        stars[sy, sx] = np.clip(col * 1.2, 0, 255)

    # Relativistic Doppler beaming (left side approaches -> hotter white-gold; right side recedes -> molten amber)
    doppler = 0.72 + 0.46 * np.clip(-tx / (95.0 * S), -0.8, 1.0)

    def _plasma_color(intensity: np.ndarray, dop: np.ndarray) -> np.ndarray:
        I = np.clip(intensity * dop, 0.0, 2.2)
        # Blackbody ramp: deep crimson-umber -> molten orange -> incandescent gold -> solar white
        r_c = np.clip(255.0 * np.power(np.clip(I * 1.18, 0.0, 1.0), 0.72), 0, 255)
        g_c = np.clip(255.0 * np.power(np.clip((I - 0.14) * 1.02, 0.0, 1.0), 1.05), 0, 255)
        b_c = np.clip(255.0 * np.power(np.clip((I - 0.58) * 1.12, 0.0, 1.0), 1.35), 0, 255)
        return np.stack([r_c, g_c, b_c], axis=-1)

    N_FRAMES = 8
    bg_frames: list[Image.Image] = []
    # Front plasma stream bounding box (Type 51 draws OVER Type 49 Event Horizon!)
    F51_X, F51_Y, F51_W, F51_H = 4, 134, 232, 72
    front_frames: list[Image.Image] = []

    for f in range(N_FRAMES):
        phase = (2.0 * math.pi * f) / N_FRAMES

        # 1) Upper & Lower Relativistic Einstein Lensing Halo (light bent over/under black hole!)
        halo_band = np.exp(-np.power((r - R_bh * 1.12) / (15.5 * S), 2.0)) * (r >= R_bh * 0.94)
        # Warped swirling plasma filaments flowing along Einstein arch
        swirl_arch = (
            0.62
            + 0.24 * np.sin(3.0 * ang - phase + 0.055 * r)
            + 0.14 * np.sin(6.0 * ang - 2.0 * phase - 0.03 * r)
        )
        # Upper arch brighter & taller than lower reflected arch
        vert_bias = np.where(dy < 0, 1.08, 0.74)
        halo_i = halo_band * swirl_arch * vert_bias * 1.28

        # 2) Outer atmospheric golden bloom around horizon
        bloom = np.exp(-np.power((r - R_bh * 1.04) / (36.0 * S), 2.0)) * 0.28

        # 3) Back half of tilted equatorial accretion disk (ty <= 4*S)
        disk_ring = np.exp(-np.power((disk_r - 0.68) / 0.26, 2.0)) * np.clip((disk_r - 0.34) / 0.16, 0.0, 1.0)
        disk_stripes = (
            0.58
            + 0.26 * np.sin(4.0 * disk_ang - phase + disk_r * 11.0)
            + 0.16 * np.sin(8.0 * disk_ang - 2.0 * phase - disk_r * 7.0)
        )
        back_mask = np.clip((6.0 * S - ty) / (12.0 * S), 0.0, 1.0)
        back_disk_i = disk_ring * disk_stripes * back_mask * 1.42

        total_bg_i = halo_i + bloom + back_disk_i
        rgb = _plasma_color(total_bg_i, doppler) + stars * np.clip(1.0 - total_bg_i * 1.4, 0.0, 1.0)[:, :, None]

        # Event horizon interior on BG is deep black so digits never bleed through edges
        rgb[r < R_bh * 0.94] = 0.0

        # Subtle bottom cockpit obsidian vignette & hairline gold rule
        im_bg = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").resize(
            (SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS
        )
        dr_b = ImageDraw.Draw(im_bg)
        dr_b.line([(24, 232), (216, 232)], fill=(78, 52, 24), width=1)
        # Subtle cockpit dot separators
        dr_b.ellipse([(103, 249), (105, 251)], fill=(142, 98, 46))
        dr_b.ellipse([(149, 249), (151, 251)], fill=(142, 98, 46))
        # Crisp 3D-rimmed molten gold colon aligned to sculpted lining numerals (y=46..152)
        for cy_d in (74, 102):
            dr_b.ellipse([(115, cy_d - 4), (124, cy_d + 5)], fill=(182, 122, 52))
            dr_b.ellipse([(116, cy_d - 3), (123, cy_d + 4)], fill=(252, 214, 134))
            dr_b.ellipse([(117, cy_d - 2), (120, cy_d + 1)], fill=(255, 246, 220))
        bg_frames.append(im_bg)

        # 4) Type 51 FRONT Equatorial Plasma Stream sweeping IN FRONT OF Event Horizon + orbiting sparks!
        front_mask = np.clip((ty + 3.0 * S) / (10.0 * S), 0.0, 1.0) * (r < 126.0 * S)
        # Razor-bright front equatorial ribbon crossing right across the pitch-black sphere
        core_band = np.exp(-np.power((ty - 4.0 * S) / (6.8 * S), 2.0)) * np.exp(-np.power(tx / (108.0 * S), 4.0))
        front_swirl = (
            0.66
            + 0.24 * np.sin(5.0 * (tx / (90.0 * S)) - phase)
            + 0.14 * np.cos(10.0 * (tx / (80.0 * S)) - phase + ty * 0.14)
        )
        front_i = (core_band * front_swirl * 1.65 + disk_ring * disk_stripes * front_mask * 1.12)
        f_rgb = _plasma_color(front_i, doppler)

        # Crop to Type 51 box at 2x then downsample
        x0s, y0s, x1s, y1s = F51_X * S, F51_Y * S, (F51_X + F51_W) * S, (F51_Y + F51_H) * S
        crop_i = front_i[y0s:y1s, x0s:x1s]
        crop_rgb = f_rgb[y0s:y1s, x0s:x1s]
        # Add 6 orbiting relativistic spark glints moving across front of horizon
        for k in range(6):
            sp_t = ((f / N_FRAMES) + k / 6.0) % 1.0
            sx_l = int((0.08 + 0.84 * sp_t) * F51_W * S)
            sy_l = int((0.50 + 0.18 * math.sin(sp_t * math.pi) - 0.12 * (sp_t - 0.5)) * F51_H * S)
            if 2 <= sx_l < F51_W * S - 2 and 2 <= sy_l < F51_H * S - 2:
                crop_rgb[sy_l - 1:sy_l + 2, sx_l - 1:sx_l + 2] = np.array([255, 244, 206], dtype=np.float32)
                crop_i[sy_l - 1:sy_l + 2, sx_l - 1:sx_l + 2] = 1.5

        f_im = Image.fromarray(np.clip(crop_rgb, 0, 255).astype(np.uint8), "RGB").resize(
            (F51_W, F51_H), Image.Resampling.LANCZOS
        )
        f_a = Image.fromarray(np.clip(crop_i * 255.0, 0, 255).astype(np.uint8), "L").resize(
            (F51_W, F51_H), Image.Resampling.LANCZOS
        )
        front_frames.append(Image.fromarray(_safe_opaque(np.asarray(f_im), np.asarray(f_a) >= 56, floor=(20, 10, 8)), "RGB"))

    # Type 49 Foreground Depth: Opaque Pitch-Black Event Horizon Sphere + Razor-Sharp Photon Ring!
    F49_X, F49_Y, F49_W, F49_H = 70, 118, 100, 100
    x0s, y0s, x1s, y1s = F49_X * S, F49_Y * S, (F49_X + F49_W) * S, (F49_Y + F49_H) * S
    r_sub = r[y0s:y1s, x0s:x1s]
    dop_sub = doppler[y0s:y1s, x0s:x1s]
    # Blazing razor-thin photon ring right at R_bh
    photon_ring = np.exp(-np.power((r_sub - R_bh * 1.01) / (2.3 * S), 2.0)) * 1.55
    p_rgb = _plasma_color(photon_ring, dop_sub)
    # Interior of black hole sphere: opaque near-black (8,8,12) so it cleanly occludes digits behind it!
    sphere_mask = r_sub <= (R_bh * 1.06)
    ring_vis = (photon_ring >= 0.24) | sphere_mask
    inside_bh = r_sub < (R_bh * 0.96)
    p_rgb[inside_bh] = np.array([8.0, 8.0, 12.0], dtype=np.float32)

    fg49_im = Image.fromarray(np.clip(p_rgb, 0, 255).astype(np.uint8), "RGB").resize(
        (F49_W, F49_H), Image.Resampling.LANCZOS
    )
    fg49_m = Image.fromarray((ring_vis.astype(np.uint8) * 255), "L").resize(
        (F49_W, F49_H), Image.Resampling.LANCZOS
    )
    fg49 = Image.fromarray(_safe_opaque(np.asarray(fg49_im), np.asarray(fg49_m) >= 120, floor=(8, 8, 12)), "RGB")

    # Sculpted 3D Celestial-Gold Lining Serif Numerals (y=46..152 — bottom cleanly eclipsed behind Event Horizon!)
    DIG_W, DIG_H = 48, 106
    hh_mm_frames = [
        _shade_celestial_gold_glyph(ch, DIG_W, DIG_H, "palab.ttf", 92, matte_rgb=(12, 8, 6))
        for ch in DIGITS_14
    ]
    X_HH, X_MM, Y_TIME = 16, 128, 46

    # Live Ticking Seconds (Type 6) & Bottom Telemetry
    SEC_W, SEC_H = 11, 18
    sec_frames = make_digit_14_table(SEC_W, SEC_H, "bahnschrift.ttf", 15, (255, 194, 86), (6, 6, 8), axes=[650, 95])
    week_frames = make_weekday_14_table(32, 16, "bahnschrift.ttf", 11, (226, 212, 186), (6, 6, 8), axes=[600, 100])
    day_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (255, 206, 112), (6, 6, 8), axes=[650, 100])
    month_frames = make_month_24_table(32, 16, "bahnschrift.ttf", 11, (176, 154, 124), (6, 6, 8), axes=[600, 100])
    batt_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (236, 224, 202), (6, 6, 8), axes=[650, 100])
    pct_frame = render_colorkey_text_frame("%", 10, 16, "bahnschrift.ttf", 11, (255, 188, 76), (6, 6, 8), axes=[650, 100])

    entries = [
        {"type": 4,  "w": DIG_W,    "h": DIG_H,    "x": X_HH, "y": Y_TIME, "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 5,  "w": DIG_W,    "h": DIG_H,    "x": X_MM, "y": Y_TIME, "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": 116,  "y": 241,    "anim_time": 0,   "frames": sec_frames},
        {"type": 12, "w": 32,       "h": 16,       "x": 66,   "y": 242,    "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": 9,        "h": 16,       "x": 48,   "y": 242,    "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 32,       "h": 16,       "x": 16,   "y": 242,    "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,      "anim_time": 100, "frames": bg_frames},
        {"type": 33, "w": 9,        "h": 16,       "x": 174,  "y": 242,    "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 10,       "h": 16,       "x": 200,  "y": 242,    "anim_time": 0,   "frames": [pct_frame]},
        {"type": 49, "w": F49_W,    "h": F49_H,    "x": F49_X,"y": F49_Y,  "anim_time": 0,   "frames": [fg49]},
        {"type": 51, "w": F51_W,    "h": F51_H,    "x": F51_X,"y": F51_Y,  "anim_time": 100, "frames": front_frames},
    ]
    return {
        "sn_no": 0x00F000D7,
        "slug": "01_gargantua_eclipse_depth",
        "name": "Gargantua Eclipse Depth",
        "subtitle": "8f Relativistic Disk + Type 49 Event Horizon",
        "entries": entries,
    }


# ---------------------------------------------------------------------------
# WATCHFACE 2: KOI POND RIPPLE DEPTH (0x00F000D8)
# ---------------------------------------------------------------------------
def _draw_koi(
    base_rgba: Image.Image,
    cx: float,
    cy: float,
    heading: float,
    body_len: float,
    tail_phase: float,
    palette: str,
    scale: int = 2,
) -> None:
    """Paint a graceful, sinuous 2x-supersampled Japanese Koi fish with translucent fins & Kohaku markings."""
    dr = ImageDraw.Draw(base_rgba, "RGBA")
    n_seg = 24
    # Compute spine points from nose (u=0) to tail tip (u=1)
    pts: list[tuple[float, float]] = []
    # Width profile along koi body (rounded snout -> broad shoulders -> sleek tapering peduncle)
    widths: list[float] = []
    ux, uy = math.cos(heading), math.sin(heading)
    nx, ny = -uy, ux

    for i in range(n_seg):
        u = i / (n_seg - 1)
        # Sinuous lateral S-wave increasing smoothly toward tail
        sway = math.sin(tail_phase - u * 4.4) * (body_len * 0.14) * (u ** 1.45)
        px = (cx - ux * (u - 0.35) * body_len + nx * sway) * scale
        py = (cy - uy * (u - 0.35) * body_len + ny * sway) * scale
        pts.append((px, py))
        if u < 0.24:
            w = math.sin((u / 0.24) * math.pi * 0.5) * body_len * 0.175
        else:
            t = (u - 0.24) / 0.76
            w = body_len * 0.175 * ((1.0 - t) ** 1.18) + body_len * 0.018
        widths.append(w * scale)

    # Underwater soft dark shadow offset down-right
    sh_off = 5 * scale
    for i in range(n_seg - 1):
        r = widths[i] * 1.08
        x, y = pts[i][0] + sh_off, pts[i][1] + sh_off
        dr.ellipse([(x - r, y - r), (x + r, y + r)], fill=(2, 10, 12, 85))

    # Translucent gossamer pectoral fins at u ~ 0.28
    fin_idx = 6
    fx, fy = pts[fin_idx]
    fin_col = (245, 232, 212, 132) if palette == "kohaku" else (255, 224, 138, 138)
    for side in (-1, 1):
        fa = heading + side * (math.pi * 0.68 + 0.12 * math.sin(tail_phase))
        fl = body_len * 0.27 * scale
        fw = body_len * 0.11 * scale
        p1 = (fx + side * nx * widths[fin_idx] * 0.5, fy + side * ny * widths[fin_idx] * 0.5)
        p2 = (p1[0] + math.cos(fa - 0.28 * side) * fl, p1[1] + math.sin(fa - 0.28 * side) * fl)
        p3 = (p1[0] + math.cos(fa + 0.22 * side) * (fl * 0.85), p1[1] + math.sin(fa + 0.22 * side) * (fl * 0.85))
        p4 = (p1[0] - ux * fw, p1[1] - uy * fw)
        dr.polygon([p1, p2, p3, p4], fill=fin_col)

    # Flowing forked translucent tail fin at spine end
    tx0, ty0 = pts[-1]
    t_ang = math.atan2(pts[-1][1] - pts[-4][1], pts[-1][0] - pts[-4][0])
    tl = body_len * 0.30 * scale
    tail_sway = 0.22 * math.sin(tail_phase - 4.2)
    tp1 = (tx0 + math.cos(t_ang + 0.44 + tail_sway) * tl, ty0 + math.sin(t_ang + 0.44 + tail_sway) * tl)
    tp_mid = (tx0 + math.cos(t_ang + tail_sway) * (tl * 0.58), ty0 + math.sin(t_ang + tail_sway) * (tl * 0.58))
    tp2 = (tx0 + math.cos(t_ang - 0.44 + tail_sway) * tl, ty0 + math.sin(t_ang - 0.44 + tail_sway) * tl)
    dr.polygon([(tx0, ty0), tp1, tp_mid, tp2], fill=fin_col)

    # Koi body base circles (back to front -> lush smooth volume!)
    if palette == "kohaku":
        body_base = (244, 240, 232, 255)
        body_shad = (196, 200, 198, 255)
        spot_col = (238, 66, 36, 255)
        spot_hi = (255, 118, 66, 255)
    else:
        body_base = (242, 184, 52, 255)
        body_shad = (192, 128, 26, 255)
        spot_col = (255, 224, 116, 255)
        spot_hi = (255, 244, 194, 255)

    for i in range(n_seg - 1, -1, -1):
        x, y = pts[i]
        r = widths[i]
        dr.ellipse([(x - r, y - r), (x + r, y + r)], fill=body_shad)
        dr.ellipse([(x - r * 0.88, y - r * 0.88), (x + r * 0.82, y + r * 0.82)], fill=body_base)

    # Iconic Kohaku vermilion dorsal patches (or Ogon gold crown shimmer)
    for idx_s, rad_k in ((2, 0.78), (5, 0.92), (7, 0.86), (11, 0.80), (14, 0.72)):
        x, y = pts[idx_s]
        r = widths[idx_s] * rad_k
        dr.ellipse([(x - r, y - r), (x + r, y + r)], fill=spot_col)
        dr.ellipse([(x - r * 0.55, y - r * 0.55), (x + r * 0.35, y + r * 0.35)], fill=spot_hi)

    # Crisp dorsal fin ridge line
    dorsal = pts[5:16]
    dr.line(dorsal, fill=(255, 250, 242, 175), width=max(2, scale))

    # Dark eyes near snout
    ex, ey = pts[2]
    er = max(2, int(1.6 * scale))
    for side in (-1, 1):
        ox = ex + side * nx * widths[2] * 0.62
        oy = ey + side * ny * widths[2] * 0.62
        dr.ellipse([(ox - er, oy - er), (ox + er, oy + er)], fill=(14, 18, 22, 255))


def _build_koi_lily_lotus_fg() -> Image.Image:
    """Type 49 Foreground Depth: Floating emerald lily pads + detailed blooming blush lotus on 0x0000 colorkey."""
    S = 2
    W, H = SCREEN_W * S, SCREEN_H * S
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im, "RGBA")

    def _lily_pad(cx: float, cy: float, rx: float, ry: float, notch_deg: float, c_dark: tuple, c_mid: tuple, c_hi: tuple) -> None:
        # Soft water-contact rim shadow
        dr.pieslice(
            [(cx - rx - 3 * S, cy - ry - 2 * S), (cx + rx + 4 * S, cy + ry + 5 * S)],
            start=notch_deg + 14,
            end=notch_deg + 346,
            fill=(4, 22, 22, 165),
        )
        # Main pad body
        dr.pieslice(
            [(cx - rx, cy - ry), (cx + rx, cy + ry)],
            start=notch_deg + 14,
            end=notch_deg + 346,
            fill=c_dark,
        )
        dr.pieslice(
            [(cx - rx * 0.90, cy - ry * 0.90), (cx + rx * 0.86, cy + ry * 0.86)],
            start=notch_deg + 16,
            end=notch_deg + 344,
            fill=c_mid,
        )
        # Radial leaf veins
        for a_deg in range(int(notch_deg) + 32, int(notch_deg) + 336, 26):
            rad = math.radians(a_deg)
            x2 = cx + math.cos(rad) * rx * 0.86
            y2 = cy + math.sin(rad) * ry * 0.86
            dr.line([(cx, cy), (x2, y2)], fill=c_hi, width=max(1, S))
        # Center stem dimple + tiny specular dewdrop
        dr.ellipse([(cx - 3 * S, cy - 3 * S), (cx + 3 * S, cy + 3 * S)], fill=c_hi)
        dx, dy = cx - rx * 0.34, cy - ry * 0.24
        dr.ellipse([(dx - 3 * S, dy - 2.5 * S), (dx + 3 * S, dy + 2.5 * S)], fill=(190, 242, 238, 220))
        dr.ellipse([(dx - 1.5 * S, dy - 1.5 * S), (dx + 0.5 * S, dy + 0.5 * S)], fill=(255, 255, 255, 245))

    # 4 thoughtfully placed lily pads creating real depth occlusion WITHOUT obscuring digits
    _lily_pad(14 * S, 24 * S, 33 * S, 28 * S, 42, (16, 68, 46, 255), (26, 98, 62, 255), (64, 146, 92, 220))
    _lily_pad(224 * S, 152 * S, 44 * S, 38 * S, 195, (14, 62, 44, 255), (24, 92, 58, 255), (58, 138, 86, 220))
    _lily_pad(16 * S, 206 * S, 38 * S, 32 * S, -35, (14, 58, 42, 255), (22, 86, 56, 255), (54, 132, 84, 220))
    _lily_pad(204 * S, 206 * S, 34 * S, 28 * S, 130, (18, 72, 48, 255), (28, 102, 66, 255), (68, 150, 96, 220))

    # Detailed blooming Japanese Lotus flower perched on right-side lily pad (cx=198, cy=146)
    lcx, lcy = 198.0 * S, 144.0 * S
    for ring, n_petals, plen, pwid, col_out, col_in in [
        (0, 10, 24 * S, 8.5 * S, (218, 128, 152, 255), (248, 198, 212, 255)),
        (1, 8, 17 * S, 6.8 * S, (242, 168, 188, 255), (255, 232, 238, 255)),
        (2, 6, 11 * S, 4.8 * S, (255, 212, 222, 255), (255, 248, 248, 255)),
    ]:
        for k in range(n_petals):
            a = (2.0 * math.pi * k) / n_petals + ring * 0.34
            ca, sa = math.cos(a), math.sin(a)
            px, py = -sa, ca
            base = (lcx + ca * 2 * S, lcy + sa * 2 * S)
            tip = (lcx + ca * plen, lcy + sa * plen)
            left = (lcx + ca * plen * 0.52 + px * pwid, lcy + sa * plen * 0.52 + py * pwid)
            right = (lcx + ca * plen * 0.52 - px * pwid, lcy + sa * plen * 0.52 - py * pwid)
            dr.polygon([base, left, tip, right], fill=col_out)
            tip_i = (lcx + ca * plen * 0.78, lcy + sa * plen * 0.78)
            left_i = (lcx + ca * plen * 0.45 + px * pwid * 0.52, lcy + sa * plen * 0.45 + py * pwid * 0.52)
            right_i = (lcx + ca * plen * 0.45 - px * pwid * 0.52, lcy + sa * plen * 0.45 - py * pwid * 0.52)
            dr.polygon([base, left_i, tip_i, right_i], fill=col_in)
    # Golden stamen crown
    dr.ellipse([(lcx - 5.5 * S, lcy - 5.5 * S), (lcx + 5.5 * S, lcy + 5.5 * S)], fill=(246, 188, 52, 255))
    dr.ellipse([(lcx - 2.5 * S, lcy - 2.5 * S), (lcx + 2.5 * S, lcy + 2.5 * S)], fill=(255, 234, 134, 255))

    im_s = im.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    arr = np.asarray(im_s, dtype=np.uint8)
    # Crop tightly to y=0..236 so bottom HUD stays untouched
    arr_c = arr[0:236, 0:SCREEN_W]
    return Image.fromarray(_safe_opaque(arr_c[:, :, :3], arr_c[:, :, 3] >= 96, floor=(10, 26, 20)), "RGB")


def build_koi_pond_ripple_depth() -> dict[str, Any]:
    print("Building 2/4: Koi Pond Ripple Depth (8f Swimming Koi + Type 49 Lily/Lotus + 5f Raindrop Ripples)...")
    S = 2
    W, H = SCREEN_W * S, SCREEN_H * S
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    xn, yn = xx / W, yy / H

    # Deep emerald-jade pond base gradient + soft smooth submerged river stones
    dist_c = np.sqrt((xn - 0.50) ** 2 + (yn - 0.52) ** 2)
    r_b = 6.0 + 10.0 * np.clip(1.0 - dist_c * 1.4, 0.0, 1.0)
    g_b = 28.0 + 30.0 * np.clip(1.0 - dist_c * 1.3, 0.0, 1.0)
    b_b = 32.0 + 26.0 * np.clip(1.0 - dist_c * 1.3, 0.0, 1.0)
    pond_base = np.stack([r_b, g_b, b_b], axis=-1)

    # Subtle smooth dark pebbles on pond floor
    for px_c, py_c, rx_c, ry_c, tone in [
        (0.24, 0.62, 0.09, 0.06, 0.72),
        (0.68, 0.72, 0.11, 0.07, 0.66),
        (0.46, 0.78, 0.08, 0.05, 0.76),
        (0.76, 0.34, 0.08, 0.06, 0.70),
        (0.32, 0.30, 0.07, 0.05, 0.74),
    ]:
        peb = np.exp(-(((xn - px_c) / rx_c) ** 2 + ((yn - py_c) / ry_c) ** 2) * 1.8)
        pond_base *= (1.0 - 0.30 * peb[:, :, None]) + tone * 0.12 * peb[:, :, None]

    N_FRAMES = 8
    bg_frames: list[Image.Image] = []
    for f in range(N_FRAMES):
        phase = (2.0 * math.pi * f) / N_FRAMES
        # Soft shifting underwater caustic light net
        caustic = (
            np.sin(xn * 11.0 + yn * 7.0 + phase)
            * np.cos(xn * 8.0 - yn * 10.0 - phase)
        )
        c_glow = np.clip((caustic - 0.35) * 1.8, 0.0, 1.0)
        frame_rgb = pond_base.copy()
        frame_rgb[:, :, 0] += c_glow * 10.0
        frame_rgb[:, :, 1] += c_glow * 26.0
        frame_rgb[:, :, 2] += c_glow * 22.0

        canvas = Image.fromarray(np.clip(frame_rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

        # Koi A (Kohaku Vermilion & Porcelain) gliding in graceful elliptical pond orbit
        a1 = phase - 0.35
        k1x = 122.0 + 58.0 * math.cos(a1)
        k1y = 176.0 + 34.0 * math.sin(a1)
        h1 = math.atan2(34.0 * math.cos(a1), -58.0 * math.sin(a1))
        _draw_koi(canvas, k1x, k1y, h1, body_len=66.0, tail_phase=phase * 2.0, palette="kohaku", scale=S)

        # Koi B (Ogon Metallic Gold) swimming counter-orbit across upper-mid pond
        a2 = phase + math.pi + 0.25
        k2x = 118.0 + 62.0 * math.cos(a2)
        k2y = 166.0 + 36.0 * math.sin(a2)
        h2 = math.atan2(36.0 * math.cos(a2), -62.0 * math.sin(a2))
        _draw_koi(canvas, k2x, k2y, h2, body_len=52.0, tail_phase=phase * 2.0 + 1.6, palette="ogon", scale=S)

        im_bg = canvas.convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
        dr_b = ImageDraw.Draw(im_bg)
        # Sunken dark jade-lacquer telemetry capsule at bottom (y=238..270)
        dr_b.rounded_rectangle([(12, 238), (228, 270)], radius=14, fill=(6, 20, 22), outline=(62, 114, 92), width=1)
        for sx_d in (80, 115, 174):
            dr_b.ellipse([(sx_d, 253), (sx_d + 2, 255)], fill=(86, 148, 122))
        # Delicate twin gold-ivory colon dots between HH and MM
        dr_b.ellipse([(117, 72), (123, 78)], fill=(238, 214, 152))
        dr_b.ellipse([(117, 98), (123, 104)], fill=(238, 214, 152))
        bg_frames.append(im_bg)

    # Type 49 Foreground Depth: Lily pads + blooming Lotus (0, 0, 240x236)
    fg49 = _build_koi_lily_lotus_fg()

    # Type 51 Topmost Coprime 5-frame Crisp Luminous Raindrop Ripples (1x pixel-sharp -> ZERO dark colorkey fringe!)
    R_X, R_Y, R_W, R_H = 16, 104, 208, 126
    ripple_frames: list[Image.Image] = []
    drops = [(54, 56, 0), (144, 34, 2), (104, 86, 3)]
    for rf in range(5):
        rim = Image.new("RGB", (R_W, R_H), BLACK)
        dr_r = ImageDraw.Draw(rim)
        for dx0, dy0, offset in drops:
            age = (rf + offset) % 5  # 0..4 expanding cycle
            rad = 6 + age * 8
            fade = max(0.38, 1.0 - age * 0.15)
            col = (int(128 * fade), int(228 * fade), int(218 * fade))
            dr_r.ellipse([(dx0 - rad, dy0 - rad), (dx0 + rad, dy0 + rad)], outline=col, width=1)
            if age >= 1:
                rad2 = max(3, rad - 7)
                col2 = (int(84 * fade), int(172 * fade), int(166 * fade))
                dr_r.ellipse([(dx0 - rad2, dy0 - rad2), (dx0 + rad2, dy0 + rad2)], outline=col2, width=1)
        ripple_frames.append(rim)

    # Carved 3D Porcelain-Ivory Lining Serif Numerals (ANTQUAB.TTF: uniform baseline, zero descending 9!)
    DIG_W, DIG_H = 46, 94
    hh_mm_frames = [
        _shade_carved_ivory_glyph(ch, DIG_W, DIG_H, "ANTQUAB.TTF", 82, matte_rgb=(10, 34, 38))
        for ch in DIGITS_14
    ]
    X_HH, X_MM, Y_TIME = 18, 130, 40

    SEC_W, SEC_H = 11, 16
    sec_frames = make_digit_14_table(SEC_W, SEC_H, "bahnschrift.ttf", 14, (248, 198, 92), (6, 20, 22), axes=[650, 95])
    week_frames = make_weekday_14_table(32, 16, "bahnschrift.ttf", 11, (222, 236, 228), (6, 20, 22), axes=[600, 100])
    day_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (248, 198, 92), (6, 20, 22), axes=[650, 100])
    step_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (226, 240, 234), (6, 20, 22), axes=[650, 100])
    batt_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (156, 236, 204), (6, 20, 22), axes=[650, 100])
    pct_frame = render_colorkey_text_frame("%", 9, 16, "bahnschrift.ttf", 11, (156, 236, 204), (6, 20, 22), axes=[650, 100])

    entries = [
        {"type": 4,  "w": DIG_W,    "h": DIG_H,    "x": X_HH, "y": Y_TIME, "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 5,  "w": DIG_W,    "h": DIG_H,    "x": X_MM, "y": Y_TIME, "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": 88,   "y": 246,    "anim_time": 0,   "frames": sec_frames},
        {"type": 13, "w": 9,        "h": 16,       "x": 58,   "y": 246,    "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 32,       "h": 16,       "x": 22,   "y": 246,    "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,    "y": 0,      "anim_time": 100, "frames": bg_frames},
        {"type": 25, "w": 9,        "h": 16,       "x": 122,  "y": 246,    "anim_time": 0,   "frames": step_frames},
        {"type": 33, "w": 9,        "h": 16,       "x": 180,  "y": 246,    "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 9,        "h": 16,       "x": 205,  "y": 246,    "anim_time": 0,   "frames": [pct_frame]},
        {"type": 49, "w": SCREEN_W, "h": 236,      "x": 0,    "y": 0,      "anim_time": 0,   "frames": [fg49]},
        {"type": 51, "w": R_W,      "h": R_H,      "x": R_X,  "y": R_Y,    "anim_time": 100, "frames": ripple_frames},
    ]
    return {
        "sn_no": 0x00F000D8,
        "slug": "02_koi_pond_ripple_depth",
        "name": "Koi Pond Ripple Depth",
        "subtitle": "8f Swimming Koi + Type 49 Lotus + 5f Ripples",
        "entries": entries,
    }


# ---------------------------------------------------------------------------
# WATCHFACE 3: BIOLUMINESCENT ABYSS DEPTH (0x00F000D9)
# ---------------------------------------------------------------------------
def _render_jellyfish_frame(w: int, h: int, phase: float) -> Image.Image:
    """Synthesize a luminous translucent bioluminescent jellyfish pulsing & trailing undulating tentacles."""
    S = 2
    W, H = w * S, h * S
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # Rhythmic propulsion bob + umbrella expansion/contraction
    pulse = math.sin(phase)
    bob_y = -6.0 * S * math.cos(phase)
    bell_cx = W * 0.56
    bell_cy = H * 0.30 + bob_y
    bell_rx = (44.0 + 7.5 * pulse) * S
    bell_ry = (32.0 - 4.5 * pulse) * S

    # Normalized bell coordinates
    bx = (xx - bell_cx) / bell_rx
    by = (yy - bell_cy) / bell_ry
    br2 = bx * bx + by * by
    br = np.sqrt(br2 + 1e-6)

    # Scalloped bottom skirt margin of umbrella bell
    skirt_y = 0.24 + 0.08 * np.cos(bx * 6.0 * math.pi) - 0.14 * (bx * bx)
    in_bell = (br <= 1.0) & (by <= skirt_y)

    # Translucent volumetric Fresnel shell (bright glowing rim + bioluminescent inner dome ribs)
    edge_glow = np.exp(-np.power((br - 0.88) / 0.13, 2.0)) * in_bell
    skirt_glow = np.exp(-np.power((by - skirt_y) / 0.11, 2.0)) * ((np.abs(bx) <= 0.99) & (by <= skirt_y + 0.06))
    ribs = (0.5 + 0.5 * np.cos(bx * 5.0 * math.pi)) * np.clip(1.0 - br * 0.6, 0.0, 1.0) * in_bell
    # Inner glowing violet-magenta gonads / heart core
    core = np.exp(-(((bx) / 0.36) ** 2 + ((by + 0.12) / 0.30) ** 2)) * (0.78 + 0.22 * math.sin(phase + 0.8))

    r = np.zeros((H, W), dtype=np.float32)
    g = np.zeros((H, W), dtype=np.float32)
    b = np.zeros((H, W), dtype=np.float32)
    alpha = np.zeros((H, W), dtype=np.float32)

    # Compose glowing translucent bell (deliberately semi-sheer in middle so digits read cleanly around it!)
    bell_i = edge_glow * 1.15 + skirt_glow * 0.95 + ribs * 0.34 + in_bell * 0.14
    r += bell_i * 42.0 + core * 238.0 + skirt_glow * 125.0
    g += bell_i * 226.0 + core * 68.0 + edge_glow * 70.0
    b += bell_i * 255.0 + core * 246.0
    alpha = np.maximum(alpha, np.clip(bell_i * 0.95 + core * 1.05, 0.0, 1.0))

    # 7 flowing undulating bioluminescent ribbon tentacles & frilly oral arms
    tentacle_specs = [
        (-0.68, 0.92, 2.4, (44, 240, 255), 0.0),
        (-0.42, 1.05, 3.2, (168, 96, 255), 0.9),
        (-0.18, 1.12, 4.0, (255, 118, 224), 1.8),
        (0.04,  1.15, 4.2, (74, 248, 255), 2.6),
        (0.26,  1.06, 3.4, (242, 108, 232), 3.4),
        (0.48,  0.96, 2.8, (64, 232, 255), 4.2),
        (0.70,  0.84, 2.2, (152, 112, 255), 5.0),
    ]
    start_y = bell_cy + bell_ry * 0.14
    max_len = H * 0.64

    for x_frac, len_k, thick, col_t, ph_off in tentacle_specs:
        t_len = max_len * len_k
        dy_t = yy - start_y
        u = np.clip(dy_t / t_len, 0.0, 1.0)
        valid_y = (dy_t >= 0) & (dy_t <= t_len)
        # Traveling sine wave down each tentacle (phase-locked 2*pi loop!)
        amp = (6.0 + 13.0 * u) * S
        tx_center = (
            bell_cx
            + x_frac * bell_rx * (0.86 - 0.14 * u)
            + amp * np.sin(u * 5.2 - phase + ph_off)
        )
        dist_t = np.abs(xx - tx_center)
        w_t = (thick * S) * (1.0 - 0.58 * u)
        ribbon = np.exp(-np.power(dist_t / np.maximum(1.0, w_t), 2.0)) * valid_y * np.power(1.0 - u, 0.65)
        r += ribbon * col_t[0] * 1.12
        g += ribbon * col_t[1] * 1.12
        b += ribbon * col_t[2] * 1.12
        alpha = np.maximum(alpha, np.clip(ribbon * 1.15, 0.0, 1.0))

    # Boost outer rim glow & raise alpha cutoff cleanly so jellyfish has ZERO dark halo over bright digits!
    rgb = np.stack([np.clip(r * 1.12, 0, 255), np.clip(g * 1.12, 0, 255), np.clip(b * 1.12, 0, 255)], axis=-1).astype(np.uint8)
    im_s = Image.fromarray(rgb, "RGB").resize((w, h), Image.Resampling.LANCZOS)
    a_s = Image.fromarray(np.clip(alpha * 255, 0, 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.LANCZOS)
    return Image.fromarray(_safe_opaque(np.asarray(im_s), np.asarray(a_s) >= 104, floor=(18, 62, 92)), "RGB")


def build_bioluminescent_abyss_depth() -> dict[str, Any]:
    print("Building 3/4: Bioluminescent Abyss Depth (Pure AMOLED + 3D Glass Numerals + 8f Jellyfish Depth + 5f Plankton)...")
    # Static pure AMOLED #000000 backdrop with subtle sapphire top volumetric light shafts
    yy, xx = np.mgrid[0:SCREEN_H, 0:SCREEN_W].astype(np.float32)
    xn, yn = xx / SCREEN_W, yy / SCREEN_H
    ray = (
        np.exp(-yn * 4.2)
        * (0.5 + 0.5 * np.sin((xn - 0.35) * 14.0 + yn * 4.5))
        * np.exp(-((xn - 0.52) / 0.45) ** 2)
    )
    bg_arr = np.zeros((SCREEN_H, SCREEN_W, 3), dtype=np.float32)
    bg_arr[:, :, 0] = ray * 8.0
    bg_arr[:, :, 1] = ray * 26.0
    bg_arr[:, :, 2] = ray * 56.0
    bg = Image.fromarray(np.clip(bg_arr, 0, 255).astype(np.uint8), "RGB")
    dr_b = ImageDraw.Draw(bg)
    dr_b.line([(20, 236), (220, 236)], fill=(18, 56, 82), width=1)
    # Tiny crisp magenta heart icon next to HR & dot separator before seconds
    dr_b.ellipse([(88, 252), (90, 254)], fill=(72, 186, 214))
    hx, hy = 136, 251
    dr_b.ellipse([(hx - 3, hy - 2), (hx, hy + 1)], fill=(255, 98, 212))
    dr_b.ellipse([(hx, hy - 2), (hx + 3, hy + 1)], fill=(255, 98, 212))
    dr_b.polygon([(hx - 3, hy), (hx + 3, hy), (hx, hy + 4)], fill=(255, 98, 212))

    # Monumental centered-left stacked 3D Refractive Abyssal Glass Numerals (HH top cyan, MM bottom sapphire-violet)
    DIG_W, DIG_H = 70, 98
    hh_frames = [_shade_abyss_glass_glyph(ch, DIG_W, DIG_H, "ariblk.ttf", 90, tint_mode="cyan") for ch in DIGITS_14]
    mm_frames = [_shade_abyss_glass_glyph(ch, DIG_W, DIG_H, "ariblk.ttf", 90, tint_mode="violet") for ch in DIGITS_14]
    X_TIME, Y_HH, Y_MM = 32, 24, 126

    # Type 24: 8-frame Pulsing Translucent Bioluminescent Jellyfish swimming RIGHT OVER the stacked digits!
    J_X, J_Y, J_W, J_H = 74, 28, 160, 202
    jelly_frames = [_render_jellyfish_frame(J_W, J_H, (2.0 * math.pi * f) / 8) for f in range(8)]

    # Type 51: 5-frame Coprime Rising Bioluminescent Plankton & Micro-Bubbles (LCM(8,5)=40 ticks!)
    P_X, P_Y, P_W, P_H = 8, 16, 224, 214
    plankton_frames: list[Image.Image] = []
    seeds = [
        (22, 185, 3, (72, 246, 255)),
        (56, 72,  2, (238, 112, 255)),
        (104, 152, 2, (92, 240, 255)),
        (168, 44,  3, (172, 122, 255)),
        (206, 174, 2, (72, 246, 255)),
        (36, 118,  2, (164, 134, 255)),
        (192, 98,  2, (255, 132, 228)),
        (134, 198, 2, (82, 248, 240)),
    ]
    for pf in range(5):
        pim = Image.new("RGB", (P_W, P_H), BLACK)
        dr_p = ImageDraw.Draw(pim)
        for sx, sy, sr, scol in seeds:
            y_cur = int((sy - pf * 36) % (P_H - 12)) + 6
            x_cur = int(sx + 4.0 * math.sin(pf * 1.25 + sx))
            x_cur = max(4, min(P_W - 5, x_cur))
            halo = (scol[0] // 3, scol[1] // 3, scol[2] // 3)
            dr_p.ellipse([(x_cur - sr - 1, y_cur - sr - 1), (x_cur + sr + 1, y_cur + sr + 1)], fill=halo)
            dr_p.ellipse([(x_cur - sr, y_cur - sr), (x_cur + sr, y_cur + sr)], fill=scol)
        plankton_frames.append(pim)

    # Bottom Abyssal HUD + Live Ticking Seconds (Type 6)
    SEC_W, SEC_H = 11, 18
    sec_frames = make_digit_14_table(SEC_W, SEC_H, "bahnschrift.ttf", 15, (255, 124, 232), BLACK, axes=[650, 95])
    week_frames = make_weekday_14_table(32, 16, "bahnschrift.ttf", 11, (168, 226, 242), BLACK, axes=[600, 100])
    day_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (86, 244, 255), BLACK, axes=[650, 100])
    hr_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (232, 178, 255), BLACK, axes=[650, 100])
    batt_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (168, 226, 242), BLACK, axes=[650, 100])
    pct_frame = render_colorkey_text_frame("%", 9, 16, "bahnschrift.ttf", 11, (86, 244, 255), BLACK, axes=[650, 100])

    entries = [
        {"type": 4,  "w": DIG_W,    "h": DIG_H,    "x": X_TIME, "y": Y_HH, "anim_time": 0,   "frames": hh_frames},
        {"type": 5,  "w": DIG_W,    "h": DIG_H,    "x": X_TIME, "y": Y_MM, "anim_time": 0,   "frames": mm_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": 96,     "y": 244,  "anim_time": 0,   "frames": sec_frames},
        {"type": 13, "w": 9,        "h": 16,       "x": 58,     "y": 245,  "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 32,       "h": 16,       "x": 20,     "y": 245,  "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,      "y": 0,    "anim_time": 0,   "frames": [bg]},
        {"type": 19, "w": 9,        "h": 16,       "x": 142,    "y": 245,  "anim_time": 0,   "frames": hr_frames},
        {"type": 24, "w": J_W,      "h": J_H,      "x": J_X,    "y": J_Y,  "anim_time": 100, "frames": jelly_frames},
        {"type": 33, "w": 9,        "h": 16,       "x": 182,    "y": 245,  "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 9,        "h": 16,       "x": 207,    "y": 245,  "anim_time": 0,   "frames": [pct_frame]},
        {"type": 51, "w": P_W,      "h": P_H,      "x": P_X,    "y": P_Y,  "anim_time": 100, "frames": plankton_frames},
    ]
    return {
        "sn_no": 0x00F000D9,
        "slug": "03_bioluminescent_abyss_depth",
        "name": "Bioluminescent Abyss Depth",
        "subtitle": "3D Glass Time + 8f Animated Jellyfish Depth",
        "entries": entries,
    }


# ---------------------------------------------------------------------------
# WATCHFACE 4: FERROFLUID PULSE 3D (0x00F000DA)
# ---------------------------------------------------------------------------
def _render_ferrofluid_frame(w: int, h: int, phase: float) -> Image.Image:
    """3D normal-mapped HDR iridescent liquid-chrome magnetic ferrofluid sculpture (2x supersampled)."""
    S = 2
    W, H = w * S, h * S
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W * 0.50, H * 0.50
    dx = (xx - cx) / (W * 0.44)
    dy = (yy - cy) / (H * 0.44)
    r = np.sqrt(dx * dx + dy * dy) + 1e-6
    ang = np.arctan2(dy, dx)

    # Organic magnetic Kelvin-Helmholtz boundary modulation (8-lobe + 5-lobe counter-rotating harmonics)
    boundary = (
        0.74
        + 0.14 * np.cos(7.0 * ang - phase)
        + 0.08 * np.cos(5.0 * ang + phase)
        + 0.05 * np.sin(11.0 * ang - 2.0 * phase)
    )
    rn = r / boundary
    inside = rn < 1.0

    # 3D liquid dome + sharp erupting Kelvin-Helmholtz magnetic ferrofluid spikes
    dome = np.power(np.clip(1.0 - rn * rn, 0.0, 1.0), 0.62)
    spikes_outer = (
        np.exp(-np.power((rn - 0.66) / 0.17, 2.0))
        * np.power(0.5 + 0.5 * np.cos(7.0 * ang - phase), 2.8)
        * 0.72
    )
    spikes_inner = (
        np.exp(-np.power((rn - 0.36) / 0.14, 2.0))
        * np.power(0.5 + 0.5 * np.cos(5.0 * ang + phase + 0.6), 2.6)
        * 0.60
    )
    center_peak = np.exp(-np.power(rn / 0.19, 2.0)) * (0.36 + 0.18 * math.sin(phase))
    z = (dome * 0.74 + spikes_outer + spikes_inner + center_peak) * inside
    z = ndimage.gaussian_filter(z, sigma=0.95)

    gy, gx = np.gradient(z)
    nx, ny, nz = -gx * 19.0, -gy * 19.0, np.ones_like(z) * 0.62
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    # Reflected HDR studio chrome map — deeper pitch-obsidian valleys + razor-bright liquid-chrome ridges!
    rx, ry = 2.0 * nz * nx, 2.0 * nz * ny
    ry_t = ry * 0.82 + rx * 0.42
    sky = np.power(np.clip((-ry_t - 0.06) / 0.52, 0.0, 1.0), 0.85)
    horizon = np.exp(-np.power((ry_t - 0.04) / 0.11, 2.0))
    spec1 = np.exp(-np.power((ry_t + 0.46) / 0.12, 2.0)) * np.exp(-np.power((rx + 0.16) / 0.42, 2.0))
    spec2 = np.exp(-np.power((ry_t - 0.38) / 0.14, 2.0)) * np.exp(-np.power((rx - 0.24) / 0.38, 2.0))
    fresnel = np.power(np.clip(1.0 - nz, 0.0, 1.0), 1.45)

    base = 12.0 + 158.0 * sky - 22.0 * horizon + 215.0 * spec1 + 115.0 * spec2
    # Thin-film oil-slick iridescence (electric cyan / plasma violet / molten copper) along steep spike slopes
    irid = fresnel * 3.8 + ang * 1.0 - phase * 0.5
    r_c = base + fresnel * (108.0 * np.cos(irid) + 52.0)
    g_c = base + fresnel * (88.0 * np.cos(irid + 2.05) + 46.0)
    b_c = base + fresnel * (118.0 * np.cos(irid + 4.10) + 58.0)

    rgb = np.stack([np.clip(r_c, 0, 255), np.clip(g_c, 0, 255), np.clip(b_c, 0, 255)], axis=-1)
    # Softly matte border against dial plate (10,12,16)
    edge_a = np.clip((1.0 - rn) / 0.06, 0.0, 1.0)
    bg_m = np.array([10.0, 12.0, 16.0], dtype=np.float32)
    comp = rgb * edge_a[:, :, None] + bg_m * (1.0 - edge_a[:, :, None])

    im_s = Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8), "RGB").resize((w, h), Image.Resampling.LANCZOS)
    a_s = Image.fromarray((edge_a * 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.LANCZOS)
    return Image.fromarray(_safe_opaque(np.asarray(im_s), np.asarray(a_s) >= 80, floor=(10, 12, 16)), "RGB")


def build_ferrofluid_pulse_3d() -> dict[str, Any]:
    print("Building 4/4: Ferrofluid Pulse 3D (8f HDR Liquid-Chrome Ferrofluid + 4f Magnetic Flux Reticle + 3D Chrome Time)...")
    # Precision-machined brushed obsidian-titanium gallery dial plate
    yy, xx = np.mgrid[0:SCREEN_H, 0:SCREEN_W].astype(np.float32)
    cx, cy = 120.0, 174.0
    r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    ang = np.arctan2(yy - cy, xx - cx)

    # Subtle radial brushed titanium sheen
    sheen = 0.5 + 0.5 * np.cos(2.0 * ang - 0.9)
    grooves = 0.5 + 0.5 * np.sin(r * 1.45)
    base_v = 9.0 + 9.0 * sheen * np.exp(-r / 150.0) + 2.2 * grooves * np.exp(-np.power((r - 58.0) / 38.0, 2.0))
    bg_arr = np.stack([base_v * 0.94, base_v * 1.00, base_v * 1.12], axis=-1)
    bg = Image.fromarray(np.clip(bg_arr, 0, 255).astype(np.uint8), "RGB")
    dr_b = ImageDraw.Draw(bg)

    # Sleek titanium bezel hairline + recessed magnetic containment well
    dr_b.rounded_rectangle([(3, 3), (SCREEN_W - 4, SCREEN_H - 4)], radius=28, outline=(34, 40, 52), width=1)
    dr_b.ellipse([(42, 110), (198, 238)], fill=(8, 10, 14), outline=(44, 52, 68), width=1)
    # 24 micro magnetic degree ticks around basin perimeter
    for k in range(24):
        a = (2.0 * math.pi * k) / 24.0
        x1 = 120 + math.cos(a) * 80
        y1 = 174 + math.sin(a) * 66
        x2 = 120 + math.cos(a) * (85 if k % 3 == 0 else 83)
        y2 = 174 + math.sin(a) * (70 if k % 3 == 0 else 68)
        col_t = (118, 134, 158) if k % 3 == 0 else (48, 56, 72)
        dr_b.line([(x1, y1), (x2, y2)], fill=col_t, width=1)
    # Glowing chrome-copper colon between HH and MM
    dr_b.ellipse([(116, 52), (123, 59)], fill=(255, 134, 62))
    dr_b.ellipse([(116, 76), (123, 83)], fill=(66, 236, 232))
    # Subtle laser-etched micro-labels for bottom telemetry (STP / BPM / BAT)
    f_micro = _win_font("bahnschrift.ttf", 9, axes=[600, 100])
    dr_b.text((38, 265), "STP", fill=(96, 108, 126), font=f_micro)
    dr_b.text((114, 265), "BPM", fill=(168, 92, 54), font=f_micro)
    dr_b.text((186, 265), "BAT", fill=(54, 152, 156), font=f_micro)

    # Type 24: 8-frame Morphing 3D HDR Iridescent Ferrofluid Core
    F24_X, F24_Y, F24_W, F24_H = 44, 114, 152, 120
    ferro_frames = [_render_ferrofluid_frame(F24_W, F24_H, (2.0 * math.pi * f) / 8) for f in range(8)]

    # Type 29: 4-frame Rotating Copper-Cyan Electromagnetic Flux Arcs around the ferrofluid basin (draws OVER Type 24)
    F29_X, F29_Y, F29_W, F29_H = 34, 104, 172, 140
    reticle_frames: list[Image.Image] = []
    S = 2
    for rf in range(4):
        rim = Image.new("RGB", (F29_W * S, F29_H * S), BLACK)
        dr_r = ImageDraw.Draw(rim)
        start_deg = rf * 90
        bbox = [(6 * S, 6 * S), ((F29_W - 6) * S, (F29_H - 6) * S)]
        # Opposing molten-copper & electric-cyan magnetic flux arcs rotating smoothly
        dr_r.arc(bbox, start=start_deg, end=start_deg + 48, fill=(255, 132, 58), width=2 * S)
        dr_r.arc(bbox, start=start_deg + 180, end=start_deg + 228, fill=(58, 234, 232), width=2 * S)
        # Subtle trailing ghost arcs
        dr_r.arc(bbox, start=start_deg - 24, end=start_deg, fill=(112, 54, 28), width=S)
        dr_r.arc(bbox, start=start_deg + 156, end=start_deg + 180, fill=(26, 102, 110), width=S)
        r_s = rim.resize((F29_W, F29_H), Image.Resampling.LANCZOS)
        arr = np.asarray(r_s, dtype=np.uint8)
        vis = (arr[:, :, 0] > 18) | (arr[:, :, 1] > 18) | (arr[:, :, 2] > 18)
        reticle_frames.append(Image.fromarray(_safe_opaque(arr, vis, floor=(18, 24, 28)), "RGB"))

    # Monumental 3D Liquid-Mercury Chrome Numerals (upper half y=30..108)
    DIG_W, DIG_H = 48, 76
    hh_mm_frames = [_shade_liquid_chrome_iridescent_glyph(ch, DIG_W, DIG_H, "ariblk.ttf", 66) for ch in DIGITS_14]
    X_HH, X_MM, Y_TIME = 16, 128, 30

    # Top slim date strip (y=10..26) & Bottom telemetry strip (y=248..268) + Live Seconds (Type 6)
    week_frames = make_weekday_14_table(32, 16, "bahnschrift.ttf", 11, (176, 192, 214), (10, 12, 16), axes=[600, 100])
    day_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (64, 236, 234), (10, 12, 16), axes=[650, 100])
    month_frames = make_month_24_table(32, 16, "bahnschrift.ttf", 11, (132, 146, 168), (10, 12, 16), axes=[600, 100])
    sec_frames = make_digit_14_table(11, 16, "bahnschrift.ttf", 14, (255, 134, 62), (10, 12, 16), axes=[650, 95])
    step_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (224, 234, 248), (10, 12, 16), axes=[650, 100])
    hr_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (255, 134, 62), (10, 12, 16), axes=[650, 100])
    batt_frames = make_digit_14_table(9, 16, "bahnschrift.ttf", 12, (64, 236, 234), (10, 12, 16), axes=[650, 100])
    pct_frame = render_colorkey_text_frame("%", 9, 16, "bahnschrift.ttf", 11, (64, 236, 234), (10, 12, 16), axes=[650, 100])

    entries = [
        {"type": 4,  "w": DIG_W,    "h": DIG_H,    "x": X_HH,  "y": Y_TIME, "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 5,  "w": DIG_W,    "h": DIG_H,    "x": X_MM,  "y": Y_TIME, "anim_time": 0,   "frames": hh_mm_frames},
        {"type": 6,  "w": 11,       "h": 16,       "x": 196,   "y": 11,     "anim_time": 0,   "frames": sec_frames},
        {"type": 12, "w": 32,       "h": 16,       "x": 76,    "y": 11,     "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": 9,        "h": 16,       "x": 54,    "y": 11,     "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 32,       "h": 16,       "x": 20,    "y": 11,     "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,     "y": 0,      "anim_time": 0,   "frames": [bg]},
        {"type": 19, "w": 9,        "h": 16,       "x": 110,   "y": 248,    "anim_time": 0,   "frames": hr_frames},
        {"type": 24, "w": F24_W,    "h": F24_H,    "x": F24_X, "y": F24_Y,  "anim_time": 100, "frames": ferro_frames},
        {"type": 25, "w": 9,        "h": 16,       "x": 24,    "y": 248,    "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": F29_W,    "h": F29_H,    "x": F29_X, "y": F29_Y,  "anim_time": 100, "frames": reticle_frames},
        {"type": 33, "w": 9,        "h": 16,       "x": 180,   "y": 248,    "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 9,        "h": 16,       "x": 205,   "y": 248,    "anim_time": 0,   "frames": [pct_frame]},
    ]
    return {
        "sn_no": 0x00F000DA,
        "slug": "04_ferrofluid_pulse_3d",
        "name": "Ferrofluid Pulse 3D",
        "subtitle": "8f HDR Ferrofluid Spikes + 4f Flux Arcs",
        "entries": entries,
    }


# ---------------------------------------------------------------------------
# HARDWARE-FAITHFUL MULTI-FRAME SIMULATOR & PACKER
# ---------------------------------------------------------------------------
def _draw_digits_centered(canvas: Image.Image, frames: list[Image.Image], digits: list[int], x: int, y: int, box_slots: int) -> Image.Image:
    w = frames[0].width
    pad = ((box_slots - len(digits)) * w) // 2
    for i, d in enumerate(digits):
        canvas = paste_colorkey(canvas, frames[3 + d], (x + pad + i * w, y))
    return canvas


def simulate_hardware_frame(entries: list[dict[str, Any]], tick: int) -> Image.Image:
    """Composite a single hardware-faithful 240x280 frame at exact QCY Watch GTS Z-order."""
    by_type = {e["type"]: e for e in entries}
    bg_e = by_type[17]
    canvas = bg_e["frames"][tick % len(bg_e["frames"])].copy()

    # Exact QCY Watch GTS Z-order:
    # 1) Type 17 (done) -> 2) Time & Telemetry (4,5,6,12,13,15,19,25,33,34) -> 3) Type 24 -> 4) Type 29 -> 5) Type 49 -> 6) Type 51
    sec_val = (36 + tick // 2) % 60  # Real 2.00 Hz tick -> seconds advance every 2 ticks!

    if 4 in by_type:
        e = by_type[4]
        canvas = paste_colorkey(canvas, e["frames"][3 + 1], (e["x"], e["y"]))
        canvas = paste_colorkey(canvas, e["frames"][3 + 0], (e["x"] + e["w"], e["y"]))
    if 5 in by_type:
        e = by_type[5]
        canvas = paste_colorkey(canvas, e["frames"][3 + 0], (e["x"], e["y"]))
        canvas = paste_colorkey(canvas, e["frames"][3 + 9], (e["x"] + e["w"], e["y"]))
    if 6 in by_type:
        e = by_type[6]
        canvas = paste_colorkey(canvas, e["frames"][3 + sec_val // 10], (e["x"], e["y"]))
        canvas = paste_colorkey(canvas, e["frames"][3 + sec_val % 10], (e["x"] + e["w"], e["y"]))
    if 15 in by_type:
        e = by_type[15]
        canvas = paste_colorkey(canvas, e["frames"][4], (e["x"], e["y"]))  # THU
    if 13 in by_type:
        e = by_type[13]
        canvas = paste_colorkey(canvas, e["frames"][3 + 0], (e["x"], e["y"]))
        canvas = paste_colorkey(canvas, e["frames"][3 + 8], (e["x"] + e["w"], e["y"]))
    if 12 in by_type:
        e = by_type[12]
        canvas = paste_colorkey(canvas, e["frames"][4], (e["x"], e["y"]))  # MAY
    if 19 in by_type:
        e = by_type[19]
        canvas = _draw_digits_centered(canvas, e["frames"], [7, 2], e["x"], e["y"], 3)
    if 25 in by_type:
        e = by_type[25]
        canvas = _draw_digits_centered(canvas, e["frames"], [8, 4, 2, 0], e["x"], e["y"], 5)
    if 33 in by_type:
        e = by_type[33]
        canvas = _draw_digits_centered(canvas, e["frames"], [8, 4], e["x"], e["y"], 3)
    if 34 in by_type:
        e = by_type[34]
        canvas = paste_colorkey(canvas, e["frames"][0], (e["x"], e["y"]))

    for t in (24, 29, 49, 51):
        if t in by_type:
            e = by_type[t]
            canvas = paste_colorkey(canvas, e["frames"][tick % len(e["frames"])], (e["x"], e["y"]))

    return canvas


def _round_bezel_crop(im: Image.Image, radius: int = 34) -> Image.Image:
    """Apply clean QCY Watch GTS physical 34px corner mask on dark gallery card."""
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (im.width - 1, im.height - 1)], radius=radius, fill=255)
    out = Image.new("RGB", im.size, (14, 16, 20))
    out.paste(im, (0, 0), mask)
    return out


def compile_and_render_all() -> None:
    specs = [
        build_gargantua_eclipse_depth(),
        build_koi_pond_ripple_depth(),
        build_bioluminescent_abyss_depth(),
        build_ferrofluid_pulse_3d(),
    ]

    f_title = _win_font("segoeuib.ttf", 17)
    f_sub = _win_font("segoeui.ttf", 12)
    f_meta = _win_font("consolab.ttf", 12)

    card_w, card_h = 264, 348
    pad = 16
    hdr_h = 44
    sheet_w = pad + 4 * (card_w + pad)
    sheet_h = hdr_h + card_h + pad

    # 16 ticks at 2.00 Hz (= 8 seconds of live animation) for silky animated GIF showcase
    N_SIM = 16
    results: list[dict[str, Any]] = []

    for idx, spec in enumerate(specs, start=1):
        entries = list(spec["entries"])
        sim_frames = [simulate_hardware_frame(entries, t) for t in range(N_SIM)]
        prev = sim_frames[0]

        # Insert Type 10 preview entry in strict ascending type order
        entries_with_prev = sorted(
            entries + [{"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]}],
            key=lambda e: e["type"],
        )
        d_dir = OUT_DIR / spec["slug"]
        d_dir.mkdir(parents=True, exist_ok=True)
        bin_path = d_dir / f"{spec['slug']}.bin"
        prev_path = d_dir / "preview.png"
        pack_and_compress_watchface(entries_with_prev, spec["sn_no"], bin_path, prev, prev_path)
        kb = bin_path.stat().st_size / 1024.0
        assert kb <= 850.0, f"{spec['name']} exceeded 850 KB limit: {kb:.1f} KB!"

        # Save individual smooth animated GIF (260ms preview cadence ~ lively wrist motion)
        gif_path = OUT_DIR / f"{spec['slug']}.gif"
        rounded_frames = [_round_bezel_crop(fr) for fr in sim_frames]
        rounded_frames[0].save(
            gif_path,
            save_all=True,
            append_images=rounded_frames[1:],
            duration=360,
            loop=0,
            optimize=False,
        )

        results.append({
            **spec,
            "idx": idx,
            "kb": kb,
            "bin_path": bin_path,
            "gif_path": gif_path,
            "sim_frames": sim_frames,
            "rounded_frames": rounded_frames,
        })
        print(f"  [OK] #{idx} {spec['name']}: {kb:.1f} KB (<= 850 KB) -> {gif_path.name}")

    # Build 4x1 static showcase + 4x1 animated GIF showcase
    def _compose_sheet(tick: int) -> Image.Image:
        sheet = Image.new("RGB", (sheet_w, sheet_h), (10, 12, 16))
        dr = ImageDraw.Draw(sheet)
        dr.text((pad, 12), "SOLIS AI ANIMATED v5  —  4 Hardware-Animated QCY Watch GTS Watchfaces (240x280, 2Hz RLE)", fill=(232, 238, 248), font=f_title)
        for i, res in enumerate(results):
            cx0 = pad + i * (card_w + pad)
            cy0 = hdr_h
            dr.rounded_rectangle([(cx0, cy0), (cx0 + card_w, cy0 + card_h)], radius=18, fill=(18, 21, 28), outline=(42, 48, 62), width=1)
            # Crisp 1:1 watch screen centered in card
            wx = cx0 + (card_w - SCREEN_W) // 2
            wy = cy0 + 10
            dr.rounded_rectangle([(wx - 2, wy - 2), (wx + SCREEN_W + 1, wy + SCREEN_H + 1)], radius=35, outline=(66, 74, 92), width=1)
            sheet.paste(res["rounded_frames"][tick], (wx, wy))
            # Title & specs
            dr.text((cx0 + 12, wy + SCREEN_H + 8), f"{res['idx']}. {res['name']}", fill=(244, 248, 255), font=f_title)
            dr.text((cx0 + 12, wy + SCREEN_H + 30), res["subtitle"], fill=(162, 174, 194), font=f_sub)
            dr.text((cx0 + 12, wy + SCREEN_H + 46), f"ANIMATED RLE · {res['kb']:.1f} KB · Live Sec", fill=(94, 232, 196), font=f_meta)
        return sheet

    static_sheet = _compose_sheet(0)
    static_path = OUT_DIR / "showcase_ai_anim_4.jpg"
    static_sheet.save(static_path, quality=96)

    anim_sheets = [_compose_sheet(t) for t in range(N_SIM)]
    anim_gif_path = OUT_DIR / "showcase_ai_anim_4.gif"
    anim_sheets[0].save(
        anim_gif_path,
        save_all=True,
        append_images=anim_sheets[1:],
        duration=380,
        loop=0,
        optimize=False,
    )

    # Build 4x4 Motion Filmstrip (each row = 1 watchface across ticks 0, 2, 4, 6 so every animation phase is inspectable!)
    strip_ticks = [0, 2, 4, 6]
    fw, fh = 240, 280
    strip_w = pad + 4 * (fw + pad)
    strip_h = hdr_h + 4 * (fh + 34 + pad)
    strip = Image.new("RGB", (strip_w, strip_h), (10, 12, 16))
    dr_s = ImageDraw.Draw(strip)
    dr_s.text((pad, 12), "MOTION QA FILMSTRIP  —  Frames t=0, t=2, t=4, t=6 (Verifying Smooth Motion, Depth & Zero Artifacts)", fill=(232, 238, 248), font=f_title)
    for row, res in enumerate(results):
        ry0 = hdr_h + row * (fh + 34 + pad)
        dr_s.text((pad, ry0), f"{res['idx']}. {res['name']}  ({res['kb']:.1f} KB)", fill=(128, 234, 206), font=f_title)
        for col, t in enumerate(strip_ticks):
            rx0 = pad + col * (fw + pad)
            strip.paste(res["rounded_frames"][t], (rx0, ry0 + 24))
            dr_s.text((rx0 + 8, ry0 + 26), f"f={t}", fill=(255, 224, 128), font=f_meta)

    strip_path = OUT_DIR / "filmstrip_ai_anim_4.jpg"
    strip.save(strip_path, quality=94)

    print(f"\nALL 4 ANIMATED WATCHFACES BUILT!")
    print(f"  Static Showcase : {static_path}")
    print(f"  Animated GIF    : {anim_gif_path}")
    print(f"  Motion Filmstrip: {strip_path}")


SELECTED_SLUGS = {"01_gargantua_eclipse_depth", "02_koi_pond_ripple_depth"}


def install_selected_to_catalog() -> None:
    """Install user-approved animated watchfaces (#1 Gargantua, #2 Koi Pond) into watchfaces/custom/ & catalog.json."""
    custom_dir = ROOT / "watchfaces" / "custom"
    cat_path = custom_dir / "catalog.json"
    cat = json.loads(cat_path.read_text(encoding="utf-8"))
    specs = [
        build_gargantua_eclipse_depth(),
        build_koi_pond_ripple_depth(),
    ]
    installed = []
    for spec in specs:
        entries = list(spec["entries"])
        prev = simulate_hardware_frame(entries, 0)
        entries_with_prev = sorted(
            entries + [{"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]}],
            key=lambda e: e["type"],
        )
        title = spec["name"]
        face_dir = custom_dir / title
        face_dir.mkdir(parents=True, exist_ok=True)
        bin_name = title.replace(" ", "_").replace("-", "_") + ".bin"
        bin_path = face_dir / bin_name
        prev_path = face_dir / "preview.png"
        pack_and_compress_watchface(entries_with_prev, spec["sn_no"], bin_path, prev, prev_path)
        kb = bin_path.stat().st_size / 1024.0
        assert kb <= 850.0, f"{title} exceeded 850 KB: {kb:.1f} KB"
        installed.append({
            "snNo": spec["sn_no"],
            "snNoHex": f"0x{spec['sn_no']:08X}",
            "name": title,
            "file": f"{title}/{bin_name}",
            "preview": f"{title}/preview.png",
            "builder": "watchfaces/builders/build_ai_animated_v5_4.py",
        })
        print(f"  [INSTALLED] {title} ({spec['sn_no']:#010x}): {kb:.1f} KB")

    names = {c["name"] for c in installed}
    existing = [w for w in cat["watchfaces"] if w.get("name") not in names]
    existing.extend(installed)
    cat["watchfaces"] = existing
    cat_path.write_text(json.dumps(cat, indent=2) + "\n", encoding="utf-8")
    print(f"Updated catalog.json -> {len(existing)} watchfaces total!")


if __name__ == "__main__":
    if "--install-selected" in sys.argv:
        install_selected_to_catalog()
    else:
        compile_and_render_all()
