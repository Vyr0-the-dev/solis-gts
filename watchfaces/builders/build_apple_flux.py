#!/usr/bin/env python3
"""
Apple Flux Single-Column Hourly Minute-Tide Watchface Compiler (sn_no=0x00F0000D):
- Target: QCY Watch GTS (WA22GTSA / RH303LDV002985), 240x280 RGB565-BE, Hardware RLE (header[19]=2).
- Real silicon-verified single full-width (240px) hourly minute-progress tide:
  - Verified in rtl_gui_show_bmp_sector (0x02DA5A: cmp LCD_WIDTH, widget.x; ble return 0):
    When Type 5 (MM, RLE!) has w=240, h=212 at (x=0, y=34), Digit 0 (minute/10 in 0..5) spans
    the full single 240x212 active column cleanly, while Digit 1 (minute%10 at x=240) returns 0
    on line 1 with zero memory reads or DMA writes!
  - Layer 0 (Type 17, BG): Full 240x280 deep electric midnight-cobalt gradient (:00 top of hour).
  - Layer 1 (Type 4, id=4, RLE): Giant sculptural HH filled in bright warm ivory.
  - Layer 2 (Type 5, id=5, RLE, 14 frames 240x212 @(0, 34)): Single-column rising orange minute tide!
      - :00..:09 (frame '0'):   0% orange -> 100% pure electric blue (resets every top of the hour!)
      - :10..:19 (frame '1'):  20% rising vermilion-orange
      - :20..:29 (frame '2'):  40% rising vermilion-orange
      - :30..:39 (frame '3'):  60% rising vermilion-orange (climbs across HH!)
      - :40..:49 (frame '4'):  80% rising vermilion-orange
      - :50..:59 (frame '5'): 100% full glowing vermilion-orange -> snaps back to 100% blue at :00!
    Sits strictly inside y=34..246 (never touches top/bottom bars) with a 0x0000 cutout for SEC pill.
  - Layer 3 (Types 57, 58, 59, 60, id=57..60 > 5, RAW RGB565 per 0x04BD38):
      - Types 57/58 (H1, H2): inset dark-obsidian cores morphing HH pixel-for-pixel from luminous
        ivory hollow-outline (on blue) into bold solid deep obsidian (on rising orange)!
      - Types 59/60 (M1, M2): matching bold obsidian numerals framed with a crisp ivory keyline
        for razor-sharp legibility across both blue (:00..:19) and glowing orange (:20..:59)!
  - Full telemetry: Top bar (SUN · 22 NOV | 1% live Battery %), floating live Type 6 SEC pill
    (driven by invisible Type 29 @ 500ms), Bottom bar (Steps | Heart Rate BPM).
- Strict ascending entries: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 19 < 25 < 29 < 33 < 34 < 57 < 58 < 59 < 60.
"""

from __future__ import annotations

import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lunar_common import (
    DIGIT_CHARS,
    REPO_ROOT,
    SCREEN_H,
    SCREEN_W,
    load_font,
    make_digit_14_table,
    make_month_24_table,
    make_weekday_14_table,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

SN_NO = 0x00F0000D
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom" / "Apple Flux"

# Digit geometry (56x86 -> 2 digits = 112px wide; 4 x 14 x 56 x 86 x 2 = 539,392 B RAW)
DIG_W, DIG_H = 56, 86
X_TIME = 44
Y_HOUR = 44
Y_MIN = 150

# Single full-width active minute-tide column (strictly between top bar y=8..32 & bottom bar y=248..272)
TIDE_Y0 = 34
TIDE_H = 212  # y = 34..246

# Floating SEC pill geometry (punched out of Type 5 so dark pill + Type 6 stay crystal clear!)
SEC_PILL_BOX = (180, 128, 228, 154)
X_SEC, Y_SEC = 191, 132
SEC_W, SEC_H = 13, 18

TOP_BAR_BOX = (10, 8, 230, 32)
BOT_BAR_BOX = (10, 248, 230, 272)

MATTE_BAR = (12, 16, 26)
MATTE_SEC_PILL = (10, 14, 22)

COLOR_IVORY = (254, 248, 236)
COLOR_OBSIDIAN_CORE = (14, 18, 32)
COLOR_ORANGE_TEXT = (255, 118, 62)
COLOR_ICE_TEXT = (224, 232, 246)
COLOR_MUTED = (140, 152, 174)
COLOR_HEART = (242, 74, 62)

# Fill fractions for minute/10 digits '0'..'5' (:00..:09 -> 0%, :10..:19 -> 20%, ..., :50..:59 -> 100%)
MINUTE_TENS_FILL = {
    "0": 0.00,
    "1": 0.20,
    "2": 0.40,
    "3": 0.60,
    "4": 0.80,
    "5": 1.00,
}


def draw_heart_vector(d: ImageDraw.ImageDraw, cx: int, cy: int, r: float, color: tuple[int, int, int]) -> None:
    d.ellipse([(cx - r, cy - r * 0.72), (cx + r * 0.04, cy + r * 0.30)], fill=color)
    d.ellipse([(cx - r * 0.04, cy - r * 0.72), (cx + r, cy + r * 0.30)], fill=color)
    d.polygon([(cx - r * 0.96, cy - r * 0.05), (cx + r * 0.96, cy - r * 0.05), (cx, cy + r * 1.08)], fill=color)


def build_background() -> Image.Image:
    """Build Type 17 electric midnight-cobalt blue background + floating SEC pill & top/bottom telemetry bars."""
    bg = Image.new("RGB", (SCREEN_W, SCREEN_H), (12, 20, 44))
    d = ImageDraw.Draw(bg)
    for y in range(SCREEN_H):
        t = y / SCREEN_H
        r = int(12 + 16 * (t ** 1.1))
        g = int(20 + 30 * (t ** 1.1))
        b = int(46 + 68 * (t ** 1.1))
        d.line([(0, y), (SCREEN_W, y)], fill=(r, g, b))

    # Subtle center hairline at y=141 behind floating SEC pill
    d.line([(12, 141), (176, 141)], fill=(44, 68, 118), width=1)

    # Floating dark seconds pill (Type 6 draws cleanly here!)
    d.rounded_rectangle(SEC_PILL_BOX, radius=13, fill=MATTE_SEC_PILL, outline=(255, 146, 98), width=1)

    # Top pill bar: SUN · 22 NOV | live 1% Battery %
    d.rounded_rectangle(TOP_BAR_BOX, radius=10, fill=MATTE_BAR, outline=(42, 54, 78), width=1)
    d.ellipse([(57, 19), (59, 21)], fill=COLOR_MUTED)
    d.line([(164, 13), (164, 27)], fill=(42, 54, 78), width=1)

    # Bottom pill bar: STP 3457 | [heart] BPM 72
    d.rounded_rectangle(BOT_BAR_BOX, radius=10, fill=MATTE_BAR, outline=(42, 54, 78), width=1)
    f_lbl = load_font("bahnschrift.ttf", 9, [600, 105])
    d.text((22, 260), "STP", font=f_lbl, fill=COLOR_MUTED, anchor="lm")
    d.line([(134, 253), (134, 267)], fill=(42, 54, 78), width=1)
    draw_heart_vector(d, 152, 260, 4.0, COLOR_HEART)
    d.text((161, 260), "BPM", font=f_lbl, fill=COLOR_MUTED, anchor="lm")
    return bg


def build_minute_tide_14_frames() -> list[Image.Image]:
    """Build 14-slot Type 5 (MM) table where frames '0'..'5' render the single 240x212 rising orange tide!

    Digit 0 (minute/10) renders at x=0 spanning the full 240px single column; Digit 1 (minute%10) at x=240
    is clipped cleanly on line 1 by firmware rtl_gui_show_bmp_sector (0x02DA5A: cmp 240, x; ble return 0).
    """
    frames: list[Image.Image] = []
    sx0, sy0, sx1, sy1 = SEC_PILL_BOX
    local_sec_box = (sx0 - 1, sy0 - TIDE_Y0 - 1, sx1 + 1, sy1 - TIDE_Y0 + 1)

    for ch in DIGIT_CHARS:
        im = Image.new("RGB", (SCREEN_W, TIDE_H), (0, 0, 0))
        frac = MINUTE_TENS_FILL.get(ch, 0.0)
        fill_h = int(round(frac * TIDE_H))

        if fill_h > 0:
            d = ImageDraw.Draw(im)
            y_top = TIDE_H - fill_h
            for y in range(y_top, TIDE_H):
                t = y / max(1, TIDE_H)
                r = int(246 - 26 * t)
                g = int(88 - 28 * t)
                b = int(40 - 12 * t)
                d.line([(0, y), (SCREEN_W, y)], fill=(r, g, b))

            # Glowing liquid horizon line at y = y_top when partially filled (:10..:49)
            if 0 < y_top < TIDE_H:
                d.line([(0, y_top), (SCREEN_W, y_top)], fill=(255, 202, 160), width=2)

            # Punch 0x0000 cutout over the floating SEC pill so dark pill + Type 6 remain crisp
            d.rounded_rectangle(local_sec_box, radius=13, fill=(0, 0, 0))

        frames.append(im)
    return frames


def make_flux_digit_tables() -> tuple[list[Image.Image], list[Image.Image], list[Image.Image]]:
    """Generate pixel-registered HH outer ivory (Type 4), HH obsidian core (57/58), and MM keylined obsidian (59/60)."""
    ss = 2
    sw, sh = DIG_W * ss, DIG_H * ss
    fnt = load_font("bahnschrift.ttf", int(102 * ss), axes=[700, 96])
    ref_box = fnt.getbbox("0")
    assert ref_box is not None
    ref_h = ref_box[3] - ref_box[1]

    hh_outer_frames: list[Image.Image] = []
    hh_core_frames: list[Image.Image] = []
    mm_combo_frames: list[Image.Image] = []

    for ch in DIGIT_CHARS:
        alpha_2x = Image.new("L", (sw, sh), 0)
        ad = ImageDraw.Draw(alpha_2x)
        cur_box = fnt.getbbox(ch)
        if cur_box:
            bw = cur_box[2] - cur_box[0]
            tx = (sw - bw) // 2 - cur_box[0]
            ty = (sh - ref_h) // 2 - ref_box[1]
            ad.text((tx, ty), ch, font=fnt, fill=255)

        outer_mask = alpha_2x.filter(ImageFilter.MaxFilter(5)).resize((DIG_W, DIG_H), Image.Resampling.LANCZOS)
        inner_mask = alpha_2x.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MinFilter(3)).resize((DIG_W, DIG_H), Image.Resampling.LANCZOS)
        # Tighter 2px keyline for MM (Types 59/60) so MM matches HH outline style on blue AND stays bold obsidian on orange!
        mm_rim_mask = alpha_2x.filter(ImageFilter.MaxFilter(3)).resize((DIG_W, DIG_H), Image.Resampling.LANCZOS)
        mm_core_mask = alpha_2x.filter(ImageFilter.MinFilter(5)).resize((DIG_W, DIG_H), Image.Resampling.LANCZOS)

        # 1. HH outer warm ivory (Type 4, drawn BEFORE Type 5 tide)
        outer_im = Image.new("RGB", (DIG_W, DIG_H), (0, 0, 0))
        om_px, o_px = outer_mask.load(), outer_im.load()
        for y in range(DIG_H):
            for x in range(DIG_W):
                a = om_px[x, y]
                if a >= 96:
                    t = a / 255.0
                    o_px[x, y] = (
                        int(round(18 + (COLOR_IVORY[0] - 18) * t)),
                        int(round(32 + (COLOR_IVORY[1] - 32) * t)),
                        int(round(72 + (COLOR_IVORY[2] - 72) * t)),
                    )

        # 2. HH inner obsidian core (Types 57/58, drawn AFTER Type 5 tide -> morphs seamlessly across wave!)
        core_im = Image.new("RGB", (DIG_W, DIG_H), (0, 0, 0))
        im_px, c_px = inner_mask.load(), core_im.load()
        for y in range(DIG_H):
            for x in range(DIG_W):
                if im_px[x, y] >= 120:
                    c_px[x, y] = COLOR_OBSIDIAN_CORE

        # 3. MM keylined obsidian (Types 59/60, drawn AFTER Type 5 tide -> razor-sharp over BOTH blue & orange!)
        mm_im = Image.new("RGB", (DIG_W, DIG_H), (0, 0, 0))
        mr_px, mc_px, m_px = mm_rim_mask.load(), mm_core_mask.load(), mm_im.load()
        for y in range(DIG_H):
            for x in range(DIG_W):
                if mc_px[x, y] >= 120:
                    m_px[x, y] = COLOR_OBSIDIAN_CORE
                elif mr_px[x, y] >= 120:
                    m_px[x, y] = COLOR_IVORY

        hh_outer_frames.append(outer_im)
        hh_core_frames.append(core_im)
        mm_combo_frames.append(mm_im)

    return hh_outer_frames, hh_core_frames, mm_combo_frames


def render_preview_for_minute(
    bg: Image.Image,
    tide_frames: list[Image.Image],
    hh_outer: list[Image.Image],
    hh_core: list[Image.Image],
    mm_combo: list[Image.Image],
    sec_frames: list[Image.Image],
    week_frames: list[Image.Image],
    day_frames: list[Image.Image],
    month_frames: list[Image.Image],
    step_frames: list[Image.Image],
    hr_frames: list[Image.Image],
    batt_frames: list[Image.Image],
    pct_frame: Image.Image,
    hh_str: str,
    mm_str: str,
) -> Image.Image:
    """Exact hardware Z-order simulation: BG(17) -> HH_outer(4) -> Tide(5, min/10) -> SEC(6) -> Telemetry -> HH_core(57/58) + MM(59/60)."""
    im = bg.copy()
    h1, h2 = DIGIT_CHARS.index(hh_str[0]), DIGIT_CHARS.index(hh_str[1])
    m1, m2 = DIGIT_CHARS.index(mm_str[0]), DIGIT_CHARS.index(mm_str[1])

    # Layer 1: Type 4 (HH outer ivory)
    im = paste_colorkey(im, hh_outer[h1], (X_TIME, Y_HOUR))
    im = paste_colorkey(im, hh_outer[h2], (X_TIME + DIG_W, Y_HOUR))

    # Layer 2: Type 5 (Single-column 240x212 minute/10 rising orange tide! Digit 1 at x=240 skipped by 0x02DA5A)
    im = paste_colorkey(im, tide_frames[m1], (0, TIDE_Y0))

    # Type 6 (SEC='32', id=6 > 5) inside floating dark pill
    im = paste_colorkey(im, sec_frames[6], (X_SEC, Y_SEC))
    im = paste_colorkey(im, sec_frames[5], (X_SEC + SEC_W, Y_SEC))

    # Telemetry (Types 12, 13, 15, 19, 25, 33, 34 -> ALL id > 5)
    im = paste_colorkey(im, week_frames[7], (20, 12))
    im = paste_colorkey(im, day_frames[5], (64, 12))
    im = paste_colorkey(im, day_frames[5], (72, 12))
    im = paste_colorkey(im, month_frames[22], (84, 12))

    b_w = batt_frames[0].width
    im = paste_colorkey(im, batt_frames[11], (180 + 4, 12))
    im = paste_colorkey(im, batt_frames[9], (180 + 4 + b_w, 12))
    im = paste_colorkey(im, pct_frame, (206, 12))

    s_w = step_frames[0].width
    for idx, fi in enumerate([6, 7, 8, 10]):
        im = paste_colorkey(im, step_frames[fi], (52 + 4 + idx * s_w, 252))
    h_w = hr_frames[0].width
    im = paste_colorkey(im, hr_frames[10], (188 + 4, 252))
    im = paste_colorkey(im, hr_frames[5], (188 + 4 + h_w, 252))

    # Layer 3: Types 57/58 (HH obsidian core) + Types 59/60 (MM keylined obsidian)
    im = paste_colorkey(im, hh_core[h1], (X_TIME, Y_HOUR))
    im = paste_colorkey(im, hh_core[h2], (X_TIME + DIG_W, Y_HOUR))
    im = paste_colorkey(im, mm_combo[m1], (X_TIME, Y_MIN))
    im = paste_colorkey(im, mm_combo[m2], (X_TIME + DIG_W, Y_MIN))
    return im


def build_apple_flux(states_out_dir: Path | None = None) -> Path:
    print("Building Apple Flux Watchface (Single-Column Hourly Minute-Tide :00 Blue -> :59 Full Orange)...")
    bg = build_background()
    tide_frames = build_minute_tide_14_frames()
    hh_outer, hh_core, mm_combo = make_flux_digit_tables()

    sec_frames = make_digit_14_table(SEC_W, SEC_H, "bahnschrift.ttf", 16, COLOR_ORANGE_TEXT, MATTE_SEC_PILL, axes=[700, 95])

    BAR_H = 16
    week_frames = make_weekday_14_table(32, BAR_H, "bahnschrift.ttf", 11, COLOR_ICE_TEXT, MATTE_BAR, axes=[600, 100])
    day_frames = make_digit_14_table(8, BAR_H, "bahnschrift.ttf", 11, COLOR_ICE_TEXT, MATTE_BAR, axes=[600, 100])
    month_frames = make_month_24_table(32, BAR_H, "bahnschrift.ttf", 11, COLOR_ICE_TEXT, MATTE_BAR, axes=[600, 100])

    MET_W = 8
    batt_frames = make_digit_14_table(MET_W, BAR_H, "bahnschrift.ttf", 12, COLOR_ORANGE_TEXT, MATTE_BAR, axes=[700, 95])
    pct_frame = render_colorkey_text_frame("%", 9, BAR_H, "bahnschrift.ttf", 12, COLOR_ORANGE_TEXT, MATTE_BAR, axes=[700, 95])

    step_frames = make_digit_14_table(MET_W, BAR_H, "bahnschrift.ttf", 12, COLOR_ICE_TEXT, MATTE_BAR, axes=[700, 95])
    hr_frames = make_digit_14_table(MET_W, BAR_H, "bahnschrift.ttf", 12, COLOR_ICE_TEXT, MATTE_BAR, axes=[700, 95])

    tick_trigger = [Image.new("RGB", (2, 2), (0, 0, 0)), Image.new("RGB", (2, 2), (0, 0, 0))]

    # Showcase Type 10 preview at 20:35 (60% rising orange slicing cleanly across HH!)
    prev = render_preview_for_minute(
        bg, tide_frames, hh_outer, hh_core, mm_combo,
        sec_frames, week_frames, day_frames, month_frames,
        step_frames, hr_frames, batt_frames, pct_frame, "20", "35",
    )

    if states_out_dir is not None:
        samples = [
            ("20", "05", ":00–:09 (0% Blue)"),
            ("20", "15", ":10–:19 (20%)"),
            ("20", "25", ":20–:29 (40%)"),
            ("20", "35", ":30–:39 (60%)"),
            ("20", "45", ":40–:49 (80%)"),
            ("20", "55", ":50–:59 (100% Full)"),
        ]
        pad = 14
        header_h = 54
        bw = pad * 7 + SCREEN_W * 6
        bh = header_h + pad * 2 + SCREEN_H + 30
        strip = Image.new("RGB", (bw, bh), (9, 10, 14))
        sd = ImageDraw.Draw(strip)
        sd.text((bw // 2, 20), "APPLE FLUX — SINGLE-COLUMN HOURLY MINUTE TIDE (:00 BLUE -> :59 FULL ORANGE)", font=load_font("bahnschrift.ttf", 17, [700, 105]), fill=(244, 246, 250), anchor="mm")
        sd.text((bw // 2, 41), "Type 4 HH Ivory -> Type 5 (240x212 Single Column, x=240 clipped by 0x02DA5A) -> Types 57-60", font=load_font("bahnschrift.ttf", 12, [400, 100]), fill=(148, 154, 168), anchor="mm")
        for idx, (hh, mm, cap) in enumerate(samples):
            im_lvl = render_preview_for_minute(
                bg, tide_frames, hh_outer, hh_core, mm_combo,
                sec_frames, week_frames, day_frames, month_frames,
                step_frames, hr_frames, batt_frames, pct_frame, hh, mm,
            )
            ox = pad + idx * (SCREEN_W + pad)
            oy = header_h + pad
            strip.paste(im_lvl, (ox, oy))
            sd.text((ox + SCREEN_W // 2, oy + SCREEN_H + 16), cap, font=load_font("bahnschrift.ttf", 13, [700, 100]), fill=(232, 236, 244), anchor="mm")
        states_out_dir.mkdir(parents=True, exist_ok=True)
        strip.save(states_out_dir / "flux_minute_tide_states.png")

    # Strictly ascending entry table: 4 < 5 < 6 < 10 < 12 < 13 < 15 < 17 < 19 < 25 < 29 < 33 < 34 < 57 < 58 < 59 < 60
    entries_meta = [
        {"type": 4,  "w": DIG_W,    "h": DIG_H,    "x": X_TIME,         "y": Y_HOUR,  "anim_time": 0,   "frames": hh_outer},
        {"type": 5,  "w": SCREEN_W, "h": TIDE_H,   "x": 0,              "y": TIDE_Y0, "anim_time": 0,   "frames": tide_frames},
        {"type": 6,  "w": SEC_W,    "h": SEC_H,    "x": X_SEC,          "y": Y_SEC,   "anim_time": 0,   "frames": sec_frames},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0,              "y": 0,       "anim_time": 0,   "frames": [prev]},
        {"type": 12, "w": 32,       "h": BAR_H,    "x": 84,             "y": 12,      "anim_time": 0,   "frames": month_frames},
        {"type": 13, "w": 8,        "h": BAR_H,    "x": 64,             "y": 12,      "anim_time": 0,   "frames": day_frames},
        {"type": 15, "w": 32,       "h": BAR_H,    "x": 20,             "y": 12,      "anim_time": 0,   "frames": week_frames},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0,              "y": 0,       "anim_time": 0,   "frames": [bg]},
        {"type": 19, "w": MET_W,    "h": BAR_H,    "x": 188,            "y": 252,     "anim_time": 0,   "frames": hr_frames},
        {"type": 25, "w": MET_W,    "h": BAR_H,    "x": 52,             "y": 252,     "anim_time": 0,   "frames": step_frames},
        {"type": 29, "w": 2,        "h": 2,        "x": 0,              "y": 0,       "anim_time": 500, "frames": tick_trigger},
        {"type": 33, "w": MET_W,    "h": BAR_H,    "x": 180,            "y": 12,      "anim_time": 0,   "frames": batt_frames},
        {"type": 34, "w": 9,        "h": BAR_H,    "x": 206,            "y": 12,      "anim_time": 0,   "frames": [pct_frame]},
        {"type": 57, "w": DIG_W,    "h": DIG_H,    "x": X_TIME,         "y": Y_HOUR,  "anim_time": 0,   "frames": hh_core},
        {"type": 58, "w": DIG_W,    "h": DIG_H,    "x": X_TIME + DIG_W, "y": Y_HOUR,  "anim_time": 0,   "frames": hh_core},
        {"type": 59, "w": DIG_W,    "h": DIG_H,    "x": X_TIME,         "y": Y_MIN,   "anim_time": 0,   "frames": mm_combo},
        {"type": 60, "w": DIG_W,    "h": DIG_H,    "x": X_TIME + DIG_W, "y": Y_MIN,   "anim_time": 0,   "frames": mm_combo},
    ]

    out_bin = CUSTOM_DIR / "Apple_Flux.bin"
    pack_and_compress_watchface(entries_meta, SN_NO, out_bin, prev, CUSTOM_DIR / "preview.png")
    return out_bin


if __name__ == "__main__":
    out_states = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    build_apple_flux(states_out_dir=out_states)
