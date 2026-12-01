#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a labeled metric-entry calibration watchface."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


SCREEN_W = 240
SCREEN_H = 280


def font(size):
    for candidate in ("C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/arial.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    return ImageFont.load_default()


def save(img, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG", optimize=True)


def make_bg(path):
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), (5, 6, 10))
    d = ImageDraw.Draw(img)
    for y in range(SCREEN_H):
        t = y / (SCREEN_H - 1)
        d.line((0, y, SCREEN_W, y), fill=(int(6 + 14 * t), int(8 + 20 * t), int(16 + 36 * t)))

    d.rectangle((0, 0, SCREEN_W - 1, SCREEN_H - 1), outline=(90, 220, 255), width=2)
    d.text((12, 10), "METRIC CAL", font=font(19), fill=(245, 245, 245))
    d.text((12, 34), "TYPE -> LIVE VALUE", font=font(12), fill=(90, 220, 255))

    rows = [
        ("13", "steps?", 62),
        ("15", "temp?", 102),
        ("19", "hr?", 142),
        ("1E", "cal?", 182),
    ]
    for type_label, hint, y in rows:
        d.text((12, y + 2), type_label, font=font(22), fill=(255, 230, 80))
        d.text((45, y + 7), hint, font=font(12), fill=(170, 185, 195))
        d.line((92, y + 28, 214, y + 28), fill=(50, 76, 88), width=1)

    d.text((12, 250), "watch live changes", font=font(12), fill=(90, 220, 255))
    save(img, path)


def numeric_frames(out_dir, prefix, w=24, h=28, color=(150, 235, 255)):
    chars = ["-", ".", "/"] + list("0123456789") + [":"]
    paths = []
    fnt = font(24)
    for i, ch in enumerate(chars):
        img = Image.new("RGB", (w, h), (0, 0, 0))
        d = ImageDraw.Draw(img)
        box = d.textbbox((0, 0), ch, font=fnt)
        x = (w - (box[2] - box[0])) // 2 - box[0]
        y = (h - (box[3] - box[1])) // 2 - box[1]
        d.text((x, y), ch, font=fnt, fill=color)
        p = out_dir / f"{prefix}_{i:02d}.png"
        save(img, p)
        paths.append(f"assets/{p.name}")
    return paths


def main():
    out_dir = Path("test_output/metric_calibration")
    assets = out_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)

    make_bg(assets / "bg.png")
    digits = numeric_frames(assets, "metric")

    cfg = {
        "width": SCREEN_W,
        "height": SCREEN_H,
        "screen_type": 0,
        "has_bg": 1,
        "is_valid": 255,
        "sn_no": "00000000",
        "header_tail": "00ffffffff",
        "entries": [
            {"type": 0x0013, "pos_x": 96, "pos_y": 62, "width": 24, "height": 28, "animation_time": 0, "frames": digits},
            {"type": 0x0015, "pos_x": 96, "pos_y": 102, "width": 24, "height": 28, "animation_time": 0, "frames": digits},
            {"type": 0x0019, "pos_x": 96, "pos_y": 142, "width": 24, "height": 28, "animation_time": 0, "frames": digits},
            {"type": 0x001E, "pos_x": 96, "pos_y": 182, "width": 24, "height": 28, "animation_time": 0, "frames": digits},
            {"type": 0x0011, "pos_x": 0, "pos_y": 0, "width": SCREEN_W, "height": SCREEN_H, "animation_time": 0, "frames": ["assets/bg.png"]},
        ],
    }

    json_path = out_dir / "watchface.json"
    bin_path = out_dir / "watchface.bin"
    json_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(Path(__file__).parent / "compile_anim_watchface.py"), str(json_path), str(bin_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())

    dest = Path("watchfaces/fwtest_metrics_labeled.bin")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(bin_path, dest)
    print(f"{dest}: {dest.stat().st_size} bytes ({dest.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
