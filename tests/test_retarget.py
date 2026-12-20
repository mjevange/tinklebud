import json
import tempfile
import unittest
from pathlib import Path

from tinklebud import devices, setup
from tinklebud.profile import Profile
from tinklebud.settings_map import SettingsMap
from tests.fixtures import make_profile
from tests.test_cli import run

MAP = SettingsMap.bundled(devices.get("6x-ce"))


class Retarget(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "card"
        pack = self.root / "profile" / "Pack"
        pack.mkdir(parents=True)
        (self.root / "rt6x_199290.rbf").write_bytes(b"")
        setup.save(self.root, {"tink": {"model": "6x-ce"},
                               "display": {"output": "1080p120", "hdr": "HDR10 [8-bit]"},
                               "sources": [{"name": "SNES", "input": "HD15/RGBS"}]})
        p = make_profile()
        for k, v in {"main-menu.input-source": "SCART/RGBS", "hdmi-output.output-resolution": "4K60",
                     "hdmi-output.sync-lock": "Triple Buffer",
                     "processing-effects-setup.scanline.strength": 45}.items():
            MAP.get(k).encode(p.body, v)
        (pack / "CRT.rt4").write_bytes(p.to_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def test_retarget_folder_keeps_look(self):
        out = self.root / "profile" / "Mine"
        code, _ = run("retarget", self.root, self.root / "profile" / "Pack", "--out-dir", out)
        self.assertEqual(code, 0)
        p = Profile.load(out / "Pack" / "CRT.rt4")
        get = lambda k: MAP.get(k).decode(p.body)  # noqa: E731
        self.assertEqual(get("main-menu.input-source"), "HD15/RGBS")
        # a 4K (.rt4) profile on a 6X CE keeps its 4K output so the 6X converts its scaling
        self.assertEqual(get("hdmi-output.output-resolution"), "4K60")
        self.assertEqual(get("hdmi-output.hdr"), "HDR10 [8-bit]")
        self.assertEqual(get("hdmi-output.sync-lock"), "Frame")
        self.assertEqual(get("processing-effects-setup.scanline.strength"), 45)  # look kept
        code, _ = run("check", self.root, out)
        self.assertEqual(code, 0)

    def test_needs_setup(self):
        setup.path(self.root).unlink()
        code, text = run("retarget", self.root, self.root / "profile" / "Pack", "--out-dir", self.root)
        self.assertEqual(code, 2)
        self.assertIn("setup", text)


if __name__ == "__main__":
    unittest.main()
