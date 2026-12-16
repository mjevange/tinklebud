import unittest

from tinklebud.settings_map import SettingsMap, as_number
from tests.fixtures import make_profile

MAP = SettingsMap.bundled()


class Map(unittest.TestCase):
    def test_loads_all_settings_with_unique_keys(self):
        self.assertEqual(len(MAP.settings), 172)
        self.assertEqual(len({s.key for s in MAP.settings}), 172)

    def test_ambiguous_labels_carry_their_section(self):
        for key in ("processing-effects-setup.mask.enable",
                    "processing-effects-setup.scanline.function",
                    "processing-effects-setup.scanline.strength",
                    "processing-effects-setup.mask.strength",
                    "main-menu.input-source",
                    "hdmi-output.hdr"):
            self.assertIn(key, MAP.by_key)

    def test_hdr_lives_at_body_592(self):
        # Confirmed on a 6X CE by saving one profile twice with only HDR toggled.
        self.assertEqual(MAP.get("hdmi-output.hdr").bytes_at(), [(592, 1)])

    def test_unknown_key_suggests(self):
        with self.assertRaises(KeyError) as cm:
            MAP.get("hdr")
        self.assertIn("hdmi-output.hdr", str(cm.exception))

    def test_as_number(self):
        self.assertEqual(as_number("+3"), 3)
        self.assertEqual(as_number("-0.50"), -0.5)
        self.assertEqual(as_number("1.000 (Rmax: 30)"), 1.0)
        self.assertEqual(as_number("+-100"), -100)


class Codecs(unittest.TestCase):
    def setUp(self):
        self.p = make_profile()

    def roundtrip(self, key, value, el=0):
        s = MAP.get(key)
        s.encode(self.p.body, value, el)
        return s.decode(self.p.body, el)

    def test_list_setting(self):
        self.assertEqual(self.roundtrip("hdmi-output.hdr", "HDR10 [8-bit]"), "HDR10 [8-bit]")
        self.assertEqual(self.p.body[592], 1)
        self.assertEqual(self.roundtrip("hdmi-output.hdr", "Off"), "Off")
        self.assertEqual(self.p.body[592], 0)

    def test_list_rejects_unknown_value(self):
        with self.assertRaises(ValueError):
            MAP.get("hdmi-output.hdr").encode(self.p.body, "Dolby Vision")

    def test_signed_int_number(self):
        self.assertEqual(self.roundtrip("scaling-crop-setup.top-trim", -3), -3)

    def test_float_number(self):
        self.assertAlmostEqual(self.roundtrip("color-correction-setup.saturation", 0.75), 0.75)

    def test_number_is_clamped(self):
        s = MAP.get("color-correction-setup.saturation")
        s.encode(self.p.body, 9)
        self.assertEqual(s.decode(self.p.body), s.codec.max)

    def test_per_mode_copies_are_independent(self):
        key = "scaling-crop-setup.top-trim"
        self.roundtrip(key, 5, el=2)
        s = MAP.get(key)
        self.assertEqual(s.decode(self.p.body, 2), 5)
        self.assertEqual(s.decode(self.p.body, 0), 0)
        self.assertIn(2, MAP.modes_used(self.p.body))

    def test_edit_touches_only_its_bytes(self):
        before = bytes(self.p.body)
        MAP.get("hdmi-output.deep-color").encode(self.p.body, "On")
        changed = [i for i in range(len(before)) if before[i] != self.p.body[i]]
        (off, length), = MAP.get("hdmi-output.deep-color").bytes_at()
        self.assertTrue(set(changed) <= set(range(off, off + length)))


if __name__ == "__main__":
    unittest.main()
