"""RetroTINK models: detection and what differs between them.

The settings map was measured on a RetroTINK-4K Pro. The 6X CE stores profiles in the same
format, with a few differences found by test saves on real hardware (see docs/FORMAT.md).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODEL = "6x-ce"


@dataclass(frozen=True)
class Model:
    key: str
    name: str
    bfi_offset: int          # body offset of the byte that switches BFI on/off
    no_outputs: tuple = ()   # output resolutions (map names) this model can't produce
    no_inputs: tuple = ()    # input sources (map names) this model doesn't have
    verified: bool = False   # lists confirmed from the device's own menus


MODELS = {
    # From the 6X CE's HDMI Output and Input Source menus (firmware 1.99.29). Its menu also lists
    # 3840x1080p59.97 and 1280x720p60.00, probably in the map's Custom 1/2 slots (unconfirmed).
    "6x-ce": Model("6x-ce", "RetroTINK 6X CE", bfi_offset=680,
                   no_outputs=("4K60", "4K50", "1440p100", "1440p120"),
                   no_inputs=("HDMI", "HD15/YC-Enh"), verified=True),
    "4k-pro": Model("4k-pro", "RetroTINK-4K Pro", bfi_offset=616),
    "4k-ce": Model("4k-ce", "RetroTINK-4K CE", bfi_offset=616),
    # A 4K card on its own can't say which 4K it came from (it carries both bitstreams).
    "4k": Model("4k", "RetroTINK-4K (Pro or CE)", bfi_offset=616),
}

# What the wizard offers, in order.
CHOICES = ["6x-ce", "4k-pro", "4k-ce"]

ALIASES = {"6x": "6x-ce", "6xce": "6x-ce", "6x-ce": "6x-ce", "rt6x": "6x-ce",
           "4k": "4k", "rt4k": "4k",
           "4k-pro": "4k-pro", "4kpro": "4k-pro", "pro": "4k-pro",
           "4k-ce": "4k-ce", "4kce": "4k-ce", "rt4kce": "4k-ce", "ce": "4k-ce"}

_FW_PATTERNS = [
    (re.compile(r"^rt6x_(\d+)\.rbf$", re.I), "6x-ce"),
    (re.compile(r"^rt4k(?:ce)?_(\d+)\.rbf$", re.I), "4k"),
]


def get(key: str) -> Model:
    k = ALIASES.get(key.lower().replace(" ", ""))
    if not k:
        raise ValueError(f"unknown RetroTINK model '{key}' (use: {', '.join(MODELS)})")
    return MODELS[k]


def _version(digits: str) -> str:
    """rt6x_199290.rbf -> '1.99.29' (firmware 1.99.29 ships as 199290); best effort."""
    d = digits.rstrip("0") or "0"
    if len(d) >= 3:
        return f"{d[0]}.{d[1:3]}" + (f".{d[3:]}" if d[3:] else "")
    return digits


def detect(root: Path) -> tuple:
    """(Model, firmware version or None, evidence filename) from firmware files, or (None,…)."""
    found = []
    for p in Path(root).iterdir():
        for pat, key in _FW_PATTERNS:
            m = pat.match(p.name)
            if m:
                found.append((int(m.group(1)), key, p.name, m.group(1)))
    if not found:
        return None, None, None
    _, key, name, digits = max(found)  # newest firmware file wins
    return MODELS[key], _version(digits), name


def for_path(path: str | Path, root: Path | None = None) -> tuple:
    """(Model, how it was decided) for a profile: card firmware, then .rt6, then default."""
    if root is not None:
        model, _, evidence = detect(root)
        if model:
            return model, f"card firmware {evidence}"
    if Path(path).suffix.lower() == ".rt6":
        return MODELS["6x-ce"], ".rt6 file (saved by a 6X)"
    return MODELS[DEFAULT_MODEL], "default"
