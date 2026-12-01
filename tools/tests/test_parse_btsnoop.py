import importlib.util
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[1] / "ble" / "parse_btsnoop.py"
_spec = importlib.util.spec_from_file_location("parse_btsnoop", MODULE_PATH)
_module = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_module)


class ParseAttReadGroupTests(unittest.TestCase):
    def test_malformed_attribute_length_returns_empty_entries(self):
        data = bytes([0x11, 0x03, 0x00, 0x00])

        self.assertEqual(_module.parse_att_read_grp(data), [])

    def test_complete_entry_returns_entry_list(self):
        data = bytes([0x11, 0x04, 0x0C, 0x00, 0x0B, 0x00, 0x18, 0x00])

        self.assertEqual(_module.parse_att_read_grp(data), [(0x000C, 0x000B, "")])

    def test_truncated_final_entry_is_ignored(self):
        data = bytes([0x11, 0x06, 0x0C, 0x00, 0x0B, 0x00])

        self.assertEqual(_module.parse_att_read_grp(data), [])


if __name__ == "__main__":
    unittest.main()
