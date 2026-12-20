"""Build a fresh RetroTINK SD card: stock image, firmware, optionally your old profiles."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from . import card, devices
from . import firmware as fw
from . import setup as su
from .profmap import ProfMap


@dataclass
class Result:
    files: int = 0
    image: str = ""
    firmware: str = ""
    update_method: str | None = None   # "menu", "reset" or None (nothing to update)
    carried: list = field(default_factory=list)


def build(target: Path, model_key: str = "6x-ce", image: Path | None = None,
          firmware: str = "latest", carry_from: Path | None = None, say=print) -> Result:
    """Lay a stock image on an empty card, add firmware, carry over the user's own files.

    firmware: "latest" (download newest release), "image" (keep the image's own), or a path
    to a zip/folder/card to copy firmware from (e.g. the old card, to match what the Tink runs).
    """
    target = Path(target)
    model = devices.get(model_key)
    if card.classify(target) != "empty":
        raise fw.FirmwareError(f"{target} isn't empty; a fresh card has to start empty")
    res = Result()

    if image is None:
        images = fw.sd_images(model.key)
        if not images:
            raise fw.FirmwareError(f"RetroTINK publishes no SD image for the {model.name}")
        _digits, name, url = images[0]
        say(f"Downloading RetroTINK's stock SD image {name}…")
        data = fw.fetch(url)
        res.image = name
    else:
        data = Path(image).read_bytes()
        res.image = Path(image).name
    res.files = fw.install_image(data, target)
    say(f"Laid out {res.files} files from {res.image}")

    if firmware == "image":
        res.firmware = "the image's own"
    else:
        if firmware == "latest":
            rel = fw.releases("experimental")[0]
            say(f"Downloading firmware {rel.version}…")
            blob = fw.fetch(rel.url)
            fw.verify(blob, rel.sha256)
            files = fw.firmware_files_in(blob)
            res.firmware = rel.version
            res.update_method = "reset"
        else:
            src = Path(firmware).expanduser()
            files = fw.firmware_files_in(src)
            res.firmware = f"copied from {src}"
            res.update_method = None
        fw.install_firmware(fw.only_for_model(files, model.key), target)

    if carry_from is not None:
        res.carried = carry_over(Path(carry_from), target)
    return res


def carry_over(old: Path, new: Path) -> list:
    """Copy the user's own profiles, button map and setup from an old card."""
    old = card.find_root(old)
    copied = []
    own = {p for p in card.iter_profiles(old) if su.device_saved(p)}
    pm = card.profmap_path(old)
    if pm.exists():
        for _label, rel in ProfMap.load(pm).entries():
            if rel and (old / card.PROFILE_DIR / rel).is_file():
                own.add(old / card.PROFILE_DIR / rel)
    for p in sorted(own):
        rel = p.relative_to(old)
        dest = new / rel
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest)
            copied.append(rel.as_posix())
    for extra in (card.PROFILE_DIR + "/" + card.PROFMAP_NAME, su.SETUP_NAME):
        if (old / extra).is_file():
            (new / extra).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(old / extra, new / extra)
            copied.append(extra)
    return copied
