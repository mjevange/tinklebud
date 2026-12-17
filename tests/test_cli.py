import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from tinklebud.cli import main
from tinklebud.profile import Profile
from tinklebud.settings_map import SettingsMap
from tests.fixtures import make_profile

MAP = SettingsMap.bundled()


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = main([str(a) for a in argv])
    return code, out.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        p = make_profile()
        MAP.get("hdmi-output.hdr").encode(p.body, "HDR10 [8-bit]")
        self.src = self.dir / "src.rt6"
        self.src.write_bytes(p.to_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def test_set_writes_only_the_setting_and_crc(self):
        out = self.dir / "out.rt6"
        code, _ = run("set", self.src, "hdmi-output.hdr=off", "-o", out)
        self.assertEqual(code, 0)
        a, b = self.src.read_bytes(), out.read_bytes()
        self.assertEqual([i for i in range(len(a)) if a[i] != b[i]], [32, 33, 720])
        self.assertTrue(Profile.load(out).crc_ok)

    def test_set_needs_a_destination(self):
        code, text = run("set", self.src, "hdmi-output.hdr=off")
        self.assertEqual(code, 2)
        self.assertIn("--in-place", text)

    def test_set_rejects_bad_value(self):
        code, text = run("set", self.src, "hdmi-output.hdr=nope", "-o", self.dir / "x.rt6")
        self.assertEqual(code, 2)
        self.assertIn("HDR10 [8-bit]", text)

    def test_copy_settings_to_new_folder(self):
        dst = self.dir / "dst.rt6"
        dst.write_bytes(make_profile().to_bytes())
        code, _ = run("copy-settings", self.src, dst, "-k", "hdmi-output.hdr",
                      "--out-dir", self.dir / "new")
        self.assertEqual(code, 0)
        copied = Profile.load(self.dir / "new" / "dst.rt6")
        self.assertEqual(MAP.get("hdmi-output.hdr").decode(copied.body), "HDR10 [8-bit]")
        self.assertEqual(Profile.load(dst).body[592], 0)  # original untouched

    def test_diff_hides_save_noise_unless_raw(self):
        noisy = Profile.load(self.src)
        noisy.body[22600] ^= 0xFF  # a save-time measurement byte
        other = self.dir / "noisy.rt6"
        other.write_bytes(noisy.to_bytes())
        _, quiet = run("diff", self.src, other)
        self.assertIn("1 more that change on every save hidden", quiet)
        self.assertNotIn("22600:", quiet)
        _, raw = run("diff", self.src, other, "--raw")
        self.assertIn("22600:", raw)

    def test_diff_reports_setting(self):
        other = self.dir / "o.rt6"
        run("set", self.src, "hdmi-output.hdr=off", "-o", other)
        code, text = run("diff", self.src, other)
        self.assertEqual(code, 0)
        self.assertIn("hdmi-output.hdr: HDR10 [8-bit]  ->  Off", text)


class ButtonsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "card"
        (self.root / "profile" / "Mine").mkdir(parents=True)
        (self.root / "profile" / "Mine" / "A.rt6").write_bytes(make_profile().to_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def test_set_list_clear(self):
        code, _ = run("buttons", self.root, "set", "3", "Mine/A.rt6", "--no-backup")
        self.assertEqual(code, 0)
        code, _ = run("buttons", self.root, "set", "power-on",
                      self.root / "profile" / "Mine" / "A.rt6", "--no-backup")
        self.assertEqual(code, 0)
        code, text = run("buttons", self.root)
        self.assertIn("button 3   Mine/A.rt6", text)
        self.assertIn("power-on   Mine/A.rt6", text)
        run("buttons", self.root, "clear", "3", "--no-backup")
        _, text = run("buttons", self.root)
        self.assertIn("button 3   -", text)

    def test_set_rejects_missing_profile(self):
        code, text = run("buttons", self.root, "set", "1", "Mine/nope.rt6", "--no-backup")
        self.assertEqual(code, 2)
        self.assertIn("no such profile", text)

    def test_list_flags_missing_targets(self):
        from tinklebud.profmap import ProfMap
        pm = ProfMap()
        pm.set(0, "Gone/old.rt6")
        (self.root / "profile" / "prof.map").write_bytes(pm.to_bytes())
        _, text = run("buttons", self.root)
        self.assertIn("missing file", text)


if __name__ == "__main__":
    unittest.main()
