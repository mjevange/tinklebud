"""The user's setup: which Tink, which display, which sources. Stored on the card.

`tinklebud.json` at the card root describes the three things a profile has to match:

* tink    - the RetroTINK model (detected from the card's firmware file)
* display - the output the TV accepts (resolution/refresh) and whether it does HDR
* sources - each console and how it's connected (which decides the Tink input)

Look (CRT effects) and fit (aspect/crop) are taste and are not part of the setup.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from . import card, devices
from .profile import Profile, ProfileError
from .profmap import ProfMap

SETUP_NAME = "tinklebud.json"
# Files the 6X CE writes carry this timestamp (it has no clock): 2020-01-01 00:00 UTC.
DEVICE_EPOCH = 1577836800


def path(root: Path) -> Path:
    return Path(root) / SETUP_NAME


def load(root: Path) -> dict | None:
    p = path(root)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError) as e:
        raise card.CardError(f"{p}: can't read setup ({e})") from None


def save(root: Path, data: dict) -> Path:
    p = path(root)
    card.atomic_write(p, (json.dumps(data, indent=2) + "\n").encode("utf-8"))
    return p


def empty() -> dict:
    return {"tink": {}, "display": {}, "sources": []}


def device_saved(p: Path) -> bool:
    """True for files written by the Tink itself (dated at its clockless epoch)."""
    return abs(p.stat().st_mtime - DEVICE_EPOCH) < 2 * 86400


def detect(root: Path, smap_for) -> dict:
    """Evidence from the card. ``smap_for(model)`` returns a SettingsMap for a model."""
    root = Path(root)
    model, version, evidence = devices.detect(root)
    found = {"model": model.key if model else None, "model_name": model.name if model else None,
             "firmware": version, "firmware_file": evidence, "profiles": [],
             "saved": 0, "inputs": Counter(), "outputs": Counter(), "hdr": Counter(), "flags": {}}
    smap = smap_for(model or devices.get(devices.DEFAULT_MODEL))

    # Profiles the Tink saved record the input and output actually in use, so they are the
    # evidence. Profiles that are only on buttons (e.g. stock imports) are listed, not counted.
    saved = {p for p in card.iter_profiles(root) if device_saved(p)}
    on_buttons = set()
    pm_path = card.profmap_path(root)
    if pm_path.exists():
        for _label, rel in ProfMap.load(pm_path).entries():
            target = root / card.PROFILE_DIR / rel
            if rel and target.is_file():
                on_buttons.add(target)
    found["saved"] = len(saved)
    for p in sorted(saved | on_buttons):
        found["profiles"].append(p.relative_to(root / card.PROFILE_DIR).as_posix())
    for p in sorted(saved):
        try:
            prof = Profile.load(p)
        except ProfileError:
            continue
        found["inputs"][smap.get("main-menu.input-source").decode(prof.body)] += 1
        found["outputs"][smap.get("hdmi-output.output-resolution").decode(prof.body)] += 1
        found["hdr"][smap.get("hdmi-output.hdr").decode(prof.body)] += 1
    for flag in sorted(root.glob("z_*")):
        if flag.is_file() and flag.stat().st_size <= 4:
            found["flags"][flag.name] = flag.read_bytes().hex()
    return found


def proposal(found: dict) -> dict:
    """A setup suggested by the evidence: the most common values in the user's own profiles."""
    data = empty()
    if found["model"]:
        data["tink"] = {"model": found["model"], "firmware": found["firmware"],
                        "detected_from": found["firmware_file"]}
    model = devices.MODELS.get(found["model"] or "")
    outputs = [o for o, _ in found["outputs"].most_common()
               if o and not (model and o in model.no_outputs)]
    if outputs:
        data["display"]["output"] = outputs[0]
        data["display"]["accepts"] = outputs
    hdr = [h for h, _ in found["hdr"].most_common() if h]
    if hdr:
        data["display"]["hdr"] = hdr[0]
    for i, (inp, _) in enumerate(x for x in found["inputs"].most_common() if x[0]):
        data["sources"].append({"name": f"source {i + 1}", "input": inp,
                                "console": "", "connection": ""})
    return data
