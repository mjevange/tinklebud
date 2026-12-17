import tempfile
import unittest
from pathlib import Path

from tinklebud import devices
from tinklebud.profile import Profile
from tinklebud.profmap import ProfMap
from tinklebud.settings_map import SettingsMap
from tests.fixtures import make_profile
from tests.test_cli import run

MAP = SettingsMap.bundled(devices.get("6x-ce"))


class Variants(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "card"
        (self.root / "profile" / "Mine").mkdir(parents=True)
        self.base = self.root / "profile" / "Mine" / "KV.rt6"
        self.base.write_bytes(make_profile().to_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def test_one_change_each_and_buttons(self):
        code, _ = run("variants", self.base, "processing-effects-setup.mask.strength=-6,6",
                      "--card", self.root, "--buttons", "7-8", "--no-backup")
        self.assertEqual(code, 0)
        folder = self.root / "profile" / "Mine" / "KV variants"
        names = sorted(p.name for p in folder.iterdir())
        self.assertEqual(names, ["KV mask strength -6.rt6", "KV mask strength 6.rt6"])
        base = Profile.load(self.base).to_bytes()
        for n in names:
            v = Profile.load(folder / n)
            self.assertTrue(v.crc_ok)
            diff = [i for i, (a, b) in enumerate(zip(base, v.to_bytes())) if a != b]
            off = MAP.get("processing-effects-setup.mask.strength").bytes_at()[0][0] + 128
            self.assertTrue(set(diff) <= {32, 33, off, off + 1, off + 2, off + 3})
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual(pm.get(6), "Mine/KV variants/KV mask strength -6.rt6")

    def test_too_few_buttons(self):
        code, text = run("variants", self.base, "processing-effects-setup.mask.strength=-6,0,6",
                         "--card", self.root, "--buttons", "7-8", "--no-backup")
        self.assertEqual(code, 2)
        self.assertIn("only 2 button", text)


if __name__ == "__main__":
    unittest.main()
