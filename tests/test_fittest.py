import io
import json
import tempfile
import unittest
from pathlib import Path

from tinklebud import devices, fittest, setup
from tinklebud.profile import Profile
from tinklebud.profmap import ProfMap
from tinklebud.settings_map import SettingsMap
from tinklebud.ui import UI
from tests.fixtures import make_profile

MAP = SettingsMap.bundled(devices.get("6x-ce"))


class FitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "CARD"
        pack = self.root / "profile" / "_Packs" / "Matty Pack"
        pack.mkdir(parents=True)
        for name in ("A Fill.rt4", "A Stretch.rt4"):
            p = make_profile()
            MAP.get("scaling-crop-setup.top-trim").encode(p.body, -8, 2)
            MAP.get("scaling-crop-setup.bottom-trim").encode(p.body, -8, 2)
            (pack / name).write_bytes(p.to_bytes())
        pm = ProfMap()
        pm.set(0, "_Packs/Matty Pack/A Fill.rt4")
        pm.set(1, "_Packs/Matty Pack/A Stretch.rt4")
        (self.root / "profile" / "prof.map").write_bytes(pm.to_bytes())
        self.data = {"tink": {"model": "6x-ce"}}
        setup.save(self.root, self.data)

    def tearDown(self):
        self.tmp.cleanup()

    def test_candidates(self):
        self.assertEqual(fittest.candidates(-8, -8),
                         [(-8, -8), (-12, -12), (-4, -4), (-12, -4), (-4, -12)])
        self.assertIn((0, 0), fittest.candidates(-2, -2))   # never positive

    def test_start_then_apply_to_whole_folder(self):
        base = self.root / "profile" / "_Packs" / "Matty Pack" / "A Fill.rt4"
        fittest.start(UI(answers=[], out=io.StringIO()), self.root, self.data, MAP, base)
        data = json.loads((self.root / "tinklebud.json").read_text())
        plan = data["pending_fit_test"]["buttons"]
        self.assertEqual(len(plan), 5)
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual(pm.get(0), "_Packs/Matty Pack/A Fill.rt4")    # used buttons untouched
        # pick the third variant (looser: -4/-4), apply to every profile in the pack folder
        fittest.resume(UI(answers=["3", "1"], out=io.StringIO()), self.root, data, MAP)
        for name in ("A Fill.rt4", "A Stretch.rt4"):
            body = Profile.load(self.root / "profile" / "_Packs" / "Matty Pack" / name).body
            self.assertEqual(MAP.get("scaling-crop-setup.top-trim").decode(body, 2), -4)
            self.assertEqual(MAP.get("scaling-crop-setup.bottom-trim").decode(body, 2), -4)
        data = json.loads((self.root / "tinklebud.json").read_text())
        self.assertNotIn("pending_fit_test", data)
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual([pm.get(i) for i in range(2, 12)], [""] * 10)
        self.assertFalse((self.root / "profile" / fittest.TEST_FOLDER).exists())


class Borrowing(FitTest):
    def test_borrows_buttons_when_full_and_puts_them_back(self):
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        for i in range(2, 12):
            pm.set(i, "_Packs/Matty Pack/A Stretch.rt4")
        (self.root / "profile" / "prof.map").write_bytes(pm.to_bytes())
        base = self.root / "profile" / "_Packs" / "Matty Pack" / "A Fill.rt4"
        out = io.StringIO()
        fittest.start(UI(answers=["y"], out=out), self.root, self.data, MAP, base)
        self.assertIn("Borrow button(s) 8, 9, 10, 11, 12", out.getvalue())
        data = json.loads((self.root / "tinklebud.json").read_text())
        self.assertEqual(sorted(data["pending_fit_test"]["buttons"], key=int), ["8", "9", "10", "11", "12"])
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual(pm.get(0), "_Packs/Matty Pack/A Fill.rt4")     # the tested profile stays
        # finish with "None of them looked right": borrowed buttons get their profiles back
        fittest.resume(UI(answers=["6"], out=io.StringIO()), self.root, data, MAP)
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual([pm.get(i) for i in range(7, 12)], ["_Packs/Matty Pack/A Stretch.rt4"] * 5)


if __name__ == "__main__":
    unittest.main()
