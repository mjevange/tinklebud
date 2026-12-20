import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from tinklebud import firmware as fw
from tests.test_cli import run

PAGE = """
## Instructions
## Version 1.99.29 (2026-12-12)
### [Download](https://cdn.example/rt4k_199290.zip)
CRC-32: `D017CA27`
SHA-256: `2201fee525f3ced9d704b167ba283a7c1b09d221ffde78428260961b7523b2a4`

## Version 1.99.28 (2026-12-10)
Notes without a download.

## Version 1.99.26 (2026-12-01)
### [Download](https://cdn.example/rt4k_199260.zip)
"""


def make_zip(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


class Firmware(unittest.TestCase):
    def test_parse_releases_takes_links_and_sha_as_published(self):
        rels = fw.parse_releases(PAGE)
        self.assertEqual([r.version for r in rels], ["1.99.29", "1.99.26"])
        self.assertEqual(rels[0].url, "https://cdn.example/rt4k_199290.zip")
        self.assertTrue(rels[0].sha256.startswith("2201fee5"))
        self.assertIsNone(rels[1].sha256)

    def test_verify(self):
        fw.verify(b"x", None)
        with self.assertRaises(fw.FirmwareError):
            fw.verify(b"x", "0" * 64)

    def test_firmware_files_from_zip_skip_junk(self):
        z = make_zip({"rt4kup.bin": b"u", "rt6x_199290.rbf": b"6", "readme.txt": b"r",
                      "__MACOSX/._rt4kup.bin": b"junk", "sub/rt4k_199290.rbf": b"4"})
        files = fw.firmware_files_in(z)
        self.assertEqual(sorted(files), ["rt4k_199290.rbf", "rt4kup.bin", "rt6x_199290.rbf"])

    def test_only_for_model(self):
        files = {"rt4kup.bin": b"u", "rt4k_199290.rbf": b"4", "rt4kce_199290.rbf": b"c",
                 "rt6x_199290.rbf": b"6"}
        self.assertEqual(sorted(fw.only_for_model(files, "6x-ce")), ["rt4kup.bin", "rt6x_199290.rbf"])
        self.assertEqual(sorted(fw.only_for_model(files, "4k")),
                         ["rt4k_199290.rbf", "rt4kce_199290.rbf", "rt4kup.bin"])
        self.assertEqual(sorted(fw.only_for_model(files, "4k-pro")), ["rt4k_199290.rbf", "rt4kup.bin"])
        self.assertEqual(sorted(fw.only_for_model(files, "4k-ce")), ["rt4kce_199290.rbf", "rt4kup.bin"])
        self.assertEqual(fw.only_for_model(files, None), files)
        with self.assertRaises(fw.FirmwareError):
            fw.only_for_model({"rt4kup.bin": b"u", "rt4k_1.rbf": b"4"}, "6x-ce")

    def test_firmware_command_copies_only_this_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, card = Path(tmp) / "rel", Path(tmp) / "card"
            src.mkdir()
            card.mkdir()
            for n in ("rt4kup.bin", "rt4k_199300.rbf", "rt4kce_199300.rbf", "rt6x_199300.rbf"):
                (src / n).write_bytes(b"x")
            (card / "rt6x_199290.rbf").write_bytes(b"old")   # a 6X card
            run("firmware", card, "--from", src)
            self.assertEqual(sorted(p.name for p in card.iterdir()),
                             ["rt4kup.bin", "rt6x_199290.rbf", "rt6x_199300.rbf"])
            run("firmware", card, "--from", src, "--all-models")
            self.assertTrue((card / "rt4k_199300.rbf").exists())

    def test_firmware_needs_updater(self):
        with self.assertRaises(fw.FirmwareError):
            fw.firmware_files_in(make_zip({"rt6x_1.rbf": b"x"}))

    def test_sd_images_filters_model(self):
        listing = [{"name": "Rt4k_196_sdcard.zip", "download_url": "u1"},
                   {"name": "Rt6x_1770_sdcard.zip", "download_url": "u2"},
                   {"name": "Rt6x_1560_sdcard.zip", "download_url": "u3"}]
        self.assertEqual([n for _, n, _ in fw.sd_images("6x-ce", listing)],
                         ["Rt6x_1770_sdcard.zip", "Rt6x_1560_sdcard.zip"])

    def test_install_image_strips_top_folder_and_refuses_non_empty(self):
        z = make_zip({"RT6X_SD/rt6x_1770.rbf": b"f", "RT6X_SD/profile/a.rt6": b"p",
                      "RT6X_SD/._junk": b"j"})
        with tempfile.TemporaryDirectory() as tmp:
            card = Path(tmp) / "card"
            card.mkdir()
            self.assertEqual(fw.install_image(z, card), 2)
            self.assertTrue((card / "profile" / "a.rt6").is_file())
            self.assertFalse((card / "._junk").exists())
            with self.assertRaises(fw.FirmwareError):
                fw.install_image(z, card)

    def test_firmware_command_from_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, card = Path(tmp) / "rel", Path(tmp) / "card"
            src.mkdir()
            card.mkdir()
            (src / "rt4kup.bin").write_bytes(b"u")
            (src / "rt6x_199290.rbf").write_bytes(b"6")
            code, text = run("firmware", card, "--from", src)
            self.assertEqual(code, 0)
            self.assertTrue((card / "rt6x_199290.rbf").is_file())
            self.assertIn("Reset button", text)  # fresh card: nothing bootable before
            (src / "rt6x_199300.rbf").write_bytes(b"7")
            code, text = run("firmware", card, "--from", src)
            self.assertIn("Check SD Card", text)  # card already had firmware


if __name__ == "__main__":
    unittest.main()
