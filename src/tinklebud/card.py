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
