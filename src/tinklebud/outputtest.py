"""Find which output modes a TV accepts by trying them: test profiles on spare buttons.

The card has to go to the RetroTINK and back, so the test is remembered in tinklebud.json
("pending_output_test") and finished the next time the wizard runs.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from . import card
from . import setup as su
from .profile import Profile
from .profmap import ProfMap
from .settings_map import SettingsMap

TEST_FOLDER = "_TINKleBUD output test"


def _base_profile(root: Path, pm: ProfMap) -> Path | None:
    """A profile known to work: power-on, then button 1, then any profile the Tink saved."""
    for slot in (12, 0):
        rel = pm.get(slot)
        if rel and (root / card.PROFILE_DIR / rel).is_file():
            return root / card.PROFILE_DIR / rel
    saved = [p for p in card.iter_profiles(root) if su.device_saved(p)]
    return saved[0] if saved else None


def start(ui, root: Path, data: dict, model) -> None:
    pm_path = card.profmap_path(root)
    pm = ProfMap.load(pm_path) if pm_path.exists() else ProfMap()
    smap = SettingsMap.bundled(model)
    outputs = [v for v, _ in smap.get("hdmi-output.output-resolution").codec.values
               if v not in model.no_outputs and not v.startswith("Custom") and v != "480p60"]
    current = (data.get("display") or {}).get("output")
    outputs = [o for o in outputs if o != current][:12]
    free = [i for i in range(12) if not pm.get(i)]
    slots = free[:len(outputs)]
    if len(slots) < len(outputs):
        need = len(outputs) - len(slots)
        if not ui.yes_no(f"Only {len(free)} spare button(s). Borrow {need} more (put back afterwards)?"):
            outputs = outputs[:len(slots)]
        else:
            slots += [i for i in range(11, -1, -1) if i not in slots][:need]
    if not outputs:
        ui.warn("no spare buttons for a test")
        return
    base = _base_profile(root, pm)
    if base is None:
        ui.warn("no working profile to base the test on; save one on the RetroTINK first")
        return

    folder = root / card.PROFILE_DIR / TEST_FOLDER
    folder.mkdir(exist_ok=True)
    key = "hdmi-output.output-resolution"
    plan, restore = {}, {}
    for slot, out in zip(slots, outputs):
        prof = Profile.load(base)
        smap.get(key).encode(prof.body, out)
        target = folder / f"{out}{base.suffix}"
        card.write_profile(prof, target)
        restore[str(slot + 1)] = pm.get(slot)
        pm.set(slot, f"{TEST_FOLDER}/{target.name}")
        plan[str(slot + 1)] = out
    if pm_path.exists():
        card.backup_file(pm_path)
    card.atomic_write(pm_path, pm.to_bytes())
    data["pending_output_test"] = {"buttons": plan, "restore": restore, "folder": TEST_FOLDER}
    su.save(root, data)

    ui.heading("Output test ready")
    ui.say(f"Based on {base.name}; only the output resolution differs.")
    for b, out in plan.items():
        ui.say(f"  button {b:>2}: {out}")
    flags = su.detect(root, lambda m: smap)["flags"]
    if flags.get("z_keep_cur_res") == "01":
        ui.warn("Keep Cur. Res is ON: the RetroTINK ignores a profile's output while it's on.")
        ui.say("  Turn it off first: Main Menu > Manage Profiles > Keep Cur. Res: Off (turn it back on after).")
    ui.say("At the TV: press each button and note which show a picture and which say")
    ui.say("'Invalid Format' or stay black. If one goes black, press a button that worked.")
    ui.say("Then bring the card back and run tinklebud again: it will ask for the results.")


def resume(ui, root: Path, data: dict) -> None:
    test = data["pending_output_test"]
    ui.heading("Finish the output test")
    if not ui.yes_no("Did you try the test buttons on your TV?"):
        if ui.yes_no("Cancel the test and put your buttons back?", default=False):
            _clean(root, data, test)
        return
    works = []
    for b, out in test["buttons"].items():
        if ui.yes_no(f"Button {b} ({out}): did it show a picture?"):
            works.append(out)
    disp = data.setdefault("display", {})
    disp["accepts"] = sorted(set(disp.get("accepts") or []) | set(works)
                             | ({disp["output"]} if disp.get("output") else set()))
    ui.ok(f"your TV accepts: {', '.join(disp['accepts'])}")
    if works and ui.yes_no("Use one of these as your output?", default=False):
        options = disp["accepts"]
        disp["output"] = options[ui.menu("Output", options)]
    _clean(root, data, test)
    ui.note("Remember to turn Keep Cur. Res back on if you use it.")


def _clean(root: Path, data: dict, test: dict) -> None:
    pm_path = card.profmap_path(root)
    pm = ProfMap.load(pm_path)
    for b, old in test["restore"].items():
        slot = int(b) - 1
        if pm.get(slot).startswith(test["folder"] + "/"):
            if old:
                pm.set(slot, old)
            else:
                pm.clear(slot)
    card.atomic_write(pm_path, pm.to_bytes())
    shutil.rmtree(root / card.PROFILE_DIR / test["folder"], ignore_errors=True)
    data.pop("pending_output_test", None)
    su.save(root, data)
