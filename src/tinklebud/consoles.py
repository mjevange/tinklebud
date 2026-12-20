"""Which connections each console can use, and the RetroTINK input each one needs.

Never guess the input from the console alone: an SNES can be composite, S-Video, RGB SCART or
RGB over HD-15. The wizard asks the console, then offers that console's connections.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources


@dataclass(frozen=True)
class Option:
    connection: str   # key, e.g. "rgb_hd15"
    label: str        # e.g. "RGB over HD-15 (VGA-style) cable or adapter"
    input: str        # settings-map input name, e.g. "HD15/RGBS"
    note: str = ""


@lru_cache(maxsize=1)
def _data() -> dict:
    text = resources.files("tinklebud").joinpath("data/consoles.json").read_text("utf-8")
    return json.loads(text)


def consoles() -> list:
    """[(key, name)] in table order."""
    return [(k, v["name"]) for k, v in _data()["consoles"].items()]


def options(console: str, model=None) -> list:
    """The console's connection options, hiding inputs the RetroTINK model doesn't have."""
    data = _data()
    out = []
    for o in data["consoles"][console]["options"]:
        c = data["connections"][o["connection"]]
        if model is not None and c["input"] in model.no_inputs:
            continue
        out.append(Option(o["connection"], c["label"], c["input"], o.get("note", "")))
    return out


def all_connections(model=None) -> list:
    """Every known connection type, for 'Other console'."""
    out = []
    for key, c in _data()["connections"].items():
        if model is not None and c["input"] in model.no_inputs:
            continue
        out.append(Option(key, c["label"], c["input"]))
    return out


def name(console: str) -> str:
    return _data()["consoles"][console]["name"]


DEFAULT_CROP = (-8, -8)   # the most common case: 224-line games in a 240-line frame


def crop(console: str | None) -> tuple:
    """(top, bottom) lines to trim for this console's games to fill the screen height."""
    c = _data()["consoles"].get(console or "")
    return tuple(c["crop"]) if c and "crop" in c else DEFAULT_CROP
