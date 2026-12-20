"""RetroTINK firmware and stock SD-card images, from RetroTINK's own published pages.

Release links and SHA-256 sums are read from the markdown pages in the RetroTINK-LLC/firmware
repository (the source of retrotink-llc.github.io/firmware), never guessed. One release zip
serves every model: it holds rt4kup.bin plus rt4k_*, rt4kce_* and rt6x_* bitstreams (.rbf).

How the Tink updates (RetroTINK's instructions):
* Menu: Advanced Settings > OSD/Firmware > Check SD Card. The Tink must first boot from the
  card, so the .rbf of the firmware it currently runs has to be there too (keep old .rbf).
* Reset button: unplug power, hold the Reset button, plug power back in. Works without the old
  .rbf, so it's the way to update from a fresh card or an unknown current version.
* Either way: about 40 s, LED flashing pink then blue, then green. Red blinking = error.
"""

from __future__ import annotations

import hashlib
import io
import re
import shutil
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

REPO = "RetroTINK-LLC/firmware"
RAW = f"https://raw.githubusercontent.com/{REPO}/main"
PAGES = {"experimental": f"{RAW}/4k-experimental.md", "stable": f"{RAW}/4k.md"}
SD_IMAGES_API = f"https://api.github.com/repos/{REPO}/contents/RetroTINK-4K/SD%20card%20images"
USER_AGENT = "tinklebud"

FIRMWARE_FILE = re.compile(r"^(rt4kup\.bin|rt(?:4k|4kce|6x)_[0-9a-z]+\.rbf)$", re.I)
_VERSION_HEAD = re.compile(r"^##\s+Version\s+([0-9][0-9A-Za-z.\-]*)\s*(?:\(([^)]*)\))?", re.M)
_DOWNLOAD = re.compile(r"\[Download\]\((https?://[^)\s]+\.zip)\)", re.I)
_SHA = re.compile(r"SHA-256:\s*`([0-9a-fA-F]{64})`")
_IMAGE = re.compile(r"^(Rt6x|Rt4k)_([0-9a-z]+)_sdcard\.zip$", re.I)


@dataclass
class Release:
    version: str
    date: str
    url: str
    sha256: str | None


class FirmwareError(Exception):
    pass


# --- reading RetroTINK's pages ---------------------------------------------------------------

def parse_releases(markdown: str) -> list:
    """Releases in page order (newest first): each '## Version …' section's first download."""
    heads = list(_VERSION_HEAD.finditer(markdown))
    out = []
    for i, h in enumerate(heads):
        section = markdown[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(markdown)]
        dl = _DOWNLOAD.search(section)
        if not dl:
            continue
        sha = _SHA.search(section)
        out.append(Release(h.group(1), h.group(2) or "", dl.group(1), sha.group(1).lower() if sha else None))
    return out


def fetch(url: str, progress=None) -> bytes:
    """Download a URL. ``progress(done, total, finished)`` is called as bytes arrive."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            total = int(r.headers.get("Content-Length") or 0)
            chunks, done = [], 0
            while True:
                chunk = r.read(64 * 1024)
                if not chunk:
                    break
                chunks.append(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total, False)
            if progress:
                progress(done, total, True)
            return b"".join(chunks)
    except OSError as e:
        raise FirmwareError(f"couldn't download {url}: {e}") from None


def releases(channel: str = "experimental") -> list:
    return parse_releases(fetch(PAGES[channel]).decode("utf-8", "replace"))


def sd_images(model_key: str, listing: list | None = None) -> list:
    """[(firmware digits, name, download url)] of stock SD images for a model, newest first."""
    import json
    if listing is None:
        listing = json.loads(fetch(SD_IMAGES_API).decode("utf-8"))
    prefix = "rt6x" if model_key == "6x-ce" else "rt4k"   # the 4K Pro and CE share one image
    found = []
    for item in listing:
        m = _IMAGE.match(item.get("name", ""))
        if m and m.group(1).lower() == prefix:
            found.append((m.group(2), item["name"], item.get("download_url")))
    return sorted(found, key=lambda x: _digits_key(x[0]), reverse=True)


def _digits_key(d: str):
    return [int(p) if p.isdigit() else p for p in re.findall(r"\d+|\D+", d)]


# --- verifying and installing ----------------------------------------------------------------

def verify(data: bytes, sha256: str | None) -> None:
    if sha256 and hashlib.sha256(data).hexdigest() != sha256.lower():
        raise FirmwareError("download doesn't match RetroTINK's published SHA-256; not installing")


def _zip_members(zf: zipfile.ZipFile):
    for info in zf.infolist():
        name = info.filename
        if info.is_dir() or "__MACOSX/" in name or Path(name).name.startswith("._"):
            continue
        yield info


def firmware_files_in(source: Path | bytes) -> dict:
    """{filename: bytes} of rt4kup.bin and .rbf files in a zip (bytes/path) or a folder."""
    out = {}
    if isinstance(source, (bytes, bytearray)) or (Path(source).is_file() and zipfile.is_zipfile(source)):
        zf = zipfile.ZipFile(io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source)
        for info in _zip_members(zf):
            name = Path(info.filename).name
            if FIRMWARE_FILE.match(name):
                out[name] = zf.read(info)
    elif Path(source).is_dir():
        for p in Path(source).iterdir():
            if p.is_file() and FIRMWARE_FILE.match(p.name):
                out[p.name] = p.read_bytes()
    if not out:
        raise FirmwareError(f"no firmware files (rt4kup.bin / *.rbf) in {source if not isinstance(source, (bytes, bytearray)) else 'the download'}")
    if "rt4kup.bin" not in {n.lower() for n in out}:
        raise FirmwareError("the firmware has no rt4kup.bin")
    return out


BITSTREAM_PREFIXES = {"6x-ce": ("rt6x_",), "4k-pro": ("rt4k_",), "4k-ce": ("rt4kce_",),
                      "4k": ("rt4k_", "rt4kce_")}


def only_for_model(files: dict, model_key: str | None) -> dict:
    """Keep rt4kup.bin (the updater every model uses) and that model's .rbf files.

    Confirmed on a 6X CE: rt4kup.bin plus the rt6x_ bitstream alone updates fine. With no
    model, everything is kept.
    """
    prefixes = BITSTREAM_PREFIXES.get(model_key or "")
    if not prefixes:
        return files
    kept = {n: d for n, d in files.items()
            if n.lower() == "rt4kup.bin" or n.lower().startswith(prefixes)}
    if not any(n.lower().endswith(".rbf") for n in kept):
        raise FirmwareError(f"this firmware has no bitstream for the {model_key}")
    return kept


def install_firmware(files: dict, root: Path) -> list:
    """Write firmware files to the card root (replacing rt4kup.bin, keeping other .rbf)."""
    from .card import atomic_write
    for name, data in sorted(files.items()):
        atomic_write(Path(root) / name, data)
    return sorted(files)


def card_firmware(root: Path) -> dict:
    """What firmware files the card has: {'rbf': [...], 'updater': bool}."""
    names = [p.name for p in Path(root).iterdir() if p.is_file()]
    return {"rbf": sorted(n for n in names if n.lower().endswith(".rbf")),
            "updater": any(n.lower() == "rt4kup.bin" for n in names)}


def install_image(zip_source: Path | bytes, target: Path) -> int:
    """Lay a stock SD image onto an empty card: strip the zip's top folder and macOS junk."""
    from .card import classify
    target = Path(target)
    if classify(target) != "empty":
        raise FirmwareError(f"{target} isn't empty; a fresh card must start empty (format it first)")
    zf = zipfile.ZipFile(io.BytesIO(zip_source) if isinstance(zip_source, (bytes, bytearray)) else zip_source)
    members = list(_zip_members(zf))
    tops = {Path(m.filename).parts[0] for m in members}
    strip = 1 if len(tops) == 1 and all(len(Path(m.filename).parts) > 1 for m in members) else 0
    count = 0
    for info in members:
        rel = Path(*Path(info.filename).parts[strip:])
        dest = (target / rel).resolve()
        if target.resolve() not in dest.parents:
            raise FirmwareError(f"unsafe path in zip: {info.filename}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as src, open(dest, "wb") as out:
            shutil.copyfileobj(src, out)
        count += 1
    return count


UPDATE_STEPS = {
    "menu": [
        "Put the card in the RetroTINK and power it on.",
        "Go to Advanced Settings > OSD/Firmware > Check SD Card, and confirm the install.",
        "Wait about 40 seconds: the LED flashes pink, then blue, then turns green. Done.",
    ],
    "reset": [
        "Put the card in the RetroTINK with its power unplugged.",
        "Hold down the Reset button, then plug the power back in. The install starts automatically.",
        "Wait about 40 seconds: the LED flashes pink, then blue, then turns green. Done.",
        "If the LED blinks red, the install failed: check the card's files and try again.",
    ],
}
