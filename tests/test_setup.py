import json
import os
import tempfile
import unittest
from pathlib import Path

from tinklebud import devices, setup
from tinklebud.settings_map import SettingsMap
from tests.fixtures import make_profile
from tests.test_cli import run

MAP = SettingsMap.bundled(devices.get("6x-ce"))


def saved_profile(path: Path, inp="HD15/RGBS", out="1080p120"):
    p = make_profile()
    MAP.get("main-menu.input-source").encode(p.body, inp)
    MAP.get("hdmi-output.output-resolution").encode(p.body, out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(p.to_bytes())
    os.utime(path, (setup.DEVICE_EPOCH, setup.DEVICE_EPOCH))  # as the Tink dates its saves


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "card"
        (self.root / "profile").mkdir(parents=True)
        (self.root / "rt6x_199290.rbf").write_bytes(b"")
        saved_profile(self.root / "profile" / "Mine" / "A.rt6")
        saved_profile(self.root / "profile" / "Mine" / "B.rt6")
        stock = make_profile()  # a stock import: not dated by the Tink, asks for 4K60/HDMI
        MAP.get("main-menu.input-source").encode(stock.body, "HDMI")
        MAP.get("hdmi-output.output-resolution").encode(stock.body, "4K60")
        (self.root / "profile" / "Stock.rt4").write_bytes(stock.to_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def test_detect_uses_only_device_saved_profiles(self):
        found = setup.detect(self.root, lambda m: SettingsMap.bundled(m))
        self.assertEqual((found["model"], found["firmware"]), ("6x-ce", "1.99.29"))
        self.assertEqual(found["saved"], 2)
        self.assertEqual(dict(found["inputs"]), {"HD15/RGBS": 2})
        self.assertEqual(dict(found["outputs"]), {"1080p120": 2})
        prop = setup.proposal(found)
        self.assertEqual(prop["display"]["output"], "1080p120")
        self.assertEqual(prop["sources"][0]["input"], "HD15/RGBS")

    def test_detect_then_save_then_flags(self):
        code, text = run("setup", self.root, "--detect")
        self.assertEqual(code, 0)
        self.assertIn("RetroTINK 6X CE 1.99.29", text)
        self.assertFalse(setup.path(self.root).exists())  # not saved without --save
        run("setup", self.root, "--detect", "--save")
        run("setup", self.root, "--source", "SNES=hd15/rgbs", "--hdr", "on")
        data = json.loads(setup.path(self.root).read_text())
        self.assertEqual([s["name"] for s in data["sources"]], ["SNES"])  # replaced "source 1"
        self.assertEqual(data["display"]["hdr"], "HDR10 [8-bit]")

    def test_rejects_outputs_the_model_cant_make(self):
        code, text = run("setup", self.root, "--tink", "auto", "--output", "4K60")
        self.assertEqual(code, 2)
        self.assertIn("can't output 4K60", text)

    def test_rejects_input_the_model_lacks(self):
        code, text = run("setup", self.root, "--tink", "auto", "--source", "PS2=HDMI")
        self.assertEqual(code, 2)
        self.assertIn("has no HDMI input", text)

    def test_rejects_unknown_input(self):
        code, text = run("setup", self.root, "--source", "SNES=USB")
        self.assertEqual(code, 2)
        self.assertIn("HD15/RGBS", text)


if __name__ == "__main__":
    unittest.main()
