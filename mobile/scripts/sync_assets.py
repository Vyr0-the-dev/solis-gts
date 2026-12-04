#!/usr/bin/env python3
"""Sync bundled Operation GTS custom watchfaces and generate MONOLITH launcher icons."""

from __future__ import annotations

import json
import shutil
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
MOBILE = ROOT / "mobile"
SRC_CUSTOM = ROOT / "watchfaces" / "custom"
DST_ASSETS = MOBILE / "assets" / "watchfaces"
RES_DIR = MOBILE / "android" / "app" / "src" / "main" / "res"


def _detect_bin_animated(bin_path: Path) -> bool:
    data = bin_path.read_bytes()
    off = 24
    while off + 24 <= len(data):
        tid = struct.unpack_from("<H", data, off)[0]
        if tid == 0:
            break
        anim_cnt = data[off + 16]
        if tid in (17, 24) and anim_cnt > 1:
            return True
        off += 24
    return False


def sync_watchfaces() -> None:
    DST_ASSETS.mkdir(parents=True, exist_ok=True)
    catalog = json.loads((SRC_CUSTOM / "catalog.json").read_text(encoding="utf-8"))
    mobile_entries: list[dict[str, object]] = []
    total_bytes = 0

    for idx, item in enumerate(catalog["watchfaces"]):
        slug = f"wf_{idx + 1:02d}_{item['name'].lower().replace(' ', '_').replace('-', '_')}"
        src_bin = SRC_CUSTOM / item["file"]
        src_prev = SRC_CUSTOM / item["preview"]
        dst_bin_name = f"{slug}.bin"
        dst_prev_name = f"{slug}.png"
        shutil.copy2(src_bin, DST_ASSETS / dst_bin_name)
        shutil.copy2(src_prev, DST_ASSETS / dst_prev_name)
        size_bytes = src_bin.stat().st_size
        total_bytes += size_bytes
        mobile_entries.append(
            {
                "id": slug,
                "snNo": item["snNo"],
                "snNoHex": item["snNoHex"],
                "name": item["name"],
                "binAsset": f"assets/watchfaces/{dst_bin_name}",
                "previewAsset": f"assets/watchfaces/{dst_prev_name}",
                "sizeBytes": size_bytes,
                "compressionMode": catalog.get("compressionMode", 2),
                "isAnimated": _detect_bin_animated(src_bin),
            }
        )

    mobile_catalog = {
        "schemaVersion": 1,
        "device": catalog["device"],
        "firmware": catalog["firmware"],
        "watchfaces": mobile_entries,
    }
    (DST_ASSETS / "catalog.json").write_text(
        json.dumps(mobile_catalog, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Synced {len(mobile_entries)} watchfaces ({total_bytes / 1024:.1f} KiB)")


def render_monolith_icon(size: int, adaptive_foreground: bool = False) -> Image.Image:
    ss = size * 4
    img = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))

    if not adaptive_foreground:
        bg_img = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
        bg_draw = ImageDraw.Draw(bg_img)
        for y in range(ss):
            t = y / max(ss - 1, 1)
            c_r = int(42 - 18 * t)
            c_g = int(45 - 20 * t)
            c_b = int(52 - 22 * t)
            bg_draw.line([(0, y), (ss, y)], fill=(c_r, c_g, c_b, 255))

        mask = Image.new("L", (ss, ss), 0)
        m_draw = ImageDraw.Draw(mask)
        pad = int(ss * 0.04)
        rad = int(ss * 0.22)
        m_draw.rounded_rectangle([pad, pad, ss - pad, ss - pad], radius=rad, fill=255)
        img.paste(bg_img, (0, 0), mask)
        rim_draw = ImageDraw.Draw(img)
        rim_draw.rounded_rectangle(
            [pad, pad, ss - pad, ss - pad],
            radius=rad,
            outline=(255, 255, 255, 44),
            width=max(2, ss // 128),
        )

    # Adaptive icons have a 66/108 safe zone; keep the 5x5 dot grid crisp inside it
    margin = ss * (0.295 if adaptive_foreground else 0.21)
    grid_span = ss - 2 * margin
    step = grid_span / 4.0
    dot_r = step * 0.31

    # Glowing vermilion LED bloom on top-right dot (row=0, col=4)
    glow = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow)
    rx = margin + 4 * step
    ry = margin + 0 * step
    g_r = dot_r * 2.5
    g_draw.ellipse([rx - g_r, ry - g_r, rx + g_r, ry + g_r], fill=(255, 59, 31, 195))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=dot_r * 1.15))
    if not adaptive_foreground:
        # Clip LED bloom strictly inside the squircle silhouette
        glow.putalpha(Image.composite(glow.split()[3], Image.new("L", (ss, ss), 0), mask))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img)

    for row in range(5):
        for col in range(5):
            cx = margin + col * step
            cy = margin + row * step
            fill = (255, 59, 31, 255) if (row == 0 and col == 4) else (244, 246, 250, 248)
            draw.ellipse([cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r], fill=fill)

    core_r = dot_r * 0.40
    draw.ellipse([rx - core_r, ry - core_r, rx + core_r, ry + core_r], fill=(255, 175, 145, 215))
    return img.resize((size, size), Image.Resampling.LANCZOS)


def generate_icons() -> None:
    densities = {
        "mipmap-mdpi": (48, 108),
        "mipmap-hdpi": (72, 162),
        "mipmap-xhdpi": (96, 216),
        "mipmap-xxhdpi": (144, 324),
        "mipmap-xxxhdpi": (192, 432),
    }
    for folder, (legacy_px, adaptive_px) in densities.items():
        out_dir = RES_DIR / folder
        out_dir.mkdir(parents=True, exist_ok=True)
        render_monolith_icon(legacy_px, adaptive_foreground=False).save(out_dir / "ic_launcher.png")
        render_monolith_icon(adaptive_px, adaptive_foreground=True).save(
            out_dir / "ic_launcher_foreground.png"
        )

    brand_dir = MOBILE / "assets" / "branding"
    brand_dir.mkdir(parents=True, exist_ok=True)
    render_monolith_icon(512, adaptive_foreground=False).save(brand_dir / "solis_icon.png")
    print("Generated MONOLITH 5x5 dot-matrix icons across all mipmap densities")


if __name__ == "__main__":
    sync_watchfaces()
    generate_icons()
