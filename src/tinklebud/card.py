"""SD-card helpers: find the card root, back it up, write files safely."""

from __future__ import annotations

import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from .profile import Profile, is_profile_path

PROFILE_DIR = "profile"
PROFMAP_NAME = "prof.map"


class CardError(Exception):
    pass


# Entries a freshly formatted card may already contain.
_SYSTEM_ENTRIES = {"System Volume Information", ".Trashes", ".fseventsd", ".Spotlight-V100",
                   "lost+found", "$RECYCLE.BIN", ".DS_Store"}


def mount_candidates() -> list:
    """Folders where removable media get mounted on Linux, macOS and Windows."""
    import os
    import string
    user = os.environ.get("USER") or os.environ.get("USERNAME") or ""
    patterns = [Path("/run/media") / user, Path("/media") / user, Path("/media"), Path("/mnt")]
    out = []
    for base in patterns:
        if base.is_dir():
            out += [p for p in sorted(base.iterdir()) if p.is_dir() and p not in patterns]
    vols = Path("/Volumes")
    if vols.is_dir():
        out += [p for p in sorted(vols.iterdir()) if p.is_dir() and not p.is_symlink()]
    if os.name == "nt":
        out += [Path(f"{d}:\\") for d in string.ascii_uppercase[3:] if Path(f"{d}:\\").exists()]
    seen, unique = set(), []
    for p in out:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return unique


def classify(path: Path) -> str:
    """'retrotink' (a RetroTINK card), 'empty' (nothing but system files), or 'other'."""
    try:
        entries = [e for e in Path(path).iterdir() if e.name not in _SYSTEM_ENTRIES]
    except OSError:
        return "other"
    if not entries:
        return "empty"
    names = {e.name.lower() for e in entries}
    if (Path(path) / PROFILE_DIR).is_dir() and (
            "rt4kup.bin" in names or any(n.endswith(".rbf") for n in names)):
        return "retrotink"
    return "other"


def find_cards(candidates=None) -> list:
    """[(path, kind)] for mounted volumes that are RetroTINK cards or empty (fresh-card ready)."""
    found = []
    for p in (mount_candidates() if candidates is None else candidates):
        kind = classify(p)
        if kind in ("retrotink", "empty"):
            found.append((p, kind))
    return found


# --- unmounted cards (Linux) -------------------------------------------------------------------

def _run(cmd: list) -> str | None:
    import shutil as _sh
    import subprocess
    if not _sh.which(cmd[0]):
        return None
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def unmounted_cards(lsblk_json: str | None = None) -> list:
    """Removable FAT/exFAT partitions that are inserted but not mounted (Linux, via lsblk).

    [{'device': '/dev/sda1', 'size': '958.9M', 'label': 'SDCARD'}]
    """
    import json
    raw = lsblk_json if lsblk_json is not None else _run(
        ["lsblk", "-J", "-o", "NAME,PATH,SIZE,FSTYPE,LABEL,RM,HOTPLUG,MOUNTPOINTS"])
    if not raw:
        return []
    out = []

    def walk(dev, removable):
        removable = removable or bool(dev.get("rm")) or bool(dev.get("hotplug"))
        for child in dev.get("children") or []:
            walk(child, removable)
        mounts = [m for m in (dev.get("mountpoints") or []) if m]
        if removable and not mounts and (dev.get("fstype") or "").lower() in ("vfat", "exfat"):
            out.append({"device": dev.get("path") or f"/dev/{dev['name']}",
                        "size": dev.get("size") or "", "label": dev.get("label") or ""})

    for dev in json.loads(raw).get("blockdevices", []):
        walk(dev, False)
    return out


def mount(device: str) -> Path:
    """Mount a card with udisksctl (no root needed); returns where it was mounted."""
    import re
    out = _run(["udisksctl", "mount", "-b", device])
    m = re.search(r" at (.+?)\.?\s*$", out or "")
    if not m:
        raise CardError(f"couldn't mount {device} (is udisks2 installed?)")
    return Path(m.group(1))


def unmount(path: Path) -> bool:
    """Safely unmount the card mounted at path (udisksctl). True if it worked."""
    src = (_run(["findmnt", "-n", "-o", "SOURCE", "--target", str(path)]) or "").strip()
    if not src.startswith("/dev/"):
        return False
    _run(["sync"])
    return _run(["udisksctl", "unmount", "-b", src]) is not None


def find_root(path: str | Path) -> Path:
    """The card root: the given folder or the nearest parent with a profile/ folder."""
    p = Path(path).expanduser().resolve()
    for candidate in [p, *p.parents]:
        if (candidate / PROFILE_DIR).is_dir():
            return candidate
    raise CardError(f"{path}: no '{PROFILE_DIR}' folder here or above; is this a RetroTINK SD card?")


def profmap_path(root: Path) -> Path:
    return root / PROFILE_DIR / PROFMAP_NAME


def iter_profiles(root: Path):
    """Every profile file under profile/, skipping macOS '._' files, sorted."""
    base = root / PROFILE_DIR
    yield from sorted(p for p in base.rglob("*") if p.is_file() and is_profile_path(p))


def backup(root: Path, dest: str | Path | None = None) -> Path:
    """Copy the whole card into a new timestamped folder and return it."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    parent = Path(dest).expanduser() if dest else Path.home() / "tinklebud-backups"
    target = parent / f"card-{stamp}"
    if target.exists():
        raise CardError(f"{target} already exists")
    parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(root, target, ignore=shutil.ignore_patterns("System Volume Information"))
    return target


def backup_file(path: str | Path, dest: str | Path | None = None) -> Path:
    """Copy one file into a timestamped backup folder and return the copy's path."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    parent = Path(dest).expanduser() if dest else Path.home() / "tinklebud-backups"
    folder = parent / f"files-{stamp}"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / Path(path).name
    n = 2
    while target.exists():
        target = folder / f"{Path(path).stem}-{n}{Path(path).suffix}"
        n += 1
    shutil.copy2(path, target)
    return target


def atomic_write(path: Path, data: bytes) -> None:
    """Write via a temp file in the same folder, fsync, then rename over the target."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=".tinklebud-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def write_profile(profile: Profile, path: Path) -> None:
    """Serialise with a fresh CRC, check it parses back identically, then write atomically."""
    data = profile.to_bytes()
    check = Profile.parse(data)
    if not check.crc_ok or check.to_bytes() != data:
        raise CardError("internal error: profile failed its own CRC check; nothing written")
    atomic_write(path, data)


def relative_profile_path(root: Path, profile: str | Path) -> str:
    """A profile path as prof.map stores it: relative to profile/, with forward slashes.

    Accepts an absolute/relative filesystem path or a path already relative to profile/.
    """
    base = (root / PROFILE_DIR).resolve()
    p = Path(profile).expanduser()
    candidates = [p.resolve()] if p.is_absolute() or p.exists() else []
    candidates.append((base / p).resolve())
    for c in candidates:
        if c.is_file():
            try:
                return c.relative_to(base).as_posix()
            except ValueError:
                raise CardError(f"{profile} is not inside {base}") from None
    raise CardError(f"{profile}: no such profile under {base}")
