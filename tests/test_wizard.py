import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tinklebud import devices, fresh, setup, wizard
from tinklebud.settings_map import SettingsMap
from tinklebud.ui import UI
from tests.fixtures import make_profile

MAP = SettingsMap.bundled(devices.get("6x-ce"))


def saved(path, inp="HD15/RGBS", out="1080p120"):
    p = make_profile()
    MAP.get("main-menu.input-source").encode(p.body, inp)
    MAP.get("hdmi-output.output-resolution").encode(p.body, out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(p.to_bytes())
    os.utime(path, (setup.DEVICE_EPOCH, setup.DEVICE_EPOCH))


def drive(answers, candidates):
    out = io.StringIO()
    with mock.patch("sys.stdout", out):  # commands run by the wizard print to stdout
        wizard.main(UI(answers=answers, out=out), candidates=candidates)
    return out.getvalue()


class Wizard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "CARD"
        (self.root / "profile").mkdir(parents=True)
        (self.root / "rt6x_199290.rbf").write_bytes(b"")
        (self.root / "rt4kup.bin").write_bytes(b"")
        saved(self.root / "profile" / "Mine" / "Fav.rt6")

    def tearDown(self):
        self.tmp.cleanup()

    def test_auto_detect_setup(self):
        text = drive([
            "1",        # which card
            "",         # no setup yet, so "Describe my RetroTINK…" is the default
            "n",        # backup
            "",         # read the card first: yes
            "",         # detected 6X CE correct
            "1",        # HD15/RGBS console: SNES
            "",         # add another console: no
            "LG C8",    # TV name
            "",         # use 1080p120
            "",         # HDR yes
            "",         # test other outputs: no
            "",         # jobs: done
            "n",        # don't eject
        ], [self.root])
        data = json.loads((self.root / "tinklebud.json").read_text())
        self.assertEqual(data["tink"]["model"], "6x-ce")
        self.assertEqual(data["sources"], [{"name": "Super Nintendo / Super Famicom", "console": "snes",
                                            "connection": "rgb_hd15", "input": "HD15/RGBS"}])
        self.assertEqual(data["display"]["output"], "1080p120")
        self.assertEqual(data["display"]["name"], "LG C8")
        self.assertIn("RGB over HD-15", text)

    def test_manual_setup_other_console(self):
        drive([
            "1", "", "n",           # card, describe, no backup
            "n",                    # don't read the card first (manual)
            "1",                    # RetroTINK 6X CE
            "11", "Atari 7800", "1",  # Other console: name, first connection (composite)
            "",                     # no more consoles
            "", "",                 # no TV name, pick default output (1080p60)
            "n", "",                # no HDR, no output test
            "q",                    # quit at jobs menu
        ], [self.root])
        data = json.loads((self.root / "tinklebud.json").read_text())
        self.assertEqual(data["sources"][0]["name"], "Atari 7800")
        self.assertEqual(data["sources"][0]["input"], "Front/CVBS")
        self.assertEqual(data["display"], {"name": "", "output": "1080p60",
                                           "accepts": ["1080p60"], "hdr": "Off"})

    def test_fresh_card_on_empty_volume(self):
        blank = Path(self.tmp.name) / "BLANK"
        blank.mkdir()

        def fake_build(target, **kw):
            (Path(target) / "profile").mkdir()
            (Path(target) / "rt6x_199290.rbf").write_bytes(b"")
            return fresh.Result(files=1, image="Rt6x_1770_sdcard.zip", firmware="1.99.29",
                                update_method="reset")

        from tinklebud import firmware as fw
        rels = [fw.Release("1.99.30", "2026-12-19", "u", None), fw.Release("1.99.29", "2026-12-12", "u", None)]
        with mock.patch.object(fresh, "build", side_effect=fake_build) as build, \
                mock.patch.object(fw, "releases", return_value=rels):
            text = drive([
                "1",   # which card: the empty one is first
                "",    # build a fresh card here: yes
                "1",   # 6X CE
                "",    # newest firmware
                "3",   # it runs 1.99.29 (1 = don't know, 2 = 1.99.30)
                "n",   # don't copy profiles from the old card
                "n",   # don't set up now
                "n",   # don't load a pack
                "",    # jobs: done
                "n",   # don't eject
            ], [blank, self.root])
        self.assertEqual(build.call_args.kwargs["firmware"], "latest")
        self.assertEqual(build.call_args.kwargs["running"], "1.99.29")
        self.assertIn("Reset button", text)


    def test_card_with_setup_goes_to_jobs_and_firmware(self):
        setup.save(self.root, {"tink": {"model": "6x-ce"}, "display": {"output": "1080p120"},
                               "sources": [{"name": "SNES", "input": "HD15/RGBS"}]})
        from tinklebud import firmware as fw
        latest = fw.Release("1.99.29", "2026-12-12", "u", None)
        with mock.patch.object(fw, "releases", return_value=[latest]):
            text = drive([
                "1",    # which card
                "",     # default is now "Manage profiles and buttons"
                "8",    # jobs: update firmware
                "",     # jobs: done
                "n",    # don't eject
            ], [self.root])
        self.assertIn("1. Manage profiles and buttons", text)
        self.assertIn("that's the newest release", text)


    def test_firmware_staging_shows_install_guide(self):
        setup.save(self.root, {"tink": {"model": "6x-ce"}, "display": {"output": "1080p120"},
                               "sources": [{"name": "SNES", "input": "HD15/RGBS"}]})
        from tinklebud import firmware as fw
        newer = fw.Release("1.99.30", "2026-12-19", "u", None)
        with mock.patch.object(fw, "releases", return_value=[newer]), \
                mock.patch.object(wizard.cli, "main", return_value=0) as cli_main:
            text = drive(["1", "", "8", "y", "", "n"], [self.root])
        self.assertEqual(cli_main.call_args.args[0][-1], "--latest")
        self.assertIn("Next: install it on your RetroTINK", text)
        self.assertIn("Check SD Card", text)
        self.assertIn("running 1.99.29 until you install 1.99.30", text)
        wizard.STAGED.clear()


    def test_fine_tune_picks_by_button_and_can_cancel(self):
        from tinklebud.profmap import ProfMap
        setup.save(self.root, {"tink": {"model": "6x-ce"}, "display": {"output": "1080p120"},
                               "sources": [{"name": "SNES", "input": "HD15/RGBS"}]})
        pm = ProfMap()
        pm.set(0, "Mine/Fav.rt6")
        (self.root / "profile" / "prof.map").write_bytes(pm.to_bytes())
        text = drive([
            "1", "",        # card, manage
            "5", "2", "",   # fine-tune: "Another profile", Enter on empty = cancel
            "5", "1",       # fine-tune again: button 1 · Fav
            "5", "n",       # a test is waiting: don't finish it now
            "", "n",        # done, don't eject
        ], [self.root])
        self.assertIn("Button 1 · Fav", text)
        self.assertIn("cancelled", text)
        self.assertIn("Fill test ready", text)
        self.assertIn("a fill test is already on your buttons", text)
        self.assertNotIn("Button 2 · crop", text)     # test profiles aren't offered
        data = json.loads((self.root / "tinklebud.json").read_text())
        self.assertIn("pending_fit_test", data)


if __name__ == "__main__":
    unittest.main()
