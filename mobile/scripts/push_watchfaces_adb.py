#!/usr/bin/env python3
"""
Zero-Rebuild ADB Watchface Sync for SOLIS (com.solis.solis_gts).

Pushes all custom watchfaces (or only specified names/snNoHex filters) directly to:
  /sdcard/Android/data/com.solis.solis_gts/files/watchfaces/
so SOLIS picks them up instantly on launch or pull-to-refresh — NO Flutter/APK rebuild needed!
"""

from __future__ import annotations

import argparse
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC_CUSTOM = ROOT / "watchfaces" / "custom"
REMOTE_DIR = "/sdcard/Android/data/com.solis.solis_gts/files/watchfaces"


def detect_is_animated(bin_path: Path) -> bool:
    try:
        data = bin_path.read_bytes()
        if len(data) < 48:
            return False
        off = 24
        while off + 24 <= len(data):
            tid = struct.unpack_from("<H", data, off)[0]
            if tid == 0:
                break
            anim_cnt = data[off + 16]
            if tid in (17, 24) and anim_cnt > 1:
                return True
            off += 24
    except Exception:
        pass
    return False


def run_adb(*args: str) -> None:
    cmd = ["adb", *args]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"adb {' '.join(args)} failed:\n{res.stderr or res.stdout}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Push watchfaces directly to SOLIS via ADB (no APK rebuild).")
    parser.add_argument("filters", nargs="*", help="Optional name or snNoHex substrings to push (default: all).")
    args = parser.parse_args()

    catalog = json.loads((SRC_CUSTOM / "catalog.json").read_text(encoding="utf-8"))
    run_adb("shell", "mkdir", "-p", REMOTE_DIR)

    entries: list[dict[str, object]] = []
    pushed = 0

    for idx, item in enumerate(catalog["watchfaces"]):
        slug = f"wf_{idx + 1:02d}_{item['name'].lower().replace(' ', '_').replace('-', '_')}"
        bin_name = f"{slug}.bin"
        prev_name = f"{slug}.png"
        src_bin = SRC_CUSTOM / item["file"]
        src_prev = SRC_CUSTOM / item["preview"]

        entries.append(
            {
                "id": slug,
                "snNo": item["snNo"],
                "snNoHex": item["snNoHex"],
                "name": item["name"],
                "binFile": bin_name,
                "previewFile": prev_name,
                "sizeBytes": src_bin.stat().st_size,
                "compressionMode": catalog.get("compressionMode", 2),
                "isAnimated": bool(item.get("isAnimated")) or detect_is_animated(src_bin),
            }
        )

        if args.filters:
            hay = f"{item['name']} {item['snNoHex']} {slug}".lower()
            if not any(f.lower() in hay for f in args.filters):
                continue

        run_adb("push", str(src_bin), f"{REMOTE_DIR}/{bin_name}")
        if src_prev.exists():
            run_adb("push", str(src_prev), f"{REMOTE_DIR}/{prev_name}")
        pushed += 1

    ext_catalog = {
        "schemaVersion": 1,
        "device": catalog["device"],
        "firmware": catalog["firmware"],
        "watchfaces": entries,
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump(ext_catalog, tf, indent=2, ensure_ascii=False)
        tmp_path = Path(tf.name)
    try:
        run_adb("push", str(tmp_path), f"{REMOTE_DIR}/catalog.json")
    finally:
        tmp_path.unlink(missing_ok=True)

    print(f"Zero-rebuild ADB sync complete: pushed {pushed} watchface(s) + catalog.json ({len(entries)} total) to {REMOTE_DIR}")
    print("Pull down to refresh in SOLIS -> Watchfaces (Kadranlar) to load immediately.")


if __name__ == "__main__":
    main()
