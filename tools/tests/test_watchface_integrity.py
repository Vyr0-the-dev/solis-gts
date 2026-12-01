"""Structural integrity tests for compiled watchfaces under watchfaces/custom/."""

from __future__ import annotations

import importlib.util
import json
import struct
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CUSTOM_WATCHFACES_DIR = REPO_ROOT / "watchfaces" / "custom"
CATALOG_PATH = CUSTOM_WATCHFACES_DIR / "catalog.json"
CODEC_PATH = REPO_ROOT / "watchfaces" / "builders" / "rle_codec.py"

_spec = importlib.util.spec_from_file_location("rle_codec_integrity", CODEC_PATH)
_codec = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_codec)

HEADER_SIZE = 24
ENTRY_SIZE = 24
SEPARATOR_SIZE = 2
MAX_WATCHFACE_BYTES = 1_048_576
EXPECTED_WIDTH = 240
EXPECTED_HEIGHT = 280


def parse_watchface_binary(bin_path: Path) -> dict:
    data = bin_path.read_bytes()
    if len(data) < HEADER_SIZE + SEPARATOR_SIZE:
        raise ValueError(f"{bin_path.name} is too small ({len(data)} bytes)")

    sn_no = struct.unpack_from("<I", data, 0)[0]
    payload_size = struct.unpack_from("<I", data, 4)[0]
    stored_crc = struct.unpack_from("<I", data, 8)[0]
    width, height = struct.unpack_from("<HH", data, 12)
    screen_type = data[16]
    has_bg = data[17]
    is_valid = data[18]
    compression_mode = data[19]
    computed_crc = zlib.crc32(data[HEADER_SIZE:]) & 0xFFFFFFFF

    entries = []
    offset = HEADER_SIZE
    while offset + ENTRY_SIZE <= len(data):
        type_id = struct.unpack_from("<H", data, offset)[0]
        if type_id == 0:
            break
        ew = struct.unpack_from("<H", data, offset + 2)[0]
        pic_start = struct.unpack_from("<I", data, offset + 4)[0]
        eh = struct.unpack_from("<H", data, offset + 8)[0]
        ex = struct.unpack_from("<H", data, offset + 10)[0]
        ey = struct.unpack_from("<H", data, offset + 12)[0]
        anim_time = struct.unpack_from("<H", data, offset + 14)[0]
        anim_cnt = data[offset + 16]
        entries.append(
            {
                "type": type_id,
                "w": ew,
                "h": eh,
                "x": ex,
                "y": ey,
                "pic_start": pic_start,
                "anim_time": anim_time,
                "anim_cnt": anim_cnt,
            }
        )
        offset += ENTRY_SIZE

    separator = data[offset : offset + SEPARATOR_SIZE]
    pixel_start = offset + SEPARATOR_SIZE

    return {
        "raw": data,
        "size": len(data),
        "sn_no": sn_no,
        "payload_size": payload_size,
        "stored_crc": stored_crc,
        "computed_crc": computed_crc,
        "width": width,
        "height": height,
        "screen_type": screen_type,
        "has_bg": has_bg,
        "is_valid": is_valid,
        "compression_mode": compression_mode,
        "entries": entries,
        "separator": separator,
        "pixel_start": pixel_start,
    }


class CustomWatchfaceIntegrityTests(unittest.TestCase):
    def test_custom_watchface_corpus_and_catalog_match(self) -> None:
        self.assertTrue(CATALOG_PATH.exists(), "watchfaces/custom/catalog.json missing")
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        entries = catalog["watchfaces"]
        self.assertGreaterEqual(len(entries), 20)

        bins = sorted(CUSTOM_WATCHFACES_DIR.rglob("*.bin"))
        self.assertEqual(len(bins), len(entries), "Custom watchface .bin count must match catalog.json")

        seen_sn: set[int] = set()
        for item in entries:
            bin_path = CUSTOM_WATCHFACES_DIR / item["file"]
            self.assertTrue(bin_path.exists(), f"Missing catalog watchface {bin_path}")
            parsed = parse_watchface_binary(bin_path)
            self.assertEqual(parsed["sn_no"], item["snNo"], f"{bin_path.name} sn_no mismatch with catalog")
            self.assertNotEqual(parsed["sn_no"], 0, f"{bin_path.name} must have non-zero sn_no")
            self.assertNotIn(parsed["sn_no"], seen_sn, f"Duplicate sn_no {parsed['sn_no']:#x}")
            seen_sn.add(parsed["sn_no"])

    def test_all_custom_watchfaces_pass_binary_and_rle_contract(self) -> None:
        bins = sorted(CUSTOM_WATCHFACES_DIR.rglob("*.bin"))
        for bin_path in bins:
            with self.subTest(watchface=bin_path.name):
                parsed = parse_watchface_binary(bin_path)
                data = parsed["raw"]
                comp_mode = parsed["compression_mode"]

                self.assertLessEqual(parsed["size"], MAX_WATCHFACE_BYTES)
                self.assertEqual(parsed["payload_size"], parsed["size"] - HEADER_SIZE)
                self.assertEqual(parsed["stored_crc"], parsed["computed_crc"])
                self.assertEqual((parsed["width"], parsed["height"]), (EXPECTED_WIDTH, EXPECTED_HEIGHT))
                self.assertEqual(parsed["screen_type"], 1)
                self.assertEqual(parsed["has_bg"], 1)
                self.assertEqual(comp_mode, 2, "All custom watchfaces should ship hardware RLE (header[19]=2)")
                self.assertEqual(parsed["separator"], b"\x00\x00")

                type_ids = [entry["type"] for entry in parsed["entries"]]
                self.assertEqual(type_ids, sorted(type_ids), "Entry type IDs must be strictly ascending")
                self.assertEqual(len(type_ids), len(set(type_ids)), "Duplicate entry type IDs")
                self.assertIn(10, type_ids, "Gallery preview (Type 10) missing")
                self.assertIn(17, type_ids, "Active background (Type 17) missing")

                expected_addr = parsed["pixel_start"]
                for entry in parsed["entries"]:
                    self.assertEqual(
                        entry["pic_start"],
                        expected_addr,
                        f"Address chain broken at type {entry['type']}",
                    )
                    frame_count = max(entry["anim_cnt"], 1)
                    if comp_mode in (2, 3) and _codec.is_compressed_type_id(entry["type"]):
                        pos = expected_addr
                        for _ in range(frame_count):
                            frame_body_len = struct.unpack_from("<I", data, pos)[0]
                            pos += 4 + frame_body_len
                        expected_addr = pos
                    else:
                        expected_addr += entry["w"] * entry["h"] * 2 * frame_count

                self.assertEqual(expected_addr, parsed["size"], "Pixel payload does not terminate cleanly at EOF")

    def test_layout_and_feature_invariants(self) -> None:
        # 1. FeazOS: live Type 6 seconds, dynamic Month (12), HR (19) below Steps (25), blinking '_' cursor (29), no 100% battery overlap
        feaz = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "FeazOS" / "FeazOS.bin")
        f_by_t = {e["type"]: e for e in feaz["entries"]}
        self.assertIn(6, f_by_t, "FeazOS must include live Type 6 seconds")
        self.assertEqual(f_by_t[12]["anim_cnt"], 24)
        self.assertLess(f_by_t[25]["y"], f_by_t[19]["y"], "Steps (25) must sit on [STEP] line above HR (19)")
        self.assertEqual(f_by_t[29]["anim_cnt"], 2)
        self.assertGreaterEqual(f_by_t[29]["anim_time"], 100)
        self.assertGreaterEqual(f_by_t[34]["x"], f_by_t[33]["x"] + 3 * f_by_t[33]["w"])

        # 2. G3 Digital: live Type 6 + animated trigger (29), dynamic AM/PM (16), zero 100% battery overlap
        g3 = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "G3 Digital" / "G3_Digital.bin")
        g_by_t = {e["type"]: e for e in g3["entries"]}
        self.assertIn(6, g_by_t)
        self.assertEqual(g_by_t[16]["anim_cnt"], 4)
        self.assertGreaterEqual(g_by_t[29]["anim_cnt"], 2)
        self.assertGreaterEqual(g_by_t[29]["anim_time"], 100)
        self.assertGreaterEqual(g_by_t[34]["x"], g_by_t[33]["x"] + 3 * g_by_t[33]["w"])

        # 3. Digital Sport: live Type 6 + animated trigger (29)
        ds = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "Digital Sport" / "Digital_Sport.bin")
        d_by_t = {e["type"]: e for e in ds["entries"]}
        self.assertIn(6, d_by_t)
        self.assertGreaterEqual(d_by_t[29]["anim_cnt"], 2)
        self.assertGreaterEqual(d_by_t[29]["anim_time"], 100)

        # 4. Banksy Cleaner: zero 100% battery overlap
        bk = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "Banksy Cleaner" / "Banksy_Cleaner.bin")
        b_by_t = {e["type"]: e for e in bk["entries"]}
        self.assertGreaterEqual(b_by_t[34]["x"], b_by_t[33]["x"] + 3 * b_by_t[33]["w"])

        # 5. Lunar Depth: live Type 6 + trigger (29), dynamic Month (12), depth overlay (49), zero 100% overlap
        ld = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "Lunar Depth" / "Lunar_Depth.bin")
        l_by_t = {e["type"]: e for e in ld["entries"]}
        self.assertIn(6, l_by_t)
        self.assertEqual(l_by_t[12]["anim_cnt"], 24)
        self.assertGreaterEqual(l_by_t[29]["anim_cnt"], 2)
        self.assertGreaterEqual(l_by_t[29]["anim_time"], 100)
        self.assertIn(49, l_by_t)
        self.assertGreaterEqual(l_by_t[34]["x"], l_by_t[33]["x"] + 3 * l_by_t[33]["w"])

        # 6. Nocturne Editorial: live Type 6 + trigger (29), dynamic Month (12), HR (19), Steps (25), zero 100% overlap
        ne = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "Nocturne Editorial" / "Nocturne_Editorial.bin")
        n_by_t = {e["type"]: e for e in ne["entries"]}
        self.assertIn(6, n_by_t)
        self.assertEqual(n_by_t[12]["anim_cnt"], 24)
        self.assertIn(19, n_by_t)
        self.assertIn(25, n_by_t)
        self.assertGreaterEqual(n_by_t[29]["anim_cnt"], 2)
        self.assertGreaterEqual(n_by_t[29]["anim_time"], 100)
        self.assertGreaterEqual(n_by_t[34]["x"], n_by_t[33]["x"] + 3 * n_by_t[33]["w"])

        # 7. Nothing Dot: live Type 6 + pulsing red LED (29), dynamic Month (12), zero 100% overlap
        nd = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "Nothing Dot" / "Nothing_Dot.bin")
        nd_t = {e["type"]: e for e in nd["entries"]}
        self.assertIn(6, nd_t)
        self.assertEqual(nd_t[12]["anim_cnt"], 24)
        self.assertEqual(nd_t[29]["anim_cnt"], 2)
        self.assertGreaterEqual(nd_t[29]["anim_time"], 100)
        self.assertGreaterEqual(nd_t[34]["x"], nd_t[33]["x"] + 3 * nd_t[33]["w"])

        # 8. Sumi-e Depth: live Type 6 + trigger (29), dynamic Month (12), Type 49 depth overlay, zero 100% overlap
        sd = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "Sumi-e Depth" / "Sumi-e_Depth.bin")
        sd_t = {e["type"]: e for e in sd["entries"]}
        self.assertIn(6, sd_t)
        self.assertEqual(sd_t[12]["anim_cnt"], 24)
        self.assertIn(49, sd_t)
        self.assertGreaterEqual(sd_t[29]["anim_cnt"], 2)
        self.assertGreaterEqual(sd_t[29]["anim_time"], 100)
        self.assertGreaterEqual(sd_t[34]["x"], sd_t[33]["x"] + 3 * sd_t[33]["w"])

        # 9. Cartier Santos: native raw analog hands (1/2/3 at 120,140), dynamic Month/Day/Weekday (12/13/15), zero 100% overlap
        cs = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "Cartier Santos" / "Cartier_Santos.bin")
        cs_t = {e["type"]: e for e in cs["entries"]}
        for hand_t in (1, 2, 3):
            self.assertIn(hand_t, cs_t)
            self.assertEqual((cs_t[hand_t]["x"], cs_t[hand_t]["y"]), (120, 140))
        self.assertEqual(cs_t[12]["anim_cnt"], 24)
        self.assertEqual(cs_t[13]["anim_cnt"], 14)
        self.assertEqual(cs_t[15]["anim_cnt"], 14)
        self.assertGreaterEqual(cs_t[34]["x"], cs_t[33]["x"] + 3 * cs_t[33]["w"])

        # 10. Glashutte Seventies: native raw analog hands (1/2/3), giant Panorama Date (13), dynamic Month/Weekday, zero 100% overlap
        gs = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "Glashutte Seventies" / "Glashutte_Seventies.bin")
        gs_t = {e["type"]: e for e in gs["entries"]}
        for hand_t in (1, 2, 3):
            self.assertIn(hand_t, gs_t)
            self.assertEqual((gs_t[hand_t]["x"], gs_t[hand_t]["y"]), (120, 140))
        self.assertEqual(gs_t[12]["anim_cnt"], 24)
        self.assertEqual(gs_t[13]["anim_cnt"], 14)
        self.assertEqual(gs_t[15]["anim_cnt"], 14)
        self.assertGreaterEqual(gs_t[34]["x"], gs_t[33]["x"] + 3 * gs_t[33]["w"])

        # 11. Apple Flux: single-column hourly minute tide (Type 5 240x212 RLE -> Types 57..60 raw), live Type 6 + trigger (29), zero 100% overlap
        af = parse_watchface_binary(CUSTOM_WATCHFACES_DIR / "Apple Flux" / "Apple_Flux.bin")
        af_t = {e["type"]: e for e in af["entries"]}
        self.assertIn(6, af_t)
        self.assertEqual((af_t[5]["w"], af_t[5]["h"], af_t[5]["anim_cnt"]), (240, 212, 14))
        self.assertEqual(af_t[12]["anim_cnt"], 24)
        self.assertIn(19, af_t)
        self.assertIn(25, af_t)
        self.assertGreaterEqual(af_t[29]["anim_cnt"], 2)
        self.assertGreaterEqual(af_t[29]["anim_time"], 100)
        self.assertGreaterEqual(af_t[34]["x"], af_t[33]["x"] + 3 * af_t[33]["w"])
        for core_t in (57, 58, 59, 60):
            self.assertIn(core_t, af_t)
            self.assertEqual(af_t[core_t]["anim_cnt"], 14)


if __name__ == "__main__":
    unittest.main()
