"""Format an SD card for the RetroTINK: one FAT32 partition. Erases everything on it.

RetroTINK asks for a "freshly formatted FAT32 SD card"; nothing says exFAT works. FAT32 is
used whatever the size: officially up to 32 GB, and larger cards formatted FAT32 are reported
to work (Windows' own formatter refuses FAT32 above 32 GB; Linux's mkfs.vfat doesn't).

Safety: only removable disks are offered, never one holding a mounted system folder, and the
caller must have the user type the device name before format() is called.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
from dataclasses import dataclass, field

LABEL = "RETROTINK"
SYSTEM_MOUNTS = ("/", "/boot", "/boot/efi", "/efi", "/home", "/usr", "/var", "[SWAP]")
OFFICIAL_MAX_BYTES = 32 * 1000 ** 3


class FormatError(Exception):
    pass


@dataclass
class Disk:
    name: str          # e.g. "sda" or "mmcblk0"
    path: str          # e.g. "/dev/sda"
    size_bytes: int
    reader: str
    partitions: list = field(default_factory=list)   # [{'path','size','fstype','label','mounts'}]

    @property
    def size_text(self) -> str:
        gb = self.size_bytes / 1000 ** 3
        return f"{gb:.1f} GB" if gb < 100 else f"{gb:.0f} GB"

    @property
    def over_official_max(self) -> bool:
        return self.size_bytes > OFFICIAL_MAX_BYTES * 1.05   # "32 GB" cards are a bit under

    def partition_path(self, n: int = 1) -> str:
        return f"{self.path}p{n}" if self.name[-1].isdigit() else f"{self.path}{n}"


def removable_disks(lsblk_json: str | None = None) -> list:
    """Removable whole disks safe to offer for formatting (Linux)."""
    if lsblk_json is None:
        try:
            lsblk_json = subprocess.run(
                ["lsblk", "-J", "-b", "-o",
                 "NAME,PATH,SIZE,TYPE,RM,HOTPLUG,MODEL,VENDOR,FSTYPE,LABEL,MOUNTPOINTS"],
                capture_output=True, text=True, timeout=30, check=True).stdout
        except (OSError, subprocess.SubprocessError):
            return []
    out = []
    for dev in json.loads(lsblk_json).get("blockdevices", []):
        if dev.get("type") != "disk":
            continue
        removable = bool(dev.get("rm")) or bool(dev.get("hotplug")) or dev["name"].startswith("mmcblk")
        if not removable or not int(dev.get("size") or 0):
            continue
        parts, system = [], False
        for child in [dev] + (dev.get("children") or []):
            mounts = [m for m in (child.get("mountpoints") or []) if m]
            if any(m in SYSTEM_MOUNTS or m.startswith(("/boot", "/usr", "/var")) for m in mounts):
                system = True
            if child is not dev:
                parts.append({"path": child.get("path"), "size": int(child.get("size") or 0),
                              "fstype": child.get("fstype") or "", "label": child.get("label") or "",
                              "mounts": mounts})
        if system:
            continue
        reader = " ".join(x.strip() for x in (dev.get("vendor"), dev.get("model")) if x and x.strip())
        out.append(Disk(dev["name"], dev.get("path") or f"/dev/{dev['name']}", int(dev["size"]),
                        reader, parts))
    return out


def admin_prefix() -> list:
    """How to run a command as administrator: sudo, else pkexec."""
    if os.geteuid() == 0:
        return []
    for tool in ("sudo", "pkexec"):
        if shutil.which(tool):
            return [tool]
    raise FormatError("formatting needs administrator rights, but neither sudo nor pkexec is available")


def missing_tools() -> list:
    return [t for t in ("sfdisk", "mkfs.vfat") if not shutil.which(t)]


def script(disk: Disk) -> str:
    """The shell commands that repartition and format the disk (run once, as administrator)."""
    d, p = shlex.quote(disk.path), shlex.quote(disk.partition_path(1))
    return " && ".join([
        f"wipefs -a {d} >/dev/null 2>&1 || true",
        f"printf 'label: dos\\n,,c\\n' | sfdisk --quiet {d}",     # one FAT32 (LBA) partition
        f"(partprobe {d} 2>/dev/null || true)",
        f"for i in 1 2 3 4 5 6 7 8 9 10; do [ -b {p} ] && break; sleep 0.5; done",
        f"mkfs.vfat -F 32 -n {LABEL} {p} >/dev/null",
    ])


def format_disk(disk: Disk, confirm_name: str, run=subprocess.run) -> str:
    """Erase the disk and make one FAT32 partition. Returns the new partition's path.

    ``confirm_name`` must be what the user typed; it has to match the device name exactly.
    """
    if confirm_name.strip() not in (disk.name, disk.path):
        raise FormatError("the typed name doesn't match the device; nothing was erased")
    if missing_tools():
        raise FormatError(f"missing {', '.join(missing_tools())} (install util-linux and dosfstools)")
    for part in disk.partitions:
        if part["mounts"]:
            run(["udisksctl", "unmount", "-b", part["path"]], capture_output=True)
    result = run(admin_prefix() + ["sh", "-c", script(disk)])
    if getattr(result, "returncode", 1) != 0:
        raise FormatError("formatting failed (see the messages above)")
    return disk.partition_path(1)
