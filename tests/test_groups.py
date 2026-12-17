import tempfile
import unittest
from pathlib import Path

from tinklebud import devices, groups
from tinklebud.profile import Profile
from tinklebud.settings_map import SettingsMap
from tests.fixtures import make_profile
from tests.test_cli import run

MAP = SettingsMap.bundled(devices.get("6x-ce"))


class Groups(unittest.TestCase):
    def test_every_group_resolves_to_known_settings(self):
        for name, entries in groups.GROUPS.items():
            keys = groups.resolve(MAP, name)
            self.assertTrue(keys, name)
            for e in entries:  # every entry matches something, so typos are caught
                hit = [k for k in keys if (k.startswith(e) if e.endswith(".") else k == e)]
                self.assertTrue(hit, f"{name}: {e}")

    def test_fit_contents(self):
        fit = groups.resolve(MAP, "fit")
        self.assertIn("scaling-crop-setup.top-trim", fit)
        self.assertIn("scaling-crop-setup.aspect-correction", fit)
        self.assertNotIn("hdmi-output.hdr", fit)

    def test_unknown_group(self):
        with self.assertRaises(ValueError):
            groups.resolve(MAP, "vibes")

    def test_copy_settings_by_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = make_profile()
            MAP.get("scaling-crop-setup.top-trim").encode(src.body, -16, 2)
            MAP.get("hdmi-output.hdr").encode(src.body, "HDR10 [8-bit]")
            (tmp / "src.rt6").write_bytes(src.to_bytes())
            (tmp / "dst.rt6").write_bytes(make_profile().to_bytes())
            code, _ = run("copy-settings", tmp / "src.rt6", tmp / "dst.rt6", "--group", "fit",
                          "--out-dir", tmp / "out")
            self.assertEqual(code, 0)
            out = Profile.load(tmp / "out" / "dst.rt6")
            self.assertEqual(MAP.get("scaling-crop-setup.top-trim").decode(out.body, 2), -16)
            self.assertEqual(MAP.get("hdmi-output.hdr").decode(out.body), "Off")  # not in fit


if __name__ == "__main__":
    unittest.main()
