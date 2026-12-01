#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build safe full-screen animated watchfaces from GIF files.

The QCY Watch GTS stores watchface pixels as raw RGB565, so full-screen GIFs
become large very quickly. This script samples long GIFs down to a safe frame
count, fits frames to 240x280, compiles .bin files, and writes contact sheets
for quick visual review.
"""

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageSequence


SCREEN_W = 240
SCREEN_H = 280
SAFE_UPLOAD_BYTES = 900 * 1024
HARD_UPLOAD_BYTES = 1000 * 1024
HEADER_SIZE = 24
ENTRY_SIZE = 24
SEPARATOR_SIZE = 2
FRAME_BYTES = SCREEN_W * SCREEN_H * 2


def slugify(path):
    chars = []
    for ch in path.stem.lower():
        if ch.isalnum():
            chars.append(ch)
        elif chars and chars[-1] != "_":
            chars.append("_")
    slug = "".join(chars).strip("_")
    return slug or "gif"


def fit_frame(frame, mode):
    frame = frame.convert("RGB")
    src_w, src_h = frame.size
    if mode == "contain":
        scale = min(SCREEN_W / src_w, SCREEN_H / src_h)
    else:
        scale = max(SCREEN_W / src_w, SCREEN_H / src_h)

    new_w = max(1, int(round(src_w * scale)))
    new_h = max(1, int(round(src_h * scale)))
    resized = frame.resize((new_w, new_h), Image.Resampling.LANCZOS)

    canvas = Image.new("RGB", (SCREEN_W, SCREEN_H), (0, 0, 0))
    left = (SCREEN_W - new_w) // 2
    top = (SCREEN_H - new_h) // 2
    canvas.paste(resized, (left, top))

    if mode == "cover":
        crop_left = max(0, -left)
        crop_top = max(0, -top)
        canvas = resized.crop((crop_left, crop_top, crop_left + SCREEN_W, crop_top + SCREEN_H))
    return canvas


def get_gif_frames(gif_path):
    frames = []
    durations = []
    with Image.open(gif_path) as img:
        for frame in ImageSequence.Iterator(img):
            frames.append(frame.copy().convert("RGBA"))
            durations.append(int(frame.info.get("duration", img.info.get("duration", 100)) or 100))
    return frames, durations


def pick_indices(frame_count, max_frames):
    if frame_count <= max_frames:
        return list(range(frame_count))
    if max_frames <= 1:
        return [0]
    step = (frame_count - 1) / (max_frames - 1)
    indices = []
    used = set()
    for i in range(max_frames):
        idx = int(round(i * step))
        while idx in used and idx + 1 < frame_count:
            idx += 1
        used.add(idx)
        indices.append(idx)
    return indices


def calculate_max_fullscreen_frames(include_preview):
    overhead = HEADER_SIZE + ENTRY_SIZE + SEPARATOR_SIZE
    if include_preview:
        overhead += ENTRY_SIZE + FRAME_BYTES
    return max(1, (SAFE_UPLOAD_BYTES - overhead) // FRAME_BYTES)


def write_contact_sheet(frame_paths, output_path):
    thumbs = []
    for path in frame_paths:
        img = Image.open(path).convert("RGB")
        thumb = img.resize((120, 140), Image.Resampling.LANCZOS)
        thumbs.append(thumb)

    cols = min(3, max(1, len(thumbs)))
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * 120, rows * 164), (20, 20, 20))
    draw = ImageDraw.Draw(sheet)
    for i, thumb in enumerate(thumbs):
        x = (i % cols) * 120
        y = (i // cols) * 164
        sheet.paste(thumb, (x, y))
        draw.text((x + 6, y + 144), f"frame {i}", fill=(230, 230, 230))
    sheet.save(output_path, "PNG", optimize=True)


def build_one(gif_path, output_root, mode, max_frames, min_anim_ms, include_preview, force):
    gif_path = Path(gif_path)
    slug = slugify(gif_path)
    output_dir = output_root / slug
    assets_dir = output_dir / "assets"

    if output_dir.exists() and force:
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(parents=True, exist_ok=True)

    frames, durations = get_gif_frames(gif_path)
    if not frames:
        raise RuntimeError(f"No frames found in {gif_path}")

    safe_max = calculate_max_fullscreen_frames(include_preview)
    if max_frames is None:
        selected_max = safe_max
    else:
        selected_max = min(max_frames, safe_max)

    selected = pick_indices(len(frames), selected_max)
    selected_durations = [durations[i] for i in selected]
    selected_frames = [frames[i] for i in selected]

    # Preserve approximate loop duration after sampling, but respect firmware clamp.
    original_loop_ms = sum(durations)
    anim_time = int(round(original_loop_ms / len(selected)))
    anim_time = max(min_anim_ms, anim_time)

    frame_paths = []
    for out_idx, frame in enumerate(selected_frames):
        fitted = fit_frame(frame, mode)
        frame_path = assets_dir / f"frame_{out_idx:03d}.png"
        fitted.save(frame_path, "PNG", optimize=True)
        frame_paths.append(frame_path)

    contact_path = output_dir / "contact_sheet.png"
    write_contact_sheet(frame_paths, contact_path)

    entries = []
    if include_preview:
        preview_path = assets_dir / "preview.png"
        Image.open(frame_paths[0]).save(preview_path, "PNG", optimize=True)
        entries.append(
            {
                "type": 0x000A,
                "pos_x": 0,
                "pos_y": 0,
                "width": SCREEN_W,
                "height": SCREEN_H,
                "animation_time": 0,
                "frames": ["assets/preview.png"],
            }
        )

    entries.append(
        {
            "type": 0x0011,
            "pos_x": 0,
            "pos_y": 0,
            "width": SCREEN_W,
            "height": SCREEN_H,
            "animation_time": anim_time,
            "frames": [f"assets/{path.name}" for path in frame_paths],
        }
    )

    config = {
        "width": SCREEN_W,
        "height": SCREEN_H,
        "screen_type": 0,
        "has_bg": 1,
        "is_valid": 255,
        "sn_no": "00000000",
        "header_tail": "00ffffffff",
        "entries": entries,
    }

    json_path = output_dir / "watchface.json"
    json_path.write_text(json.dumps(config, indent=2), encoding="utf-8")

    bin_path = output_dir / "watchface.bin"
    compile_script = Path(__file__).parent / "compile_anim_watchface.py"
    result = subprocess.run(
        [sys.executable, str(compile_script), str(json_path), str(bin_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())

    size = bin_path.stat().st_size
    status = "safe"
    if size > HARD_UPLOAD_BYTES:
        status = "too_large"
    elif size > SAFE_UPLOAD_BYTES:
        status = "near_limit"

    summary = {
        "source": str(gif_path),
        "output_dir": str(output_dir),
        "bin": str(bin_path),
        "contact_sheet": str(contact_path),
        "fit_mode": mode,
        "source_frames": len(frames),
        "selected_indices": selected,
        "selected_frames": len(selected),
        "source_duration_ms": original_loop_ms,
        "animation_time_ms": anim_time,
        "estimated_frame_bytes": FRAME_BYTES,
        "binary_size": size,
        "status": status,
        "include_preview": include_preview,
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description="Build QCY GTS watchfaces from GIFs.")
    parser.add_argument("gifs", nargs="+", help="GIF files to convert")
    parser.add_argument("--output-root", default="test_output/gif_batch", help="Output directory")
    parser.add_argument("--mode", choices=("cover", "contain"), default="cover", help="Frame fit mode")
    parser.add_argument("--max-frames", type=int, default=None, help="Maximum selected animation frames")
    parser.add_argument("--min-anim-ms", type=int, default=500, help="Firmware-safe minimum frame time")
    parser.add_argument("--include-preview", action="store_true", help="Include Type 10 preview entry")
    parser.add_argument("--force", action="store_true", help="Replace existing output directories")
    args = parser.parse_args()

    output_root = Path(args.output_root)
    output_root.mkdir(parents=True, exist_ok=True)

    all_summaries = []
    for gif in args.gifs:
        summary = build_one(
            Path(gif),
            output_root,
            args.mode,
            args.max_frames,
            args.min_anim_ms,
            args.include_preview,
            args.force,
        )
        all_summaries.append(summary)
        print(
            f"{Path(gif).name}: {summary['selected_frames']}/{summary['source_frames']} frames, "
            f"{summary['animation_time_ms']}ms, {summary['binary_size']/1024:.1f} KB, "
            f"{summary['status']}"
        )
        print(f"  bin: {summary['bin']}")
        print(f"  preview: {summary['contact_sheet']}")

    (output_root / "batch_summary.json").write_text(json.dumps(all_summaries, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
