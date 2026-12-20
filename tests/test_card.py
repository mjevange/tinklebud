import tempfile
import unittest
from pathlib import Path

from tinklebud import card
from tinklebud.profile import Profile
from tests.fixtures import make_profile


class CardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "SDCARD"
        (self.root / "profile" / "Sub").mkdir(parents=True)
        self.prof = self.root / "profile" / "Sub" / "A.rt6"
        self.prof.write_bytes(make_profile().to_bytes())
        (self.root / "profile" / "Sub" / "._A.rt6").write_bytes(b"junk")

    def tearDown(self):
        self.tmp.cleanup()

    def test_classify_and_find_cards(self):
        empty = Path(self.tmp.name) / "BLANK"
        (empty / "System Volume Information").mkdir(parents=True)
        other = Path(self.tmp.name) / "PHOTOS"
        other.mkdir()
        (other / "a.jpg").write_bytes(b"")
        (self.root / "rt6x_199290.rbf").write_bytes(b"")
        self.assertEqual(card.classify(self.root), "retrotink")
        self.assertEqual(card.classify(empty), "empty")
        self.assertEqual(card.classify(other), "other")
        found = card.find_cards([self.root, empty, other])
        self.assertEqual([(p.name, k) for p, k in found], [("SDCARD", "retrotink"), ("BLANK", "empty")])

    def test_unmounted_cards_from_lsblk(self):
        import json
        sample = json.dumps({"blockdevices": [
            {"name": "sda", "path": "/dev/sda", "size": "959M", "fstype": None, "label": None,
             "rm": True, "hotplug": True, "mountpoints": [None], "children": [
                 {"name": "sda1", "path": "/dev/sda1", "size": "958.9M", "fstype": "vfat",
                  "label": "TINK", "rm": True, "hotplug": True, "mountpoints": [None]}]},
            {"name": "nvme0n1", "path": "/dev/nvme0n1", "size": "238G", "rm": False, "hotplug": False,
             "fstype": None, "mountpoints": [None], "children": [
                 {"name": "nvme0n1p1", "path": "/dev/nvme0n1p1", "size": "100M", "fstype": "vfat",
                  "rm": False, "hotplug": False, "mountpoints": [None]}]},
            {"name": "sdb", "path": "/dev/sdb", "size": "32G", "rm": True, "hotplug": True,
             "fstype": None, "mountpoints": [None], "children": [
                 {"name": "sdb1", "path": "/dev/sdb1", "size": "32G", "fstype": "vfat",
                  "rm": True, "hotplug": True, "mountpoints": ["/run/media/me/X"]}]}]})
        self.assertEqual(card.unmounted_cards(sample),
                         [{"device": "/dev/sda1", "size": "958.9M", "label": "TINK", "reader": ""}])

    def test_card_title_and_reader(self):
        import json
        sample = json.dumps({"blockdevices": [
            {"name": "sda", "path": "/dev/sda", "size": "959M", "model": "SDDR-113", "vendor": "SanDisk ",
             "rm": True, "hotplug": True, "fstype": None, "mountpoints": [], "children": [
                 {"name": "sda1", "path": "/dev/sda1", "size": "958.9M", "fstype": "vfat", "label": None,
                  "model": None, "vendor": None, "rm": True, "hotplug": True,
                  "mountpoints": ["/run/media/me/1A2B-3C4D"]}]}]})
        info = card.removable_partitions(sample)[0]
        self.assertEqual(info["reader"], "SanDisk SDDR-113")
        self.assertEqual(info["mounts"], ["/run/media/me/1A2B-3C4D"])
        self.assertEqual(card.card_title(info), "SD card · 959 MB · SanDisk SDDR-113")
        self.assertEqual(card.unmounted_cards(sample), [])
        self.assertEqual(card.nice_size("29.7G"), "29.7 GB")

    def test_mount_parses_udisksctl(self):
        from unittest import mock
        with mock.patch.object(card, "_run", return_value="Mounted /dev/sda1 at /run/media/me/1A2B-3C4D\n"):
            self.assertEqual(card.mount("/dev/sda1"), Path("/run/media/me/1A2B-3C4D"))
        with mock.patch.object(card, "_run", return_value=None):
            with self.assertRaises(card.CardError):
                card.mount("/dev/sda1")

    def test_find_root_from_inside(self):
        self.assertEqual(card.find_root(self.root / "profile" / "Sub"), self.root.resolve())

    def test_find_root_rejects_other_folders(self):
        with self.assertRaises(card.CardError):
            card.find_root(self.tmp.name)

    def test_iter_profiles_skips_appledouble(self):
        self.assertEqual([p.name for p in card.iter_profiles(self.root)], ["A.rt6"])

    def test_write_profile_recomputes_crc(self):
        p = Profile.load(self.prof)
        p.body[592] = 1
        card.write_profile(p, self.prof)
        again = Profile.load(self.prof)
        self.assertTrue(again.crc_ok)
        self.assertEqual(again.body[592], 1)
        self.assertEqual(list(self.prof.parent.glob(".tinklebud-*")), [])

    def test_backup_copies_everything(self):
        dest = card.backup(self.root, Path(self.tmp.name) / "backups")
        self.assertTrue((dest / "profile" / "Sub" / "A.rt6").is_file())

    def test_relative_profile_path(self):
        self.assertEqual(card.relative_profile_path(self.root, self.prof), "Sub/A.rt6")
        self.assertEqual(card.relative_profile_path(self.root, "Sub/A.rt6"), "Sub/A.rt6")
        with self.assertRaises(card.CardError):
            card.relative_profile_path(self.root, "Sub/missing.rt6")


if __name__ == "__main__":
    unittest.main()
