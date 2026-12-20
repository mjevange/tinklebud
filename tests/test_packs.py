import tempfile
import unittest
from pathlib import Path

from tinklebud import devices, packs
from tinklebud.profile import Profile
from tinklebud.profmap import ProfMap
from tinklebud.settings_map import SettingsMap
from tests.fixtures import make_profile
from tests.test_cli import run

SIX = devices.get("6x-ce")
MAP = SettingsMap.bundled(SIX)
KURO = "_CRT Emulation/CRT TV and PVM Emulation by Kuro Houou"


class Packs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "CARD"
        kuro = self.root / "profile" / KURO
        kuro.mkdir(parents=True)
        (self.root / "rt6x_199300.rbf").write_bytes(b"")
        for name in ("Sony KV-FV310 - 4K HDR BFI.rt4", "JVC TM-H150CG - 4K HDR BFI.rt4"):
            p = make_profile()
            MAP.get("main-menu.input-source").encode(p.body, "SCART/RGBS")
            MAP.get("hdmi-output.output-resolution").encode(p.body, "4K60")
            MAP.get("scaling-crop-setup.top-trim").encode(p.body, 1, 2)   # stores CP 240p settings
            MAP.get("processing-effects-setup.scanline.strength").encode(p.body, 15)
            (kuro / name).write_bytes(p.to_bytes())
        self.setup = {"tink": {"model": "6x-ce"},
                      "display": {"output": "1080p120", "hdr": "HDR10 [8-bit]"},
                      "sources": [{"name": "SNES", "input": "HD15/RGBS"}]}

    def tearDown(self):
        self.tmp.cleanup()

    def test_five_packs_recommended_first_taster_last(self):
        av = packs.available()
        self.assertEqual(len(av), 5)
        self.assertEqual(av[0][:2], ("matty", "Matty Pack (recommended)"))
        self.assertEqual(av[-1][0], "taster")
        for key, _name, _about in av:
            pack = packs.load(key)
            for k in set(pack.get("shared", {})) | {k for e in pack["profiles"] for k in e.get("set", {})}:
                MAP.get(k)
            for model in ("6x-ce", "4k-pro", "4k-ce"):
                self.assertLessEqual(len(packs.selected(pack, {"stretch"}, model)), 12)
            self.assertEqual(pack.get("fill_crop"), "console")

    def test_model_aware_packs(self):
        six = [k for k, _, _ in packs.available("6x-ce")]
        four = [k for k, _, _ in packs.available("4k-pro")]
        self.assertIn("retrotink-classics", six)
        self.assertNotIn("retrotink-classics", four)
        taster = packs.load("taster")
        six_names = [p["name"] for p in packs.selected(taster, (), "6x-ce")]
        four_names = [p["name"] for p in packs.selected(taster, (), "4k-ce")]
        self.assertIn("Classic PVM", six_names)
        self.assertNotIn("Classic PVM", four_names)
        self.assertIn("PVM 600 TVL", four_names)
        with self.assertRaises(packs.PackError):
            packs.build(self.root, packs.load("retrotink-classics"),
                        SettingsMap.bundled(devices.get("4k-pro")), self.setup, say=lambda *_: None)

    def test_console_crop(self):
        setup = dict(self.setup, sources=[{"name": "SMS", "console": "sms", "input": "HD15/RGBS"}])
        written = packs.build(self.root, packs.load("matty"), MAP, setup, say=lambda *_: None)
        body = Profile.load(written[0]).body
        self.assertEqual(MAP.get("scaling-crop-setup.top-trim").decode(body, 2), -24)

    def test_matty_pack_ships_and_is_valid(self):
        self.assertIn("matty", [k for k, _, _ in packs.available()])
        pack = packs.load("matty")
        keys = set(pack["shared"]) | {k for e in pack["profiles"] for k in e.get("set", {})}
        for k in keys:
            MAP.get(k)   # every setting name exists
        self.assertEqual(len(packs.selected(pack)), 2)
        self.assertEqual(len(packs.selected(pack, {"stretch"})), 4)

    def test_build_fits_setup_and_maps_buttons(self):
        written = packs.build(self.root, packs.load("matty"), MAP, self.setup, say=lambda *_: None,
                              include={"stretch"})
        self.assertEqual(len(written), 4)
        kv = Profile.load(written[0])

        def get(key, el=0):
            return MAP.get(key).decode(kv.body, el)

        self.assertEqual(get("main-menu.input-source"), "HD15/RGBS")          # fitted to setup
        # a 4K profile keeps asking for 4K so the 6X converts it (its scaling is 4K-sized)
        self.assertEqual(get("hdmi-output.output-resolution"), "4K60")
        self.assertEqual(get("scaling-crop-setup.top-trim", 2), -8)           # the recipe
        self.assertEqual(get("scaling-crop-setup.bottom-trim", 2), -8)
        self.assertEqual(get("color-correction-setup.saturation"), 0.3)
        self.assertEqual(get("hdmi-output.sync-lock"), "Gen")
        self.assertEqual(get("bfi"), "Off")
        self.assertEqual(get("processing-effects-setup.scanline.strength"), 15)
        tm = Profile.load(written[2])
        self.assertEqual(MAP.get("processing-effects-setup.scanline.strength").decode(tm.body), 30)
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual(pm.get(0), "_Packs/Matty Pack/Sony KV-FV310 Fill.rt4")
        self.assertEqual(pm.get(1), "_Packs/Matty Pack/Sony KV-FV310 Stretch.rt4")  # next to its fill
        self.assertEqual(pm.get(2), "_Packs/Matty Pack/JVC TM-H150CG Fill.rt4")
        self.assertEqual(pm.get(12), "_Packs/Matty Pack/Sony KV-FV310 Fill.rt4")       # power-on

    def test_cli_pack_from_button_7(self):
        code, _ = run("pack", self.root, "matty", "--first", "7", "--no-power-on")
        self.assertEqual(code, 0)
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual(pm.get(6), "_Packs/Matty Pack/Sony KV-FV310 Fill.rt4")
        self.assertEqual(pm.get(7), "_Packs/Matty Pack/Sony KV-FV310 Stretch.rt4")  # stretch by default
        self.assertEqual(pm.get(9), "_Packs/Matty Pack/JVC TM-H150CG Stretch.rt4")
        run("pack", self.root, "matty", "--first", "7", "--no-power-on", "--no-stretch")
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual(pm.get(7), "_Packs/Matty Pack/JVC TM-H150CG Fill.rt4")  # fills adjacent
        self.assertEqual(pm.get(8), "")
        self.assertEqual(pm.get(12), "")

    def test_reload_clears_old_pack_buttons(self):
        pm = ProfMap()
        pm.set(4, "_Packs/Matty Pack/KV Definition.rt4")   # left over from an older pack version
        pm.set(5, "Mine/Keep.rt6")                          # someone else's: left alone
        (self.root / "profile" / "prof.map").write_bytes(pm.to_bytes())
        run("pack", self.root, "matty", "--no-power-on")
        pm = ProfMap.load(self.root / "profile" / "prof.map")
        self.assertEqual(pm.get(4), "")
        self.assertEqual(pm.get(5), "Mine/Keep.rt6")

    def test_missing_stock_profile(self):
        (self.root / "profile" / KURO / "Sony KV-FV310 - 4K HDR BFI.rt4").unlink()
        code, text = run("pack", self.root, "matty")
        self.assertEqual(code, 2)
        self.assertIn("doesn't have the stock profile", text)


if __name__ == "__main__":
    unittest.main()
