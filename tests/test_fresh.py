import os
import tempfile
import unittest
from pathlib import Path

from tinklebud import fresh, setup
from tinklebud.profmap import ProfMap
from tests.fixtures import make_profile
from tests.test_cli import run
from tests.test_firmware import make_zip

IMAGE = make_zip({"RT6X_SD/rt6x_1770.rbf": b"old", "RT6X_SD/rt4kup.bin": b"oldup",
                  "RT6X_SD/profile/_starter/Console.rt6": make_profile().to_bytes()})


class Fresh(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.target = self.dir / "BLANK"
        self.target.mkdir()
        (self.dir / "image.zip").write_bytes(IMAGE)
        self.fwdir = self.dir / "rel"
        self.fwdir.mkdir()
        (self.fwdir / "rt4kup.bin").write_bytes(b"newup")
        (self.fwdir / "rt6x_199290.rbf").write_bytes(b"new")
        # an old card with one device-saved profile on button 1
        self.old = self.dir / "OLD"
        (self.old / "profile" / "Mine").mkdir(parents=True)
        mine = self.old / "profile" / "Mine" / "Fav.rt6"
        mine.write_bytes(make_profile().to_bytes())
        os.utime(mine, (setup.DEVICE_EPOCH, setup.DEVICE_EPOCH))
        pm = ProfMap()
        pm.set(0, "Mine/Fav.rt6")
        (self.old / "profile" / "prof.map").write_bytes(pm.to_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_with_firmware_and_carry_over(self):
        res = fresh.build(self.target, image=self.dir / "image.zip", firmware=str(self.fwdir),
                          carry_from=self.old, say=lambda *_: None)
        t = self.target
        self.assertTrue((t / "profile" / "_starter" / "Console.rt6").is_file())
        self.assertEqual((t / "rt4kup.bin").read_bytes(), b"newup")      # replaced
        self.assertTrue((t / "rt6x_1770.rbf").is_file())                  # old kept
        self.assertTrue((t / "rt6x_199290.rbf").is_file())
        self.assertTrue((t / "profile" / "Mine" / "Fav.rt6").is_file())
        self.assertEqual(ProfMap.load(t / "profile" / "prof.map").get(0), "Mine/Fav.rt6")
        self.assertIn("profile/Mine/Fav.rt6", res.carried)

    def test_refuses_non_empty(self):
        (self.target / "something.txt").write_text("x")
        code, text = run("init", self.target, "--image", self.dir / "image.zip", "--firmware", "image")
        self.assertEqual(code, 2)
        self.assertIn("isn't empty", text)

    def test_cli_keep_image_firmware(self):
        code, text = run("init", self.target, "--image", self.dir / "image.zip", "--firmware", "image")
        self.assertEqual(code, 0)
        self.assertIn("Fresh card ready", text)


if __name__ == "__main__":
    unittest.main()
