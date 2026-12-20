"""The guided wizard: `tinklebud` with no command.

It describes your setup (Tink, display, consoles) by asking, after first reading what the card
already says, then offers the everyday jobs. Every job runs the same code as the matching
command, so the wizard and the CLI always agree.
"""

from __future__ import annotations

from pathlib import Path

from . import card, cli, consoles, devices
from . import setup as su
from .settings_map import SettingsMap
from .ui import UI, Quit

SUBTITLE = "RetroTINK profiles and remote buttons, straight from the SD card"

ROUND_SETTINGS = [
    ("Mask strength (CRT texture vs brightness)", "processing-effects-setup.mask.strength", "-6,0,6"),
    ("Scanline strength", "processing-effects-setup.scanline.strength", "15,30,45"),
    ("Saturation (colour)", "color-correction-setup.saturation", "0,0.15,0.3"),
    ("HDR brightness (peak nits)", "color-correction-setup.smpte-2084-pq",
     "1666.7 nits,2000.0 nits,2500.0 nits"),
    ("Aspect (4:3 or 16:9)", "scaling-crop-setup.aspect-correction", "4:3 (PAR),16:9 (PAR)"),
    ("Black frame insertion", "bfi", "Off,On"),
]


def main(ui: UI | None = None, candidates=None) -> int:
    ui = ui or UI()
    ui.banner(SUBTITLE)
    try:
        run(ui, candidates)
    except Quit:
        ui.say()
        ui.note("Bye! Eject the card properly before taking it out.")
    return 0


def run(ui: UI, candidates=None) -> None:
    root, kind = pick_card(ui, candidates)
    if kind == "empty":
        if ui.yes_no(f"{root} is empty. Build a fresh RetroTINK card on it?"):
            root = fresh_card(ui, root, candidates)
        else:
            raise Quit()
    else:
        data = su.load(root)
        if data and data.get("pending_output_test"):
            from . import outputtest
            outputtest.resume(ui, root, data)
        if data and data.get("pending_fit_test"):
            from . import fittest
            fittest.resume(ui, root, data, _smap_for(data))
        has_setup = bool(data and data.get("sources"))
        options = {
            "manage": ("Manage profiles and buttons",
                       "check your buttons, fit a profile pack, set buttons, comparison rounds"),
            "describe": ("Describe my RetroTINK, consoles and TV",
                         "doesn't change your profiles; lets TINKleBUD check and fit them for you"),
            "firmware": ("Update the firmware on this card",
                         "downloads RetroTINK's newest release and explains how to install it"),
            "fresh": ("Build a fresh card on another, empty card",
                      "stock image + firmware, optional copy of your profiles"),
        }
        order = (["manage", "describe"] if has_setup else ["describe", "manage"]) + ["firmware", "fresh"]
        if not has_setup:
            ui.note("TINKleBUD doesn't know your consoles and TV yet: describing them comes first.")
        pick = order[ui.menu("What would you like to do?", [options[k] for k in order])]
        if pick == "fresh":
            target, _ = pick_card(ui, candidates, want="empty")
            root = fresh_card(ui, target, candidates, old=root)
        elif pick == "describe":
            describe(ui, root)
        elif pick == "firmware":
            update_firmware(ui, root)
    jobs(ui, root)


# --- picking a card ----------------------------------------------------------------------------

def pick_card(ui: UI, candidates=None, want: str | None = None):
    found = card.find_cards(candidates)
    if want:
        found = [(p, k) for p, k in found if k == want]
    parts = card.removable_partitions() if candidates is None else []
    by_mount = {Path(m): d for d in parts for m in d["mounts"]}
    loose = [d for d in parts if not d["mounts"]]
    ui.heading("Choose the SD card")
    labels = []
    for p, k in found:
        info = by_mount.get(Path(p))
        if k == "retrotink":
            model, version, _ = devices.detect(p)
            what = f"RetroTINK {model.name.replace('RetroTINK ', '') if model else ''} card".replace("  ", " ")
            what += f", firmware {version}" if version else ""
        else:
            what = "empty card"
        where = f"{info['device']}, mounted at {p}" if info else str(p)
        labels.append((card.card_title(info) if info else str(p), f"{what} · {where}"))
    labels += [(card.card_title(c), f"inserted, not mounted yet: I'll mount it · {c['device']}")
               for c in loose]
    from . import formatcard
    disks = formatcard.removable_disks() if candidates is None else []
    if disks:
        labels.append(("Format a card for the RetroTINK", "erases everything on it; you confirm first"))
    labels.append(("Type a folder path", "e.g. where your card is mounted"))
    if not found and not loose:
        ui.note("No card found. Is it inserted? You can also type where it's mounted.")
    i = ui.menu("Which card?", labels)
    if i < len(found):
        return found[i]
    if disks and i == len(found) + len(loose):
        where = format_flow(ui, disks)
        return where, card.classify(where)
    if i < len(found) + len(loose):
        where = card.mount(loose[i - len(found)]["device"])
        ui.ok(f"mounted at {where}")
        kind = card.classify(where)
        if kind == "retrotink":
            return card.find_root(where), kind
        if kind == "empty":
            return where, kind
        ui.warn("that card is neither a RetroTINK card nor empty")
    while True:
        p = ui.path("Card folder")
        kind = card.classify(p)
        if kind == "retrotink":
            return card.find_root(p), kind
        if kind == "empty":
            return p, kind
        ui.warn("that folder is neither a RetroTINK card nor empty")


def format_flow(ui: UI, disks: list) -> Path:
    """Pick a removable card, show what's on it, confirm by typing its name, format FAT32."""
    from . import formatcard
    ui.heading("Format a card for the RetroTINK")
    opts = []
    for d in disks:
        parts = ", ".join(f"{p['fstype'] or 'unformatted'}"
                          + (f" '{p['label']}'" if p["label"] else "") for p in d.partitions) or "no partitions"
        opts.append((f"{d.reader or 'Card'} · {d.size_text}", f"{d.path} · now: {parts}"))
    d = disks[ui.menu("Which card should be erased?", opts)]
    missing = formatcard.missing_tools()
    if missing:
        ui.warn(f"can't format: {', '.join(missing)} not installed (packages util-linux, dosfstools)")
        raise Quit()
    ui.warn(f"This ERASES EVERYTHING on {d.path} ({d.reader or 'card'}, {d.size_text}).")
    if d.over_official_max:
        ui.note("RetroTINK officially supports cards up to 32 GB; larger cards formatted FAT32 "
                "are reported to work.")
    ui.note("It will be one FAT32 partition named RETROTINK, as RetroTINK asks for. Your "
            "password may be needed (formatting needs administrator rights).")
    typed = ui.text(f"Type {d.name} to erase it (anything else cancels)", required=False)
    if typed.strip() != d.name:
        ui.ok("cancelled: nothing was erased")
        raise Quit()
    part = formatcard.format_disk(d, typed)
    ui.ok(f"formatted {part} as FAT32")
    where = card.mount(part)
    ui.ok(f"mounted at {where}")
    return where


# --- fresh card -------------------------------------------------------------------------------

def fresh_card(ui: UI, target: Path, candidates=None, old: Path | None = None) -> Path:
    from . import fresh
    ui.heading("Build a fresh card")
    model = choose_model(ui)
    if old is None:
        cards = [p for p, k in card.find_cards(candidates) if k == "retrotink"]
        old = cards[0] if cards else None
    fw_opts = [("Newest firmware (recommended)", "downloaded from RetroTINK")]
    if old:
        fw_opts.append((f"Same firmware as my current card", f"{old}: your RetroTINK boots it as is"))
    fw_opts.append(("Keep the stock image's firmware", "only if you know your RetroTINK runs it"))
    pick = ui.menu("Firmware for the new card", fw_opts)
    firmware = "latest" if pick == 0 else (str(old) if old and pick == 1 else "image")
    running = ask_running_version(ui) if firmware == "latest" else None
    carry = old if old and ui.yes_no(f"Copy your own profiles, buttons and setup from {old}?") else None
    res = fresh.build(target, model_key=model.key, firmware=firmware, carry_from=carry, say=ui.step,
                      running=running, progress=ui.download)
    ui.ok(f"fresh card ready: {res.image}, firmware {res.firmware}")
    if res.update_method == "menu":
        install_guide(ui, current=running, new=res.firmware.split()[0], bootable=True)
    elif res.update_method == "reset":
        install_guide(ui, current=None, new=res.firmware.split()[0], bootable=False)
    elif firmware == "latest":
        ui.ok("your RetroTINK already runs this version: it boots as normal, nothing to install")
    if not carry and ui.yes_no("Set up this card for your console and TV now?"):
        setup_flow(ui, target, auto=False, model=model)
    if not carry:
        ui.say("The card has RetroTINK's stock profiles, but nothing on your remote's buttons yet.")
        if ui.yes_no("Load a ready-made pack of favourite profiles onto your buttons, from button 1?"):
            load_pack(ui, target, first=1)
    return target


def load_pack(ui: UI, root: Path, first: int | None = None) -> None:
    from . import packs
    data = su.load(root) or {}
    model = devices.get((data.get("tink") or {}).get("model") or devices.DEFAULT_MODEL)
    available = packs.available(model.key)
    if not available:
        ui.warn("no packs available")
        return
    i = ui.menu("Which pack?", [(name, about) for _key, name, about in available])
    pack = packs.load(available[i][0])
    include = {opt for opt, text in (pack.get("options") or {}).items()
               if ui.yes_no(f"Add {text}?", default=True)}
    count = len(packs.selected(pack, include, model.key))
    if first is None:
        first = int(ui.text(f"First button ({count} profiles; replaces what's there)", default="1"))
    power = bool(pack.get("power_on")) and ui.yes_no(
        f"Also make '{pack['power_on']}' the profile the RetroTINK starts with?")
    packs.build(root, pack, SettingsMap.bundled(model), data, first_button=first, power_on=power,
                say=ui.ok, include=include)
    ui.ok(f"{pack['name']} loaded: try the buttons at your TV")
    ui.note("Picture spills past the screen or leaves bars? Use 'Fine-tune the fill' next time.")


def ask_running_version(ui: UI) -> str | None:
    """Which firmware the RetroTINK runs now (None = don't know)."""
    from . import firmware as fw
    try:
        rels = fw.releases("experimental")
    except fw.FirmwareError as e:
        ui.warn(f"couldn't read RetroTINK's release list: {e}")
        return None
    ui.say("Know which firmware your RetroTINK runs? Then the new card boots as normal and you")
    ui.say("update from the menu, no Reset button needed. Not sure? No problem: pick 'I don't know'.")
    ui.note("(It's at the bottom of the RetroTINK's menu, e.g. 'v1.99.29'.)")
    shown = rels[:5]
    opts = [("I don't know", "no problem: the card gets the newest, and you install it with the "
                             "Reset button (step-by-step guide shown)")]
    for n, r in enumerate(shown):
        if n == 0:
            opts.append((f"{r.version} (newest)", f"{r.date} · nothing to install: the new card just boots"))
        else:
            opts.append((r.version, f"{r.date} · the card gets this one too, so it boots; then update "
                                    f"from the menu"))
    opts.append(("Another version: type it", ""))
    i = ui.menu("Which firmware does your RetroTINK run now?", opts)
    if i == 0:
        return None
    if i <= len(shown):
        return shown[i - 1].version
    return ui.text("Version (e.g. 1.98.2)").lstrip("vV")


def choose_model(ui: UI):
    keys = devices.CHOICES
    return devices.get(keys[ui.menu("Which RetroTINK?", [devices.MODELS[k].name for k in keys])])


# --- describing the setup ---------------------------------------------------------------------

def describe(ui: UI, root: Path) -> dict:
    """Ask about the RetroTINK, consoles and TV (reading the card first, if wanted)."""
    if ui.yes_no("Back up the whole card first? (recommended)"):
        ui.ok(f"backed up to {card.backup(root)}")
    auto = ui.yes_no("Read the card first and suggest answers? (recommended)")
    return setup_flow(ui, root, auto=auto)


def update_firmware(ui: UI, root: Path) -> None:
    from . import firmware as fw
    model, version, _ = devices.detect(root)
    ui.heading("Firmware")
    ui.say(f"This card has {model.name if model else 'RetroTINK'} firmware {version or 'unknown'}.")
    try:
        latest = fw.releases("experimental")[0]
    except (fw.FirmwareError, IndexError) as e:
        ui.warn(f"couldn't check RetroTINK's release page: {e}")
        return
    if version and latest.version == version:
        ui.ok(f"that's the newest release ({latest.version}, {latest.date})")
        return
    ui.say(f"Newest release: {latest.version} ({latest.date}).")
    ui.note("RetroTINK marks these releases experimental; they're the only ones that support the 6X CE.")
    if ui.yes_no(f"Put {latest.version} on this card? (your current firmware stays, so it still boots)"):
        cli.main(["firmware", str(root), "--latest"])
        install_guide(ui, current=version, new=latest.version, bootable=bool(version))
        STAGED.append(latest.version)


STAGED: list = []  # firmware versions put on the card this session (for the reminder at eject)


def install_guide(ui: UI, current: str | None, new: str, bootable: bool) -> None:
    """Plain-words steps for installing firmware that's on the card."""
    ui.heading("Next: install it on your RetroTINK")
    ui.say(f"  The new firmware is on the card, but your RetroTINK keeps running "
           f"{current or 'its current firmware'} until you install {new}.")
    if bootable:
        steps = [
            "Eject the card here, put it in the RetroTINK and power it on (it boots as normal).",
            "Open the menu: Advanced Settings > OSD/Firmware > Firmware Update > Check SD Card.",
            "Confirm. Don't unplug it now: about 40 s, the LED flashes pink, then blue, then green.",
            f"Done: the menu footer shows v{new}.",
        ]
    else:
        steps = [
            "Eject the card here. With the RetroTINK unplugged, put the card in.",
            "Hold down the Reset button, then plug the power back in. The install starts by itself.",
            "Don't unplug it now: about 40 s, the LED flashes pink, then blue, then green.",
            f"Done: the menu footer shows v{new}.",
        ]
    for n, step in enumerate(steps, 1):
        ui.say(f"  {n}. {step}")
    ui.warn("Blinking red LED = the install failed: unplug, bring the card back, run tinklebud again.")


# --- setup ------------------------------------------------------------------------------------

def setup_flow(ui: UI, root: Path, auto: bool, model=None) -> dict:
    data = su.load(root) or su.empty()
    found = su.detect(root, lambda m: SettingsMap.bundled(m)) if auto else None

    ui.heading("Your RetroTINK")
    if model is None and found and found["model"]:
        model = devices.get(found["model"])
        if not ui.yes_no(f"Detected {model.name}, firmware {found['firmware']}. Correct?"):
            model = None
    if model is not None and model.key == "4k":   # a 4K card can't tell Pro from CE
        model = devices.get(["4k-pro", "4k-ce"][ui.menu("Which RetroTINK-4K?", ["4K Pro", "4K CE"])])
    if model is None:
        model = choose_model(ui)
    data["tink"] = {"model": model.key}
    if found and found["model"] == model.key:
        data["tink"].update(firmware=found["firmware"], detected_from=found["firmware_file"])

    ui.heading("Your consoles")
    sources = []
    seen_inputs = [i for i, _ in found["inputs"].most_common() if i] if found else []
    for inp in seen_inputs:
        ui.say(f"Your saved profiles use the input {inp}.")
        src = ask_source(ui, model, only_input=inp)
        if src:
            sources.append(src)
    if not sources or ui.yes_no("Add another console?", default=False):
        while True:
            src = ask_source(ui, model)
            if src:
                sources.append(src)
            if not ui.yes_no("Add another console?", default=False):
                break
    data["sources"] = sources

    ui.heading("Your TV")
    disp = data.get("display") or {}
    disp["name"] = ui.text("Name this display (optional; handy if you have more than one TV or monitor)",
                           default=disp.get("name") or "", required=False)
    smap = SettingsMap.bundled(model)
    outputs = [v for v, _ in smap.get("hdmi-output.output-resolution").codec.values
               if v not in model.no_outputs and not v.startswith("Custom")]
    seen_out = [o for o, _ in found["outputs"].most_common() if o in outputs] if found else []
    if seen_out and ui.yes_no(f"Your saved profiles output {seen_out[0]}. Use that?"):
        disp["output"] = seen_out[0]
    else:
        ui.note("120 Hz modes have the lowest lag and allow BFI; 60 Hz modes work on almost any TV.")
        disp["output"] = outputs[ui.menu("Output resolution", outputs,
                                         default=outputs.index("1080p60") + 1 if "1080p60" in outputs else 1)]
    disp["accepts"] = sorted(set(disp.get("accepts") or []) | {disp["output"]})
    disp["hdr"] = "HDR10 [8-bit]" if ui.yes_no("Does your TV do HDR?", default=True) else "Off"
    data["display"] = disp
    path = su.save(root, data)
    ui.ok(f"setup saved ({path.name})")
    ui.say("Not sure which other output modes your TV accepts? TINKleBUD can add one test profile")
    ui.say("per mode to your spare remote buttons; you try them at the TV, and it puts your")
    ui.say("buttons back afterwards.")
    if ui.yes_no("Add the output test buttons?", default=False):
        from . import outputtest
        outputtest.start(ui, root, data, model)
    return data


def ask_source(ui: UI, model, only_input: str | None = None) -> dict | None:
    keys = [k for k, _ in consoles.consoles()
            if not only_input or any(o.input == only_input for o in consoles.options(k, model))]
    names = [consoles.name(k) for k in keys] + ["Other / not listed"]
    i = ui.menu("Which console" + (" is that?" if only_input else "?"), names)
    if i < len(keys):
        key, console_name = keys[i], consoles.name(keys[i])
        opts = consoles.options(key, model)
    else:
        key, console_name = "other", ui.text("Console name", default="My console")
        opts = consoles.all_connections(model)
    if only_input:
        opts = [o for o in opts if o.input == only_input] or opts
    if len(opts) == 1:
        o = opts[0]
        ui.ok(f"{o.label} → input {o.input}" + (f" ({o.note})" if o.note else ""))
    else:
        o = opts[ui.menu("How is it connected?", [(x.label, x.note) for x in opts])]
    return {"name": console_name, "console": key, "connection": o.connection, "input": o.input}


# --- everyday jobs ----------------------------------------------------------------------------

def jobs(ui: UI, root: Path) -> None:
    while True:
        i = ui.menu("What next?", [
            ("Check my buttons", "find profiles that won't work with your setup"),
            ("Fit a profile pack to my setup", "copies with your input/output, same look"),
            ("Set a remote button or the power-on profile", ""),
            ("Load a profile pack onto my buttons", "ready-made favourites, e.g. the Matty Pack"),
            ("Fine-tune the fill (crop)", "picture spills over or leaves bars? try a few crops"),
            ("Make a comparison round on spare buttons", "one setting, a few values, flip at the TV"),
            ("Test TV outputs", "find which output modes your TV accepts"),
            ("Update the firmware on this card", ""),
            ("Describe my RetroTINK, consoles and TV", "review or change what TINKleBUD knows"),
            ("Done", ""),
        ], default=10)
        if i == 0:
            cli.main(["check", str(root)])
        elif i == 1:
            fit_pack(ui, root)
        elif i == 2:
            set_button(ui, root)
        elif i == 3:
            load_pack(ui, root)
        elif i == 4:
            fine_tune_fill(ui, root)
        elif i == 5:
            comparison_round(ui, root)
        elif i == 6:
            from . import outputtest
            data = su.load(root) or {}
            outputtest.start(ui, root, data, devices.get((data.get("tink") or {}).get("model") or devices.DEFAULT_MODEL))
        elif i == 7:
            update_firmware(ui, root)
        elif i == 8:
            cli.main(["setup", str(root)])
            if ui.yes_no("Change it?", default=False):
                describe(ui, root)
        else:
            if ui.yes_no("Safely eject the card now, so you can take it out?") and card.unmount(root):
                ui.ok("card ejected: you can take it out")
                if STAGED:
                    ui.note(f"Reminder: install {STAGED[-1]} on the RetroTINK: Advanced Settings > "
                            f"OSD/Firmware > Check SD Card.")
            else:
                ui.note("Eject the card properly before taking it out.")
            return


def _smap_for(data: dict) -> SettingsMap:
    return SettingsMap.bundled(devices.get((data.get("tink") or {}).get("model") or devices.DEFAULT_MODEL))


def fine_tune_fill(ui: UI, root: Path) -> None:
    from . import fittest
    data = su.load(root) or {}
    if data.get("pending_fit_test"):
        ui.warn("a fill test is already on your buttons")
        if ui.yes_no("Finish it now (say which button looked best)?"):
            fittest.resume(ui, root, data, _smap_for(data))
        return
    base = pick_profile(ui, root, "Which profile should the fill test start from?")
    if base is None:
        ui.note("cancelled")
        return
    fittest.start(ui, root, data, _smap_for(data), base)


def _profile_path(ui: UI, root: Path, question: str, want_dir: bool = False) -> Path | None:
    """Type a path inside profile/ (Tab completes); an empty answer cancels (None)."""
    base = root / card.PROFILE_DIR
    ui.note(f"Paths are inside {base}; Tab completes; press Enter on an empty line to cancel.")
    while True:
        rel = ui.text(question, required=False)
        if not rel:
            return None
        p = Path(rel).expanduser()
        p = p if p.is_absolute() else base / rel
        if (p.is_dir() if want_dir else p.is_file()):
            return p
        ui.warn(f"not found: {p}")


def pick_profile(ui: UI, root: Path, question: str = "Which profile?") -> Path | None:
    """Choose a profile by remote button (or type a path). None = cancelled."""
    from .profmap import ProfMap
    pm_path = card.profmap_path(root)
    pm = ProfMap.load(pm_path) if pm_path.exists() else ProfMap()
    base = root / card.PROFILE_DIR
    choices, labels = [], []
    for label, rel in pm.entries():
        if rel.startswith("_TINKleBUD "):          # a test's temporary profiles
            continue
        if rel and (base / rel).is_file() and base / rel not in choices:
            choices.append(base / rel)
            labels.append((f"{label.capitalize()} · {Path(rel).stem}", rel))
    labels += [("Another profile: type its path", ""), ("Cancel", "")]
    i = ui.menu(question, labels)
    if i < len(choices):
        return choices[i]
    if i == len(choices):
        return _profile_path(ui, root, "Profile")
    return None


def fit_pack(ui: UI, root: Path) -> None:
    if not su.load(root):
        ui.warn("set up the card first (console and TV)")
        return
    src = _profile_path(ui, root, "Pack folder or profile (e.g. _CRT Emulation/CRT TV and PVM Emulation by Kuro Houou)")
    if src is None:
        ui.note("cancelled")
        return
    out = ui.text("Save the fitted copies in (inside profile/)", default="_Fitted")
    cli.main(["retarget", str(root), str(src), "--out-dir", str(root / card.PROFILE_DIR / out)])


def set_button(ui: UI, root: Path) -> None:
    cli.main(["buttons", str(root)])
    which = ui.text("Button (1-12, or power-on)")
    if ui.yes_no("Clear it instead of setting a profile?", default=False):
        cli.main(["buttons", str(root), "clear", which])
        return
    prof = pick_profile(ui, root, f"Which profile goes on {which}?")
    if prof is None:
        ui.note("cancelled")
        return
    cli.main(["buttons", str(root), "set", which, str(prof)])


def comparison_round(ui: UI, root: Path) -> None:
    base = pick_profile(ui, root, "Which profile should the round vary?")
    if base is None:
        ui.note("cancelled")
        return
    i = ui.menu("Which setting?", [label for label, _, _ in ROUND_SETTINGS])
    _label, key, default = ROUND_SETTINGS[i]
    values = ui.text("Values, comma-separated", default=default)
    n = len([v for v in values.split(",") if v.strip()])
    first = ui.text("First spare button", default=str(max(1, 13 - n)))
    buttons = f"{first}-{int(first) + n - 1}"
    cli.main(["variants", str(base), f"{key}={values}", "--card", str(root), "--buttons", buttons])
    ui.ok(f"loaded onto buttons {buttons}: flip between them at the TV")
