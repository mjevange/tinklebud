import tempfile
import unittest
from pathlib import Path

from tinklebud import checks, devices
from tinklebud.settings_map import SettingsMap
from tests.fixtures import make_profile

SIX = devices.get("6x-ce")
MAP = SettingsMap.bundled(SIX)
SETUP = {"display": {"output": "1080p120", "accepts": ["1080p60", "1080p120"], "hdr": "Off"},
         "sources": [{"name": "SNES", "input": "HD15/RGBS"}]}


def profile(**settings):
    p = make_profile()
    base = {"main-menu.input-source": "HD15/RGBS", "hdmi-output.output-resolution": "1080p120"}
    for k, v in {**base, **settings}.items():
        MAP.get(k).encode(p.body, v)
    return p


def problems(p, setup=SETUP, root=None):
    return [i.text for i in checks.check_profile(MAP, SIX, setup, p.body, root) if i.level == "problem"]


class Checks(unittest.TestCase):
    def test_matching_profile_is_clean(self):
        self.assertEqual(problems(profile()), [])

    def test_wrong_input(self):
        self.assertIn("input is SCART/RGBS",
                      problems(profile(**{"main-menu.input-source": "SCART/RGBS"}))[0])

    def test_input_the_model_lacks(self):
        out = problems(profile(**{"main-menu.input-source": "HDMI"}), setup=None)
        self.assertIn("doesn't exist on the RetroTINK 6X CE", out[0])

    def test_output_not_accepted(self):
        out = problems(profile(**{"hdmi-output.output-resolution": "1440p60"}))
        self.assertIn("1440p60", out[0])

    def test_hdr_on_non_hdr_display(self):
        self.assertIn("HDR", problems(profile(**{"hdmi-output.hdr": "HDR10 [8-bit]"}))[0])

    def test_triple_buffer_blocks_bfi(self):
        p = profile(**{"hdmi-output.sync-lock": "Triple Buffer", "bfi": "On"})
        self.assertIn("Triple Buffer", problems(p)[0])
        self.assertEqual(problems(profile(**{"hdmi-output.sync-lock": "Gen", "bfi": "On"})), [])

    def test_rt4k_style_bfi_is_a_note_on_6x(self):
        p = profile()
        p.body[616] = 1
        notes = [i.text for i in checks.check_profile(MAP, SIX, SETUP, p.body) if i.level == "note"]
        self.assertTrue(any("RetroTINK-4K way" in n for n in notes))

    def test_missing_mask_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mask" / "Set").mkdir(parents=True)
            (root / "mask" / "Set" / "ok.bmp").write_bytes(b"")
            self.assertEqual(problems(profile(**{"mask-file": "Set/ok.bmp"}), root=root), [])
            self.assertIn("isn't on the card",
                          problems(profile(**{"mask-file": "Set/gone.bmp"}), root=root)[0])

    def test_no_setup_skips_setup_checks(self):
        self.assertEqual(problems(profile(**{"main-menu.input-source": "SCART/RGBS"}), setup=None), [])


if __name__ == "__main__":
    unittest.main()
