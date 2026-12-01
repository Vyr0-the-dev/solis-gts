#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a battery percentage / battery icon calibration watchface."""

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
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), (6, 8, 10))
    d = ImageDraw.Draw(img)
    for y in range(SCREEN_H):
        t = y / (SCREEN_H - 1)
        d.line((0, y, SCREEN_W, y), fill=(int(8 + 10 * t), int(12 + 18 * t), int(14 + 20 * t)))
    d.rectangle((0, 0, SCREEN_W - 1, SCREEN_H - 1), outline=(120, 245, 170), width=2)
    d.text((14, 12), "BATTERY CAL", font=font(21), fill=(245, 245, 245))
    d.text((14, 38), "08 icon / 21 digits / 22 %", font=font(12), fill=(120, 245, 170))
    d.text((22, 91), "08", font=font(20), fill=(255, 225, 90))
    d.text((22, 148), "21", font=font(20), fill=(255, 225, 90))
    d.text((22, 204), "22", font=font(20), fill=(255, 225, 90))
    d.text((14, 250), "compare real battery", font=font(12), fill=(120, 245, 170))
    save(img, path)


def numeric_frames(out_dir, prefix, w=34, h=42, color=(145, 230, 255)):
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


def battery_icon_frames(out_dir):
    colors = [
        (255, 80, 80),
        (255, 150, 70),
        (255, 225, 80),
        (150, 235, 110),
        (70, 245, 155),
    ]
    paths = []
    for i, color in enumerate(colors):
        img = Image.new("RGB", (92, 28), (0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rectangle((2, 6, 78, 24), outline=(230, 240, 245), width=2)
        d.rectangle((80, 11, 88, 19), fill=(230, 240, 245))
        fill_w = int(72 * (i + 1) / 5)
        d.rectangle((6, 10, 6 + fill_w, 20), fill=color)
        d.text((34, 5), str(i), font=font(15), fill=(0, 0, 0))
        p = out_dir / f"battery_{i:02d}.png"
        save(img, p)
        paths.append(f"assets/{p.name}")
    return paths


def make_percent(path):
    img = Image.new("RGB", (28, 42), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, 1), "%", font=font(30), fill=(255, 230, 120))
    save(img, path)


def main():
    out_dir = Path("test_output/battery_percentage")
    assets = out_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)

    make_bg(assets / "bg.png")
    digits = numeric_frames(assets, "battery_percent")
    icons = battery_icon_frames(assets)
    make_percent(assets / "percent.png")

    cfg = {
        "width": SCREEN_W,
        "height": SCREEN_H,
        "screen_type": 0,
        "has_bg": 1,
        "is_valid": 255,
        "sn_no": "00000000",
        "header_tail": "00ffffffff",
        "entries": [
            {"type": 0x0008, "pos_x": 72, "pos_y": 90, "width": 92, "height": 28, "animation_time": 0, "frames": icons},
            {"type": 0x0011, "pos_x": 0, "pos_y": 0, "width": SCREEN_W, "height": SCREEN_H, "animation_time": 0, "frames": ["assets/bg.png"]},
            {"type": 0x0021, "pos_x": 74, "pos_y": 140, "width": 34, "height": 42, "animation_time": 0, "frames": digits},
            {"type": 0x0022, "pos_x": 150, "pos_y": 140, "width": 28, "height": 42, "animation_time": 0, "frames": ["assets/percent.png"]},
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

    dest = Path("watchfaces/fwtest_battery_percent_21_22.bin")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(bin_path, dest)
    print(f"{dest}: {dest.stat().st_size} bytes ({dest.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
