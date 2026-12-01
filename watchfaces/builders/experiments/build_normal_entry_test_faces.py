#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build normal-entry watchface tests for QCY Watch GTS firmware validation."""

import json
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
    return str(path)


def bg(path, title, accent=(80, 220, 255)):
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), (3, 5, 8))
    d = ImageDraw.Draw(img)
    for y in range(SCREEN_H):
        t = y / (SCREEN_H - 1)
        d.line((0, y, SCREEN_W, y), fill=(int(4 + 12 * t), int(8 + 18 * t), int(18 + 40 * t)))
    d.rectangle((0, 0, SCREEN_W - 1, SCREEN_H - 1), outline=accent, width=2)
    d.text((14, 12), title, font=font(17), fill=(240, 240, 240))
    d.text((14, 250), "NORMAL ENTRY TEST", font=font(13), fill=accent)
    save(img, path)


def hand_asset(path, w, h, color, label):
    img = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = w // 2, h // 2
    d.line((cx, cy, cx, 4), fill=color, width=4)
    d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=(255, 255, 255))
    d.text((2, h - 16), label, font=font(10), fill=color)
    save(img, path)


def numeric_frames(out_dir, prefix, w=26, h=36, color=(255, 230, 80)):
    out_dir.mkdir(parents=True, exist_ok=True)
    chars = ["-", ".", "/"] + list("0123456789") + [":"]
    paths = []
    fnt = font(28)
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


def weekday_frames(out_dir):
    labels = ["CN1", "CN2", "CN3", "CN4", "CN5", "CN6", "CN7", "MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
    paths = []
    for i, label in enumerate(labels):
        img = Image.new("RGB", (54, 22), (0, 0, 0))
        d = ImageDraw.Draw(img)
        d.text((2, 3), label, font=font(14), fill=(120, 255, 160))
        p = out_dir / f"weekday_{i:02d}.png"
        save(img, p)
        paths.append(f"assets/{p.name}")
    return paths


def ampm_frames(out_dir):
    labels = ["CNAM", "CNPM", "AM", "PM"]
    paths = []
    for i, label in enumerate(labels):
        img = Image.new("RGB", (42, 22), (0, 0, 0))
        d = ImageDraw.Draw(img)
        d.text((2, 3), label, font=font(13), fill=(255, 160, 120))
        p = out_dir / f"ampm_{i:02d}.png"
        save(img, p)
        paths.append(f"assets/{p.name}")
    return paths


def metric_frames(out_dir, prefix, w=42, h=24, color=(180, 220, 255)):
    return numeric_frames(out_dir, prefix, w=w, h=h, color=color)


def write_face(out_dir, title, entries):
    assets = out_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    bg(assets / "bg.png", title)
    cfg = {
        "width": SCREEN_W,
        "height": SCREEN_H,
        "screen_type": 0,
        "has_bg": 1,
        "is_valid": 255,
        "sn_no": "00000000",
        "header_tail": "00ffffffff",
        "entries": entries + [
            {
                "type": 0x0011,
                "pos_x": 0,
                "pos_y": 0,
                "width": SCREEN_W,
                "height": SCREEN_H,
                "animation_time": 0,
                "frames": ["assets/bg.png"],
            }
        ],
    }
    j = out_dir / "watchface.json"
    j.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    b = out_dir / "watchface.bin"
    result = subprocess.run(
        [sys.executable, str(Path(__file__).parent / "compile_anim_watchface.py"), str(j), str(b)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return b


def main():
    root = Path("test_output/normal_entry_tests")
    root.mkdir(parents=True, exist_ok=True)
    built = []

    # 1. Analog hands
    analog = root / "analog_hands_123"
    a = analog / "assets"
    hand_asset(a / "hour.png", 34, 84, (255, 210, 80), "H")
    hand_asset(a / "minute.png", 28, 112, (80, 220, 255), "M")
    hand_asset(a / "second.png", 18, 132, (255, 80, 120), "S")
    built.append(write_face(analog, "ANALOG 1/2/3", [
        {"type": 0x0001, "pos_x": 120, "pos_y": 140, "width": 34, "height": 84, "animation_time": 0, "frames": ["assets/hour.png"]},
        {"type": 0x0002, "pos_x": 120, "pos_y": 140, "width": 28, "height": 112, "animation_time": 0, "frames": ["assets/minute.png"]},
        {"type": 0x0003, "pos_x": 120, "pos_y": 140, "width": 18, "height": 132, "animation_time": 0, "frames": ["assets/second.png"]},
    ]))

    # 2. Date / weekday / AMPM
    date = root / "date_weekday_ampm"
    da = date / "assets"
    month = numeric_frames(da, "month", 26, 36, (255, 230, 80))
    day = numeric_frames(da, "day", 26, 36, (80, 220, 255))
    weekdays = weekday_frames(da)
    ampm = ampm_frames(da)
    sep_img = Image.new("RGB", (14, 36), (0, 0, 0))
    ImageDraw.Draw(sep_img).text((3, 8), "/", font=font(20), fill=(255, 255, 255))
    save(sep_img, da / "date_sep.png")
    built.append(write_face(date, "DATE WEEK AMPM", [
        {"type": 0x000B, "pos_x": 32, "pos_y": 94, "width": 26, "height": 36, "animation_time": 0, "frames": month},
        {"type": 0x000D, "pos_x": 78, "pos_y": 94, "width": 26, "height": 36, "animation_time": 0, "frames": day},
        {"type": 0x000E, "pos_x": 62, "pos_y": 94, "width": 14, "height": 36, "animation_time": 0, "frames": ["assets/date_sep.png"]},
        {"type": 0x000F, "pos_x": 32, "pos_y": 138, "width": 54, "height": 22, "animation_time": 0, "frames": weekdays},
        {"type": 0x0010, "pos_x": 100, "pos_y": 138, "width": 42, "height": 22, "animation_time": 0, "frames": ampm},
    ]))

    # 3. Activity metrics
    metrics = root / "activity_metrics"
    ma = metrics / "assets"
    digits = metric_frames(ma, "metric", 42, 24, (180, 220, 255))
    built.append(write_face(metrics, "METRICS 13/15/19/1E", [
        {"type": 0x0013, "pos_x": 28, "pos_y": 72, "width": 42, "height": 24, "animation_time": 0, "frames": digits},
        {"type": 0x0015, "pos_x": 28, "pos_y": 108, "width": 42, "height": 24, "animation_time": 0, "frames": digits},
        {"type": 0x0019, "pos_x": 28, "pos_y": 144, "width": 42, "height": 24, "animation_time": 0, "frames": digits},
        {"type": 0x001E, "pos_x": 28, "pos_y": 180, "width": 42, "height": 24, "animation_time": 0, "frames": digits},
    ]))

    manifest = []
    for path in built:
        manifest.append({"bin": str(path), "size": path.stat().st_size})
        print(f"{path}: {path.stat().st_size} bytes ({path.stat().st_size/1024:.1f} KB)")
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
