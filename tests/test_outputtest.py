import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from tinklebud import devices, outputtest, setup
from tinklebud.profile import Profile
from tinklebud.profmap import ProfMap
from tinklebud.settings_map import SettingsMap
from tinklebud.ui import UI
from tests.fixtures import make_profile

SIX = devices.get("6x-ce")
MAP = SettingsMap.bundled(SIX)


class OutputTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "CARD"
        (self.root / "profile" / "Mine").mkdir(parents=True)
        p = make_profile()
        MAP.get("hdmi-output.output-resolution").encode(p.body, "1080p120")
        fav = self.root / "profile" / "Mine" / "Fav.rt6"
        fav.write_bytes(p.to_bytes())
        pm = ProfMap()
        for slot in range(6):
            pm.set(slot, "Mine/Fav.rt6")
        pm.set(12, "Mine/Fav.rt6")
        (self.root / "profile" / "prof.map").write_bytes(pm.to_bytes())
        (self.root / "z_keep_cur_res").write_bytes(b"\x01")
        self.data = {"tink": {"model": "6x-ce"}, "display": {"output": "1080p120", "accepts": ["1080p120"]},
                     "sources": [{"name": "SNES", "input": "HD15/RGBS"}]}
        setup.save(self.root, self.data)

    def tearDown(self):
        self.tmp.cleanup()

    def test_start_then_resume_restores_buttons(self):
        out = io.StringIO()
        outputtest.start(UI(answers=[], out=out), self.root, self.data, SIX)
        text = out.getvalue()
        self.assertIn("Keep Cur. Res is ON", text)
        pending = json.loads((self.root / "tinklebud.json").read_text())["pending_output_test"]
        # 6X outputs minus the current one: 1080p60, 1080p50, 1440p60, 1440p50, 1080p100
        self.assertEqual(sorted(pending["buttons"].values()),
                         sorted(["1080p60", "1080p50", "1440p60", "1440p50", "1080p100"]))
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual(pm.get(0), "Mine/Fav.rt6")          # used buttons untouched
        test_file = self.root / "profile" / pm.get(6)
        self.assertEqual(MAP.get("hdmi-output.output-resolution").decode(Profile.load(test_file).body),
                         pending["buttons"]["7"])

        data = json.loads((self.root / "tinklebud.json").read_text())
        answers = ["y"] + ["y" if pending["buttons"][b] in ("1080p60", "1080p100") else "n"
                           for b in pending["buttons"]] + ["n"]
        outputtest.resume(UI(answers=answers, out=io.StringIO()), self.root, data)
        data = json.loads((self.root / "tinklebud.json").read_text())
        self.assertEqual(data["display"]["accepts"], ["1080p100", "1080p120", "1080p60"])
        self.assertNotIn("pending_output_test", data)
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual([pm.get(i) for i in range(6, 12)], [""] * 6)
        self.assertFalse((self.root / "profile" / outputtest.TEST_FOLDER).exists())


if __name__ == "__main__":
    unittest.main()
