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
    running: str | None = None


def build(target: Path, model_key: str = "6x-ce", image: Path | None = None,
          firmware: str = "latest", carry_from: Path | None = None, say=print,
          running: str | None = None, progress=None) -> Result:
    """Lay a stock image on an empty card, add firmware, carry over the user's own files.

    firmware: "latest" (download newest release), "image" (keep the image's own), or a path
    to a zip/folder/card to copy firmware from (e.g. the old card, to match what the Tink runs).
    progress: optional factory, label -> callback for firmware.fetch (download progress).
    running: with "latest", the firmware version the RetroTINK runs now, if the user knows it.
    Then that version's bitstream goes on the card too, so it boots and can update from the
    menu (or, if it's already the newest, there's nothing to install). Unknown: Reset button.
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
        if not progress:
            say(f"Downloading RetroTINK's stock SD image {name}…")
        data = fw.fetch(url, progress(f"RetroTINK's stock SD image {name}") if progress else None)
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
            rels = fw.releases("experimental")
            rel = rels[0]
            if not progress:
                say(f"Downloading firmware {rel.version}…")
            files = fw.only_for_model(fw.firmware_files_in(_download(rel, progress)), model.key)
            res.firmware = rel.version
            res.update_method = "reset"
            if running and running == rel.version:
                res.update_method = None          # already the newest: it just boots
            elif running:
                old = next((r for r in rels if r.version == running), None)
                if old is None:
                    say(f"Version {running} isn't on RetroTINK's release page; using the Reset button instead.")
                else:
                    if not progress:
                        say(f"Downloading your current firmware {old.version} so the card boots…")
                    extra = fw.only_for_model(fw.firmware_files_in(_download(old, progress)), model.key)
                    files.update({n: d for n, d in extra.items() if n.lower().endswith(".rbf")})
                    res.firmware = f"{rel.version} (and {old.version}, which your RetroTINK runs)"
                    res.update_method = "menu"
        else:
            src = Path(firmware).expanduser()
            files = fw.firmware_files_in(src)
            res.firmware = f"copied from {src}"
            res.update_method = None
        fw.install_firmware(fw.only_for_model(files, model.key), target)
    res.running = running

    if carry_from is not None:
        res.carried = carry_over(Path(carry_from), target)
    return res


def _download(rel, progress=None) -> bytes:
    blob = fw.fetch(rel.url, progress(f"firmware {rel.version}") if progress else None)
    fw.verify(blob, rel.sha256)
    return blob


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
