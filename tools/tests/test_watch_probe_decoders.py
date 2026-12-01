"""Unit tests for tools/ble/watch_probe.py read-only packet decoders."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "ble" / "watch_probe.py"
_spec = importlib.util.spec_from_file_location("watch_probe", MODULE_PATH)
_probe = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_probe)


class WatchProbeDecoderTests(unittest.TestCase):
    def test_decode_ble5_info_34f1_big_endian_max_comm_len(self) -> None:
        raw = bytes.fromhex("00 f4 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 04 00")
        decoded = _probe.decode_ble5_info_34f1(raw)
        self.assertEqual(decoded["maxCommunicationLength"], 244)
        self.assertEqual(decoded["recommendedChunkPayloadBytes"], 241)

    def test_decode_feature_bitmap_33f1_live_capabilities(self) -> None:
        raw = bytes.fromhex("08 0a 64 2a 21 24 39 47 75 6b ff fe d9 21 00 5f 78 5b a1 cc")
        decoded = _probe.decode_feature_bitmap_33f1(raw)
        self.assertEqual(decoded["words"]["list1"], "0x5ba1cc")
        self.assertEqual(decoded["words"]["list7"], "0x00080a")
        caps = decoded["capabilities"]
        self.assertTrue(caps["weather7Day"])
        self.assertTrue(caps["songInfoPush"])
        self.assertTrue(caps["spo2Oxygen"])
        self.assertTrue(caps["bt3Calling"])
        self.assertTrue(caps["sosContacts"])
        self.assertFalse(caps["newParameterSettings"])

    def test_decode_dial_config_and_slot(self) -> None:
        cfg = _probe.decode_dial_config(
            bytes.fromhex("26 01 00 03 11 8d 00 f0 01 18 01 00 10 00 00 02 01 00 00 00")
        )
        self.assertEqual(cfg["activeDialId"], 201101)
        self.assertEqual(cfg["resolution"], "240x280")
        self.assertEqual(cfg["maxDialDataSizeBytes"], 1_048_576)
        self.assertEqual(cfg["watchFaceCount"], 1)

        empty_slot = _probe.decode_dial_slot(bytes.fromhex("26 05 00 ff ff ff ff"))
        self.assertTrue(empty_slot["isEmpty"])
        self.assertIsNone(empty_slot["dialId"])

    def test_decode_deep_read_only_responses(self) -> None:
        lang = _probe.decode_language_response(
            bytes.fromhex("af aa 02 00 00 00 00 00 00 00 00 00 00 00 00 80 00 e4 f3 ff")
        )
        self.assertEqual(lang["currentLanguageId"], 2)
        self.assertEqual(lang["supportedMaskHex"], "80 00 e4 f3 ff")

        qs = _probe.decode_quick_switch_response(bytes.fromhex("be 02 62 40" + "00" * 16))
        self.assertEqual(qs["subCommand"], 2)
        self.assertEqual(qs["flagsHex"], "62 40")

        bd = _probe.decode_realsil_bdaddr(bytes.fromhex("78 02 b7 e1 28 10 78 02 b7 e1 28 10"))
        self.assertEqual(bd["bleMac"], "78:02:B7:E1:28:10")
        self.assertTrue(bd["identical"])

        ppcp = _probe.decode_ppcp(b"\x00" * 8)
        self.assertTrue(ppcp["isAllZero"])

    def test_no_dangerous_opcodes_in_probe_getters(self) -> None:
        for _name, uuid, _wwr, cmd in _probe.CORE_GETTERS + _probe.DEEP_GETTERS:
            self.assertNotIn("ffd1", uuid)
            self.assertNotIn("6387", uuid)
            self.assertNotIn("6487", uuid)
            self.assertFalse(cmd.startswith(b"\x26\x02"))
            self.assertFalse(cmd.startswith(b"\x26\x03"))
            self.assertFalse(cmd.startswith(b"\x26\x06"))


if __name__ == "__main__":
    unittest.main()
