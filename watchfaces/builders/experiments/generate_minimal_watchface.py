#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minimal Dynamic Watchface Generator for QCY Watch GTS (WA22GTSA)
Screen: 240x280 pixels, RGB565

Full dynamic features:
- Type 1 (0x0001): Dynamic Live Hour Hand (thick rounded pill)
- Type 2 (0x0002): Dynamic Live Minute Hand (longer thick rounded pill)
- Type 3 (0x0003): Dynamic Live Second Hand (smooth white orbiting dot)
- Type 10 (0x000A): Gallery Preview (240x280)
- Type 13 (0x000D): Dynamic Live Day of Month (14 frames: - . / 0-9 :)
- Type 15 (0x000F): Dynamic Live Weekday (14 frames: MON..SUN)
- Type 17 (0x0011): Active Background (240x280 pure black OLED)
"""

import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = ROOT_DIR / "kadran_projects" / "Minimal_Watchface"
ASSETS_DIR = PROJECT_DIR / "assets"
WATCHFACES_DIR = ROOT_DIR / "watchfaces"

PROJECT_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
WATCHFACES_DIR.mkdir(parents=True, exist_ok=True)

SCREEN_W = 240
SCREEN_H = 280
CENTER_X = SCREEN_W // 2  # 120
CENTER_Y = SCREEN_H // 2  # 140

COLOR_BG = (0, 0, 0)
COLOR_WHITE = (255, 255, 255)

def get_best_font(size):
    candidates = [
        "C:/Windows/Fonts/bahnschrift.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/consola.ttf"
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()

def render_pill_hand(w, h, pivot_y, tip_y, thickness):
    """
    Renders a vertical pill hand centered horizontally at w//2.
    The hand body goes from pivot_y to tip_y with semicircular caps of diameter 'thickness'.
    Uses 4x supersampling.
    """
    scale = 4
    sw, sh = w * scale, h * scale
    canvas = Image.new("RGB", (sw, sh), (0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    
    scx = sw // 2
    spy = pivot_y * scale
    sty = tip_y * scale
    sthick = thickness * scale
    sr = sthick // 2
    
    draw.line([(scx, spy), (scx, sty)], fill=COLOR_WHITE, width=int(sthick))
    draw.ellipse([(scx - sr, spy - sr), (scx + sr, spy + sr)], fill=COLOR_WHITE)
    draw.ellipse([(scx - sr, sty - sr), (scx + sr, sty + sr)], fill=COLOR_WHITE)
    
    return canvas.resize((w, h), Image.Resampling.LANCZOS)

def render_orbiting_dot(w, h, center_y, dot_distance, dot_radius):
    """
    Renders an orbiting dot for Type 3 (Second Hand).
    Image center is at (w//2, center_y).
    Dot is centered at (w//2, center_y - dot_distance) [pointing UP at 12 o'clock].
    """
    scale = 4
    sw, sh = w * scale, h * scale
    canvas = Image.new("RGB", (sw, sh), (0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    
    scx = sw // 2
    s_dot_y = (center_y - dot_distance) * scale
    s_dot_r = dot_radius * scale
    
    draw.ellipse([(scx - s_dot_r, s_dot_y - s_dot_r), (scx + s_dot_r, s_dot_y + s_dot_r)], fill=COLOR_WHITE)
    return canvas.resize((w, h), Image.Resampling.LANCZOS)

def generate_all_assets():
    print("Generating Minimal Watchface dynamic assets...")
    
    # 1. Hour Hand (Type 1): 24x120, pivot at center y=60, hand goes up to y=12 (length 48px)
    h_w, h_h = 24, 120
    hour_hand = render_pill_hand(h_w, h_h, pivot_y=60, tip_y=12, thickness=20)
    hour_hand.save(ASSETS_DIR / "type0001.png")
    
    # 2. Minute Hand (Type 2): 24x188, pivot at center y=94, hand goes up to y=12 (length 82px)
    m_w, m_h = 24, 188
    min_hand = render_pill_hand(m_w, m_h, pivot_y=94, tip_y=12, thickness=20)
    min_hand.save(ASSETS_DIR / "type0002.png")
    
    # 3. Second Hand (Type 3): 24x220, pivot at center y=110, dot at radius 98px (y=12), dot radius=10
    s_w, s_h = 24, 220
    sec_dot = render_orbiting_dot(s_w, s_h, center_y=110, dot_distance=98, dot_radius=9.5)
    sec_dot.save(ASSETS_DIR / "type0003.png")
    
    # 4. Day of Month Digits (Type 13 / 0x000D): 14 frames, size 14x24
    # Characters: 0:-, 1:., 2:/, 3..12: '0'..'9', 13: ':'
    day_w, day_h = 14, 24
    day_scale = 4
    font_day = get_best_font(18 * day_scale)
    chars = ["-", ".", "/"] + [str(d) for d in range(10)] + [":"]
    day_frames = []
    for i, ch in enumerate(chars):
        c_can = Image.new("RGB", (day_w * day_scale, day_h * day_scale), (0, 0, 0))
        c_dr = ImageDraw.Draw(c_can)
        bbox = c_dr.textbbox((0, 0), ch, font=font_day)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        cx = (day_w * day_scale - tw) // 2 - bbox[0]
        cy = (day_h * day_scale - th) // 2 - bbox[1]
        c_dr.text((cx, cy), ch, font=font_day, fill=COLOR_WHITE)
        frame_img = c_can.resize((day_w, day_h), Image.Resampling.LANCZOS)
        f_name = f"type000D_f{i:02d}.png"
        frame_img.save(ASSETS_DIR / f_name)
        day_frames.append(f"assets/{f_name}")
    
    # 5. Weekday (Type 15 / 0x000F): 14 frames, size 56x24
    # 0-6: MON..SUN (or CN), 7-13: MON..SUN
    # Using English uppercase MON, TUE, WED, THU, FRI, SAT, SUN for both sets so it always looks clean
    week_w, week_h = 56, 24
    week_scale = 4
    font_week = get_best_font(16 * week_scale)
    days = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
    all_week_labels = days + days  # 14 frames total
    week_frames = []
    for i, day_name in enumerate(all_week_labels):
        w_can = Image.new("RGB", (week_w * week_scale, week_h * week_scale), (0, 0, 0))
        w_dr = ImageDraw.Draw(w_can)
        bbox = w_dr.textbbox((0, 0), day_name, font=font_week)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        cx = (week_w * week_scale - tw) // 2 - bbox[0]
        cy = (week_h * week_scale - th) // 2 - bbox[1]
        w_dr.text((cx, cy), day_name, font=font_week, fill=COLOR_WHITE)
        frame_img = w_can.resize((week_w, week_h), Image.Resampling.LANCZOS)
        f_name = f"type000F_f{i:02d}.png"
        frame_img.save(ASSETS_DIR / f_name)
        week_frames.append(f"assets/{f_name}")
    
    # 6. Active Background (Type 17 / 0x0011): 240x280 pure black OLED
    bg_img = Image.new("RGB", (SCREEN_W, SCREEN_H), COLOR_BG)
    bg_img.save(ASSETS_DIR / "type0011.png")
    bg_img.save(ASSETS_DIR / "bg.png")
    
    # 7. Composite High-Resolution Gallery Preview (Type 10 / 0x000A): 240x280
    # Shows 10:09:30 (Hour at 10, Minute at 2, Second dot at 6 o'clock at bottom, Mon 28 at top)
    prev_scale = 4
    pw, ph = SCREEN_W * prev_scale, SCREEN_H * prev_scale
    prev_can = Image.new("RGB", (pw, ph), COLOR_BG)
    pdraw = ImageDraw.Draw(prev_can)
    
    # Draw Date "Mon 28"
    font_preview = get_best_font(20 * prev_scale)
    date_text = "MON 28"
    bbox = pdraw.textbbox((0, 0), date_text, font=font_preview)
    ptw = bbox[2] - bbox[0]
    pdraw.text(((pw - ptw) // 2, int(30 * prev_scale)), date_text, font=font_preview, fill=COLOR_WHITE)
    
    # Draw Hands at 10:09:30
    pcx, pcy = CENTER_X * prev_scale, CENTER_Y * prev_scale
    thick_p = 20 * prev_scale
    pr = thick_p / 2.0
    
    def draw_p_hand(angle_deg, length_px):
        rad = math.radians(angle_deg)
        tx = pcx + length_px * math.sin(rad)
        ty = pcy - length_px * math.cos(rad)
        pdraw.line([(pcx, pcy), (tx, ty)], fill=COLOR_WHITE, width=int(thick_p))
        pdraw.ellipse([(pcx - pr, pcy - pr), (pcx + pr, pcy + pr)], fill=COLOR_WHITE)
        pdraw.ellipse([(tx - pr, ty - pr), (tx + pr, ty + pr)], fill=COLOR_WHITE)
    
    # Hour hand: angle ~ 304 deg, length 48px
    draw_p_hand(304, 48 * prev_scale)
    # Minute hand: angle ~ 54 deg, length 82px
    draw_p_hand(54, 82 * prev_scale)
    # Pivot cap
    pdraw.ellipse([(pcx - pr, pcy - pr), (pcx + pr, pcy + pr)], fill=COLOR_WHITE)
    
    # Second Hand Dot at 30 seconds (180 deg, straight DOWN at bottom): radius 98px
    pdot_r = 9.5 * prev_scale
    pdot_y = (CENTER_Y + 98) * prev_scale
    pdraw.ellipse([(pcx - pdot_r, pdot_y - pdot_r), (pcx + pdot_r, pdot_y + pdot_r)], fill=COLOR_WHITE)
    
    preview_img = prev_can.resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
    preview_img.save(ASSETS_DIR / "type000A.png")
    preview_img.save(ASSETS_DIR / "preview.png")
    
    print("All dynamic assets generated successfully.")
    return preview_img, day_frames, week_frames

def compile_dynamic_bin(day_frames, week_frames):
    print("Compiling full dynamic watchface.bin...")
    
    # Construct entries in strict ascending type order:
    # 0x0001 (1) < 0x0002 (2) < 0x0003 (3) < 0x000A (10) < 0x000D (13) < 0x000F (15) < 0x0011 (17)
    entries = [
        {
            "type": 0x0001,  # Hour hand
            "pos_x": CENTER_X,
            "pos_y": CENTER_Y,
            "width": 24,
            "height": 120,
            "animation_time": 0,
            "frames": ["assets/type0001.png"]
        },
        {
            "type": 0x0002,  # Minute hand
            "pos_x": CENTER_X,
            "pos_y": CENTER_Y,
            "width": 24,
            "height": 188,
            "animation_time": 0,
            "frames": ["assets/type0002.png"]
        },
        {
            "type": 0x0003,  # Second hand (orbiting dot)
            "pos_x": CENTER_X,
            "pos_y": CENTER_Y,
            "width": 24,
            "height": 220,
            "animation_time": 0,
            "frames": ["assets/type0003.png"]
        },
        {
            "type": 0x000A,  # Gallery Preview
            "pos_x": 0,
            "pos_y": 0,
            "width": SCREEN_W,
            "height": SCREEN_H,
            "animation_time": 0,
            "frames": ["assets/type000A.png"]
        },
        {
            "type": 0x000D,  # Day of month digits (2 digits composited)
            "pos_x": 136,
            "pos_y": 30,
            "width": 14,
            "height": 24,
            "animation_time": 0,
            "frames": day_frames
        },
        {
            "type": 0x000F,  # Weekday
            "pos_x": 74,
            "pos_y": 30,
            "width": 56,
            "height": 24,
            "animation_time": 0,
            "frames": week_frames
        },
        {
            "type": 0x0011,  # Active Background
            "pos_x": 0,
            "pos_y": 0,
            "width": SCREEN_W,
            "height": SCREEN_H,
            "animation_time": 0,
            "frames": ["assets/type0011.png"]
        }
    ]
    
    cfg = {
        "width": SCREEN_W,
        "height": SCREEN_H,
        "screen_type": 1,
        "has_bg": 1,
        "is_valid": 255,
        "sn_no": "00000000",
        "header_tail": "00ffffffff",
        "entries": entries
    }
    
    spec_path = PROJECT_DIR / "watchface_spec.json"
    spec_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    
    out_bin = PROJECT_DIR / "watchface.bin"
    compile_script = ROOT_DIR / "scripts" / "compile_anim_watchface.py"
    
    cmd = [sys.executable, str(compile_script), str(spec_path), str(out_bin)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Compilation error: {res.stderr}\n{res.stdout}")
    
    print(f"Dynamic watchface compiled successfully: {out_bin} ({out_bin.stat().st_size} bytes)")
    
    # Copy to watchfaces folder
    target_bin = WATCHFACES_DIR / "Minimal_Watchface.bin"
    shutil.copy(out_bin, target_bin)
    print(f"Copied to {target_bin}")
    return target_bin

def main():
    preview, day_frames, week_frames = generate_all_assets()
    bin_path = compile_dynamic_bin(day_frames, week_frames)
    
    # Copy preview image to artifact dir
    artifact_dir = Path("C:/Users/feaz/.gemini/antigravity-cli/brain/174ab2ba-808b-4db9-9829-aa5c2462cfec")
    shutil.copy(ASSETS_DIR / "preview.png", artifact_dir / "minimal_watchface_240x280.png")
    print(f"Updated artifact preview at: {artifact_dir / 'minimal_watchface_240x280.png'}")
    print("\n--- DYNAMIC WATCHFACE BUILD COMPLETE ---")

if __name__ == "__main__":
    main()
