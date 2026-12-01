#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build small watchface binaries for firmware behavior experiments.

These are intentionally simple and low-size. They use a confirmed Type 17
background plus one experimental widget entry so each upload isolates one
firmware behavior.
"""

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


SCREEN_W = 240
SCREEN_H = 280


def load_font(size):
    for candidate in (
        "C:/Windows/Fonts/consolab.ttf",
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    return ImageFont.load_default()


def make_bg(path, title, accent):
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), (4, 5, 8))
    draw = ImageDraw.Draw(img)
    for y in range(SCREEN_H):
        t = y / (SCREEN_H - 1)
        draw.line((0, y, SCREEN_W, y), fill=(int(5 + 20 * t), int(6 + 18 * t), int(12 + 45 * t)))

    draw.rectangle((0, 0, SCREEN_W - 1, SCREEN_H - 1), outline=accent, width=2)
    draw.text((18, 18), title, font=load_font(18), fill=(235, 235, 235))
    draw.text((18, 244), "FW LAB", font=load_font(16), fill=accent)
    img.save(path, "PNG", optimize=True)


def make_colon_frames(out_dir):
    frames = []
    for idx, on in enumerate((True, False)):
        img = Image.new("RGB", (28, 72), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        if on:
            draw.ellipse((8, 14, 20, 26), fill=(255, 215, 80))
            draw.ellipse((8, 46, 20, 58), fill=(255, 215, 80))
        path = out_dir / f"colon_{idx}.png"
        img.save(path, "PNG", optimize=True)
        frames.append(f"assets/{path.name}")
    return frames


def make_battery_frames(out_dir):
    frames = []
    colors = [
        (220, 45, 45),
        (235, 120, 40),
        (230, 210, 70),
        (135, 220, 80),
        (70, 230, 120),
        (80, 170, 255),
    ]
    for idx, color in enumerate(colors):
        img = Image.new("RGB", (64, 28), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rectangle((2, 5, 54, 23), outline=(230, 230, 230), width=2)
        draw.rectangle((55, 10, 61, 18), fill=(230, 230, 230))
        if idx < 5:
            fill_w = 8 + idx * 10
            draw.rectangle((6, 9, 6 + fill_w, 19), fill=color)
        else:
            draw.polygon([(18, 22), (31, 5), (29, 15), (43, 15), (24, 27), (28, 18)], fill=color)
        path = out_dir / f"battery_{idx}.png"
        img.save(path, "PNG", optimize=True)
        frames.append(f"assets/{path.name}")
    return frames


def write_config(output_dir, title, accent, experiment_entry):
    assets = output_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    bg_path = assets / "bg.png"
    make_bg(bg_path, title, accent)

    config = {
        "width": SCREEN_W,
        "height": SCREEN_H,
        "screen_type": 0,
        "has_bg": 1,
        "is_valid": 255,
        "sn_no": "00000000",
        "header_tail": "00ffffffff",
        "entries": [
            {
                "type": 0x0011,
                "pos_x": 0,
                "pos_y": 0,
                "width": SCREEN_W,
                "height": SCREEN_H,
                "animation_time": 0,
                "frames": ["assets/bg.png"],
            },
            experiment_entry,
        ],
    }

    json_path = output_dir / "watchface.json"
    json_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return json_path


def compile_face(json_path, bin_path):
    compile_script = Path(__file__).parent / "compile_anim_watchface.py"
    result = subprocess.run(
        [sys.executable, str(compile_script), str(json_path), str(bin_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())


def main():
    output_root = Path("test_output/firmware_experiments")
    output_root.mkdir(parents=True, exist_ok=True)

    experiments = []

    colon_dir = output_root / "colon_blink_type31"
    colon_assets = colon_dir / "assets"
    colon_assets.mkdir(parents=True, exist_ok=True)
    colon_frames = make_colon_frames(colon_assets)
    colon_json = write_config(
        colon_dir,
        "TYPE31 BLINK",
        (255, 215, 80),
        {
            "type": 0x0031,
            "pos_x": 106,
            "pos_y": 96,
            "width": 28,
            "height": 72,
            "animation_time": 500,
            "frames": colon_frames,
        },
    )
    colon_bin = colon_dir / "watchface.bin"
    compile_face(colon_json, colon_bin)
    experiments.append({"name": "colon_blink_type31", "bin": str(colon_bin), "risk": "low"})

    battery_dir = output_root / "battery_6frame_type08"
    battery_assets = battery_dir / "assets"
    battery_assets.mkdir(parents=True, exist_ok=True)
    battery_frames = make_battery_frames(battery_assets)
    battery_json = write_config(
        battery_dir,
        "BATTERY 6F",
        (80, 170, 255),
        {
            "type": 0x0008,
            "pos_x": 88,
            "pos_y": 132,
            "width": 64,
            "height": 28,
            "animation_time": 500,
            "frames": battery_frames,
        },
    )
    battery_bin = battery_dir / "watchface.bin"
    compile_face(battery_json, battery_bin)
    experiments.append({"name": "battery_6frame_type08", "bin": str(battery_bin), "risk": "low"})

    manifest = output_root / "manifest.json"
    manifest.write_text(json.dumps(experiments, indent=2), encoding="utf-8")
    for item in experiments:
        size = Path(item["bin"]).stat().st_size
        print(f"{item['name']}: {size} bytes ({size/1024:.1f} KB), risk={item['risk']}")
        print(f"  {item['bin']}")


if __name__ == "__main__":
    main()
