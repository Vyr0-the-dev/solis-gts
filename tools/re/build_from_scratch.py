"""
Build a QCY Watch GTS watchface fully from generated assets — zero external dependencies.

Widget type map (reverse-engineered from stock firmware):
  0x0004 : Hour indicator   — 14 frames  (blank×2, 0-9, blank, colon-unused-here)
  0x0005 : Minute indicator — 14 frames  (same mapping)
  0x0008 : Battery level    — 5 frames   (ascending charge)
  0x000A : Gallery preview  — 1 frame    (240×280 fullscreen)
  0x0011 : Active bg        — 1 frame    (240×280 fullscreen)
  0x0031 : Colon separator  — 1 frame

Design goals:
  - Dark cyan/teal sci-fi aesthetic
  - BIG centered time (HH:MM)
  - Battery icon only (no text)
  - Heart / BPM row removed until firmware type is confirmed
  - Colon dots manually placed to align with digit optical center
"""
import argparse
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from assemble_watchface import assemble_watchface


WIDTH  = 240
HEIGHT = 280

# Digit widget cell size (must match Minimalist's confirmed 32×47)
DIGIT_W = 32
DIGIT_H = 47

# Battery icon size (matches Minimalist)
BAT_W = 31
BAT_H = 17


# ---------------------------------------------------------------------------
# Font helpers
# ---------------------------------------------------------------------------

def load_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "consolab.ttf",
        "consola.ttf",
        "C:/Windows/Fonts/consolab.ttf",
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


# ---------------------------------------------------------------------------
# Themes
# ---------------------------------------------------------------------------

THEMES = {
    "cyan": {
        "digit":       (0, 245, 255),
        "digit_glow":  (0, 70, 100),
        "sep":         (218, 195, 105),
        "ring":        (0, 190, 200),
        "panel_fill":  (5, 9, 18),
        "panel_edge":  (0, 160, 180),
        "sep_line":    (0, 120, 140),
        "bat_pill":    (0, 100, 120),
        "bg_top":      (3, 5, 8),
        "bg_bot":      (12, 18, 38),
    },
    "neon": {
        "digit":       (255, 45, 120),
        "digit_glow":  (80, 0, 40),
        "sep":         (255, 45, 120),
        "ring":        (255, 45, 120),
        "panel_fill":  (10, 0, 14),
        "panel_edge":  (200, 20, 90),
        "sep_line":    (140, 10, 60),
        "bat_pill":    (100, 0, 50),
        "bg_top":      (4, 0, 10),
        "bg_bot":      (18, 0, 30),
    },
    "gold": {
        "digit":       (245, 200, 66),
        "digit_glow":  (80, 55, 0),
        "sep":         (245, 200, 66),
        "ring":        (200, 160, 40),
        "panel_fill":  (10, 8, 0),
        "panel_edge":  (180, 140, 30),
        "sep_line":    (130, 100, 20),
        "bat_pill":    (90, 70, 10),
        "bg_top":      (8, 6, 0),
        "bg_bot":      (22, 16, 4),
    },
    "red": {
        "digit":       (255, 58, 0),
        "digit_glow":  (80, 10, 0),
        "sep":         (255, 58, 0),
        "ring":        (210, 40, 0),
        "panel_fill":  (12, 2, 0),
        "panel_edge":  (180, 30, 0),
        "sep_line":    (130, 20, 0),
        "bat_pill":    (90, 12, 0),
        "bg_top":      (8, 0, 0),
        "bg_bot":      (22, 4, 0),
    },
}


# ---------------------------------------------------------------------------
# Background
# ---------------------------------------------------------------------------

def make_background(path: Path, theme: dict) -> str:
    """Dark, premium sci-fi gradient + decorative ring grid — theme-aware."""
    bg_top = theme["bg_top"]
    bg_bot = theme["bg_bot"]
    img = Image.new("RGB", (WIDTH, HEIGHT), bg_top)
    draw = ImageDraw.Draw(img)

    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        r = int(bg_top[0] + (bg_bot[0] - bg_top[0]) * t)
        g = int(bg_top[1] + (bg_bot[1] - bg_top[1]) * t)
        b = int(bg_top[2] + (bg_bot[2] - bg_top[2]) * t)
        draw.line((0, y, WIDTH - 1, y), fill=(r, g, b))

    cx, cy = WIDTH // 2, HEIGHT // 2

    for radius, alpha in [(112, 40), (88, 55), (62, 35)]:
        overlay = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
        od = ImageDraw.Draw(overlay)
        od.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            outline=theme["ring"],
            width=1,
        )
        img = Image.blend(img, overlay, alpha / 255)

    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle(
        (28, 88, 212, 162),
        radius=16,
        fill=theme["panel_fill"],
        outline=theme["panel_edge"],
        width=1,
    )

    draw.line((48, 172, 192, 172), fill=theme["sep_line"], width=1)

    draw.rounded_rectangle(
        (88, 205, 152, 225),
        radius=6,
        fill=theme["panel_fill"],
        outline=theme["bat_pill"],
        width=1,
    )

    img.save(path)
    return str(path)


# ---------------------------------------------------------------------------
# Digit frames (0x0004 / 0x0005)
# ---------------------------------------------------------------------------

def _draw_digit_frame(char: str, theme: dict) -> Image.Image:
    """
    Render a single digit frame (DIGIT_W × DIGIT_H).

    Frame index mapping (14 frames):
      0,1,2  → blank
      3-12   → '0'-'9'
      13     → colon (unused for hours/minutes; kept for completeness)
    """
    img = Image.new("RGB", (DIGIT_W, DIGIT_H), (0, 0, 0))
    if not char.strip():
        return img

    draw = ImageDraw.Draw(img)
    font = load_font(40)

    bbox = font.getbbox(char)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    x = (DIGIT_W - text_w) // 2 - bbox[0]
    y = (DIGIT_H - text_h) // 2 - bbox[1] - 2   # -2 optical lift

    # Glow pass
    for ox, oy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        draw.text((x + ox, y + oy), char, font=font, fill=theme["digit_glow"])

    draw.text((x, y), char, font=font, fill=theme["digit"])
    return img


def generate_digit_frames(out_dir: Path, theme: dict) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)

    frames = ["", "", ""] + list("0123456789") + [""]
    paths = []
    for idx, char in enumerate(frames):
        frame = _draw_digit_frame(char, theme)
        p = out_dir / f"digit_{idx:02d}.png"
        frame.save(p)
        paths.append(str(p))
    return paths


# ---------------------------------------------------------------------------
# Colon separator (0x0031)
# ---------------------------------------------------------------------------

def generate_separator(path: Path, theme: dict) -> str:
    """
    Draw the ':' by hand so the two dots are optically centered inside the
    DIGIT_W × DIGIT_H cell, matching the visual midpoint of the digit glyphs.
    """
    img  = Image.new("RGB", (DIGIT_W, DIGIT_H), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    cx    = DIGIT_W // 2
    dot_r = 3
    y1    = 17
    y2    = 31

    SEP   = theme["sep"]
    SGLOW = theme["digit_glow"]

    for cx_off, cy_off in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        for cy_, col in [(y1, SGLOW), (y2, SGLOW)]:
            draw.ellipse(
                [cx + cx_off - dot_r, cy_ + cy_off - dot_r,
                 cx + cx_off + dot_r, cy_ + cy_off + dot_r],
                fill=col,
            )

    for cy_ in [y1, y2]:
        draw.ellipse([cx - dot_r, cy_ - dot_r, cx + dot_r, cy_ + dot_r], fill=SEP)

    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return str(path)


# ---------------------------------------------------------------------------
# Battery frames (0x0008)
# ---------------------------------------------------------------------------

def generate_battery_frames(out_dir: Path) -> list[str]:
    """5 frames — increasing charge (0 = empty/red, 4 = full/green)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    # (fill_ratio, bar_color)
    levels = [
        (0.05, (220,  40,  32)),   # critical
        (0.28, (220, 160,  32)),   # low
        (0.52, (180, 210,  80)),   # medium
        (0.76, (120, 220, 100)),   # good
        (1.00, ( 80, 220,  90)),   # full
    ]
    for idx, (ratio, bar_col) in enumerate(levels):
        img = Image.new("RGB", (BAT_W, BAT_H), (0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Outer body
        draw.rectangle((0, 2, 25, 14), outline=(200, 210, 200), width=1)
        # Terminal nub
        draw.rectangle((26, 6, 28, 10), fill=(200, 210, 200))

        # Fill bar
        fill_w = max(1, int(22 * ratio))
        draw.rectangle((2, 4, 2 + fill_w, 12), fill=bar_col)

        p = out_dir / f"battery_{idx:02d}.png"
        img.save(p)
        paths.append(str(p))
    return paths


# ---------------------------------------------------------------------------
# Gallery preview (0x000A)
# ---------------------------------------------------------------------------

def generate_preview(bg_path: Path, out_path: Path, theme: dict) -> str:
    bg = Image.open(bg_path).convert("RGB")
    preview = bg.copy()
    draw = ImageDraw.Draw(preview)

    font_time = load_font(40)
    col_digit = theme["digit"]
    col_sep   = theme["sep"]

    draw.text((40, 98),  "10", font=font_time, fill=col_digit)
    draw.text((104, 98), ":", font=font_time,  fill=col_sep)
    draw.text((135, 98), "28", font=font_time, fill=col_digit)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    preview.save(out_path)
    return str(out_path)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Build a QCY GTS watchface from scratch.")
    parser.add_argument("--out", default="scratch_watchface.bin", help="Output .bin path")
    parser.add_argument("--workdir", default="scratch_wf", help="Generated asset folder")
    parser.add_argument("--theme",   default="cyan",
                        choices=list(THEMES.keys()),
                        help="Colour theme: cyan (default), neon, gold, red")
    args = parser.parse_args()

    theme = THEMES[args.theme]
    workdir = Path(args.workdir)

    workdir.mkdir(parents=True, exist_ok=True)
    (workdir / "digits").mkdir(parents=True, exist_ok=True)
    (workdir / "battery").mkdir(parents=True, exist_ok=True)

    bg_path      = Path(workdir / "active_background.png")
    preview_path = Path(workdir / "gallery_preview.png")
    sep_path     = Path(workdir / "separator.png")

    make_background(bg_path, theme)
    generate_preview(bg_path, preview_path, theme)
    digit_frames   = generate_digit_frames(workdir / "digits", theme)
    battery_frames = generate_battery_frames(workdir / "battery")
    generate_separator(sep_path, theme)

    # Widget positions:
    #   HH  : x=40,  y=103  (left of colon)
    #   ":"  : x=104, y=103  (centre)
    #   MM  : x=135, y=103  (right of colon)
    #   BAT : x=100, y=208  (below time, centred)
    config = {
        "width":       WIDTH,
        "height":      HEIGHT,
        "screen_type": 1,
        "has_bg":      1,
        "is_valid":    255,
        "sn_no":       "00000000",
        "entries": [
            {"type": 0x0004, "pos_x":  40, "pos_y": 103,
             "width": DIGIT_W, "height": DIGIT_H, "animation_time": 0,
             "frames": digit_frames},
            {"type": 0x0005, "pos_x": 135, "pos_y": 103,
             "width": DIGIT_W, "height": DIGIT_H, "animation_time": 0,
             "frames": digit_frames},
            {"type": 0x0008, "pos_x": 100, "pos_y": 208,
             "width": BAT_W,   "height": BAT_H,   "animation_time": 0,
             "frames": battery_frames},
            {"type": 0x0031, "pos_x": 104, "pos_y": 103,
             "width": DIGIT_W, "height": DIGIT_H, "animation_time": 0,
             "frames": [str(sep_path)]},
            {"type": 0x000A, "pos_x":   0, "pos_y":   0,
             "width": 240,     "height": 280,      "animation_time": 0,
             "frames": [str(preview_path)]},
            {"type": 0x0011, "pos_x":   0, "pos_y":   0,
             "width": 240,     "height": 280,      "animation_time": 0,
             "frames": [str(bg_path)]},
        ],
    }

    assemble_watchface(config, args.out)
    print(f"\nGenerated from scratch. Upload with:")
    print(f"   .\\venv\\Scripts\\python.exe tools\\watchface_studio.py upload {args.out}")


if __name__ == "__main__":
    main()
