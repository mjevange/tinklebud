import unittest

from tinklebud import consoles, devices
from tinklebud.settings_map import SettingsMap

INPUTS = {v for v, _ in SettingsMap.bundled().get("main-menu.input-source").codec.values}


class Consoles(unittest.TestCase):
    def test_every_input_exists_in_the_map(self):
        for key, _ in consoles.consoles():
            for o in consoles.options(key):
                self.assertIn(o.input, INPUTS, f"{key}: {o.connection}")
        for o in consoles.all_connections():
            self.assertIn(o.input, INPUTS)

    def test_snes_offers_four_ways_including_hd15(self):
        opts = consoles.options("snes")
        self.assertEqual([o.input for o in opts], ["Front/CVBS", "Front/YC", "SCART/RGBS", "HD15/RGBS"])
        self.assertIn("1CHIP-03", opts[2].note)

    def test_hdmi_hidden_on_6x(self):
        six = devices.get("6x-ce")
        self.assertIn("HDMI", [o.input for o in consoles.options("n64")])
        self.assertNotIn("HDMI", [o.input for o in consoles.options("n64", six)])
        self.assertNotIn("HDMI", [o.input for o in consoles.all_connections(six)])


class Crop(unittest.TestCase):
    def test_crop_defaults(self):
        self.assertEqual(consoles.crop("snes"), (-8, -8))
        self.assertEqual(consoles.crop("ps1"), (0, 0))
        self.assertEqual(consoles.crop("other"), consoles.DEFAULT_CROP)
        self.assertEqual(consoles.crop(None), consoles.DEFAULT_CROP)


if __name__ == "__main__":
    unittest.main()
