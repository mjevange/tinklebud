import json
import unittest
from types import SimpleNamespace
from unittest import mock

from tinklebud import formatcard

GB = 1000 ** 3
LSBLK = json.dumps({"blockdevices": [
    {"name": "sda", "path": "/dev/sda", "size": 64 * GB, "type": "disk", "rm": True, "hotplug": True,
     "vendor": "SanDisk ", "model": "SDDR-113", "mountpoints": [None], "children": [
         {"name": "sda1", "path": "/dev/sda1", "size": 64 * GB, "type": "part", "fstype": "exfat",
          "label": "NEW", "mountpoints": ["/run/media/me/NEW"]}]},
    {"name": "nvme0n1", "path": "/dev/nvme0n1", "size": 256 * GB, "type": "disk", "rm": False,
     "hotplug": False, "mountpoints": [None], "children": [
         {"name": "nvme0n1p1", "path": "/dev/nvme0n1p1", "type": "part", "size": GB, "mountpoints": ["/"]}]},
    {"name": "mmcblk0", "path": "/dev/mmcblk0", "size": 8 * GB, "type": "disk", "rm": False,
     "hotplug": False, "mountpoints": [None]},
    {"name": "sdb", "path": "/dev/sdb", "size": 32 * GB, "type": "disk", "rm": True, "hotplug": True,
     "mountpoints": [None], "children": [
         {"name": "sdb1", "path": "/dev/sdb1", "type": "part", "size": 32 * GB, "mountpoints": ["/boot"]}]},
]})


class FormatCard(unittest.TestCase):
    def test_only_removable_non_system_disks(self):
        disks = formatcard.removable_disks(LSBLK)
        self.assertEqual([d.name for d in disks], ["sda", "mmcblk0"])   # not nvme, not /boot stick
        sda = disks[0]
        self.assertEqual(sda.reader, "SanDisk SDDR-113")
        self.assertTrue(sda.over_official_max)
        self.assertFalse(disks[1].over_official_max)
        self.assertEqual(disks[1].partition_path(), "/dev/mmcblk0p1")
        self.assertEqual(sda.partition_path(), "/dev/sda1")

    def test_script_makes_one_fat32_partition(self):
        sda = formatcard.removable_disks(LSBLK)[0]
        s = formatcard.script(sda)
        self.assertIn("sfdisk --quiet /dev/sda", s)
        self.assertIn(",,c", s)                          # FAT32 (LBA) partition type
        self.assertIn("mkfs.vfat -F 32 -n RETROTINK /dev/sda1", s)

    def test_typed_name_must_match(self):
        sda = formatcard.removable_disks(LSBLK)[0]
        run = mock.Mock()
        with self.assertRaises(formatcard.FormatError):
            formatcard.format_disk(sda, "sdb", run=run)
        run.assert_not_called()

    def test_format_unmounts_then_runs_as_admin(self):
        sda = formatcard.removable_disks(LSBLK)[0]
        calls = []
        run = lambda cmd, **kw: calls.append(cmd) or SimpleNamespace(returncode=0)  # noqa: E731
        with mock.patch.object(formatcard, "missing_tools", return_value=[]), \
                mock.patch.object(formatcard, "admin_prefix", return_value=["sudo"]):
            self.assertEqual(formatcard.format_disk(sda, "sda", run=run), "/dev/sda1")
        self.assertEqual(calls[0], ["udisksctl", "unmount", "-b", "/dev/sda1"])
        self.assertEqual(calls[1][:3], ["sudo", "sh", "-c"])


if __name__ == "__main__":
    unittest.main()
