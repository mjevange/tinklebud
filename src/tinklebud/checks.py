"""Checks: will this profile work with this setup, and does it do what it says?

Each rule comes from something that went wrong on real hardware (see docs/DIAL-IN.md).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

STRIPLE = "Triple Buffer"


@dataclass
class Issue:
    level: str   # "problem" or "note"
    text: str


def check_profile(smap, model, setup: dict | None, body, card_root: Path | None = None) -> list:
    out = []
    get = lambda k: smap.get(k).decode(body)  # noqa: E731
    setup = setup or {}
    disp = setup.get("display") or {}

    inp = get("main-menu.input-source")
    if inp in model.no_inputs:
        out.append(Issue("problem", f"input {inp} doesn't exist on the {model.name} (fix: retarget)"))
    inputs = sorted({s["input"] for s in setup.get("sources") or []})
    if inp not in model.no_inputs and inputs and inp not in inputs:
        out.append(Issue("problem", f"input is {inp}, but your sources use {', '.join(inputs)}: "
                                    f"expect no picture (fix: retarget)"))

    res = get("hdmi-output.output-resolution")
    if res in model.no_outputs:
        out.append(Issue("note", f"output {res} isn't possible on the {model.name}; it will use "
                                 f"another mode (Keep Cur. Res keeps your current one)"))
    elif disp.get("accepts") and res not in disp["accepts"]:
        out.append(Issue("problem", f"output {res} isn't one your display accepts "
                                    f"({', '.join(disp['accepts'])}); fine only if Keep Cur. Res is on"))

    hdr = get("hdmi-output.hdr")
    if disp.get("hdr") == "Off" and hdr != "Off":
        out.append(Issue("problem", f"HDR is {hdr}, but your display is set up without HDR"))

    bfi = smap.get("bfi").decode(body) if "bfi" in smap.by_key else None
    sync = get("hdmi-output.sync-lock")
    if bfi == "On" and sync == STRIPLE:
        out.append(Issue("problem", "BFI is on but Sync Lock is Triple Buffer, which blocks BFI "
                                    "(the menu shows Strobe N/A); use Frame or Gen"))
    if model.key == "6x-ce" and bfi == "Off" and body[616]:
        out.append(Issue("note", "BFI is set the RetroTINK-4K way, which the 6X CE ignores, so BFI "
                                 "is off here; use bfi=On if you want it"))

    mask = smap.get("mask-file").decode(body) if "mask-file" in smap.by_key else ""
    if mask and card_root is not None and not (Path(card_root) / "mask" / mask).is_file():
        out.append(Issue("problem", f"mask file {mask} isn't on the card"))
    return out
