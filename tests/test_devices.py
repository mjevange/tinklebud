import tempfile
import unittest
from pathlib import Path

from tinklebud import devices
from tinklebud.settings_map import SettingsMap
from tests.fixtures import make_profile


class Detection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "profile").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_6x_from_firmware_newest_wins(self):
        (self.root / "rt6x_1982.rbf").write_bytes(b"")
        (self.root / "rt6x_199290.rbf").write_bytes(b"")
        model, version, evidence = devices.detect(self.root)
        self.assertEqual(model.key, "6x-ce")
        self.assertEqual(version, "1.99.29")
        self.assertEqual(evidence, "rt6x_199290.rbf")

    def test_4k_from_firmware(self):
        (self.root / "rt4k_196.rbf").write_bytes(b"")
        self.assertEqual(devices.detect(self.root)[0].key, "4k")

    def test_blank_card(self):
        self.assertEqual(devices.detect(self.root), (None, None, None))

    def test_for_path_fallbacks(self):
        self.assertEqual(devices.for_path("x.rt6")[0].key, "6x-ce")
        self.assertEqual(devices.for_path("x.rt4")[0].key, devices.DEFAULT_MODEL)

    def test_aliases(self):
        self.assertEqual(devices.get("6X").key, "6x-ce")
        self.assertEqual(devices.get("rt4k").key, "4k")
        self.assertEqual(devices.get("4K Pro").key, "4k-pro")
        self.assertEqual(devices.get("rt4kce").key, "4k-ce")
        with self.assertRaises(ValueError):
            devices.get("5x")


class DeviceSettings(unittest.TestCase):
    def test_bfi_byte_differs_by_model(self):
        for key, offset in (("6x-ce", 680), ("4k-pro", 616), ("4k-ce", 616)):
            m = SettingsMap.bundled(devices.get(key))
            p = make_profile()
            m.get("bfi").encode(p.body, "On")
            changed = [i for i, b in enumerate(p.body) if b]
            self.assertEqual(changed, [offset], key)
            self.assertEqual(m.get("bfi").decode(p.body), "On")

    def test_no_virtual_settings_without_model(self):
        self.assertNotIn("bfi", SettingsMap.bundled().by_key)

    def test_mask_file_round_trip_and_clears_old_tail(self):
        m = SettingsMap.bundled(devices.get("6x-ce"))
        s = m.get("mask-file")
        p = make_profile()
        s.encode(p.body, "Mono Masks/A Grille Dense Mono.bmp")
        s.encode(p.body, "GBC/GBA_06x.bmp")
        self.assertEqual(s.decode(p.body), "GBC/GBA_06x.bmp")
        self.assertEqual(bytes(p.body[16 + 15:16 + 40]), bytes(25))
        s.encode(p.body, "")
        self.assertEqual(s.decode(p.body), "")

    def test_mask_file_too_long(self):
        s = SettingsMap.bundled(devices.get("6x-ce")).get("mask-file")
        with self.assertRaises(ValueError):
            s.encode(make_profile().body, "x" * 256)


if __name__ == "__main__":
    unittest.main()
