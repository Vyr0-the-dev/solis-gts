#!/usr/bin/env python3
"""SOLIS AI Creative v4 — 4 Avant-Garde Depth & Sculptural 3D Typography Watchfaces.

Zero boring flat system fonts — every dial features either true hardware Type 49 cinematic
depth occlusion (cv2.grabCut foreground segmentation) or custom 3D-shaded sculptural digits:
  1. Obsidian Statue Depth — Chiaroscuro basalt David + 3D hammered gold-leaf serif numerals BEHIND statue (Type 49)
  2. Liquid Chrome Fold    — Pure AMOLED #000000 + real 3D normal-mapped HDR liquid-mercury chrome digits (Types 57..60)
  3. Neon Ronin Depth      — Blade Runner twilight silhouette + katana slicing IN FRONT OF anamorphic hologram digits (Type 49)
  4. Escher Monolith 3D    — True 3D isometric extruded architectural monolith digits + 45-deg cast shadows (Types 57..60)

Stages real QCY Watch GTS RLE .bin files under `research/ai_creative_v4/` and renders a crisp 1:1
4x1 showcase sheet (`showcase_ai_v4_4.jpg`) for review before optional app integration.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from scipy import ndimage

ROOT = Path(r"C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS")
BUILDERS = ROOT / "watchfaces" / "builders"
sys.path.insert(0, str(BUILDERS))

from build_ai_curated_v2_8 import _win_font, make_text_digits_14
from build_batch_v2_62 import (
    BLACK,
    CX,
    CY,
    DIGITS_14,
    WHITE,
    load_font,
    make_en_weekdays_14,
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
OUT_DIR = ROOT / "research" / "ai_creative_v4"
OUT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# SHARED: 3D HEIGHTFIELD SHADER & GRABCUT TYPE-49 DEPTH SEGMENTATION
# ---------------------------------------------------------------------------
def _glyph_mask_hi(ch: str, w: int, h: int, font_name: str, fs: int, axes: list[int] | None = None, scale: int = 4) -> np.ndarray:
    """Render an ultra-clean supersampled binary/alpha glyph mask (float32 0..1)."""
    W, H = w * scale, h * scale
    im = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(im)
    f = _win_font(font_name, fs * scale, axes=axes)
    bb = dr.textbbox((0, 0), ch, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = (W - tw) // 2 - bb[0]
    ty = (H - th) // 2 - bb[1]
    dr.text((tx, ty), ch, font=f, fill=255)
    return np.asarray(im, dtype=np.float32) / 255.0


def _shade_metallic_gold_glyph(
    ch: str, w: int, h: int, font_name: str, fs: int, matte_rgb: tuple[int, int, int], axes: list[int] | None = None
) -> Image.Image:
    """Render a 3D chiseled, brushed gold-leaf glyph using real EDT bevel normals + diagonal sheen."""
    S = 4
    alpha = _glyph_mask_hi(ch, w, h, font_name, fs, axes=axes, scale=S)
    inside = alpha > 0.35
    if not inside.any():
        return Image.new("RGB", (w, h), BLACK)

    dist = ndimage.distance_transform_edt(inside)
    bevel_r = max(4.0, float(dist.max()) * 0.42)
    z = np.clip(dist / bevel_r, 0.0, 1.0)
    z = np.sqrt(np.clip(2.0 * z - z * z, 0.0, 1.0))
    z = ndimage.gaussian_filter(z, sigma=1.1)

    gy, gx = np.gradient(z)
    nx, ny, nz = -gx * 2.4, -gy * 2.4, np.ones_like(z) * 0.75
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    # Key light from upper-left + warm molten gold rim from below-right
    l1 = np.clip(nx * -0.55 + ny * -0.68 + nz * 0.48, 0.0, 1.0)
    l2 = np.clip(nx * 0.45 + ny * 0.55 + nz * 0.70, 0.0, 1.0)
    # Diagonal brushed metallic sheen across the face
    H_hi, W_hi = alpha.shape
    yy, xx = np.mgrid[0:H_hi, 0:W_hi].astype(np.float32)
    sheen = 0.5 + 0.5 * np.sin((xx / W_hi * 3.2 + yy / H_hi * 4.4) * np.pi)
    spec = np.power(l1, 5.0) * 0.85

    # Rich champagne-gold -> antique-bronze metallic palette
    r = 148 + 95 * l1 + 36 * sheen + 72 * spec + 18 * l2
    g = 112 + 82 * l1 + 32 * sheen + 66 * spec + 12 * l2
    b = 58 + 54 * l1 + 26 * sheen + 56 * spec + 6 * l2
    rgb = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1)

    # Composite onto background matte at 4x, downsample cleanly, then punch 0x0000 colorkey
    bg_arr = np.full_like(rgb, matte_rgb, dtype=np.float32)
    comp = rgb * alpha[:, :, None] + bg_arr * (1.0 - alpha[:, :, None])
    im_small = Image.fromarray(comp.astype(np.uint8), "RGB").resize((w, h), Image.Resampling.LANCZOS)
    a_small = Image.fromarray((alpha * 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.LANCZOS)

    out = np.asarray(im_small, dtype=np.uint8).copy()
    a_arr = np.asarray(a_small, dtype=np.uint8)
    # Prevent dark interior gold pixels from hitting RGB565 0x0000
    vis = a_arr >= 72
    out[vis] = np.maximum(out[vis], np.array([12, 12, 12], dtype=np.uint8))
    out[~vis] = 0
    return Image.fromarray(out, "RGB")


def _shade_liquid_chrome_digit(ch: str, w: int, h: int, tint: str = "cobalt") -> Image.Image:
    """Synthesize a genuine 3D inflated liquid-mercury chrome digit via EDT heightfield + HDR reflection shader."""
    S = 4
    # Ultra-heavy rounded bold silhouette inflated slightly for lush liquid-metal volume
    alpha = _glyph_mask_hi(ch, w, h, "ariblk.ttf", int(h * 0.86), scale=S)
    # Slight smooth dilation + blur -> organic molten liquid-metal curves
    alpha_soft = ndimage.gaussian_filter(alpha, sigma=2.2)
    inside = alpha_soft > 0.36
    dist = ndimage.distance_transform_edt(inside)
    dmax = max(1.0, float(dist.max()))
    dn = np.clip(dist / dmax, 0.0, 1.0)

    # Smooth 3D inflated pillow dome heightfield (steep glossy edges, lush domed crown)
    z = np.power(np.clip(1.0 - np.power(1.0 - dn, 2.3), 0.0, 1.0), 0.52)
    z = ndimage.gaussian_filter(z, sigma=2.4) * inside

    gy, gx = np.gradient(z)
    # Scale gradients strongly so curved liquid-chrome edges bend reflections dramatically!
    nx, ny, nz = -gx * 16.0, -gy * 16.0, np.ones_like(z) * 0.85
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    # Compute reflected view vector R = 2(N.V)N - V for V=(0,0,1)
    rx = 2.0 * nz * nx
    ry = 2.0 * nz * ny
    rz = 2.0 * nz * nz - 1.0

    # Procedural Studio HDR Chrome Environment Map sampled by tilted (rx, ry) so vertical stems gleam!
    ry_t = ry * 0.86 + rx * 0.34
    sky = np.clip((-ry_t - 0.04) / 0.55, 0.0, 1.0)
    sky_bright = np.power(sky, 0.62)
    # Crisp dark chrome horizon band (0.58 dip keeps vertical stems gleaming liquid silver, never black!)
    horizon = np.exp(-np.power((ry_t - 0.04) / 0.14, 2.0))
    ground = np.clip((ry_t - 0.16) / 0.55, 0.0, 1.0)
    spec1 = np.exp(-np.power((ry_t + 0.48) / 0.16, 2.0)) * np.exp(-np.power((rx + 0.14) / 0.52, 2.0))
    spec2 = np.exp(-np.power((ry_t - 0.38) / 0.18, 2.0)) * np.exp(-np.power((rx - 0.22) / 0.45, 2.0))
    fresnel = np.power(np.clip(1.0 - nz, 0.0, 1.0), 1.9)

    if tint == "cobalt":
        env_r = 46 + 204 * sky_bright + 112 * ground + 225 * spec1 + 130 * spec2 + 78 * fresnel * np.clip(-rx, 0, 1) + 178 * fresnel * np.clip(rx, 0, 1)
        env_g = 52 + 216 * sky_bright + 128 * ground + 240 * spec1 + 150 * spec2 + 178 * fresnel * np.clip(-rx, 0, 1) + 140 * fresnel * np.clip(rx, 0, 1)
        env_b = 64 + 242 * sky_bright + 170 * ground + 255 * spec1 + 210 * spec2 + 255 * fresnel * np.clip(-rx, 0, 1) + 255 * fresnel * np.clip(rx, 0, 1)
    else:
        env_r = 54 + 224 * sky_bright + 162 * ground + 255 * spec1 + 190 * spec2 + 255 * fresnel * np.clip(-rx, 0, 1) + 190 * fresnel * np.clip(rx, 0, 1)
        env_g = 46 + 206 * sky_bright + 126 * ground + 240 * spec1 + 142 * spec2 + 152 * fresnel * np.clip(-rx, 0, 1) + 162 * fresnel * np.clip(rx, 0, 1)
        env_b = 48 + 210 * sky_bright + 118 * ground + 244 * spec1 + 132 * spec2 + 126 * fresnel * np.clip(-rx, 0, 1) + 235 * fresnel * np.clip(rx, 0, 1)

    dip = 1.0 - 0.56 * horizon
    env_r *= dip
    env_g *= dip
    env_b *= dip

    ao = 0.48 + 0.52 * np.clip(dn / 0.14, 0.0, 1.0)
    rgb = np.stack([
        np.clip(env_r * ao, 0, 255),
        np.clip(env_g * ao, 0, 255),
        np.clip(env_b * ao, 0, 255),
    ], axis=-1)

    # Clean anti-aliased edge on pure black AMOLED background
    edge_a = np.clip((alpha_soft - 0.32) / 0.14, 0.0, 1.0)
    comp = rgb * edge_a[:, :, None]
    out_im = Image.fromarray(comp.astype(np.uint8), "RGB").resize((w, h), Image.Resampling.LANCZOS)
    return out_im


def _shade_hologram_scanline_glyph(
    ch: str, w: int, h: int, font_name: str, fs: int, core_rgb: tuple[int, int, int],
    fringe_l: tuple[int, int, int], fringe_r: tuple[int, int, int], matte_rgb: tuple[int, int, int],
    axes: list[int] | None = None,
) -> Image.Image:
    """Render anamorphic cyberpunk holographic glass numeral with chromatic edge split & fine scanlines."""
    S = 4
    a_c = _glyph_mask_hi(ch, w, h, font_name, fs, axes=axes, scale=S)
    if a_c.max() < 0.1:
        return Image.new("RGB", (w, h), BLACK)
    shift = 3 * S // 2
    a_l = np.roll(a_c, -shift, axis=1)
    a_r = np.roll(a_c, shift, axis=1)

    H_hi, W_hi = a_c.shape
    yy = np.arange(H_hi)[:, None]
    # Crisp fine holographic scanlines + subtle vertical brightness gradient
    scan = 0.82 + 0.18 * (((yy // S) % 2) == 0).astype(np.float32)
    vgrad = (1.06 - 0.24 * (yy / float(H_hi))).astype(np.float32)

    bg_arr = np.full((H_hi, W_hi, 3), matte_rgb, dtype=np.float32)
    # Chromatic aberration side fringes (only outside core)
    only_l = np.clip(a_l - a_c, 0.0, 1.0) * 0.72
    only_r = np.clip(a_r - a_c, 0.0, 1.0) * 0.72

    col_core = np.array(core_rgb, dtype=np.float32)[None, None, :] * (scan * vgrad)[:, :, None]
    col_l = np.array(fringe_l, dtype=np.float32)[None, None, :]
    col_r = np.array(fringe_r, dtype=np.float32)[None, None, :]

    total_a = np.clip(a_c + only_l + only_r, 0.0, 1.0)
    comp = bg_arr * (1.0 - total_a[:, :, None]) + col_core * a_c[:, :, None] + col_l * only_l[:, :, None] + col_r * only_r[:, :, None]
    im_s = Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8), "RGB").resize((w, h), Image.Resampling.LANCZOS)
    a_s = Image.fromarray((np.clip(total_a, 0, 1) * 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.LANCZOS)

    out = np.asarray(im_s, dtype=np.uint8).copy()
    vis = np.asarray(a_s, dtype=np.uint8) >= 68
    out[vis] = np.maximum(out[vis], np.array([12, 12, 12], dtype=np.uint8))
    out[~vis] = 0
    return Image.fromarray(out, "RGB")


def _shade_escher_monolith_digit(
    ch: str, w: int, h: int, face_rgb: tuple[int, int, int],
    extrude_side: tuple[int, int, int], extrude_bot: tuple[int, int, int],
    bg_patch: Image.Image,
) -> Image.Image:
    """Render a true 3D isometric extruded architectural monolith digit with directional walls + 45-deg cast shadow."""
    S = 4
    W, H = w * S, h * S
    # Start from the exact underlying canvas patch (including blueprint grid!) so opaque tile blends seamlessly!
    canvas = bg_patch.resize((W, H), Image.Resampling.LANCZOS).convert("RGBA")

    # Render monumental bold heavy glyph shifted upper-left to make room for deep 3D extrusion & shadow
    f = _win_font("bahnschrift.ttf", int(h * 0.94) * S, axes=[700, 92])
    g_im = Image.new("L", (W, H), 0)
    gdr = ImageDraw.Draw(g_im)
    bb = gdr.textbbox((0, 0), ch, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    ext_steps = 13 * S
    tx = (W - tw - ext_steps) // 2 - bb[0]
    ty = (H - th - ext_steps) // 2 - bb[1]
    gdr.text((tx, ty), ch, font=f, fill=255)
    g_arr = np.asarray(g_im, dtype=np.float32) / 255.0

    # 1. Soft 45-deg architectural cast shadow further down-right
    sh_off = int(15 * S)
    sh = np.zeros_like(g_arr)
    sh[sh_off:, sh_off:] = g_arr[:-sh_off, :-sh_off]
    sh = ndimage.gaussian_filter(sh, sigma=3.5 * S) * 0.52
    c_arr = np.asarray(canvas, dtype=np.float32)
    c_arr[:, :, :3] *= (1.0 - sh[:, :, None])

    # 2. True 3D multi-step extrusion from back to front (steps = ext_steps..1)
    # Determine whether each exposed extruded pixel is on the vertical right wall or horizontal bottom underside!
    gy, gx = np.gradient(ndimage.gaussian_filter(g_arr, sigma=1.2))
    # Normals pointing right (+x) get brighter side color; normals pointing down (+y) get deeper bottom color
    side_mix = np.clip((gx - gy) * 1.4 + 0.5, 0.0, 1.0)
    # Build smooth 3D extruded wall mask & shading
    ext_col = np.zeros((H, W, 3), dtype=np.float32)
    ext_a = np.zeros((H, W), dtype=np.float32)
    c_side = np.array(extrude_side, dtype=np.float32)
    c_bot = np.array(extrude_bot, dtype=np.float32)

    for step in range(ext_steps, 0, -2):
        depth_fade = 0.62 + 0.38 * (1.0 - step / float(ext_steps))  # subtle depth AO gradient!
        shifted = np.zeros_like(g_arr)
        shifted[step:, step:] = g_arr[:-step, :-step]
        sm_shift = np.zeros_like(side_mix)
        sm_shift[step:, step:] = side_mix[:-step, :-step]
        m = shifted > 0.45
        if m.any():
            mix = sm_shift[m][:, None]
            col = (c_side[None, :] * mix + c_bot[None, :] * (1.0 - mix)) * depth_fade
            ext_col[m] = col
            ext_a[m] = 1.0

    # Subtle diagonal ridge highlight line along extrusion step
    c_arr[:, :, :3] = c_arr[:, :, :3] * (1.0 - ext_a[:, :, None]) + ext_col * ext_a[:, :, None]

    # 3. Crisp sculpted warm-ivory front face with subtle top-left bevel highlight
    face_m = g_arr
    # Inner bevel sheen on top-left edge
    dist_f = ndimage.distance_transform_edt(face_m > 0.4)
    rim = np.clip(1.0 - dist_f / (2.5 * S), 0.0, 1.0)
    f_col = np.array(face_rgb, dtype=np.float32)[None, None, :] + rim[:, :, None] * 14.0
    c_arr[:, :, :3] = c_arr[:, :, :3] * (1.0 - face_m[:, :, None]) + np.clip(f_col, 0, 255) * face_m[:, :, None]

    return Image.fromarray(np.clip(c_arr[:, :, :3], 0, 255).astype(np.uint8), "RGB").resize((w, h), Image.Resampling.LANCZOS)


def _grabcut_depth_mask(bg_rgb: Image.Image, sure_fg_boxes: list[tuple[int, int, int, int]],
                        sure_bg_boxes: list[tuple[int, int, int, int]],
                        prob_fg_rect: tuple[int, int, int, int]) -> np.ndarray:
    """Run multi-pass OpenCV GrabCut to extract a surgical foreground mask (bool HxW)."""
    bgr = cv2.cvtColor(np.asarray(bg_rgb, dtype=np.uint8), cv2.COLOR_RGB2BGR)
    h, w = bgr.shape[:2]
    mask = np.full((h, w), cv2.GC_PR_BGD, dtype=np.uint8)
    x0, y0, x1, y1 = prob_fg_rect
    mask[y0:y1, x0:x1] = cv2.GC_PR_FGD
    for bx0, by0, bx1, by1 in sure_bg_boxes:
        mask[by0:by1, bx0:bx1] = cv2.GC_BGD
    for fx0, fy0, fx1, fy1 in sure_fg_boxes:
        mask[fy0:fy1, fx0:fx1] = cv2.GC_FGD

    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    cv2.grabCut(bgr, mask, None, bgd, fgd, 8, cv2.GC_INIT_WITH_MASK)
    fg = (mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)
    # Keep largest connected component(s) & close tiny pinholes without rounding sharp silhouettes
    fg = ndimage.binary_fill_holes(fg)
    lbl, n = ndimage.label(fg)
    if n > 1:
        sizes = ndimage.sum(fg, lbl, range(1, n + 1))
        keep = sizes >= (sizes.max() * 0.04)
        fg = np.isin(lbl, np.where(keep)[0] + 1)
    return fg


def _make_type49_overlay(bg: Image.Image, mask: np.ndarray, y_clip: tuple[int, int]) -> tuple[int, int, Image.Image]:
    """Crop minimal tight bounding box of the Type 49 depth foreground overlapping the clock band."""
    y0, y1 = y_clip
    sub_m = np.zeros_like(mask)
    sub_m[y0:y1, :] = mask[y0:y1, :]
    ys, xs = np.where(sub_m)
    x_min, x_max = int(xs.min()), int(xs.max()) + 1
    y_min, y_max = int(ys.min()), int(ys.max()) + 1
    arr = np.asarray(bg, dtype=np.uint8)[y_min:y_max, x_min:x_max].copy()
    m_crop = sub_m[y_min:y_max, x_min:x_max]
    # Lift dark foreground pixels >= (10,10,12) so RGB565 != 0x0000 colorkey; transparent outside mask!
    arr[m_crop] = np.maximum(arr[m_crop], np.array([10, 10, 12], dtype=np.uint8))
    arr[~m_crop] = 0
    return x_min, y_min, Image.fromarray(arr, "RGB")


# ---------------------------------------------------------------------------
# 1. OBSIDIAN STATUE DEPTH — Basalt David + 3D Gold-Leaf Serif Numerals (Type 49)
# ---------------------------------------------------------------------------
def build_01_obsidian_statue() -> tuple[Image.Image, list[dict[str, Any]]]:
    bg = ImageOps.fit(
        Image.open(ART_DIR / "basalt_apollo_depth_watchface_1796408725799.jpg").convert("RGB"),
        (SCREEN_W, SCREEN_H),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.55),
    )
    # Surgical GrabCut cutout of David's basalt bust & golden-lit curls
    fg_mask = _grabcut_depth_mask(
        bg,
        sure_fg_boxes=[(92, 118, 150, 190), (76, 215, 175, 278)],
        sure_bg_boxes=[(0, 0, 240, 82), (0, 82, 46, 200), (194, 82, 240, 200)],
        prob_fg_rect=(26, 84, 216, 280),
    )

    # Extract Type 49 depth foreground FIRST from clean untouched bg (so colon sits BEHIND statue curls!)
    dx, dy, depth_im = _make_type49_overlay(bg, fg_mask, (80, 164))

    # Monumental 3D hammered gold-leaf serif numerals towering right behind David's crown!
    sky_matte = sample_matte(bg, 20, 42, 200, 44)
    gold_frames = [_shade_metallic_gold_glyph(ch, 50, 112, "georgiab.ttf", 94, sky_matte) for ch in DIGITS_14]
    col_gold = _shade_metallic_gold_glyph(":", 18, 112, "georgiab.ttf", 84, sky_matte)
    bg = paste_colorkey(bg, col_gold, (111, 34))

    # Whisper-refined gold-leaf date header above the monument
    champagne = (228, 198, 142)
    bg = paste_colorkey(bg, render_colorkey_text_frame("·", 8, 14, "georgiab.ttf", 12, champagne, sample_matte(bg, 118, 14, 8, 14)), (118, 14))
    bg = paste_colorkey(bg, render_colorkey_text_frame("%", 9, 14, "bahnschrift.ttf", 12, (186, 174, 152), sample_matte(bg, 154, 14, 10, 14)), (154, 14))

    entries = [
        {"type_id": 15, "x": 58,  "y": 14, "frames": make_en_weekdays_14(34, 14, champagne, bg, 58, 14, "bahnschrift.ttf", 12)},
        {"type_id": 13, "x": 96,  "y": 14, "frames": make_text_digits_14(10, 14, (244, 234, 214), bg, 96, 14, "bahnschrift.ttf", 12, axes=[600, 95])},
        {"type_id": 33, "x": 132, "y": 14, "frames": make_text_digits_14(10, 14, (186, 174, 152), bg, 132, 14, "bahnschrift.ttf", 12, axes=[500, 95])},
        {"type_id": 4,  "x": 12,  "y": 36, "frames": gold_frames},
        {"type_id": 5,  "x": 128, "y": 36, "frames": gold_frames},
        {"type_id": 49, "x": dx,  "y": dy, "frames": [depth_im]},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 2. LIQUID CHROME FOLD — 3D Normal-Mapped HDR Liquid-Mercury Sculpture Digits
# ---------------------------------------------------------------------------
def build_02_liquid_chrome() -> tuple[Image.Image, list[dict[str, Any]]]:
    # Pure #000000 AMOLED stage — Types 4 & 5 with built-in spacing keep 3D HDR chrome sculptures ~520 KB!
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    dw, dh = 104, 114
    x_t = CX - dw
    y_hh, y_mm = 12, 154

    blank = Image.new("RGB", (dw, dh), BLACK)
    hh_digs = [_shade_liquid_chrome_digit(str(d), dw, dh, tint="cobalt") for d in range(10)]
    mm_digs = [_shade_liquid_chrome_digit(str(d), dw, dh, tint="rose") for d in range(10)]
    hh_14 = [blank, blank, blank, *hh_digs, blank]
    mm_14 = [blank, blank, blank, *mm_digs, blank]

    # Sleek center hairline chrome capsule for live Date + Battery %
    dr = ImageDraw.Draw(bg)
    dr.rounded_rectangle([46, 130, 194, 150], radius=10, fill=(14, 16, 22), outline=(44, 52, 68), width=1)
    pill_m = (14, 16, 22)
    bg = paste_colorkey(bg, render_colorkey_text_frame("·", 8, 14, "bahnschrift.ttf", 12, (120, 180, 255), pill_m), (118, 133))
    bg = paste_colorkey(bg, render_colorkey_text_frame("%", 9, 14, "bahnschrift.ttf", 12, (216, 178, 196), pill_m), (156, 133))

    entries = [
        {"type_id": 4,  "x": x_t, "y": y_hh, "frames": hh_14},
        {"type_id": 5,  "x": x_t, "y": y_mm, "frames": mm_14},
        {"type_id": 15, "x": 58,  "y": 133,  "frames": make_en_weekdays_14(34, 14, (164, 208, 255), bg, 58, 133, "bahnschrift.ttf", 12)},
        {"type_id": 13, "x": 96,  "y": 133,  "frames": make_text_digits_14(10, 14, WHITE, bg, 96, 133, "bahnschrift.ttf", 12, axes=[600, 95], matte_override=pill_m)},
        {"type_id": 33, "x": 132, "y": 133,  "frames": make_text_digits_14(10, 14, (236, 198, 210), bg, 132, 133, "bahnschrift.ttf", 12, axes=[600, 95], matte_override=pill_m)},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 3. NEON RONIN DEPTH — Cyberpunk Hood & Katana Slicing Holographic Numerals
# ---------------------------------------------------------------------------
def build_03_neon_ronin() -> tuple[Image.Image, list[dict[str, Any]]]:
    bg = ImageOps.fit(
        Image.open(ART_DIR / "cyberpunk_ronin_depth_watchface_v2_1796408749453.jpg").convert("RGB"),
        (SCREEN_W, SCREEN_H),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.56),
    )
    # GrabCut capturing BOTH the hooded ronin AND the diagonal cyan-lit katana hilt on the left!
    arr = np.asarray(bg, dtype=np.uint8)
    # Dark silhouette pixels in y=104..280 + diagonal katana hilt region (x=42..96, y=108..185)
    fg_mask = _grabcut_depth_mask(
        bg,
        sure_fg_boxes=[(98, 120, 150, 278), (68, 190, 186, 278)],
        sure_bg_boxes=[(0, 0, 240, 96), (0, 96, 40, 220), (198, 96, 240, 220)],
        prob_fg_rect=(42, 98, 196, 280),
    )
    # Ensure the sharp thin diagonal katana hilt (darker than misty teal/amber sky in x=44..95, y=108..190) is 100% captured!
    lum = arr.mean(axis=2)
    kat_roi = np.zeros_like(fg_mask)
    kat_roi[112:192, 46:96] = lum[112:192, 46:96] < 72
    # Keep only the clean diagonal bar connected to the body
    fg_mask = ndimage.binary_fill_holes(fg_mask | kat_roi)

    # Extract Type 49 depth foreground FIRST from clean untouched bg (so colon sits BEHIND the ronin's hood!)
    dx, dy, depth_im = _make_type49_overlay(bg, fg_mask, (96, 172))

    # Tall anamorphic holographic scanline numerals spanning y=40..162 -> BOTH katana hilt & hood slice in front!
    sky_matte = sample_matte(bg, 24, 52, 192, 40)
    holo_frames = [
        _shade_hologram_scanline_glyph(
            ch, 50, 118, "bahnschrift.ttf", 104,
            core_rgb=(242, 248, 255),
            fringe_l=(36, 228, 255),
            fringe_r=(255, 128, 42),
            matte_rgb=sky_matte,
            axes=[700, 76],
        )
        for ch in DIGITS_14
    ]
    col_holo = _shade_hologram_scanline_glyph(
        ":", 16, 118, "bahnschrift.ttf", 92,
        core_rgb=(255, 178, 72),
        fringe_l=(36, 228, 255),
        fringe_r=(255, 92, 32),
        matte_rgb=sky_matte,
        axes=[700, 82],
    )
    bg = paste_colorkey(bg, col_holo, (112, 38))

    # Cyberpunk minimal telemetry strip at top (y=12)
    cyan = (96, 232, 255)
    amber = (255, 176, 86)
    top_m = sample_matte(bg, 20, 12, 200, 14)
    bg = paste_colorkey(bg, render_colorkey_text_frame("//", 12, 14, "consolab.ttf", 11, amber, top_m), (92, 14))
    bg = paste_colorkey(bg, render_colorkey_text_frame("%", 9, 14, "consolab.ttf", 11, amber, top_m), (212, 14))

    entries = [
        {"type_id": 15, "x": 18,  "y": 14, "frames": make_en_weekdays_14(32, 14, cyan, bg, 18, 14, "consolab.ttf", 12)},
        {"type_id": 13, "x": 54,  "y": 14, "frames": make_text_digits_14(10, 14, WHITE, bg, 54, 14, "consolab.ttf", 12, matte_override=top_m)},
        {"type_id": 25, "x": 108, "y": 14, "frames": make_text_digits_14(10, 14, (206, 222, 234), bg, 108, 14, "consolab.ttf", 12, matte_override=top_m)},
        {"type_id": 33, "x": 190, "y": 14, "frames": make_text_digits_14(10, 14, amber, bg, 190, 14, "consolab.ttf", 12, matte_override=top_m)},
        {"type_id": 4,  "x": 12,  "y": 40, "frames": holo_frames},
        {"type_id": 5,  "x": 128, "y": 40, "frames": holo_frames},
        {"type_id": 49, "x": dx,  "y": dy, "frames": [depth_im]},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 4. ESCHER MONOLITH 3D — Sculptural Isometric Extruded Architectural Digits
# ---------------------------------------------------------------------------
def build_04_escher_monolith() -> tuple[Image.Image, list[dict[str, Any]]]:
    S = 4
    W, H = SCREEN_W * S, SCREEN_H * S
    navy = (14, 18, 30)
    grid_c = (24, 31, 50)
    ivory = (246, 241, 228)
    verm_side = (232, 74, 48)
    verm_bot = (138, 34, 24)
    cyan_side = (36, 196, 228)
    cyan_bot = (18, 98, 128)

    bg_hi = Image.new("RGB", (W, H), navy)
    dr = ImageDraw.Draw(bg_hi)
    # 24px architectural blueprint grid so dw=96 (4*24) aligns identically for both left & right digits in Types 4/5!
    for gx in range(0, W, 24 * S):
        dr.line([(gx, 0), (gx, H)], fill=grid_c, width=1)
    for gy in range(0, H, 24 * S):
        dr.line([(0, gy), (W, gy)], fill=grid_c, width=1)
    # Subtle corner registration crosshairs
    for cx_p, cy_p in [(12, 12), (228, 12), (12, 268), (228, 268)]:
        dr.line([(cx_p - 4) * S, cy_p * S, (cx_p + 4) * S, cy_p * S], fill=(64, 78, 112), width=2)
        dr.line([cx_p * S, (cy_p - 4) * S, cx_p * S, (cy_p + 4) * S], fill=(64, 78, 112), width=2)

    bg = bg_hi.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)

    # 2x2 sculptural 3D extruded monolith digits via Types 4 & 5 (~420 KB RLE, seamless on 24px grid!)
    dw, dh = 96, 102
    x_t = 24  # left digit @ 24..120, right digit @ 120..216 (exact 24px period!)
    patch_hh = bg.crop((x_t, 32, x_t + dw, 32 + dh))
    patch_mm = bg.crop((x_t, 140, x_t + dw, 140 + dh))
    hh_digs = [_shade_escher_monolith_digit(str(d), dw, dh, ivory, verm_side, verm_bot, patch_hh) for d in range(10)]
    mm_digs = [_shade_escher_monolith_digit(str(d), dw, dh, ivory, cyan_side, cyan_bot, patch_mm) for d in range(10)]
    hh_14 = [patch_hh, patch_hh, patch_hh, *hh_digs, patch_hh]
    mm_14 = [patch_mm, patch_mm, patch_mm, *mm_digs, patch_mm]

    # Live 6-stage vermilion-to-cyan architectural battery bar (bottom-left)
    b_cols = [verm_side, verm_side, (238, 172, 64), cyan_side, cyan_side]
    bat_frames: list[Image.Image] = []
    for st in range(6):
        bf = bg.crop((24, 256, 100, 266)).copy()
        bdr = ImageDraw.Draw(bf)
        for bi in range(5):
            col = b_cols[bi] if bi < st else (34, 42, 64)
            bdr.rectangle([bi * 15, 2, bi * 15 + 11, 8], fill=col)
        bat_frames.append(bf)

    entries = [
        {"type_id": 15, "x": 24,  "y": 10,  "frames": make_en_weekdays_14(36, 14, verm_side, bg, 24, 10, "bahnschrift.ttf", 13)},
        {"type_id": 13, "x": 64,  "y": 10,  "frames": make_text_digits_14(10, 14, ivory, bg, 64, 10, "bahnschrift.ttf", 13, axes=[700, 95], matte_override=navy)},
        {"type_id": 19, "x": 190, "y": 10,  "frames": make_text_digits_14(10, 14, cyan_side, bg, 190, 10, "bahnschrift.ttf", 13, axes=[700, 95], matte_override=navy)},
        {"type_id": 4,  "x": x_t, "y": 32,  "frames": hh_14},
        {"type_id": 5,  "x": x_t, "y": 140, "frames": mm_14},
        {"type_id": 32, "x": 24,  "y": 256, "frames": bat_frames},
        {"type_id": 25, "x": 156, "y": 253, "frames": make_text_digits_14(11, 14, ivory, bg, 156, 253, "consolab.ttf", 12, matte_override=navy)},
    ]
    return bg, entries


def main() -> None:
    install_mode = "--install-selected" in sys.argv
    selected_uids = {"AI4-01", "AI4-03", "AI4-04"}

    all_specs = [
        ("AI4-01", "Obsidian Statue Depth", "Real Type 49 · Gold Leaf 3D",   build_01_obsidian_statue),
        ("AI4-02", "Liquid Chrome Fold",    "HDR 3D Mercury · Types 57-60",  build_02_liquid_chrome),
        ("AI4-03", "Neon Ronin Depth",      "Real Type 49 · Holo Scanline",  build_03_neon_ronin),
        ("AI4-04", "Escher Monolith 3D",    "Isometric Extruded · 57-60",    build_04_escher_monolith),
    ]
    specs = [s for s in all_specs if s[0] in selected_uids] if install_mode else all_specs
    target_root = (ROOT / "watchfaces" / "custom") if install_mode else OUT_DIR

    start_sn = 0x00F000D4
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
            "builder": "watchfaces/builders/build_ai_creative_v4_4.py",
            "sizeBytes": rle_sz,
        })
        print(f"[{idx + 1}/{len(specs)}] {uid} -> {title:24s} {sn:#010x}  {rle_sz / 1024:6.1f} KB")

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
        print(f"\nInstalled {len(compiled)} selected v4 watchfaces into catalog.json (total: {len(existing)})!")
        return

    (OUT_DIR / "compiled_ai_v4_4.json").write_text(json.dumps(compiled, indent=2), encoding="utf-8")

    # Crisp 1:1 4x1 showcase sheet (full 240x280 hardware render per dial!)
    cols = 4
    pad_x = 28
    cell_w = SCREEN_W + pad_x * 2
    cell_h = SCREEN_H + 66
    hdr_h = 54
    sheet = Image.new("RGB", (cols * cell_w, hdr_h + cell_h + 16), (10, 11, 15))
    dr = ImageDraw.Draw(sheet)
    f_hdr = load_font("bold", 19)
    f_title = load_font("bold", 15)
    f_sub = load_font("mono", 12)

    dr.text((pad_x, 16), "SOLIS AI CREATIVE v4  ·  REAL TYPE-49 DEPTH & SCULPTURAL 3D DIGITS (1:1 RENDER)", font=f_hdr, fill=(238, 242, 250))

    for i, item in enumerate(compiled):
        ox = i * cell_w + pad_x
        oy = hdr_h + 10
        im = Image.open(item["preview"]).convert("RGB")
        sheet.paste(im, (ox, oy))
        dr.rectangle([ox - 1, oy - 1, ox + SCREEN_W, oy + SCREEN_H], outline=(68, 74, 90), width=1)
        dr.text((ox, oy + SCREEN_H + 8), f"{i + 1}. {item['name']}", font=f_title, fill=(244, 246, 252))
        dr.text((ox, oy + SCREEN_H + 28), f"{item['subtitle']}  ·  {item['sizeBytes'] // 1024}KB", font=f_sub, fill=(116, 218, 190))

    out_jpg = OUT_DIR / "showcase_ai_v4_4.jpg"
    sheet.save(out_jpg, quality=94)
    print("\nSaved 1:1 Showcase Sheet:", out_jpg)


if __name__ == "__main__":
    main()
