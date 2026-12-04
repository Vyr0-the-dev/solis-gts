#!/usr/bin/env python3
"""Compile all 17 Lewear Pro + 11 FitCloudPro watchfaces (0x00F0006F..0x00F0008A) to QCY Watch GTS 240x280 RLE."""
from __future__ import annotations

import json
import math
import os
import struct
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(r"C:\Users\feaz\Desktop\_Projeler\AI PROJECTS\Operation GTS")
BUILDERS = ROOT / "watchfaces" / "builders"
sys.path.insert(0, str(BUILDERS))

from build_cartier_santos import composite_rotated_hand
from build_pool_relax import rgba_matted_colorkey, rgba_to_colorkey_hand
from lunar_common import (
    SCREEN_W,
    SCREEN_H,
    load_font,
    pack_and_compress_watchface,
    paste_colorkey,
    render_colorkey_text_frame,
)

MA = ROOT / "research" / "multi_apps"
PICKS_DIR = MA / "picks_84"
BINS_DIR = PICKS_DIR / "bins"
ULW_DIR = PICKS_DIR / "unpacked_lw"
CUSTOM_DIR = ROOT / "watchfaces" / "custom"

CX, CY = 120, 140
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)


def sample_bg_matte(bg: Image.Image, x: int, y: int, w: int, h: int) -> tuple[int, int, int]:
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(SCREEN_W, x + max(1, w)), min(SCREEN_H, y + max(1, h))
    crop = bg.crop((x0, y0, x1, y1)).resize((1, 1), Image.Resampling.BOX)
    return crop.getpixel((0, 0))


def pick_contrast_ink(bg: Image.Image, x: int, y: int, w: int, h: int) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    m = sample_bg_matte(bg, x, y, w, h)
    lum = 0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2]
    if lum > 165:
        return (28, 28, 32), m
    return (248, 248, 252), m


def render_en_weekdays_14(tw: int, th: int, fg: tuple[int, int, int], matte: tuple[int, int, int], font_sz: int = 12) -> list[Image.Image]:
    days = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
    out = [render_colorkey_text_frame(d, tw, th, "bahnschrift.ttf", font_sz, fg, matte, axes=[650, 95]) for d in days]
    return out * 2


def render_outlined_text(ch: str, tw: int, th: int, font_name: str, fsz: int, fg: tuple[int, int, int], stroke: tuple[int, int, int], sw: int = 2, shear: float = 0.0) -> Image.Image:
    S = 2
    cw, ch0 = tw * S, th * S
    tmp = Image.new("RGBA", (cw, ch0), (0, 0, 0, 0))
    dr = ImageDraw.Draw(tmp)
    fnt = load_font(font_name, fsz * S, axes=[700, 95]) if "bahn" in font_name.lower() else load_font(font_name, fsz * S)
    bb = dr.textbbox((0, 0), ch, font=fnt)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    dr.text(((cw - bw) // 2 - bb[0], (ch0 - bh) // 2 - bb[1]), ch, font=fnt, fill=fg + (255,), stroke_width=sw * S, stroke_fill=stroke + (255,))
    if shear:
        tmp = tmp.transform(tmp.size, Image.Transform.AFFINE, (1, shear, -shear * ch0 * 0.5, 0, 1, 0), resample=Image.Resampling.BICUBIC)
    sm = tmp.resize((tw, th), Image.Resampling.LANCZOS)
    raw = sm.tobytes()
    out = bytearray(tw * th * 3)
    for i in range(0, len(raw), 4):
        if raw[i + 3] >= 84:
            r, g, b = raw[i], raw[i + 1], raw[i + 2]
            if (r >> 3) == 0 and (g >> 2) == 0 and (b >> 3) == 0:
                r, g, b = 18, 18, 22
            o = (i // 4) * 3
            out[o], out[o + 1], out[o + 2] = r, g, b
    return Image.frombytes("RGB", (tw, th), bytes(out))


def make_clean_digits_14(tw: int, th: int, fg: tuple[int, int, int], matte: tuple[int, int, int], fsz: int, outlined: bool = False, shear: float = 0.0) -> list[Image.Image]:
    chars = ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]
    if outlined:
        stroke = (22, 22, 26) if (0.299 * fg[0] + 0.587 * fg[1] + 0.114 * fg[2]) > 140 else (240, 240, 244)
        return [render_outlined_text(c, tw, th, "bahnschrift.ttf", fsz, fg, stroke, sw=1, shear=shear) for c in chars]
    return [render_colorkey_text_frame(c, tw, th, "bahnschrift.ttf", fsz, fg, matte, axes=[700, 95]) for c in chars]


class LwPack:
    def __init__(self, uid: str):
        self.root = ULW_DIR / uid
        self.data = json.loads((self.root / "layers.json").read_text(encoding="utf-8"))
        self.refs = {r["id"]: r for r in self.data.get("refs", [])}
        self.layers = self.data.get("layers", [])

    def img(self, rid: int) -> Image.Image:
        return Image.open(self.root / self.refs[rid]["file_decoded"]).convert("RGBA")

    def layer_imgs(self, lid: int) -> list[Image.Image]:
        arr = [a for a in (self.layers[lid].get("imgArr") or []) if isinstance(a, dict) and "ref" in a]
        return [self.img(a["ref"]) for a in arr]


def fit_cover(im: Image.Image) -> Image.Image:
    rgb = im.convert("RGB")
    sw, sh = rgb.size
    scale = max(SCREEN_W / sw, SCREEN_H / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    r = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
    ox, oy = (nw - SCREEN_W) // 2, (nh - SCREEN_H) // 2
    return r.crop((ox, oy, ox + SCREEN_W, oy + SCREEN_H))


def pack_save(entries_meta: list[dict], sn_no: int, name: str, prev: Image.Image, uid: str) -> dict:
    out_dir = CUSTOM_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)
    bin_name = name.replace(" ", "_") + ".bin"
    out_bin = out_dir / bin_name
    out_prev = out_dir / "preview.png"
    pack_and_compress_watchface(entries_meta, sn_no, out_bin, prev, out_prev)
    return {
        "uid": uid,
        "snNo": sn_no,
        "snNoHex": f"0x{sn_no:08X}",
        "name": name,
        "file": f"{name}/{bin_name}",
        "preview": f"{name}/preview.png",
        "builder": "watchfaces/builders/build_batch_lw_fc.py",
        "size_kb": round(out_bin.stat().st_size / 1024, 1),
    }


def digits_14_from_rgba(imgs10: list[Image.Image], tw: int, th: int, matte: tuple[int, int, int], alpha_cut: int = 48) -> list[Image.Image]:
    blank = Image.new("RGB", (tw, th), BLACK)
    conv = [rgba_matted_colorkey(imgs10[i], tw, th, matte, alpha_cut=alpha_cut) for i in range(10)]
    return [blank, blank, blank, *conv, blank]


# ==============================================================================
# 1. LEWEAR PRO COMPILER (17 dials -> 0x00F0006F .. 0x00F0007F)
# ==============================================================================
LW_SPECS = [
    ("LW-000B5384", "Cute Eyes Black",       "anim_eyes"),
    ("LW-000B53EF", "Brush Stroke 1009",     "brush"),
    ("LW-000B513A", "Yin Yang Pulse",        "anim_yinyang"),
    ("LW-000B519D", "Moonlight Jellyfish",   "jelly"),
    ("LW-000B50CE", "Crimson Hypercar",      "italic_top"),
    ("LW-000B519E", "Amber Cloudscape",      "png_italic_top"),
    ("LW-000B5082", "Peeking Tabby Cat",     "italic_cat"),
    ("LW-000B5193", "Marbled Nebula Flow",   "italic_mid"),
    ("LW-000B50D8", "Pastel Aurora Wave",    "clean_top_batt"),
    ("LW-000B50E5", "Chef Tuxedo Cat",       "clean_top_nobatt"),
    ("LW-000B5084", "Emerald Vintage GT",    "italic_top"),
    ("LW-000B519C", "Ocean Vortex Boat",     "italic_mid"),
    ("LW-000B50A3", "Painted Clown Cat",     "italic_mid"),
    ("LW-000B514E", "Sunny Pup Animated",    "anim_cute"),
    ("LW-000B50E1", "Sage Ducklings",        "clean_top_batt"),
    ("LW-000B50F6", "Arctic Snow Fox",       "snow_fox"),
    ("LW-000B514C", "Bouncing Chick",        "anim_cute"),
]


def compile_lewear_one(uid: str, name: str, mode: str, sn_no: int) -> dict:
    if mode == "png_italic_top":
        import cv2, numpy as np
        bg = fit_cover(Image.open(BINS_DIR / f"{uid}.bin"))
        # Cleanly erase ONLY bright baked-in text pixels (周四 05/08, 10:16, 80%) via OpenCV Telea inpaint — preserves amber cloud & night sky!
        arr = np.array(bg)
        mask = np.zeros((SCREEN_H, SCREEN_W), dtype=np.uint8)
        gray = arr.mean(axis=2)
        # Top date & time text mask (bright white/near-white pixels inside text bounding boxes)
        top_roi = np.zeros_like(mask, dtype=bool)
        top_roi[34:54, 78:162] = True
        top_roi[58:112, 42:188] = True
        mask[(top_roi) & (gray > 105)] = 255
        # Bottom 80% text mask (small dark/white digits on light cloud)
        bot_roi = np.zeros_like(mask, dtype=bool)
        bot_roi[244:270, 98:144] = True
        mask[(bot_roi) & (gray > 195)] = 255
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.dilate(mask, kernel, iterations=1)
        cleaned = cv2.inpaint(arr, mask, 5, cv2.INPAINT_TELEA)
        bg = Image.fromarray(cleaned, "RGB")
        # Clean italic white HH:MM + English THU 05/08 + bottom 80%
        fg_t, mt_t = pick_contrast_ink(bg, 30, 32, 180, 54)
        tw, th = 32, 48
        cw = 12
        y_t = 44
        x_hh = CX - tw * 2 - cw // 2
        x_mm = CX + cw // 2
        time_f = make_clean_digits_14(tw, th, (252, 252, 255), mt_t, 44, outlined=True, shear=0.14)
        col_im = render_outlined_text(":", cw, th, "bahnschrift.ttf", 40, (252, 252, 255), (22, 22, 26), sw=1, shear=0.14)
        bg = paste_colorkey(bg, col_im, (CX - cw // 2, y_t))
        # English weekday + MM/DD above time
        y_dt = 22
        wk_f = render_en_weekdays_14(34, 16, (245, 245, 250), sample_bg_matte(bg, 68, y_dt, 104, 16), 13)
        dm_f = make_clean_digits_14(9, 15, (245, 245, 250), sample_bg_matte(bg, 108, y_dt, 60, 15), 13, outlined=True)
        slash = render_outlined_text("/", 8, 15, "bahnschrift.ttf", 13, (245, 245, 250), (22, 22, 26), sw=1)
        bg = paste_colorkey(bg, slash, (128, y_dt))
        # Bottom Battery %
        bfg, bmt = pick_contrast_ink(bg, 94, 254, 52, 16)
        bw, bh = 9, 15
        batt_f = make_clean_digits_14(bw, bh, bfg, bmt, 13, outlined=True)
        pct_f = render_outlined_text("%", 11, bh, "bahnschrift.ttf", 12, bfg, (22, 22, 26) if bfg[0] > 140 else (240, 240, 244), sw=1)
        x_b, y_b = 102, 254

        prev = bg.copy()
        prev = paste_colorkey(prev, wk_f[11], (68, y_dt))
        prev = paste_colorkey(prev, dm_f[3], (108, y_dt))
        prev = paste_colorkey(prev, dm_f[8], (117, y_dt))
        prev = paste_colorkey(prev, dm_f[3], (136, y_dt))
        prev = paste_colorkey(prev, dm_f[11], (145, y_dt))
        prev = paste_colorkey(prev, time_f[4], (x_hh, y_t))
        prev = paste_colorkey(prev, time_f[3], (x_hh + tw, y_t))
        prev = paste_colorkey(prev, time_f[4], (x_mm, y_t))
        prev = paste_colorkey(prev, time_f[9], (x_mm + tw, y_t))
        for k, di in enumerate([11, 3]):
            prev = paste_colorkey(prev, batt_f[di], (x_b + 5 + k * bw, y_b))
        prev = paste_colorkey(prev, pct_f, (x_b + bw * 3 + 1, y_b))

        entries = [
            {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_t, "anim_time": 0, "frames": time_f},
            {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_t, "anim_time": 0, "frames": time_f},
            {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
            {"type": 11, "w": 9, "h": 15, "x": 108, "y": y_dt, "anim_time": 0, "frames": dm_f},
            {"type": 13, "w": 9, "h": 15, "x": 136, "y": y_dt, "anim_time": 0, "frames": dm_f},
            {"type": 15, "w": 34, "h": 16, "x": 68, "y": y_dt, "anim_time": 0, "frames": wk_f},
            {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
            {"type": 33, "w": bw, "h": bh, "x": x_b, "y": y_b, "anim_time": 0, "frames": batt_f},
            {"type": 34, "w": 11, "h": bh, "x": x_b + bw * 3 + 1, "y": y_b, "anim_time": 0, "frames": [pct_f]},
        ]
        return pack_save(entries, sn_no, name, prev, uid)

    p = LwPack(uid)
    bg_imgs = p.layer_imgs(0)

    if mode in ("anim_eyes", "anim_yinyang", "anim_cute"):
        # Select 4 crisp animation frames so RLE stays well under 750 KB; for anim_eyes start wide-open!
        n_bg = len(bg_imgs)
        if mode == "anim_eyes" and n_bg >= 48:
            idxs = [15, 25, 46, 10]
        else:
            idxs = [int(round(k * (n_bg - 1) / 3)) for k in range(4)] if n_bg >= 4 else list(range(n_bg))
        bg_frames = [fit_cover(bg_imgs[i]) for i in idxs]
        bg = bg_frames[0]
        t_imgs = p.layer_imgs(1)
        if mode == "anim_eyes":
            tw, th, cw, y_t = 24, 52, 12, 180
        elif mode == "anim_yinyang":
            tw, th, cw, y_t = 22, 46, 10, 117
        else:
            tw, th, cw, y_t = 24, 54, 12, 22
        x_hh = CX - tw * 2 - cw // 2
        x_mm = CX + cw // 2
        mt = sample_bg_matte(bg, x_hh, y_t, tw * 4 + cw, th)
        time_f = digits_14_from_rgba(t_imgs[:10], tw, th, mt, alpha_cut=50)
        col_im = rgba_matted_colorkey(t_imgs[10], cw, th, mt, alpha_cut=50) if len(t_imgs) > 10 else render_colorkey_text_frame(":", cw, th, "bahnschrift.ttf", int(th * 0.8), WHITE, mt)
        bg_frames = [paste_colorkey(f.copy(), col_im, (CX - cw // 2, y_t)) for f in bg_frames]
        prev = bg_frames[0].copy()
        prev = paste_colorkey(prev, time_f[4], (x_hh, y_t))
        prev = paste_colorkey(prev, time_f[3], (x_hh + tw, y_t))
        prev = paste_colorkey(prev, time_f[3], (x_mm, y_t))
        prev = paste_colorkey(prev, time_f[12], (x_mm + tw, y_t))
        entries = [
            {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_t, "anim_time": 0, "frames": time_f},
            {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_t, "anim_time": 0, "frames": time_f},
            {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
            {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 500, "frames": bg_frames},
        ]
        # Auto-trim to 2 frames if size > 780 KB
        res = pack_save(entries, sn_no, name, prev, uid)
        if res["size_kb"] > 780 and len(bg_frames) > 2:
            entries[3]["frames"] = [bg_frames[0], bg_frames[2]]
            res = pack_save(entries, sn_no, name, prev, uid)
        return res

    if mode == "brush":
        # LW-000B53EF: Bold brush stroke HH (L2 has full 0..9) / MM (L4 has full 0..9) on pure black + orange bolt
        bg = fit_cover(bg_imgs[0])
        dw, dh = 76, 110
        x_hh, y_hh = 42, 16
        x_mm, y_mm = 50, 134
        hh_f = digits_14_from_rgba(p.layer_imgs(2)[:10], dw, dh, BLACK, alpha_cut=54)
        mm_f = digits_14_from_rgba(p.layer_imgs(4)[:10], dw, dh, BLACK, alpha_cut=54)
        prev = bg.copy()
        prev = paste_colorkey(prev, hh_f[4], (x_hh, y_hh))
        prev = paste_colorkey(prev, hh_f[3], (x_hh + dw, y_hh))
        prev = paste_colorkey(prev, mm_f[3], (x_mm, y_mm))
        prev = paste_colorkey(prev, mm_f[12], (x_mm + dw, y_mm))
        entries = [
            {"type": 4,  "w": dw, "h": dh, "x": x_hh, "y": y_hh, "anim_time": 0, "frames": hh_f},
            {"type": 5,  "w": dw, "h": dh, "x": x_mm, "y": y_mm, "anim_time": 0, "frames": mm_f},
            {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
            {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        ]
        return pack_save(entries, sn_no, name, prev, uid)

    if mode == "jelly":
        bg = fit_cover(bg_imgs[0])
        t_imgs = p.layer_imgs(1)
        tw, th, cw, y_t = 28, 46, 12, 196
        x_hh = CX - tw * 2 - cw // 2
        x_mm = CX + cw // 2
        time_f = digits_14_from_rgba(t_imgs[:10], tw, th, BLACK, alpha_cut=48)
        col_im = rgba_matted_colorkey(t_imgs[10], cw, th, BLACK, alpha_cut=48)
        bg = paste_colorkey(bg, col_im, (CX - cw // 2, y_t))
        prev = bg.copy()
        prev = paste_colorkey(prev, time_f[4], (x_hh, y_t))
        prev = paste_colorkey(prev, time_f[3], (x_hh + tw, y_t))
        prev = paste_colorkey(prev, time_f[3], (x_mm, y_t))
        prev = paste_colorkey(prev, time_f[12], (x_mm + tw, y_t))
        entries = [
            {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_t, "anim_time": 0, "frames": time_f},
            {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_t, "anim_time": 0, "frames": time_f},
            {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
            {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        ]
        return pack_save(entries, sn_no, name, prev, uid)

    if mode == "snow_fox":
        bg = fit_cover(bg_imgs[0])
        t_imgs = p.layer_imgs(2)
        tw, th, cw, y_t = 30, 40, 12, 48
        x_hh = CX - tw * 2 - cw // 2
        x_mm = CX + cw // 2
        mt = sample_bg_matte(bg, x_hh, y_t, tw * 4 + cw, th)
        time_f = digits_14_from_rgba(t_imgs[:10], tw, th, mt, alpha_cut=48)
        col_im = rgba_matted_colorkey(t_imgs[10], cw, th, mt, alpha_cut=48)
        bg = paste_colorkey(bg, col_im, (CX - cw // 2, y_t))
        # Replace Chinese 周五 06 with crisp English FRI 06!
        y_dt = 24
        wk_f = render_en_weekdays_14(34, 16, WHITE, sample_bg_matte(bg, 82, y_dt, 76, 16), 13)
        d_imgs = p.layer_imgs(1)
        day_f = digits_14_from_rgba(d_imgs[:10], 11, 15, sample_bg_matte(bg, 124, y_dt, 24, 15), alpha_cut=48)
        prev = bg.copy()
        prev = paste_colorkey(prev, wk_f[12], (82, y_dt))
        prev = paste_colorkey(prev, day_f[3], (124, y_dt))
        prev = paste_colorkey(prev, day_f[9], (135, y_dt))
        prev = paste_colorkey(prev, time_f[5], (x_hh, y_t))
        prev = paste_colorkey(prev, time_f[5], (x_hh + tw, y_t))
        prev = paste_colorkey(prev, time_f[6], (x_mm, y_t))
        prev = paste_colorkey(prev, time_f[6], (x_mm + tw, y_t))
        entries = [
            {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_t, "anim_time": 0, "frames": time_f},
            {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_t, "anim_time": 0, "frames": time_f},
            {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
            {"type": 13, "w": 11, "h": 15, "x": 124, "y": y_dt, "anim_time": 0, "frames": day_f},
            {"type": 15, "w": 34, "h": 16, "x": 82, "y": y_dt, "anim_time": 0, "frames": wk_f},
            {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        ]
        return pack_save(entries, sn_no, name, prev, uid)

    if mode in ("clean_top_batt", "clean_top_nobatt"):
        bg = fit_cover(bg_imgs[0])
        t_imgs = p.layer_imgs(1)
        tw, th, cw = 24, 54, 12
        y_t = 54 if uid == "LW-000B50D8" else 22
        x_hh = CX - tw * 2 - cw // 2
        x_mm = CX + cw // 2
        mt = sample_bg_matte(bg, x_hh, y_t, tw * 4 + cw, th)
        time_f = digits_14_from_rgba(t_imgs[:10], tw, th, mt, alpha_cut=48)
        col_im = rgba_matted_colorkey(t_imgs[10], cw, th, mt, alpha_cut=48)
        bg = paste_colorkey(bg, col_im, (CX - cw // 2, y_t))
        prev = bg.copy()
        prev = paste_colorkey(prev, time_f[4], (x_hh, y_t))
        prev = paste_colorkey(prev, time_f[3], (x_hh + tw, y_t))
        prev = paste_colorkey(prev, time_f[3], (x_mm, y_t))
        prev = paste_colorkey(prev, time_f[12], (x_mm + tw, y_t))
        entries = [
            {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_t, "anim_time": 0, "frames": time_f},
            {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_t, "anim_time": 0, "frames": time_f},
            {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
            {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        ]
        if mode == "clean_top_batt":
            bfg, bmt = pick_contrast_ink(bg, 96, 255, 50, 15)
            bw, bh = 9, 15
            batt_f = make_clean_digits_14(bw, bh, bfg, bmt, 13, outlined=True)
            pct_f = render_outlined_text("%", 11, bh, "bahnschrift.ttf", 12, bfg, (22, 22, 26) if bfg[0] > 140 else (240, 240, 244), sw=1)
            x_b, y_b = 102, 255
            for k, di in enumerate([11, 3]):
                prev = paste_colorkey(prev, batt_f[di], (x_b + 5 + k * bw, y_b))
            prev = paste_colorkey(prev, pct_f, (x_b + bw * 3 + 1, y_b))
            entries[2]["frames"] = [prev]
            entries.extend([
                {"type": 33, "w": bw, "h": bh, "x": x_b, "y": y_b, "anim_time": 0, "frames": batt_f},
                {"type": 34, "w": 11, "h": bh, "x": x_b + bw * 3 + 1, "y": y_b, "anim_time": 0, "frames": [pct_f]},
            ])
        return pack_save(entries, sn_no, name, prev, uid)

    # Family A: italic_top, italic_mid, italic_cat — art BG + unpacked italic HH:MM + English THU 05/08 + bottom 80%
    bg = fit_cover(bg_imgs[0])
    t_lid = 2 if mode == "italic_cat" else 1
    t_imgs = p.layer_imgs(t_lid)
    if mode in ("italic_top", "italic_cat"):
        tw, th, cw = 36, 56, 14
        y_t = 34 if mode == "italic_top" else 42
        y_dt = y_t + th + 6
    else:
        tw, th, cw = 28, 44, 12
        y_dt = 32
        y_t = 54
    x_hh = CX - tw * 2 - cw // 2
    x_mm = CX + cw // 2
    mt_t = sample_bg_matte(bg, x_hh, y_t, tw * 4 + cw, th)
    time_f = digits_14_from_rgba(t_imgs[:10], tw, th, mt_t, alpha_cut=48)
    col_im = rgba_matted_colorkey(t_imgs[10], cw, th, mt_t, alpha_cut=48)
    bg = paste_colorkey(bg, col_im, (CX - cw // 2, y_t))

    # Crisp English weekday + MM/DD (replacing Chinese 周四!)
    dfg, dmt = pick_contrast_ink(bg, 68, y_dt, 104, 16)
    wk_f = render_en_weekdays_14(34, 16, dfg, dmt, 13)
    dm_f = make_clean_digits_14(9, 15, dfg, dmt, 13, outlined=True)
    slash = render_outlined_text("/", 8, 15, "bahnschrift.ttf", 13, dfg, (22, 22, 26) if dfg[0] > 140 else (240, 240, 244), sw=1)
    bg = paste_colorkey(bg, slash, (128, y_dt))

    # Bottom battery % with auto-contrast
    bfg, bmt = pick_contrast_ink(bg, 98, 255, 50, 15)
    bw, bh = 9, 15
    batt_f = make_clean_digits_14(bw, bh, bfg, bmt, 13, outlined=True)
    pct_f = render_outlined_text("%", 11, bh, "bahnschrift.ttf", 12, bfg, (22, 22, 26) if bfg[0] > 140 else (240, 240, 244), sw=1)
    x_b, y_b = 102, 255

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[11], (68, y_dt))
    prev = paste_colorkey(prev, dm_f[3], (108, y_dt))
    prev = paste_colorkey(prev, dm_f[8], (117, y_dt))
    prev = paste_colorkey(prev, dm_f[3], (136, y_dt))
    prev = paste_colorkey(prev, dm_f[11], (145, y_dt))
    prev = paste_colorkey(prev, time_f[4], (x_hh, y_t))
    prev = paste_colorkey(prev, time_f[3], (x_hh + tw, y_t))
    prev = paste_colorkey(prev, time_f[4], (x_mm, y_t))
    prev = paste_colorkey(prev, time_f[9], (x_mm + tw, y_t))
    for k, di in enumerate([11, 3]):
        prev = paste_colorkey(prev, batt_f[di], (x_b + 5 + k * bw, y_b))
    prev = paste_colorkey(prev, pct_f, (x_b + bw * 3 + 1, y_b))

    entries = [
        {"type": 4,  "w": tw, "h": th, "x": x_hh, "y": y_t, "anim_time": 0, "frames": time_f},
        {"type": 5,  "w": tw, "h": th, "x": x_mm, "y": y_t, "anim_time": 0, "frames": time_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 11, "w": 9, "h": 15, "x": 108, "y": y_dt, "anim_time": 0, "frames": dm_f},
        {"type": 13, "w": 9, "h": 15, "x": 136, "y": y_dt, "anim_time": 0, "frames": dm_f},
        {"type": 15, "w": 34, "h": 16, "x": 68, "y": y_dt, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 33, "w": bw, "h": bh, "x": x_b, "y": y_b, "anim_time": 0, "frames": batt_f},
        {"type": 34, "w": 11, "h": bh, "x": x_b + bw * 3 + 1, "y": y_b, "anim_time": 0, "frames": [pct_f]},
    ]
    return pack_save(entries, sn_no, name, prev, uid)


# ==============================================================================
# 2. FITCLOUDPRO TBUI + PUSH COMPILER (11 dials -> 0x00F00080 .. 0x00F0008A)
# ==============================================================================
def rgb565_le_to_rgb(lo: int, hi: int) -> tuple[int, int, int]:
    v = lo | (hi << 8)
    return (((v >> 11) & 31) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31)


def decode_tbui_all(bin_path: Path) -> tuple[int, int, list[dict], dict[int, Image.Image]]:
    b = bin_path.read_bytes()
    pt = b.find(b"TBUI")
    w0, h0 = struct.unpack_from("<HH", b, pt + 0x20)
    o1, c1, s1, o2, c2, s2 = struct.unpack_from("<IHH IHH", b, pt + 0x40)
    widgets = []
    for i in range(c1):
        idx, kind, f2, sub, x, y, cx, cy, ref = struct.unpack_from("<BBBBHHHHI", b, pt + o1 + i * s1)
        widgets.append({"idx": idx, "kind": kind, "sub": sub, "x": x, "y": y, "cx": cx, "cy": cy, "ref": ref})
    imgs = {}
    for i in range(c2):
        iid, fmt, comp, w, h, rel = struct.unpack_from("<HBBHHI", b, pt + o2 + i * s2)
        p0 = pt + rel
        if fmt == 1 and comp == 4:
            im = Image.new("RGBA", (w, h), (0, 0, 0, 255))
            px = im.load()
            offs = struct.unpack_from(f"<{h}I", b, p0)
            for y in range(h):
                pos = pt + offs[y]; x = 0
                while x < w:
                    cnt, lo, hi = b[pos], b[pos + 1], b[pos + 2]; pos += 3
                    r, g, bl = rgb565_le_to_rgb(lo, hi)
                    for _ in range(cnt):
                        if x < w: px[x, y] = (r, g, bl, 255); x += 1
            imgs[iid] = im
        elif fmt == 11 and comp == 3:
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            px = im.load()
            offs = struct.unpack_from(f"<{h}I", b, p0 + 12)
            for y in range(h):
                pos = p0 + offs[y]; x = 0
                while x < w:
                    cnt, lo, hi, a = b[pos], b[pos + 1], b[pos + 2], b[pos + 3]; pos += 4
                    r, g, bl = rgb565_le_to_rgb(lo, hi)
                    for _ in range(cnt):
                        if x < w: px[x, y] = (r, g, bl, a); x += 1
            imgs[iid] = im
        elif fmt == 8 and comp == 4:
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            px = im.load()
            offs = struct.unpack_from(f"<{h}I", b, p0)
            for y in range(h):
                pos = pt + offs[y]; x = 0
                while x < w:
                    cnt, a = b[pos], b[pos + 1]; pos += 2
                    for _ in range(cnt):
                        if x < w: px[x, y] = (255, 255, 255, a); x += 1
            imgs[iid] = im
    return w0, h0, widgets, imgs


def tbui_hand_to_gts(im: Image.Image, wx: int, wy: int, wcx: int, wcy: int, sx: float, sy: float) -> tuple[Image.Image, int, int, int]:
    nw = max(4, min(250, int(round(im.width * sx))))
    nh = max(8, min(254, int(round(im.height * sy))))
    piv_y = max(0, min(nh - 1, int(round((wcy - wy) * sy))))
    hand_rgb = rgba_to_colorkey_hand(im, nw, nh, alpha_cut=76)
    return hand_rgb, nw, nh, piv_y


FC_SPECS = [
    ("FC-510036",  "Matte Obsidian Minimal", "tbui_analog"),
    ("FC-510037",  "Noir Roman Dress",       "tbui_analog_date"),
    ("FC-510011",  "Blush Gold Deco",        "tbui_analog"),
    ("FC-510040",  "Burgundy Leather Dial",  "tbui_analog"),
    ("FC-510030",  "Lunar Ring Analog",      "tbui_analog_ring"),
    ("FC-510009",  "Cloud Blob Type",        "tbui_blob"),
    ("FC-510013",  "Cyan Bold Digital",      "tbui_cyan_dig"),
    ("FC-1020036", "Sleek Ticks Digital",    "clean_ticks"),
    ("FC-1010007", "Ocean Dolphin Minimal",  "clean_dolphin"),
    ("FC-10008",   "Pop Color Block 0756",   "pop_block"),
    ("FC-10036",   "Hybrid Chrono LCD",      "hybrid_lcd"),
]


def compile_fitcloud_one(uid: str, name: str, mode: str, sn_no: int) -> dict:
    bp = BINS_DIR / f"{uid}.bin"
    if mode.startswith("tbui_"):
        w0, h0, widgets, imgs = decode_tbui_all(bp)
        sx, sy = SCREEN_W / w0, SCREEN_H / h0
        bg_w = next(w for w in widgets if w["kind"] == 0)
        bg = imgs[bg_w["ref"]].convert("RGB").resize((SCREEN_W, SCREEN_H), Image.Resampling.LANCZOS)
        prev = bg.copy()
        entries_by_id = {17: {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]}}

        if mode in ("tbui_analog", "tbui_analog_date", "tbui_analog_ring"):
            if mode == "tbui_analog_date":
                dw_w = next((w for w in widgets if w["kind"] == 2), None)
                if dw_w:
                    d_imgs = [imgs[dw_w["ref"] + k] for k in range(10) if (dw_w["ref"] + k) in imgs]
                    dw = max(6, int(round(d_imgs[0].width * sx)))
                    dh = max(8, int(round(d_imgs[0].height * sy)))
                    dx = int(round(dw_w["x"] * sx))
                    dy = int(round(dw_w["y"] * sy))
                    mt = sample_bg_matte(bg, dx, dy, dw * 2, dh)
                    df = digits_14_from_rgba(d_imgs, dw, dh, mt, alpha_cut=56)
                    entries_by_id[13] = {"type": 13, "w": dw, "h": dh, "x": dx, "y": dy, "anim_time": 0, "frames": df}
                    prev = paste_colorkey(prev, df[4], (dx, dy))
                    prev = paste_colorkey(prev, df[5], (dx + dw, dy))
            elif mode == "tbui_analog_ring":
                # Top steps (Type 25) + bottom calories (Type 30): img[0] is '.', real digits 0..9 are img[1..10]!
                d_imgs = [imgs[k] for k in range(1, 11) if k in imgs]
                dw, dh = 8, 10
                df = digits_14_from_rgba(d_imgs, dw, dh, BLACK, alpha_cut=56)
                entries_by_id[25] = {"type": 25, "w": dw, "h": dh, "x": CX - dw * 2 - 4, "y": 14, "anim_time": 0, "frames": df}
                entries_by_id[30] = {"type": 30, "w": dw, "h": dh, "x": CX - dw * 2, "y": 258, "anim_time": 0, "frames": df}
                for k, di in enumerate([4, 3, 6, 7, 12]):
                    prev = paste_colorkey(prev, df[di], (CX - dw * 2 - 4 + k * dw, 14))
                for k, di in enumerate([4, 3, 6]):
                    prev = paste_colorkey(prev, df[di], (CX - dw * 2 + 4 + k * dw, 258))

            for sub, gts_t, ang in [(6, 1, 305.0), (7, 2, 60.0), (8, 3, 195.0)]:
                hw = next((w for w in widgets if w["kind"] == 1 and w["sub"] == sub), None)
                if hw and hw["ref"] in imgs:
                    hs, w_h, h_h, piv = tbui_hand_to_gts(imgs[hw["ref"]], hw["x"], hw["y"], hw["cx"], hw["cy"], sx, sy)
                    entries_by_id[gts_t] = {"type": gts_t, "w": w_h, "h": h_h, "x": CX, "y": CY, "pivot_y": piv, "anim_time": 0, "frames": [hs]}
                    prev = composite_rotated_hand(prev, hs, piv, ang)

        elif mode == "tbui_blob":
            # FC-510009: 4 big white organic cloud digits (img[12..21] = full 0..9 HH, img[23..32] = full 0..9 MM)
            hh_imgs = [imgs[k] for k in range(12, 22) if k in imgs]
            mm_imgs = [imgs[k] for k in range(23, 33) if k in imgs]
            if len(hh_imgs) == 10 and len(mm_imgs) == 10:
                dw, dh = 104, 126
                x0, y_hh, y_mm = 16, 12, 142
                df_h = digits_14_from_rgba(hh_imgs, dw, dh, BLACK, alpha_cut=56)
                df_m = digits_14_from_rgba(mm_imgs, dw, dh, BLACK, alpha_cut=56)
                entries_by_id[4] = {"type": 4, "w": dw, "h": dh, "x": x0, "y": y_hh, "anim_time": 0, "frames": df_h}
                entries_by_id[5] = {"type": 5, "w": dw, "h": dh, "x": x0, "y": y_mm, "anim_time": 0, "frames": df_m}
                prev = paste_colorkey(prev, df_h[4], (x0, y_hh))
                prev = paste_colorkey(prev, df_h[3], (x0 + dw, y_hh))
                prev = paste_colorkey(prev, df_m[3], (x0, y_mm))
                prev = paste_colorkey(prev, df_m[12], (x0 + dw, y_mm))

        elif mode == "tbui_cyan_dig":
            # FC-510013: Giant cyan HH (top) + white MM (bottom) + Jun 23 Fri
            big_10_19 = [imgs[k] for k in range(10, 20) if k in imgs]
            big_20_29 = [imgs[k] for k in range(20, 30) if k in imgs]
            sm_0_9 = [imgs[k] for k in range(0, 10) if k in imgs]
            dw, dh = 70, 102
            x_t = CX - dw
            hh_f = digits_14_from_rgba(big_10_19, dw, dh, BLACK, alpha_cut=54)
            mm_f = digits_14_from_rgba(big_20_29 if len(big_20_29) == 10 else big_10_19, dw, dh, BLACK, alpha_cut=54)
            day_f = digits_14_from_rgba(sm_0_9, 10, 20, BLACK, alpha_cut=54)
            mn_f = [render_colorkey_text_frame(m, 34, 20, "bahnschrift.ttf", 15, (215, 222, 230), BLACK, axes=[600, 95]) for m in ["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"]] * 2
            wk_f = render_en_weekdays_14(34, 20, (215, 222, 230), BLACK, 15)
            entries_by_id[4] = {"type": 4, "w": dw, "h": dh, "x": x_t, "y": 20, "anim_time": 0, "frames": hh_f}
            entries_by_id[5] = {"type": 5, "w": dw, "h": dh, "x": x_t, "y": 124, "anim_time": 0, "frames": mm_f}
            entries_by_id[12] = {"type": 12, "w": 34, "h": 20, "x": 68, "y": 240, "anim_time": 0, "frames": mn_f}
            entries_by_id[13] = {"type": 13, "w": 10, "h": 20, "x": 108, "y": 240, "anim_time": 0, "frames": day_f}
            entries_by_id[15] = {"type": 15, "w": 34, "h": 20, "x": 136, "y": 240, "anim_time": 0, "frames": wk_f}
            prev = paste_colorkey(prev, hh_f[3], (x_t, 20))
            prev = paste_colorkey(prev, hh_f[12], (x_t + dw, 20))
            prev = paste_colorkey(prev, mm_f[5], (x_t, 124))
            prev = paste_colorkey(prev, mm_f[3], (x_t + dw, 124))
            prev = paste_colorkey(prev, mn_f[5], (68, 240))
            prev = paste_colorkey(prev, day_f[5], (108, 240))
            prev = paste_colorkey(prev, day_f[6], (118, 240))
            prev = paste_colorkey(prev, wk_f[12], (136, 240))

        entries_by_id[10] = {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]}
        entries = [entries_by_id[k] for k in sorted(entries_by_id.keys())]
        return pack_save(entries, sn_no, name, prev, uid)

    # Clean faithful builds for the 4 special FitCloudPro dials (PA01 & PUSH) using their verified preview BG/palette + live QCY GTS widgets!
    src_prev = Image.open(MA / "previews" / "fitcloud" / f"{uid[3:]}.png").convert("RGB")
    bg_ref = fit_cover(src_prev)

    if mode == "clean_ticks":
        # FC-1020036: 100% NATIVE unpacked PA sprites (clean 240x284 tick-ring BG + original 53x70 HH/MM + 12x18 small digits + EN weekdays)!
        pa_dir = PICKS_DIR / "unpacked_fc_pa" / uid
        bg = fit_cover(Image.open(pa_dir / "pa_041_240x284.png").convert("RGB"))
        hh_raw = [Image.open(pa_dir / f"pa_{i:03d}_53x70.png").convert("RGBA") for i in range(21, 31)]
        mm_raw = [Image.open(pa_dir / f"pa_{i:03d}_53x70.png").convert("RGBA") for i in range(31, 41)]
        sm_raw = [Image.open(pa_dir / f"pa_{i:03d}_12x18.png").convert("RGBA") for i in range(0, 10)]
        dw, dh = 52, 68
        hh_f = digits_14_from_rgba(hh_raw, dw, dh, BLACK, alpha_cut=48)
        mm_f = digits_14_from_rgba(mm_raw, dw, dh, BLACK, alpha_cut=48)
        day_f = digits_14_from_rgba(sm_raw, 11, 17, BLACK, alpha_cut=48)
        hr_f = digits_14_from_rgba(sm_raw, 11, 17, BLACK, alpha_cut=48)
        wk_f = render_en_weekdays_14(38, 17, (185, 192, 204), BLACK, 14)
        x_t = CX - dw
        prev = bg.copy()
        prev = paste_colorkey(prev, wk_f[10], (82, 38))
        prev = paste_colorkey(prev, day_f[3], (126, 38))
        prev = paste_colorkey(prev, day_f[9], (137, 38))
        prev = paste_colorkey(prev, hh_f[3], (x_t, 64))
        prev = paste_colorkey(prev, hh_f[12], (x_t + dw, 64))
        prev = paste_colorkey(prev, mm_f[7], (x_t, 140))
        prev = paste_colorkey(prev, mm_f[3], (x_t + dw, 140))
        for k, di in enumerate([4, 3, 7]):
            prev = paste_colorkey(prev, hr_f[di], (108 + k * 11, 224))
        entries = [
            {"type": 4,  "w": dw, "h": dh, "x": x_t, "y": 64, "anim_time": 0, "frames": hh_f},
            {"type": 5,  "w": dw, "h": dh, "x": x_t, "y": 140, "anim_time": 0, "frames": mm_f},
            {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
            {"type": 13, "w": 11, "h": 17, "x": 126, "y": 38, "anim_time": 0, "frames": day_f},
            {"type": 15, "w": 38, "h": 17, "x": 82, "y": 38, "anim_time": 0, "frames": wk_f},
            {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
            {"type": 19, "w": 11, "h": 17, "x": 108, "y": 224, "anim_time": 0, "frames": hr_f},
        ]
        return pack_save(entries, sn_no, name, prev, uid)

    if mode == "clean_dolphin":
        # FC-1010007: 100% NATIVE unpacked PA sprites (clean 320x386 dolphin BG + original 38x62 HH/MM + 14x22 day digits)!
        pa_dir = PICKS_DIR / "unpacked_fc_pa" / uid
        bg = fit_cover(Image.open(pa_dir / "pa_030_320x386.png").convert("RGB"))
        hh_raw = [Image.open(pa_dir / f"pa_{i:03d}_38x62.png").convert("RGBA") for i in range(10, 20)]
        mm_raw = [Image.open(pa_dir / f"pa_{i:03d}_38x62.png").convert("RGBA") for i in range(20, 30)]
        sm_raw = [Image.open(pa_dir / f"pa_{i:03d}_14x22.png").convert("RGBA") for i in range(0, 10)]
        dw, dh = 29, 46
        x_t = 48
        hh_f = digits_14_from_rgba(hh_raw, dw, dh, BLACK, alpha_cut=48)
        mm_f = digits_14_from_rgba(mm_raw, dw, dh, BLACK, alpha_cut=48)
        day_f = digits_14_from_rgba(sm_raw, 11, 16, BLACK, alpha_cut=48)
        wk_f = render_en_weekdays_14(36, 16, (218, 224, 232), BLACK, 14)
        prev = bg.copy()
        prev = paste_colorkey(prev, hh_f[3], (x_t, 20))
        prev = paste_colorkey(prev, hh_f[12], (x_t + dw, 20))
        prev = paste_colorkey(prev, mm_f[7], (x_t, 70))
        prev = paste_colorkey(prev, mm_f[3], (x_t + dw, 70))
        prev = paste_colorkey(prev, wk_f[10], (48, 122))
        prev = paste_colorkey(prev, day_f[3], (90, 122))
        prev = paste_colorkey(prev, day_f[9], (101, 122))
        entries = [
            {"type": 4,  "w": dw, "h": dh, "x": x_t, "y": 20, "anim_time": 0, "frames": hh_f},
            {"type": 5,  "w": dw, "h": dh, "x": x_t, "y": 70, "anim_time": 0, "frames": mm_f},
            {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
            {"type": 13, "w": 11, "h": 16, "x": 90, "y": 122, "anim_time": 0, "frames": day_f},
            {"type": 15, "w": 36, "h": 16, "x": 48, "y": 122, "anim_time": 0, "frames": wk_f},
            {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        ]
        return pack_save(entries, sn_no, name, prev, uid)

    if mode == "pop_block":
        # FC-10008: Giant Pop Art block digits using RLE-compressed Type 4 (Vibrant Coral-Orange HH) + Type 5 (Electric Cyan MM) (<120 KB!)
        bg = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
        dw, dh = 108, 126
        def pop_set(col):
            return [render_outlined_text(c, dw, dh, "ariblk.ttf", 112, col, (16, 16, 20), sw=1) for c in ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]]
        f_hh = pop_set((255, 112, 34))
        f_mm = pop_set((32, 184, 255))
        x1, y1, y2 = 12, 12, 142
        prev = bg.copy()
        prev = paste_colorkey(prev, f_hh[3], (x1, y1))
        prev = paste_colorkey(prev, f_hh[10], (x1 + dw, y1))
        prev = paste_colorkey(prev, f_mm[8], (x1, y2))
        prev = paste_colorkey(prev, f_mm[9], (x1 + dw, y2))
        entries = [
            {"type": 4,  "w": dw, "h": dh, "x": x1, "y": y1, "anim_time": 0, "frames": f_hh},
            {"type": 5,  "w": dw, "h": dh, "x": x1, "y": y2, "anim_time": 0, "frames": f_mm},
            {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
            {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        ]
        return pack_save(entries, sn_no, name, prev, uid)

    # hybrid_lcd (FC-10036): Authentic olive-gray retro LCD shell from preview with clean live HH:MM:SS + WED MM-DD + Steps + Batt!
    bg = bg_ref.copy()
    lcd_bg = sample_bg_matte(bg, 100, 140, 20, 12)
    ink = (26, 30, 26)
    dr = ImageDraw.Draw(bg)
    # Clear old static digits on LCD panels cleanly with exact LCD olive tone (extend right to x=234 to erase leftover '2')
    dr.rectangle([(48, 66), (210, 94)], fill=lcd_bg)   # WED 04-06
    dr.rectangle([(42, 108), (234, 166)], fill=lcd_bg)  # 09:40 52
    dr.text((104, 134), ":", font=load_font("bahnschrift.ttf", 40, axes=[700, 100]), fill=ink, anchor="mm")
    dr.text((156, 80), "-", font=load_font("bahnschrift.ttf", 18, axes=[650, 100]), fill=ink, anchor="mm")

    tw, th = 26, 46
    sw_s, sh_s = 13, 24
    def lcd_digits(w, h, fsz):
        out = []
        fnt = load_font("bahnschrift.ttf", fsz, axes=[650, 95])
        for c in ["-", ".", "/", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]:
            im = Image.new("RGB", (w, h), lcd_bg)
            d0 = ImageDraw.Draw(im)
            bb = d0.textbbox((0, 0), c, font=fnt)
            d0.text(((w - (bb[2] - bb[0])) // 2 - bb[0], (h - (bb[3] - bb[1])) // 2 - bb[1]), c, font=fnt, fill=ink)
            out.append(im)
        return out

    t_f = lcd_digits(tw, th, 44)
    s_f = lcd_digits(sw_s, sh_s, 22)
    d_f = lcd_digits(12, 20, 18)
    wk_f = []
    f_wk = load_font("bahnschrift.ttf", 18, axes=[650, 95])
    for dname in ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"] * 2:
        im = Image.new("RGB", (46, 22), lcd_bg)
        d0 = ImageDraw.Draw(im)
        bb = d0.textbbox((0, 0), dname, font=f_wk)
        d0.text(((46 - (bb[2] - bb[0])) // 2 - bb[0], (22 - (bb[3] - bb[1])) // 2 - bb[1]), dname, font=f_wk, fill=ink)
        wk_f.append(im)
    trig = [Image.new("RGB", (2, 2), BLACK), Image.new("RGB", (2, 2), BLACK)]

    prev = bg.copy()
    prev = paste_colorkey(prev, wk_f[10], (56, 70))
    prev = paste_colorkey(prev, d_f[3], (124, 71))
    prev = paste_colorkey(prev, d_f[7], (136, 71))
    prev = paste_colorkey(prev, d_f[3], (164, 71))
    prev = paste_colorkey(prev, d_f[9], (176, 71))
    prev = paste_colorkey(prev, t_f[3], (46, 114))
    prev = paste_colorkey(prev, t_f[12], (72, 114))
    prev = paste_colorkey(prev, t_f[7], (112, 114))
    prev = paste_colorkey(prev, t_f[3], (138, 114))
    prev = paste_colorkey(prev, s_f[8], (174, 134))
    prev = paste_colorkey(prev, s_f[5], (187, 134))

    entries = [
        {"type": 4,  "w": tw, "h": th, "x": 46, "y": 114, "anim_time": 0, "frames": t_f},
        {"type": 5,  "w": tw, "h": th, "x": 112, "y": 114, "anim_time": 0, "frames": t_f},
        {"type": 6,  "w": sw_s, "h": sh_s, "x": 174, "y": 134, "anim_time": 0, "frames": s_f},
        {"type": 10, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [prev]},
        {"type": 11, "w": 12, "h": 20, "x": 124, "y": 71, "anim_time": 0, "frames": d_f},
        {"type": 13, "w": 12, "h": 20, "x": 164, "y": 71, "anim_time": 0, "frames": d_f},
        {"type": 15, "w": 46, "h": 22, "x": 56, "y": 70, "anim_time": 0, "frames": wk_f},
        {"type": 17, "w": SCREEN_W, "h": SCREEN_H, "x": 0, "y": 0, "anim_time": 0, "frames": [bg]},
        {"type": 29, "w": 2, "h": 2, "x": 0, "y": 0, "anim_time": 500, "frames": trig},
    ]
    return pack_save(entries, sn_no, name, prev, uid)


def main():
    sn = 0x00F0006F
    results = []

    print("=== COMPILING 17 LEWEAR PRO DIALS ===", flush=True)
    for uid, name, mode in LW_SPECS:
        r = compile_lewear_one(uid, name, mode, sn)
        results.append(r)
        print(f"  OK {uid:12s} -> {r['snNoHex']} {name:24s} ({r['size_kb']:5.1f} KB)", flush=True)
        sn += 1

    print("\n=== COMPILING 11 FITCLOUDPRO DIALS ===", flush=True)
    for uid, name, mode in FC_SPECS:
        r = compile_fitcloud_one(uid, name, mode, sn)
        results.append(r)
        print(f"  OK {uid:12s} -> {r['snNoHex']} {name:24s} ({r['size_kb']:5.1f} KB)", flush=True)
        sn += 1

    out_json = PICKS_DIR / "compiled_lw_fc.json"
    out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nCompiled {len(results)} dials (next snNo = 0x{sn:08X}). Saved {out_json}", flush=True)

    # Render QA contact sheets (2 sheets of 14 dials)
    cols, cw, ch = 6, 200, 256
    for s in range(math.ceil(len(results) / 18)):
        chunk = results[s*18 : (s+1)*18]
        rows = math.ceil(len(chunk) / cols)
        sh = Image.new("RGB", (cols*cw + 12, rows*ch + 12), (14, 15, 20))
        dr = ImageDraw.Draw(sh)
        for ci, r in enumerate(chunk):
            rr, cc = divmod(ci, cols)
            x0, y0 = 6 + cc*cw, 6 + rr*ch
            dr.rectangle([x0+2, y0+2, x0+cw-2, y0+ch-2], fill=(24,26,34), outline=(54,60,76))
            im = Image.open(CUSTOM_DIR / r["preview"]).convert("RGB").resize((180, 210), Image.Resampling.LANCZOS)
            sh.paste(im, (x0+10, y0+6))
            dr.text((x0+10, y0+220), f"{r['uid']} {r['name'][:14]}", fill=(240,240,240))
            dr.text((x0+10, y0+236), f"{r['snNoHex']} | {r['size_kb']:.0f} KB", fill=(130,220,175))
        p = PICKS_DIR / f"qa_lw_fc_{s+1}.jpg"
        sh.save(p, "JPEG", quality=90)
        print(f"Saved {p}", flush=True)


if __name__ == "__main__":
    main()
