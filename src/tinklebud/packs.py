"""Profile packs: recipes that build a set of favourite profiles onto a card's buttons.

A pack ships no profile files. It names stock profiles that come on every RetroTINK card,
the settings to change on each, and the order for the remote's buttons; the profiles are
then fitted to the user's own setup (input, output, HDR) like `retarget`.
"""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

from . import card
from .profile import Profile
from .profmap import ProfMap


class PackError(Exception):
    pass


def available(model_key: str | None = None) -> list:
    """[(key, name, about)] of the packs that ship with TINKleBUD: recommended first, taster last.

    With a model, only packs whose stock profiles that model's cards have.
    """
    found = []
    for f in resources.files("tinklebud").joinpath("data/packs").iterdir():
        if f.name.endswith(".json"):
            d = json.loads(f.read_text("utf-8"))
            if model_key and d.get("models") and model_key not in d["models"]:
                continue
            name = d["name"] + (" (recommended)" if d.get("recommended") else "")
            rank = 0 if d.get("recommended") else (2 if f.name == "taster.json" else 1)
            found.append((rank, d["name"], f.name[:-5], name, d.get("about", "")))
    return [(key, name, about) for _r, _n, key, name, about in sorted(found)]


def load(key: str) -> dict:
    f = resources.files("tinklebud").joinpath(f"data/packs/{key}.json")
    if not f.is_file():
        raise PackError(f"no pack '{key}' (have: {', '.join(k for k, _, _ in available())})")
    return json.loads(f.read_text("utf-8"))


def _apply(smap, body, settings: dict) -> None:
    for key, value in settings.items():
        s = smap.get(key)
        modes = (smap.modes_used(body) or [0]) if s.per_mode else [0]
        for el in modes:
            s.encode(body, value, el)


def keeps_output(model_key: str | None, source: Path) -> bool:
    """Leave the output resolution alone on a RetroTINK-4K profile loaded by a 6X CE.

    A .rt4 asks for 4K output and stores scaling worked out for a 4K picture. The 6X CE can't
    output 4K, so on load it converts the whole profile to its own output mode. Changing the
    output setting first stops that conversion and leaves a 4K-sized picture on a 1080p screen.
    """
    return model_key == "6x-ce" and Path(source).suffix.lower() == ".rt4"


def selected(pack: dict, include=(), model_key: str | None = None) -> list:
    """The pack's profiles, minus optional ones not asked for and ones for other models."""
    return [p for p in pack["profiles"]
            if (not p.get("optional") or p["optional"] in include)
            and (not model_key or not p.get("only") or model_key in p["only"])]


def build(root: Path, pack: dict, smap, setup: dict | None, first_button: int = 1,
          power_on: bool = True, say=print, include=()) -> list:
    """Write the pack's profiles under profile/<folder>/, map them to buttons. Returns paths.

    include: optional parts to add, e.g. {"stretch"}.
    """
    root = Path(root)
    model_key = getattr(getattr(smap, "model", None), "key", None)
    if model_key and pack.get("models") and model_key not in pack["models"]:
        raise PackError(f"the {pack['name']} pack is for {', '.join(pack['models'])} cards only")
    profiles = selected(pack, include, model_key)
    if first_button < 1 or first_button + len(profiles) - 1 > 12:
        raise PackError(f"{len(profiles)} profiles don't fit on buttons from {first_button}")
    setup = setup or {}
    disp = setup.get("display") or {}
    sources = setup.get("sources") or []
    fit_setup = {}
    if sources:
        fit_setup["main-menu.input-source"] = sources[0]["input"]
    if pack.get("fill_crop") == "console":
        from . import consoles
        top, bottom = consoles.crop(sources[0].get("console") if sources else None)
        fit_setup["scaling-crop-setup.top-trim"] = top
        fit_setup["scaling-crop-setup.bottom-trim"] = bottom
    if disp.get("output"):
        fit_setup["hdmi-output.output-resolution"] = disp["output"]
    if disp.get("hdr"):
        fit_setup["hdmi-output.hdr"] = disp["hdr"]

    folder = root / card.PROFILE_DIR / pack["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    pm_path = card.profmap_path(root)
    pm = ProfMap.load(pm_path) if pm_path.exists() else ProfMap()
    if pm_path.exists():
        card.backup_file(pm_path)
    # Reloading a pack: clear buttons still pointing at this pack's earlier profiles.
    prefix = pack["folder"].rstrip("/") + "/"
    for slot in range(13):
        if pm.get(slot).startswith(prefix):
            pm.clear(slot)
    written = []
    for n, entry in enumerate(profiles):
        src = root / card.PROFILE_DIR / entry["from"]
        if not src.is_file():
            raise PackError(f"this card doesn't have the stock profile {entry['from']}")
        prof = Profile.load(src)
        _apply(smap, prof.body, pack.get("shared", {}))
        _apply(smap, prof.body, entry.get("set", {}))
        fit = {k: v for k, v in fit_setup.items()
               if not (k == "hdmi-output.output-resolution" and keeps_output(model_key, src))}
        _apply(smap, prof.body, fit)
        target = folder / f"{entry['name']}{src.suffix}"
        card.write_profile(prof, target)
        rel = target.relative_to(root / card.PROFILE_DIR).as_posix()
        pm.set(first_button - 1 + n, rel)
        if power_on and entry["name"] == pack.get("power_on"):
            pm.set(12, rel)
        written.append(target)
        say(f"button {first_button + n}: {entry['name']}")
    card.atomic_write(pm_path, pm.to_bytes())
    return written
