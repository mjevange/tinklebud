"""Fine-tune the fill: crop variants on spare buttons, then apply the winner to a set of profiles.

Fill crops mostly depend on the console (how many lines its games draw), and packs start from
a per-console default. When a picture still spills past the screen or leaves bars (an unusual
TV, a game with odd borders), this tries a few crops side by side. The card goes to the
RetroTINK and back, so the test is remembered in tinklebud.json ("pending_fit_test").
"""

from __future__ import annotations

import shutil
from pathlib import Path

from . import card
from . import setup as su
from .profile import Profile
from .profmap import ProfMap

TEST_FOLDER = "_TINKleBUD fill test"
TOP, BOTTOM = "scaling-crop-setup.top-trim", "scaling-crop-setup.bottom-trim"


def candidates(top: int, bottom: int) -> list:
    """Crops to try around the current one: tighter, looser, and nudged up/down."""
    raw = [(top, bottom), (top - 4, bottom - 4), (top + 4, bottom + 4),
           (top - 4, bottom + 4), (top + 4, bottom - 4)]
    out = []
    for t, b in raw:
        t, b = min(0, t), min(0, b)   # trims crop with negative values
        if (t, b) not in out:
            out.append((t, b))
    return out


def describe(top: int, bottom: int, base: tuple) -> str:
    t0, b0 = base
    if (top, bottom) == base:
        return f"as now (top {top}, bottom {bottom})"
    if top - t0 == bottom - b0:
        return f"{'tighter' if top < t0 else 'looser'} (top {top}, bottom {bottom})"
    return f"shifted {'up' if top > t0 else 'down'} (top {top}, bottom {bottom})"


def _mode(smap, body) -> int:
    used = [m for m in smap.modes_used(body) if m]
    return 2 if 2 in used else (used[0] if used else 0)


def _set_crop(smap, body, top: int, bottom: int) -> None:
    for key, value in ((TOP, top), (BOTTOM, bottom)):
        s = smap.get(key)
        for el in (smap.modes_used(body) or [0]):
            s.encode(body, value, el)


def start(ui, root: Path, data: dict, smap, base: Path) -> None:
    pm_path = card.profmap_path(root)
    pm = ProfMap.load(pm_path) if pm_path.exists() else ProfMap()
    prof = Profile.load(base)
    mode = _mode(smap, prof.body)
    now = (smap.get(TOP).decode(prof.body, mode), smap.get(BOTTOM).decode(prof.body, mode))
    crops = candidates(*now)
    free = [i for i in range(12) if not pm.get(i)]
    base_rel = base.relative_to(root / card.PROFILE_DIR).as_posix()
    restore = {}
    if len(free) < len(crops):
        need = len(crops) - len(free)
        # borrow from the end, never the button holding the profile being tested
        borrowable = [i for i in range(11, -1, -1) if i not in free and pm.get(i) != base_rel]
        borrow = sorted(borrowable[:need])
        if len(borrow) < need:
            ui.warn("not enough buttons for the test")
            return
        names = ", ".join(str(i + 1) for i in borrow)
        ui.warn(f"the fill test needs {len(crops)} buttons; {len(free) or 'none'} free")
        if not ui.yes_no(f"Borrow button(s) {names} for the test (they're put back afterwards)?"):
            return
        restore = {str(i + 1): pm.get(i) for i in borrow}
        free = sorted(free + borrow)
    folder = root / card.PROFILE_DIR / TEST_FOLDER
    folder.mkdir(exist_ok=True)
    plan = {}
    for slot, (t, b) in zip(free, crops):
        p = Profile.load(base)
        _set_crop(smap, p.body, t, b)
        target = folder / f"crop {t} {b}{base.suffix}"
        card.write_profile(p, target)
        pm.set(slot, f"{TEST_FOLDER}/{target.name}")
        plan[str(slot + 1)] = [t, b]
    if pm_path.exists():
        card.backup_file(pm_path)
    card.atomic_write(pm_path, pm.to_bytes())
    data["pending_fit_test"] = {"buttons": plan, "folder": TEST_FOLDER, "now": list(now),
                                "base": base_rel, "restore": restore}
    su.save(root, data)
    ui.heading("Fill test ready")
    ui.say(f"Based on {base.name}; only the crop differs.")
    for b, (t, bt) in plan.items():
        ui.say(f"  button {b:>2}: {describe(t, bt, now)}")
    ui.say("At the TV, press each one with a game running. Pick the one where the picture fills")
    ui.say("the screen top to bottom with nothing cut off. Then bring the card back and run")
    ui.say("tinklebud again: it will ask which one, and apply it.")


def resume(ui, root: Path, data: dict, smap) -> None:
    test = data["pending_fit_test"]
    ui.heading("Finish the fill test")
    buttons = list(test["buttons"].items())
    now = tuple(test["now"])
    opts = [(f"Button {b}", describe(t, bt, now)) for b, (t, bt) in buttons]
    opts += [("None of them looked right", "keep the crop as it was"),
             ("I haven't tried them yet", "keep the test buttons for now")]
    i = ui.menu("Which button filled the screen best?", opts)
    if i == len(buttons) + 1:
        return
    if i < len(buttons):
        top, bottom = buttons[i][1]
        base = root / card.PROFILE_DIR / test["base"]
        same_folder = sorted(p for p in base.parent.iterdir()
                             if p.is_file() and p.suffix.lower() in (".rt4", ".rt6"))
        choice = ui.menu("Apply this crop to…", [
            (f"Every profile in {base.parent.name}", f"{len(same_folder)} profiles, e.g. a whole pack"),
            (f"Only {base.name}", ""),
        ])
        targets = same_folder if choice == 0 else [base]
        for t in targets:
            p = Profile.load(t)
            _set_crop(smap, p.body, top, bottom)
            card.write_profile(p, t)
        ui.ok(f"crop top {top}, bottom {bottom} applied to {len(targets)} profile(s)")
    _clean(root, data, test)


def _clean(root: Path, data: dict, test: dict) -> None:
    pm_path = card.profmap_path(root)
    pm = ProfMap.load(pm_path)
    restore = test.get("restore") or {}
    for b in test["buttons"]:
        if pm.get(int(b) - 1).startswith(test["folder"] + "/"):
            if restore.get(b):
                pm.set(int(b) - 1, restore[b])     # a borrowed button: put its profile back
            else:
                pm.clear(int(b) - 1)
    card.atomic_write(pm_path, pm.to_bytes())
    shutil.rmtree(root / card.PROFILE_DIR / test["folder"], ignore_errors=True)
    data.pop("pending_fit_test", None)
    su.save(root, data)
