#!/usr/bin/env python3
"""SOLIS AI Curated v3 — 4 Original Industrial, Horological & Swiss Modernist Watchfaces.

Tailored strictly to feaz's verified taste (physical materiality, Dieter Rams industrial hardware,
haute horology macro craftsmanship, and museum-grade Swiss/Vignelli graphic grids):
  1. Braun DN 40 Desk       — 1976 Dieter Rams pebble-textured dark charcoal faceplate + live OLED HUD
  2. Sinn 556 Flieger       — Matte bead-blasted German cockpit dial + luminous syringe hands + crimson seconds
  3. Shirakaba Birch Dress  — White-birch macro guilloche + Zaratsu silver Dauphine hands + thermally-blued seconds
  4. Vignelli Subway 72     — Massimo Vignelli 1972 Swiss transit poster grid + asymmetric typography + transit bullets

Stages real QCY Watch GTS RLE .bin files under `research/ai_curated_v3/` and renders a crisp 1:1
2x2 showcase sheet (`showcase_ai_v3_4.jpg`) for review before optional `--install-selected` integration.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(r"C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS")
BUILDERS = ROOT / "watchfaces" / "builders"
sys.path.insert(0, str(BUILDERS))

from build_ai_curated_v2_8 import (
    _make_dauphine_hand,
    _make_needle_second_hand,
    _win_font,
    make_text_digits_14,
)
from build_batch_v2_62 import (
    BLACK,
    CX,
    CY,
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
OUT_DIR = ROOT / "research" / "ai_curated_v3"
OUT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. BRAUN DN 40 DESK — 1976 Dieter Rams Industrial Hardware + Live OLED
# ---------------------------------------------------------------------------
def build_01_braun_dn40() -> tuple[Image.Image, list[dict[str, Any]]]:
    bg = ImageOps.fit(
        Image.open(ART_DIR / "braun_dn40_faceplate_v2_1796407876006.jpg").convert("RGB"),
        (SCREEN_W, SCREEN_H),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.42),
    )
    # Clean deep pitch-black interior inside the stepped bezel (x=25..211, y=42..176)
    oled_bg = (5, 6, 7)
    dr = ImageDraw.Draw(bg)
    dr.rectangle([25, 42, 211, 176], fill=oled_bg)
    # Minimal Dieter Rams hairline grid lines inside display
    dr.line([(33, 70), (203, 70)], fill=(28, 30, 34), width=1)
    dr.line([(33, 144), (203, 144)], fill=(28, 30, 34), width=1)

    braun_ivory = (242, 240, 232)
    braun_yellow = (250, 204, 24)
    braun_olive = (138, 166, 98)
    braun_ochre = (224, 168, 56)

    # Crisp Braun signal-yellow colon + subtle status dots matching physical buttons below
    bg = paste_colorkey(bg, render_colorkey_text_frame(":", 10, 52, "bahnschrift.ttf", 44, braun_yellow, oled_bg, axes=[600, 95]), (94, 80))
    dr = ImageDraw.Draw(bg)
    dr.ellipse([36, 156, 42, 162], fill=braun_olive)   # matches olive button
    dr.ellipse([130, 156, 136, 162], fill=braun_ochre) # matches ochre button

    # Live 6-stage Braun olive -> ochre -> yellow mechanical LED battery bar (top-right inside display)
    b_cols = [braun_olive, braun_olive, braun_ochre, braun_ochre, braun_yellow]
    bat_frames: list[Image.Image] = []
    for st in range(6):
        bf = Image.new("RGB", (54, 12), oled_bg)
        bdr = ImageDraw.Draw(bf)
        for bi in range(5):
            col = b_cols[bi] if bi < st else (28, 30, 34)
            bdr.rectangle([bi * 11 + 1, 2, bi * 11 + 8, 10], fill=col)
        bat_frames.append(bf)

    entries = [
        {"type_id": 15, "x": 34,  "y": 49,  "frames": make_en_weekdays_14(36, 15, braun_olive, bg, 34, 49, "bahnschrift.ttf", 14)},
        {"type_id": 13, "x": 74,  "y": 49,  "frames": make_text_digits_14(11, 15, braun_ivory, bg, 74, 49, "bahnschrift.ttf", 14, axes=[600, 95], matte_override=oled_bg)},
        {"type_id": 32, "x": 148, "y": 50,  "frames": bat_frames},
        {"type_id": 4,  "x": 34,  "y": 78,  "frames": make_text_digits_14(29, 54, braun_ivory, bg, 34, 78, "bahnschrift.ttf", 50, axes=[600, 90], matte_override=oled_bg)},
        {"type_id": 5,  "x": 106, "y": 78,  "frames": make_text_digits_14(29, 54, braun_ivory, bg, 106, 78, "bahnschrift.ttf", 50, axes=[600, 90], matte_override=oled_bg)},
        {"type_id": 6,  "x": 169, "y": 102, "frames": make_text_digits_14(16, 28, braun_yellow, bg, 169, 102, "bahnschrift.ttf", 25, axes=[600, 90], matte_override=oled_bg)},
        {"type_id": 19, "x": 47,  "y": 151, "frames": make_text_digits_14(11, 16, braun_ivory, bg, 47, 151, "bahnschrift.ttf", 15, axes=[600, 95], matte_override=oled_bg)},
        {"type_id": 25, "x": 141, "y": 151, "frames": make_text_digits_14(11, 16, braun_ivory, bg, 141, 151, "bahnschrift.ttf", 15, axes=[600, 95], matte_override=oled_bg)},
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 2. SINN 556 FLIEGER — German Cockpit Instrument Dial + Luminous Syringe Hands
# ---------------------------------------------------------------------------
def _make_flieger_hand(length_up: int, tail_down: int, half_w: int) -> tuple[Image.Image, int]:
    """4x supersampled Sinn/IWC matte-steel framed Super-LumiNova cream pilot sword hand."""
    S = 4
    w = max(16, half_w * 2 + 8)
    h = length_up + tail_down + 8
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    cx = (w * S) // 2
    py = (length_up + 4) * S
    tip_y = 4 * S
    shoulder_y = int((length_up * 0.20 + 4) * S)
    tail_y = (length_up + tail_down + 4) * S
    hw = half_w * S
    tw = max(2 * S, int(half_w * 0.45 * S))

    # Brushed gunmetal steel outer casing
    body = [
        (cx, tip_y),
        (cx + hw, shoulder_y),
        (cx + hw, py),
        (cx + tw, tail_y),
        (cx - tw, tail_y),
        (cx - hw, py),
        (cx - hw, shoulder_y),
    ]
    dr.polygon(body, fill=(36, 40, 46, 255), outline=(146, 152, 162, 255))
    # Luminous Super-LumiNova cream infill inside the upper blade
    pad = max(2 * S, int(hw * 0.28))
    lume = [
        (cx, tip_y + int(6 * S)),
        (cx + hw - pad, shoulder_y + 2 * S),
        (cx + hw - pad, py - 6 * S),
        (cx - hw + pad, py - 6 * S),
        (cx - hw + pad, shoulder_y + 2 * S),
    ]
    dr.polygon(lume, fill=(242, 238, 214, 255))
    # Matte black center pinion hub
    r_hub = max(5 * S, int(hw * 0.95))
    dr.ellipse([cx - r_hub, py - r_hub, cx + r_hub, py + r_hub], fill=(24, 26, 30, 255), outline=(146, 152, 162, 255), width=3)
    return im.resize((w, h), Image.Resampling.LANCZOS), length_up + 4


def build_02_sinn_flieger() -> tuple[Image.Image, list[dict[str, Any]]]:
    bg = ImageOps.fit(
        Image.open(ART_DIR / "german_instrument_watch_dial_3x4_v3_1796407911977.jpg").convert("RGB"),
        (SCREEN_W, SCREEN_H),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    )
    # Clean matte-black interior inside the recessed 6 o'clock date aperture (x=107..132, y=224..247)
    date_bg = (14, 16, 19)
    ImageDraw.Draw(bg).rectangle([107, 224, 132, 247], fill=date_bg)

    # Crisp German cockpit dial signature below 12 o'clock triangle
    bg = paste_colorkey(
        bg,
        render_colorkey_text_frame("FLIEGER · 556", 74, 12, "bahnschrift.ttf", 9, (186, 190, 198), sample_matte(bg, 83, 66, 74, 12), axes=[600, 95]),
        (83, 66),
    )

    hr_im, hr_piv = _make_flieger_hand(64, 16, 6)
    mn_im, mn_piv = _make_flieger_hand(94, 18, 5)
    sc_im, sc_piv = _make_needle_second_hand(104, 24, (226, 44, 38))  # high-vis instrument crimson!
    m_center = sample_matte(bg, CX - 16, CY - 16, 32, 32)

    entries = [
        {"type_id": 13, "x": 110, "y": 227, "frames": make_text_digits_14(10, 16, (242, 238, 216), bg, 110, 227, "bahnschrift.ttf", 14, axes=[600, 92], matte_override=date_bg)},
        make_hand_entry(1, hr_im, 1.0, 1.0, pivot_y_src=hr_piv, matte=m_center),
        make_hand_entry(2, mn_im, 1.0, 1.0, pivot_y_src=mn_piv, matte=m_center),
        make_hand_entry(3, sc_im, 1.0, 1.0, pivot_y_src=sc_piv, matte=m_center),
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 3. SHIRAKABA BIRCH DRESS — White Birch Macro + Zaratsu Hands + Blued Steel
# ---------------------------------------------------------------------------
def build_03_shirakaba_birch() -> tuple[Image.Image, list[dict[str, Any]]]:
    bg = ImageOps.fit(
        Image.open(ART_DIR / "white_birch_luxury_watch_dial_macro_1796407850366.jpg").convert("RGB"),
        (SCREEN_W, SCREEN_H),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    )
    # Clean charcoal-slate interior inside the polished silver 6 o'clock date aperture (x=104..138, y=206..240)
    date_bg = (26, 28, 32)
    ImageDraw.Draw(bg).rectangle([104, 206, 138, 240], fill=date_bg)

    # Crisp dark-graphite "SHIRAKABA" horological signature beneath 12 o'clock double baton
    bg = paste_colorkey(
        bg,
        render_colorkey_text_frame("SHIRAKABA", 64, 12, "georgiab.ttf", 9, (46, 50, 58), sample_matte(bg, 88, 66, 64, 12)),
        (88, 66),
    )

    # High-contrast Zaratsu mirror-silver & dark-rhodium faceted Dauphine hands (crystal legible over light birch!)
    hr_im, hr_piv = _make_dauphine_hand(66, 16, 7, (238, 242, 248), (64, 70, 82), tip_col=(255, 255, 255))
    mn_im, mn_piv = _make_dauphine_hand(96, 18, 6, (244, 248, 252), (56, 62, 74), tip_col=(255, 255, 255))
    # Thermally-blued cobalt-steel Grand Seiko needle second hand!
    sc_im, sc_piv = _make_needle_second_hand(104, 24, (24, 76, 212))
    m_center = sample_matte(bg, CX - 16, CY - 16, 32, 32)

    entries = [
        {"type_id": 13, "x": 109, "y": 213, "frames": make_text_digits_14(12, 20, (246, 248, 252), bg, 109, 213, "bahnschrift.ttf", 18, axes=[600, 92], matte_override=date_bg)},
        make_hand_entry(1, hr_im, 1.0, 1.0, pivot_y_src=hr_piv, matte=m_center),
        make_hand_entry(2, mn_im, 1.0, 1.0, pivot_y_src=mn_piv, matte=m_center),
        make_hand_entry(3, sc_im, 1.0, 1.0, pivot_y_src=sc_piv, matte=m_center),
    ]
    return bg, entries


# ---------------------------------------------------------------------------
# 4. VIGNELLI SUBWAY 72 — Massimo Vignelli Swiss Transit Poster Typography
# ---------------------------------------------------------------------------
def build_04_vignelli_72() -> tuple[Image.Image, list[dict[str, Any]]]:
    S = 4
    W, H = SCREEN_W * S, SCREEN_H * S
    paper = (244, 242, 236)
    jet = (18, 20, 24)
    cobalt = (24, 92, 198)
    vermilion = (224, 48, 36)
    signal_y = (242, 188, 20)
    emerald = (22, 146, 86)

    # Subtle matte archival poster grain
    rng = np.random.default_rng(72)
    arr = np.full((H, W, 3), paper, dtype=np.float32) + rng.normal(0, 1.2, (H, W, 3))
    bg_hi = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(bg_hi)

    # Iconic Vignelli jet-black top header band (y=0..42)
    dr.rectangle([0, 0, W, 42 * S], fill=jet)
    dr.line([0, 42 * S, W, 42 * S], fill=jet, width=2 * S)
    f_hdr = _win_font("bahnschrift.ttf", 12 * S, axes=[700, 95])
    dr.text((16 * S, 14 * S), "SOLIS · 72", font=f_hdr, fill=paper)

    # Iconic NYC Transit / Vignelli colored circular route bullets at top-right!
    bullets = [(142, cobalt, "A"), (166, vermilion, "1"), (190, signal_y, "N"), (214, emerald, "4")]
    f_bul = _win_font("bahnschrift.ttf", 11 * S, axes=[700, 95])
    for bx, bcol, lbl in bullets:
        dr.ellipse([(bx - 9) * S, 12 * S, (bx + 9) * S, 30 * S], fill=bcol)
        t_col = jet if bcol == signal_y else WHITE
        bb = dr.textbbox((0, 0), lbl, font=f_bul)
        tw_c, th_c = bb[2] - bb[0], bb[3] - bb[1]
        dr.text((bx * S - tw_c // 2 - bb[0], 21 * S - th_c // 2 - bb[1]), lbl, font=f_bul, fill=t_col)

    # Crisp Vignelli architectural horizontal & vertical grid dividers
    dr.line([14 * S, 130 * S, 226 * S, 130 * S], fill=jet, width=3 * S)
    dr.line([14 * S, 218 * S, 226 * S, 218 * S], fill=jet, width=3 * S)
    dr.line([108 * S, 218 * S, 108 * S, 270 * S], fill=jet, width=2 * S)
    # Subway trunk vertical color stripes on right of HH and left of MM
    dr.rectangle([168 * S, 52 * S, 180 * S, 120 * S], fill=cobalt)
    dr.rectangle([186 * S, 52 * S, 198 * S, 120 * S], fill=vermilion)
    dr.rectangle([204 * S, 52 * S, 216 * S, 120 * S], fill=signal_y)
    # Left transit route circle next to MM
    dr.ellipse([18 * S, 144 * S, 76 * S, 202 * S], fill=jet)
    f_big_b = _win_font("bahnschrift.ttf", 34 * S, axes=[700, 95])
    bb = dr.textbbox((0, 0), "G", font=f_big_b)
    dr.text((47 * S - (bb[2] - bb[0]) // 2 - bb[0], 173 * S - (bb[3] - bb[1]) // 2 - bb[1]), "G", font=f_big_b, fill=paper)

    # Bottom Vignelli timetable micro bullets (vermilion BPM, cobalt STEPS)
    dr.ellipse([118 * S, 228 * S, 128 * S, 238 * S], fill=vermilion)
    dr.ellipse([118 * S, 249 * S, 128 * S, 259 * S], fill=cobalt)

    bg = bg_hi.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    bg = paste_colorkey(bg, render_colorkey_text_frame("/", 8, 16, "bahnschrift.ttf", 14, vermilion, paper, axes=[700, 95]), (50, 247))

    # Live 6-stage Vignelli transit-line color battery bar (bottom-left above/under date)
    t_cols = [vermilion, vermilion, signal_y, cobalt, emerald]
    bat_frames: list[Image.Image] = []
    for st in range(6):
        bf = Image.new("RGB", (82, 8), paper)
        bdr = ImageDraw.Draw(bf)
        for bi in range(5):
            col = t_cols[bi] if bi < st else (214, 212, 204)
            bdr.rectangle([bi * 17, 1, bi * 17 + 13, 7], fill=col)
        bat_frames.append(bf)

    entries = [
        # Monumental Vignelli Helvetica/Bahnschrift stacked HH & MM
        {"type_id": 4,  "x": 16,  "y": 48,  "frames": make_text_digits_14(52, 78, jet, bg, 16, 48, "bahnschrift.ttf", 74, axes=[700, 88], matte_override=paper)},
        {"type_id": 5,  "x": 96,  "y": 135, "frames": make_text_digits_14(54, 80, jet, bg, 96, 135, "bahnschrift.ttf", 76, axes=[700, 88], matte_override=paper)},
        # Bottom-left timetable date + transit battery bar
        {"type_id": 15, "x": 16,  "y": 225, "frames": make_en_weekdays_14(42, 16, jet, bg, 16, 225, "bahnschrift.ttf", 15)},
        {"type_id": 13, "x": 16,  "y": 247, "frames": make_text_digits_14(13, 17, jet, bg, 16, 247, "bahnschrift.ttf", 16, axes=[700, 95], matte_override=paper)},
        {"type_id": 11, "x": 60,  "y": 247, "frames": make_text_digits_14(13, 17, jet, bg, 60, 247, "bahnschrift.ttf", 16, axes=[700, 95], matte_override=paper)},
        {"type_id": 32, "x": 16,  "y": 267, "frames": bat_frames},
        # Bottom-right BPM & Steps next to transit bullets
        {"type_id": 19, "x": 136, "y": 225, "frames": make_text_digits_14(12, 16, jet, bg, 136, 225, "bahnschrift.ttf", 15, axes=[700, 95], matte_override=paper)},
        {"type_id": 25, "x": 136, "y": 246, "frames": make_text_digits_14(12, 16, jet, bg, 136, 246, "bahnschrift.ttf", 15, axes=[700, 95], matte_override=paper)},
    ]
    return bg, entries


def main() -> None:
    specs = [
        ("AI3-01", "Braun DN 40 Desk",      "Dieter Rams · Live OLED",      build_01_braun_dn40),
        ("AI3-02", "Sinn 556 Flieger",      "Cockpit · Luminous Syringe",   build_02_sinn_flieger),
        ("AI3-03", "Shirakaba Birch Dress", "Horology · Blued Steel Sec",   build_03_shirakaba_birch),
        ("AI3-04", "Vignelli Subway 72",    "Swiss Transit · Poster Grid",  build_04_vignelli_72),
    ]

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

        face_dir = OUT_DIR / title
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
            "file": str(bin_path),
            "preview": str(prev_path),
            "sizeBytes": rle_sz,
        })
        print(f"[{idx + 1}/4] {uid} -> {title:24s} {sn:#010x}  {rle_sz / 1024:6.1f} KB")

    (OUT_DIR / "compiled_ai_v3_4.json").write_text(json.dumps(compiled, indent=2), encoding="utf-8")

    # Crisp 1:1 4x1 showcase sheet (full 240x280 hardware render per dial!)
    cols, rows = 4, 1
    pad_x = 28
    cell_w = SCREEN_W + pad_x * 2
    cell_h = SCREEN_H + 66
    hdr_h = 54
    sheet = Image.new("RGB", (cols * cell_w, hdr_h + rows * cell_h + 16), (12, 13, 17))
    dr = ImageDraw.Draw(sheet)
    f_hdr = load_font("bold", 19)
    f_title = load_font("bold", 15)
    f_sub = load_font("mono", 12)

    dr.text((pad_x, 16), "SOLIS AI CURATED v3  ·  INDUSTRIAL · HOROLOGY · SWISS DESIGN (1:1 HARDWARE RENDER)", font=f_hdr, fill=(238, 242, 250))

    for i, item in enumerate(compiled):
        ox = i * cell_w + pad_x
        oy = hdr_h + 10
        im = Image.open(item["preview"]).convert("RGB")
        sheet.paste(im, (ox, oy))
        dr.rectangle([ox - 1, oy - 1, ox + SCREEN_W, oy + SCREEN_H], outline=(68, 74, 90), width=1)
        dr.text((ox, oy + SCREEN_H + 8), f"{i + 1}. {item['name']}", font=f_title, fill=(244, 246, 252))
        dr.text((ox, oy + SCREEN_H + 28), f"{item['subtitle']}  ·  {item['sizeBytes'] // 1024}KB", font=f_sub, fill=(116, 218, 190))

    out_jpg = OUT_DIR / "showcase_ai_v3_4.jpg"
    sheet.save(out_jpg, quality=94)
    print("\nSaved 1:1 Showcase Sheet:", out_jpg)


if __name__ == "__main__":
    main()
