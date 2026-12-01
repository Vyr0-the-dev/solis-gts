#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build one-watchface-per-metric isolation tests."""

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


def make_bg(path, type_label, hint):
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), (5, 7, 11))
    d = ImageDraw.Draw(img)
    for y in range(SCREEN_H):
        t = y / (SCREEN_H - 1)
        d.line((0, y, SCREEN_W, y), fill=(int(8 + 18 * t), int(10 + 18 * t), int(16 + 32 * t)))
    d.rectangle((0, 0, SCREEN_W - 1, SCREEN_H - 1), outline=(255, 220, 80), width=2)
    d.text((16, 14), f"TYPE {type_label}", font=font(28), fill=(255, 230, 80))
    d.text((16, 48), hint, font=font(15), fill=(170, 190, 205))
    d.text((16, 92), "LIVE VALUE", font=font(15), fill=(120, 230, 255))
    d.line((16, 175, 220, 175), fill=(70, 100, 110), width=1)
    d.text((16, 250), "single entry isolation", font=font(12), fill=(120, 230, 255))
    save(img, path)


def numeric_frames(out_dir, prefix, w=34, h=42, color=(150, 235, 255)):
    chars = ["-", ".", "/"] + list("0123456789") + [":"]
    paths = []
    fnt = font(38)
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


def build_one(root, type_id, type_label, hint):
    out_dir = root / f"type_{type_label.lower()}"
    assets = out_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    make_bg(assets / "bg.png", type_label, hint)
    digits = numeric_frames(assets, f"metric_{type_label.lower()}")

    cfg = {
        "width": SCREEN_W,
        "height": SCREEN_H,
        "screen_type": 0,
        "has_bg": 1,
        "is_valid": 255,
        "sn_no": "00000000",
        "header_tail": "00ffffffff",
        "entries": [
            {"type": type_id, "pos_x": 34, "pos_y": 118, "width": 34, "height": 42, "animation_time": 0, "frames": digits},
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

    dest = Path(f"watchfaces/fwtest_metric_{type_label.lower()}_only.bin")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(bin_path, dest)
    return dest


def main():
    root = Path("test_output/metric_isolation")
    tests = [
        (0x0013, "13", "candidate: steps"),
        (0x0015, "15", "candidate: temperature"),
        (0x0019, "19", "candidate: heart rate"),
        (0x001E, "1E", "candidate: calories"),
    ]
    for type_id, label, hint in tests:
        path = build_one(root, type_id, label, hint)
        print(f"{path}: {path.stat().st_size} bytes ({path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
