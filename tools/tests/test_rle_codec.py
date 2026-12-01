"""Unit tests for hardware RLE watchface codec (watchfaces/builders/rle_codec.py)."""

from __future__ import annotations

import importlib.util
import struct
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CODEC_PATH = REPO_ROOT / "watchfaces" / "builders" / "rle_codec.py"
CUSTOM_DIR = REPO_ROOT / "watchfaces" / "custom"

_spec = importlib.util.spec_from_file_location("rle_codec", CODEC_PATH)
_codec = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_codec)


class RleCodecTests(unittest.TestCase):
    def test_type_id_compression_classification_matches_apk_and_firmware(self) -> None:
        # Always raw: 1..3, 35..46, 52..70
        for raw_tid in list(range(1, 4)) + list(range(35, 47)) + list(range(52, 71)):
            self.assertFalse(_codec.is_compressed_type_id(raw_tid), f"Type {raw_tid} must stay raw")
        # Compressible: 4..34, 47..51
        for comp_tid in list(range(4, 35)) + list(range(47, 52)):
            self.assertTrue(_codec.is_compressed_type_id(comp_tid), f"Type {comp_tid} must compress")

    def test_single_frame_roundtrip_flat_and_checkerboard_and_long_runs(self) -> None:
        # 1. Flat black 240x280 -> extreme compression
        flat = b"\x00\x00" * (240 * 280)
        enc_flat = _codec.encode_frame_rle(flat, 240, 280)
        self.assertLess(len(enc_flat), 4000)
        self.assertEqual(_codec.decode_frame_rle(enc_flat, 240, 280), flat)

        # 2. 300-pixel wide solid row (>255 run length split check)
        wide_solid = b"\xf8\x00" * (300 * 4)
        enc_wide = _codec.encode_frame_rle(wide_solid, 300, 4)
        self.assertEqual(_codec.decode_frame_rle(enc_wide, 300, 4), wide_solid)

        # 3. 260-pixel alternating row (>255 distinct runs per group split check)
        alt_row = b"".join(struct.pack(">H", i & 0xFFFF) for i in range(260))
        alt = alt_row * 3
        enc_alt = _codec.encode_frame_rle(alt, 260, 3)
        self.assertEqual(_codec.decode_frame_rle(enc_alt, 260, 3), alt)

    def test_lossless_roundtrip_on_all_6_custom_watchfaces(self) -> None:
        bins = sorted(CUSTOM_DIR.rglob("*.bin"))
        self.assertGreaterEqual(len(bins), 6)
        for bin_path in bins:
            with self.subTest(watchface=bin_path.name):
                blob = bin_path.read_bytes()
                if blob[19] in (2, 3):
                    raw = _codec.decompress_watchface_bin(blob)
                    recompressed = _codec.compress_watchface_bin(raw, compression_mode=blob[19])
                    self.assertEqual(recompressed, blob, "Decompress->recompress must be byte-identical")
                    comp = blob
                else:
                    raw = blob
                    comp = _codec.compress_watchface_bin(raw, compression_mode=2)

                self.assertIn(comp[19], (2, 3))
                self.assertEqual(
                    struct.unpack_from("<I", comp, 8)[0],
                    zlib.crc32(comp[24:]) & 0xFFFFFFFF,
                )
                self.assertEqual(struct.unpack_from("<I", comp, 4)[0], len(comp) - 24)

                # Decompress back and verify pixel/body byte-identity (original header[19] may be 0 or 1)
                restored = _codec.decompress_watchface_bin(comp)
                self.assertEqual(restored[:19], raw[:19])
                self.assertEqual(restored[20:24], raw[20:24])
                self.assertEqual(restored[24:], raw[24:])


if __name__ == "__main__":
    unittest.main()
