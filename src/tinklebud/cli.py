"""tinklebud command-line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, card, devices
from .profile import Profile, ProfileError
from .settings_map import SettingsMap, is_save_noise

# Input-mode names, from Cruller's editor.js (itself from PIPe's RT4K Profiler).
MODE_NAMES = {
    0: "No Signal", 1: "CP 480i", 2: "CP 240p", 3: "CP 576i", 4: "CP 288p", 5: "CP 480p",
    6: "CP 576p", 7: "CP 720p", 8: "CP 1080i", 9: "CP 1080p", 10: "DOS 400p70", 11: "DOS 350p70",
    12: "SVGA 800x600", 13: "XGA 1024x768", 14: "VESA 1280x960", 15: "VESA 1280x1024",
    16: "VESA 1600x1200", 17: "VGA 640x480", 18: "Unknown", 19: "PC 1368x768",
    69: "Custom Input Mode No Slot", 96: "SDP 240p", 97: "SDP 480i", 98: "SDP 288p",
    99: "SDP 576i", 100: "HDMI Custom", 101: "HDMI 480i", 102: "HDMI 240p", 103: "HDMI 480p",
    104: "HDMI 576i", 105: "HDMI 288p", 106: "HDMI 480i (SR)", 107: "HDMI 240p (SR)",
    108: "HDMI 576i (SR)", 109: "HDMI 288p (SR)", 110: "HDMI 576p", 111: "HDMI 720p",
    112: "HDMI 1080i", 113: "HDMI 1080p", 114: "HDMI 640x480", 115: "HDMI 800x600",
    116: "HDMI 1024x768", 117: "HDMI 1280x1024", 118: "HDMI GBI", 119: "HDMI 960i",
    120: "MiSTer 240p", 121: "MiSTer 480i", 122: "MiSTer 288p", 123: "MiSTer 576i",
    124: "MiSTer Gen.",
    **{70 + k: f"Custom Input Mode {k + 1}" for k in range(24)},
}


def _smap(args, path=None) -> SettingsMap:
    """The settings map for the RetroTINK model in use: --device, else detected."""
    if getattr(args, "device", None):
        return SettingsMap.bundled(devices.get(args.device))
    root = None
    if path:
        try:
            root = card.find_root(Path(path).parent)
        except card.CardError:
            root = None
    model, _how = devices.for_path(path or "", root)
    return SettingsMap.bundled(model)


def mode_name(k: int) -> str:
    return f"mode {k}" + (f" ({MODE_NAMES[k]})" if k in MODE_NAMES else "")


def _fmt(value, setting, body, el=0) -> str:
    if value == "" and setting.codec.type == "text":
        return "(none)"
    if value is None:
        return f"<unknown 0x{setting.hex_at(body, el)}>"
    return str(value)


def _load(path: str) -> Profile:
    try:
        p = Profile.load(path)
    except (OSError, ProfileError) as e:
        raise SystemExit(f"error: {path}: {e}")
    if not p.crc_ok:
        print(f"warning: {path}: stored CRC does not match its contents", file=sys.stderr)
    return p


def _values_by_mode(setting, body, modes):
    """{mode: shown value} for a per-mode setting over the given modes."""
    return {m: _fmt(setting.decode(body, m), setting, body, m) for m in modes}


def _setting_lines(smap, profile, settings, mode):
    body = profile.body
    used = [m for m in smap.modes_used(body) if m != 0] or [0]
    for s in settings:
        if s.per_mode:
            modes = [mode] if mode is not None else used
            vals = _values_by_mode(s, body, modes)
            distinct = set(vals.values())
            if len(distinct) == 1:
                yield s, next(iter(distinct))
            else:
                yield s, "; ".join(f"{v} [{mode_name(m)}]" for m, v in vals.items())
        else:
            yield s, _fmt(s.decode(body), s, body)


# --- commands ---------------------------------------------------------------------------------


def cmd_verify(args) -> int:
    root = card.find_root(args.card)
    ok = bad = 0
    for path in card.iter_profiles(root):
        try:
            p = Profile.load(path)
            good = p.crc_ok
        except ProfileError:
            good = False
        if good:
            ok += 1
        else:
            bad += 1
            print(f"BAD  {path.relative_to(root)}")
    print(f"{ok} profiles OK, {bad} bad")
    return 1 if bad else 0


def cmd_backup(args) -> int:
    root = card.find_root(args.card)
    dest = card.backup(root, args.dest)
    print(f"backed up {root} -> {dest}")
    return 0


def cmd_settings(args) -> int:
    smap = _smap(args)
    settings = smap.search(args.search) if args.search else smap.settings
    for s in settings:
        scope = " (per input mode)" if s.per_mode else ""
        print(f"{s.key}{scope}\n    {s.raw['path']} > {s.label}: {s.describe_values()}")
    return 0


def cmd_groups(args) -> int:
    from . import groups
    smap = _smap(args)
    for name, text in groups.DESCRIPTIONS.items():
        keys = groups.resolve(smap, name)
        print(f"{name} ({len(keys)} settings): {text}")
        if args.verbose:
            for k in keys:
                print(f"    {k}")
    return 0


def cmd_show(args) -> int:
    smap = _smap(args, args.profile)
    p = _load(args.profile)
    settings = smap.search(args.search) if args.search else smap.settings
    used = [m for m in smap.modes_used(p.body) if m != 0]
    print(f"# {args.profile}")
    print(f"# input modes with stored settings: {', '.join(mode_name(m) for m in used) or 'none'}")
    menu = None
    for s, text in _setting_lines(smap, p, settings, args.mode):
        if s.menu != menu:
            menu = s.menu
            print(f"\n[{menu}]")
        print(f"  {s.key:52} {text}")
    return 0


def _diff_ranges(a: bytes, b: bytes, skip: set) -> list:
    ranges, start = [], None
    for i in range(min(len(a), len(b)) + 1):
        differs = i < min(len(a), len(b)) and a[i] != b[i] and i not in skip
        if differs and start is None:
            start = i
        elif not differs and start is not None:
            ranges.append((start, i - 1))
            start = None
    return ranges


def cmd_diff(args) -> int:
    smap = _smap(args, args.a)
    a, b = _load(args.a), _load(args.b)
    modes = sorted(set(smap.modes_used(a.body)) | set(smap.modes_used(b.body)) - {0}) or [0]
    changed = 0
    for s in smap.settings:
        for el in (modes if s.per_mode else [0]):
            va = _fmt(s.decode(a.body, el), s, a.body, el)
            vb = _fmt(s.decode(b.body, el), s, b.body, el)
            if va != vb:
                where = f" [{mode_name(el)}]" if s.per_mode else ""
                print(f"  {s.key}{where}: {va}  ->  {vb}")
                changed += 1
    covered = smap.covered()
    hidden = 0
    if not args.raw:
        noise = {i for i in range(min(len(a.body), len(b.body)))
                 if i not in covered and is_save_noise(i)}
        hidden = len(_diff_ranges(a.body, b.body, covered - noise)) - len(
            _diff_ranges(a.body, b.body, covered | noise))
        covered = covered | noise
    unmapped = _diff_ranges(a.body, b.body, covered)
    if unmapped:
        print(f"\nbytes the map doesn't cover that differ (body offsets; file offset = +128):")
        for lo, hi in unmapped:
            span = f"{lo}" if lo == hi else f"{lo}-{hi}"
            print(f"  {span}: {a.body[lo:hi + 1].hex()} -> {b.body[lo:hi + 1].hex()}")
    note = f" ({hidden} more that change on every save hidden; --raw shows them)" if hidden else ""
    print(f"\n{changed} mapped setting(s) differ, {len(unmapped)} unmapped byte range(s) differ{note}")
    return 0


def _parse_value(setting, text: str):
    """A command-line value for a setting: a number, or a list value (case-insensitive)."""
    c = setting.codec
    if c.type == "text":
        return text
    if c.type == "number":
        try:
            return float(text)
        except ValueError:
            raise ValueError(f"{setting.key} needs a number ({setting.describe_values()})") from None
    if c.type == "list":
        shown = [v for v, _ in c.values]
        if text in shown:
            return text
        folded = [v for v in shown if v.lower() == text.lower()]
        if len(folded) == 1:
            return folded[0]
        loose = [v for v in shown if v.lower().startswith(text.lower())]
        if len(loose) == 1:
            return loose[0]
        raise ValueError(f"{setting.key}: '{text}' is not one of: {' | '.join(shown)}")
    raise ValueError(f"{setting.key}: the map doesn't know how to write this setting")


def _target_modes(smap, body, mode):
    if mode is not None:
        return [mode]
    return smap.modes_used(body) or [0]


def _save(profile: Profile, src: str, out: str | None, in_place: bool, no_backup: bool) -> str:
    if out:
        target = Path(out)
        if target.exists() and target.resolve() == Path(src).resolve():
            raise ValueError("use --in-place to overwrite the source file")
        target.parent.mkdir(parents=True, exist_ok=True)
    elif in_place:
        target = Path(src)
        if not no_backup:
            print(f"  backup: {card.backup_file(target)}")
    else:
        raise ValueError("say where to write: -o OUTPUT or --in-place")
    card.write_profile(profile, target)
    return str(target)


def cmd_set(args) -> int:
    smap = _smap(args, args.profile)
    p = _load(args.profile)
    for assignment in args.assignments:
        key, sep, text = assignment.partition("=")
        if not sep:
            raise ValueError(f"'{assignment}' should look like key=value")
        s = smap.get(key.strip())
        value = _parse_value(s, text.strip())
        modes = _target_modes(smap, p.body, args.mode) if s.per_mode else [0]
        for el in modes:
            before = _fmt(s.decode(p.body, el), s, p.body, el)
            s.encode(p.body, value, el)
            where = f" [{mode_name(el)}]" if s.per_mode else ""
            print(f"  {s.key}{where}: {before} -> {s.decode(p.body, el)}")
    print(f"wrote {_save(p, args.profile, args.output, args.in_place, args.no_backup)}")
    return 0


def _keys_from(args, smap) -> list:
    """Setting keys from --keys and --group options, de-duplicated, in order given."""
    from . import groups
    keys = [k.strip() for k in (args.keys or "").split(",") if k.strip()]
    for g in args.group or []:
        keys += groups.resolve(smap, g)
    if not keys:
        raise ValueError("name settings with --keys and/or --group")
    return list(dict.fromkeys(keys))


def cmd_copy_settings(args) -> int:
    smap = _smap(args, args.source)
    src = _load(args.source)
    settings = [smap.get(k) for k in _keys_from(args, smap)]
    src_modes = smap.modes_used(src.body) or [0]
    for dst_path in args.targets:
        dst = _load(dst_path)
        print(f"{dst_path}:")
        changed = 0
        for s in settings:
            for el in (src_modes if s.per_mode else [0]):
                before = _fmt(s.decode(dst.body, el), s, dst.body, el)
                for (off, length) in s.bytes_at(el):
                    dst.body[off:off + length] = src.body[off:off + length]
                after = _fmt(s.decode(dst.body, el), s, dst.body, el)
                if before != after:
                    changed += 1
                    where = f" [{mode_name(el)}]" if s.per_mode else ""
                    print(f"  {s.key}{where}: {before} -> {after}")
        print(f"  {len(settings)} setting(s) copied, {changed} value(s) changed")
        out = str(Path(args.out_dir) / Path(dst_path).name) if args.out_dir else None
        print(f"  wrote {_save(dst, dst_path, out, not args.out_dir, args.no_backup)}")
    return 0


def cmd_buttons(args) -> int:
    from .profmap import ProfMap, slot_for

    root = card.find_root(args.card)
    path = card.profmap_path(root)
    pm = ProfMap.load(path) if path.exists() else ProfMap()
    action = args.action
    if action == "list":
        for label, target in pm.entries():
            mark = ""
            if target and not (root / card.PROFILE_DIR / target).is_file():
                mark = "   <-- missing file"
            print(f"  {label:10} {target or '-'}{mark}")
        return 0
    if action == "set":
        if len(args.rest) != 2:
            raise ValueError("usage: buttons CARD set BUTTON PROFILE   (BUTTON: 1-12 or power-on)")
        slot, rel = slot_for(args.rest[0]), card.relative_profile_path(root, args.rest[1])
        pm.set(slot, rel)
    elif action == "clear":
        if len(args.rest) != 1:
            raise ValueError("usage: buttons CARD clear BUTTON")
        slot = slot_for(args.rest[0])
        pm.clear(slot)
    if not args.no_backup and path.exists():
        print(f"  backup: {card.backup_file(path)}")
    card.atomic_write(path, pm.to_bytes())
    label, target = pm.entries()[slot]
    print(f"  {label}: {target or '-'}")
    return 0


def _print_setup(data: dict) -> None:
    tink, disp = data.get("tink") or {}, data.get("display") or {}
    model = devices.MODELS.get(tink.get("model", ""))
    print(f"  Tink:    {model.name if model else '(not set)'}"
          + (f", firmware {tink['firmware']}" if tink.get("firmware") else ""))
    print(f"  Display: {disp.get('name') or '(unnamed)'}; output {disp.get('output') or '(not set)'}"
          f"; accepts {', '.join(disp.get('accepts') or []) or '(not set)'}"
          f"; HDR {disp.get('hdr') or '(not set)'}")
    sources = data.get("sources") or []
    if not sources:
        print("  Sources: (none)")
    for s in sources:
        extra = " / ".join(x for x in (s.get("console"), s.get("connection")) if x)
        print(f"  Source:  {s['name']}: input {s['input']}" + (f" ({extra})" if extra else ""))


def _pick(smap, key, text, what):
    try:
        return _parse_value(smap.get(key), text)
    except ValueError:
        values = " | ".join(v for v, _ in smap.get(key).codec.values)
        raise ValueError(f"{what} '{text}' isn't one of: {values}") from None


def cmd_setup(args) -> int:
    from . import setup as su

    root = card.find_root(args.card)
    data = su.load(root)
    existed = data is not None
    data = data or su.empty()
    if args.detect:
        found = su.detect(root, lambda m: SettingsMap.bundled(m))
        print("Found on the card:")
        print(f"  firmware: {found['firmware_file'] or 'none'}"
              + (f" -> {found['model_name']} {found['firmware']}" if found["model"] else ""))
        print(f"  profiles saved by the Tink: {found['saved']} (these show your real input/output); "
              f"on buttons or saved: {len(found['profiles'])}")
        for label in ("inputs", "outputs", "hdr"):
            seen = ", ".join(f"{k} x{n}" for k, n in found[label].most_common() if k) or "-"
            print(f"  {label} used: {seen}")
        for name, value in found["flags"].items():
            print(f"  {name}: {value}")
        proposed = su.proposal(found)
        for part in ("tink", "display"):
            for k, v in proposed[part].items():
                data[part].setdefault(k, v)
        if not data["sources"]:
            data["sources"] = proposed["sources"]

    flags = any(x is not None for x in (args.tink, args.output, args.accepts, args.hdr,
                                         args.display_name)) or bool(args.source)
    model_key = (data.get("tink") or {}).get("model") or devices.DEFAULT_MODEL
    if args.tink:
        if args.tink == "auto":
            model, version, evidence = devices.detect(root)
            if not model:
                raise ValueError("no firmware file on the card to detect from; pass --tink 6x-ce or 4k")
            data["tink"] = {"model": model.key, "firmware": version, "detected_from": evidence}
        else:
            data["tink"] = {"model": devices.get(args.tink).key}
        model_key = data["tink"]["model"]
    model = devices.get(model_key)
    smap = SettingsMap.bundled(model)
    disp = data["display"]
    if args.display_name is not None:
        disp["name"] = args.display_name
    if args.accepts is not None:
        disp["accepts"] = [_pick(smap, "hdmi-output.output-resolution", a.strip(), "output")
                           for a in args.accepts.split(",") if a.strip()]
    if args.output is not None:
        disp["output"] = _pick(smap, "hdmi-output.output-resolution", args.output, "output")
        disp.setdefault("accepts", [])
        if disp["output"] not in disp["accepts"]:
            disp["accepts"].append(disp["output"])
    for out in [disp.get("output")] + list(disp.get("accepts") or []):
        if out and out in model.no_outputs:
            raise ValueError(f"the {model.name} can't output {out}")
    if args.hdr is not None:
        aliases = {"on": "HDR10 [8-bit]", "off": "Off", "hdr10": "HDR10 [8-bit]", "hlg": "HLG [8-bit]"}
        disp["hdr"] = _pick(smap, "hdmi-output.hdr", aliases.get(args.hdr.lower(), args.hdr), "HDR")
    for spec in args.source or []:
        name, sep, inp = spec.partition("=")
        if not sep or not name.strip():
            raise ValueError(f"--source '{spec}' should look like NAME=INPUT, e.g. SNES=HD15/RGBS")
        entry = {"name": name.strip(), "input": _pick(smap, "main-menu.input-source", inp.strip(), "input"),
                 "console": "", "connection": ""}
        if entry["input"] in model.no_inputs:
            raise ValueError(f"the {model.name} has no {entry['input']} input")
        # replace a source of the same name, and an auto-named one ("source N") on the same input
        data["sources"] = [s for s in data["sources"] if s["name"] != entry["name"] and not (
            s["name"].startswith("source ") and s["input"] == entry["input"])] + [entry]

    print(f"Setup for {root}:" + ("" if existed or flags or args.detect else " (none yet)"))
    _print_setup(data)
    if flags or args.save:
        print(f"saved {su.save(root, data)}")
    elif args.detect:
        print("not saved: add --save to keep this, or adjust it with --output/--hdr/--source")
    return 0


def cmd_check(args) -> int:
    from . import checks
    from . import setup as su
    from .profmap import ProfMap

    root = card.find_root(args.card)
    data = su.load(root)
    if data is None:
        print("note: no setup on this card yet, so input/output checks are skipped "
              "(run: tinklebud setup CARD --detect --save)")
    model_key = ((data or {}).get("tink") or {}).get("model")
    model = devices.get(args.device or model_key or (devices.detect(root)[0] or
                        devices.get(devices.DEFAULT_MODEL)).key)
    smap = SettingsMap.bundled(model)

    targets, labels = [], {}
    pm_path = card.profmap_path(root)
    problems = 0
    if pm_path.exists():
        for label, rel in ProfMap.load(pm_path).entries():
            if not rel:
                continue
            p = root / card.PROFILE_DIR / rel
            if not p.is_file():
                print(f"{label}: {rel}\n  PROBLEM: file is missing")
                problems += 1
                continue
            labels.setdefault(p, []).append(label)
            targets.append(p)
    if args.all:
        targets += list(card.iter_profiles(root))
    for extra in args.paths:
        ep = Path(extra)
        targets += sorted(x for x in ep.rglob("*") if x.is_file()) if ep.is_dir() else [ep]
    seen, clean, notes = set(), 0, 0
    for p in targets:
        p = p.resolve()
        if p in seen or not p.is_file():
            continue
        seen.add(p)
        try:
            prof = Profile.load(p)
        except ProfileError:
            continue
        issues = checks.check_profile(smap, model, data, prof.body, root)
        if not prof.crc_ok:
            issues.insert(0, checks.Issue("problem", "checksum doesn't match (corrupt?)"))
        n_notes = sum(i.level == "note" for i in issues)
        notes += n_notes
        shown = issues if args.notes else [i for i in issues if i.level == "problem"]
        if not issues:
            clean += 1
        if not shown:
            continue
        try:
            name = p.relative_to(root.resolve() / card.PROFILE_DIR).as_posix()
        except ValueError:
            name = str(p)
        tag = f"{', '.join(labels.get(p, []))}: " if labels.get(p) else ""
        print(f"{tag}{name}")
        for i in shown:
            print(f"  {i.level.upper()}: {i.text}")
            problems += i.level == "problem"
    hint = "" if args.notes or not notes else " (--notes lists them)"
    print(f"\nchecked {len(seen)} profile(s) for the {model.name}: {clean} clean, "
          f"{problems} problem(s), {notes} note(s){hint}")
    return 1 if problems else 0


def cmd_retarget(args) -> int:
    from . import checks
    from . import setup as su

    root = card.find_root(args.card)
    data = su.load(root)
    if not data:
        raise ValueError("no setup on this card yet: run 'tinklebud setup CARD --detect --save' first")
    sources = data.get("sources") or []
    if args.source:
        chosen = [s for s in sources if s["name"].lower() == args.source.lower()]
        if not chosen:
            raise ValueError(f"no source named '{args.source}' (have: {', '.join(s['name'] for s in sources)})")
        source = chosen[0]
    elif len({s["input"] for s in sources}) == 1:
        source = sources[0]
    else:
        raise ValueError("several sources in the setup; pick one with --source NAME")
    model = devices.get(args.device or (data.get("tink") or {}).get("model") or devices.DEFAULT_MODEL)
    smap = SettingsMap.bundled(model)
    disp = data.get("display") or {}
    wanted = [("main-menu.input-source", source["input"])]
    if disp.get("output"):
        wanted.append(("hdmi-output.output-resolution", disp["output"]))
    if disp.get("hdr"):
        wanted.append(("hdmi-output.hdr", disp["hdr"]))

    files = []
    for spec in args.profiles:
        sp_ = Path(spec)
        if sp_.is_dir():
            files += [(f, f.relative_to(sp_.parent)) for f in sorted(sp_.rglob("*"))
                      if f.is_file() and f.suffix.lower() in (".rt4", ".rt6") and not f.name.startswith("._")]
        else:
            files.append((sp_, Path(sp_.name)))
    if not files:
        raise ValueError("no profiles given")
    from .packs import keeps_output
    for f, rel in files:
        p = _load(str(f))
        changes = []
        for key, value in wanted:
            if key == "hdmi-output.output-resolution" and keeps_output(model.key, f):
                continue   # a 6X converts a 4K profile itself; see packs.keeps_output
            s = smap.get(key)
            before = s.decode(p.body)
            if before != value:
                s.encode(p.body, value)
                changes.append(f"{key.split('.')[-1]} {before} -> {value}")
        sync = smap.get("hdmi-output.sync-lock")
        if sync.decode(p.body) == checks.STRIPLE:
            sync.encode(p.body, "Frame")
            changes.append("sync-lock Triple Buffer -> Frame")
        out = None if args.in_place else str(Path(args.out_dir) / rel)
        if args.in_place or changes or args.out_dir:
            written = _save(p, str(f), out, args.in_place, args.no_backup)
            print(f"{written}: {'; '.join(changes) or 'already matched'}")
    return 0


def _button_list(spec: str) -> list:
    """'7-12' or '7,8,9' -> [7, 8, …]."""
    out = []
    for part in spec.split(","):
        a, sep, b = part.strip().partition("-")
        out += list(range(int(a), int(b) + 1)) if sep else [int(a)]
    if any(not 1 <= n <= 12 for n in out):
        raise ValueError("buttons are 1-12")
    return out


def cmd_variants(args) -> int:
    from .profmap import ProfMap

    smap = _smap(args, args.base)
    base = _load(args.base)
    bp = Path(args.base)
    out_dir = Path(args.out_dir) if args.out_dir else bp.parent / f"{bp.stem} variants"
    made = []
    for spec in args.changes:
        key, sep, values = spec.partition("=")
        if not sep:
            raise ValueError(f"'{spec}' should look like key=value1,value2,...")
        s = smap.get(key.strip())
        for text in [v.strip() for v in values.split(",") if v.strip()]:
            p = base.copy()
            value = _parse_value(s, text)
            for el in (_target_modes(smap, p.body, args.mode) if s.per_mode else [0]):
                s.encode(p.body, value, el)
            label = str(s.decode(p.body, (_target_modes(smap, p.body, args.mode)[0]
                                          if s.per_mode else 0))).replace("/", "-")
            short = s.key.split(".", 1)[-1].replace(".", " ")  # e.g. "mask strength"
            name = f"{bp.stem} {short} {label}{bp.suffix}"
            target = out_dir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            card.write_profile(p, target)
            made.append(target)
            print(f"  {target.name}")
    print(f"wrote {len(made)} variant(s) to {out_dir}")
    if args.buttons:
        if not args.card:
            raise ValueError("--buttons needs --card CARD")
        root = card.find_root(args.card)
        slots = _button_list(args.buttons)
        if len(made) > len(slots):
            raise ValueError(f"{len(made)} variants but only {len(slots)} button(s) given")
        pm_path = card.profmap_path(root)
        pm = ProfMap.load(pm_path) if pm_path.exists() else ProfMap()
        if pm_path.exists() and not args.no_backup:
            print(f"  backup: {card.backup_file(pm_path)}")
        for n, target in zip(slots, made):
            pm.set(n - 1, card.relative_profile_path(root, target))
            print(f"  button {n}: {target.name}")
        card.atomic_write(pm_path, pm.to_bytes())
    return 0


def _print_steps(method: str) -> None:
    from . import firmware as fw
    title = {"menu": "Update from the menu", "reset": "Update with the Reset button"}[method]
    print(f"\n{title}:")
    for i, step in enumerate(fw.UPDATE_STEPS[method], 1):
        print(f"  {i}. {step}")


def cmd_firmware(args) -> int:
    from . import firmware as fw

    root = Path(args.card).expanduser()
    if not root.is_dir():
        raise ValueError(f"{root} isn't a folder")
    model, version, evidence = devices.detect(root)
    have = fw.card_firmware(root)
    print(f"Card {root}:")
    print(f"  firmware files: {', '.join(have['rbf']) or 'none'}"
          f"{'' if have['updater'] else ' (no rt4kup.bin)'}")
    if model:
        print(f"  newest for {model.name}: {version} ({evidence})")
    if not (args.latest or args.source):
        return 0
    if args.source:
        files = fw.firmware_files_in(Path(args.source).expanduser())
        label = args.source
    else:
        rels = fw.releases(args.channel)
        if not rels:
            raise ValueError("couldn't find any releases on RetroTINK's page")
        rel = rels[0]
        print(f"Latest {args.channel} firmware: {rel.version} ({rel.date})")
        data = fw.fetch(rel.url)
        fw.verify(data, rel.sha256)
        print(f"  downloaded and checked against RetroTINK's SHA-256" if rel.sha256 else "  downloaded")
        files = fw.firmware_files_in(data)
        label = rel.version
    target_model = devices.get(args.device).key if args.device else (model.key if model else None)
    if not args.all_models:
        if target_model:
            files = fw.only_for_model(files, target_model)
        else:
            print("  (can't tell the RetroTINK model: copying every model's files; "
                  "pass --device 6x-ce or 4k to copy only yours)")
    had_bitstream = bool(have["rbf"])
    written = fw.install_firmware(files, root)
    print(f"Installed {label} onto the card: {', '.join(written)} (older .rbf files kept)")
    if had_bitstream:
        print("\nThe card still has the firmware your RetroTINK boots from, so you can update from "
              "the menu. The Reset-button method works too.")
        _print_steps("menu")
    else:
        print("\nThis card had no firmware your RetroTINK can boot from, so use the Reset button.")
        _print_steps("reset")
    return 0


def cmd_init(args) -> int:
    from . import fresh

    target = Path(args.target).expanduser()
    if not target.is_dir():
        raise ValueError(f"{target} isn't a folder; mount the empty card and give its folder")
    res = fresh.build(target, model_key=devices.get(args.model).key,
                      image=Path(args.image).expanduser() if args.image else None,
                      firmware=args.firmware, carry_from=args.carry_from, running=args.running)
    print(f"\nFresh card ready at {target}:")
    print(f"  stock image: {res.image} ({res.files} files)")
    print(f"  firmware: {res.firmware}")
    if res.carried:
        print(f"  carried over from your old card: {len(res.carried)} file(s)")
    if res.update_method == "menu":
        print("\nThe card has the firmware your RetroTINK runs now, so it boots as normal; then "
              "install the new one from the menu.")
        _print_steps("menu")
    elif res.update_method == "reset":
        from . import firmware as fw
        model = devices.get(args.model)
        from .firmware import BITSTREAM_PREFIXES
        prefix = BITSTREAM_PREFIXES.get(model.key, ("rt",))
        versions = [n for n in fw.card_firmware(target)["rbf"] if n.lower().startswith(prefix)]
        print(f"\nFirmware on the card for the {model.name}: {', '.join(versions)}.")
        print("If your RetroTINK already runs one of these, it boots as normal and you can update "
              "from the menu. If it runs another version, or you're not sure, use the Reset button: "
              "it works whatever version is installed.")
        _print_steps("reset")
        _print_steps("menu")
    elif args.firmware == "latest":
        print(f"\nYour RetroTINK already runs {res.firmware}: it boots as normal, nothing to install.")
    elif args.firmware != "image":
        print("\nThe card has the same firmware as the source you gave, so just put it in.")
    return 0


def cmd_pack(args) -> int:
    from . import packs
    from . import setup as su

    if args.list or not args.name:
        for key, name, about in packs.available(args.device and devices.get(args.device).key):
            print(f"{key}: {name}\n    {about}")
        return 0
    root = card.find_root(args.card)
    data = su.load(root)
    if not data:
        print("note: no setup on this card, so the pack keeps its profiles' own input/output "
              "(run: tinklebud setup CARD --detect --save)")
    model = devices.get(args.device or ((data or {}).get("tink") or {}).get("model")
                        or devices.DEFAULT_MODEL)
    pack = packs.load(args.name)
    include = set() if args.no_stretch else {"stretch"}
    count = len(packs.selected(pack, include, model.key))
    print(f"{pack['name']} -> buttons {args.first}-{args.first + count - 1}"
          + (", power-on" if not args.no_power_on and pack.get("power_on") else ""))
    packs.build(root, pack, SettingsMap.bundled(model), data, first_button=args.first,
                power_on=not args.no_power_on, say=lambda s: print("  " + s), include=include)
    return 0


# --- parser -----------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="tinklebud",
        description="Edit RetroTINK profiles and remote-button maps on the SD card.")
    ap.add_argument("--version", action="version", version=f"tinklebud {__version__}")
    sub = ap.add_subparsers(dest="command")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--device", help="RetroTINK model: 6x-ce or 4k (default: detect "
                        "from the card's firmware, then .rt6 = 6X CE)")

    def add(name, **kw):
        return sub.add_parser(name, parents=[common], **kw)

    sp = add("verify", help="check every profile's CRC on a card")
    sp.add_argument("card", help="SD card folder (or any folder inside it)")
    sp.set_defaults(func=cmd_verify)

    sp = add("backup", help="copy the whole card to a timestamped folder")
    sp.add_argument("card")
    sp.add_argument("dest", nargs="?", help="parent folder (default ~/tinklebud-backups)")
    sp.set_defaults(func=cmd_backup)

    sp = add("settings", help="list setting keys and their values")
    sp.add_argument("--search", "-s", help="filter by text")
    sp.set_defaults(func=cmd_settings)

    sp = add("groups", help="list the setting groups (fit, look, colour, …)")
    sp.add_argument("--verbose", "-v", action="store_true", help="list each group's settings")
    sp.set_defaults(func=cmd_groups)

    sp = add("show", help="show a profile's settings")
    sp.add_argument("profile")
    sp.add_argument("--search", "-s", help="only settings matching this text")
    sp.add_argument("--mode", type=int, help="input mode for per-mode settings")
    sp.set_defaults(func=cmd_show)

    sp = add("diff", help="compare two profiles setting by setting")
    sp.add_argument("a")
    sp.add_argument("b")
    sp.add_argument("--raw", action="store_true",
                    help="also show bytes that change on every save (scaler factors, "
                         "save-time measurements)")
    sp.set_defaults(func=cmd_diff)

    sp = add("set", help="change settings in a profile",
                        description="Example: tinklebud set P.rt6 hdmi-output.hdr=Off -o P2.rt6")
    sp.add_argument("profile")
    sp.add_argument("assignments", nargs="+", metavar="key=value")
    dest = sp.add_mutually_exclusive_group()
    dest.add_argument("-o", "--output", help="write to a new file")
    dest.add_argument("--in-place", action="store_true", help="overwrite (backs it up first)")
    sp.add_argument("--mode", type=int, help="only this input mode (per-mode settings)")
    sp.add_argument("--no-backup", action="store_true", help="skip the backup with --in-place")
    sp.set_defaults(func=cmd_set)

    sp = add("copy-settings", help="copy chosen settings from one profile to others",
                        description="Copies the raw stored bytes of each setting, so values the "
                                    "map can't name are copied faithfully too.")
    sp.add_argument("source")
    sp.add_argument("targets", nargs="+")
    sp.add_argument("--keys", "-k", help="comma-separated setting keys")
    sp.add_argument("--group", "-g", action="append",
                    help="a group of settings: fit, look, colour, bfi, sync, sampling, source, "
                         "display (repeatable; see 'tinklebud groups')")
    sp.add_argument("--out-dir", help="write copies here instead of editing targets in place")
    sp.add_argument("--no-backup", action="store_true", help="skip backups when editing in place")
    sp.set_defaults(func=cmd_copy_settings)

    sp = add("setup", help="show or set your setup: Tink model, display output, sources",
             description="The setup (tinklebud.json on the card) says what profiles must match: "
                         "the Tink model, what your TV accepts, and how each console connects.")
    sp.add_argument("card")
    sp.add_argument("--detect", action="store_true",
                    help="propose a setup from the card: firmware, and the inputs/outputs your "
                         "own saved profiles use")
    sp.add_argument("--save", action="store_true", help="save what --detect proposed")
    sp.add_argument("--tink", help="auto (from firmware on the card), 6x-ce, 4k-pro or 4k-ce")
    sp.add_argument("--display-name", help="a name for your TV, e.g. 'LG C8'")
    sp.add_argument("--output", help="the output resolution to use, e.g. 1080p120")
    sp.add_argument("--accepts", help="all outputs your TV accepts, comma-separated")
    sp.add_argument("--hdr", help="on, off, hdr10 or hlg")
    sp.add_argument("--source", action="append",
                    help="NAME=INPUT, e.g. 'SNES=HD15/RGBS' (repeatable)")
    sp.set_defaults(func=cmd_setup)

    sp = add("check", help="check profiles against your setup (buttons by default)",
             description="Checks every profile on a button (and power-on), plus any PATHS, for "
                         "inputs/outputs your setup can't use, BFI that can't switch on, "
                         "missing mask files and missing button targets.")
    sp.add_argument("card")
    sp.add_argument("paths", nargs="*", help="more profiles or folders to check")
    sp.add_argument("--all", action="store_true", help="check every profile on the card")
    sp.add_argument("--notes", action="store_true",
                    help="also list notes (harmless or informational findings)")
    sp.set_defaults(func=cmd_check)

    sp = add("retarget", help="make profiles match your setup (input, output, HDR, sync)",
             description="Writes copies of profiles with your setup's input, output and HDR, and "
                         "Triple Buffer replaced by Frame so BFI can work. Look and fit are kept. "
                         "Folders are processed recursively and keep their structure.")
    sp.add_argument("card", help="the card whose setup (tinklebud.json) to use")
    sp.add_argument("profiles", nargs="+", help="profiles or folders")
    dest = sp.add_mutually_exclusive_group(required=True)
    dest.add_argument("--out-dir", help="write the retargeted copies here")
    dest.add_argument("--in-place", action="store_true", help="overwrite (backs each up first)")
    sp.add_argument("--source", help="which setup source to target (if there are several)")
    sp.add_argument("--no-backup", action="store_true", help="skip backups with --in-place")
    sp.set_defaults(func=cmd_retarget)

    sp = add("variants", help="make one profile per value, for side-by-side comparison",
             description="Example: tinklebud variants 'KV.rt6' processing-effects-setup.mask.strength=-6,0,6 "
                         "--card CARD --buttons 7-9   (one change per variant)")
    sp.add_argument("base", help="the profile to vary")
    sp.add_argument("changes", nargs="+", metavar="key=v1,v2,...")
    sp.add_argument("--out-dir", help="where to write (default: '<base> variants' next to it)")
    sp.add_argument("--mode", type=int, help="only this input mode (per-mode settings)")
    sp.add_argument("--card", help="the card, to map the variants to buttons")
    sp.add_argument("--buttons", help="buttons to map them to, e.g. 7-12 or 7,9,11")
    sp.add_argument("--no-backup", action="store_true", help="don't back up prof.map first")
    sp.set_defaults(func=cmd_variants)

    sp = add("firmware", help="show the card's firmware, or put new firmware on it",
             description="Downloads firmware from RetroTINK's own release page (checked against "
                         "its published SHA-256), or copies it from a zip or folder, and explains "
                         "how to install it on the RetroTINK.")
    sp.add_argument("card")
    src = sp.add_mutually_exclusive_group()
    src.add_argument("--latest", action="store_true", help="download the newest release")
    src.add_argument("--from", dest="source", help="a release zip, or a folder/card to copy from")
    sp.add_argument("--channel", choices=["experimental", "stable"], default="experimental",
                    help="release page to use (the 6X CE is only on experimental; default)")
    sp.add_argument("--all-models", action="store_true",
                    help="copy every model's .rbf, not only this card's model")
    sp.set_defaults(func=cmd_firmware)

    sp = add("init", help="build a fresh card: stock image, firmware, your old profiles",
             description="Builds a RetroTINK SD card on an EMPTY, already formatted card "
                         "(FAT32; TINKleBUD never formats). Downloads RetroTINK's stock SD image "
                         "and firmware unless you give them.")
    sp.add_argument("target", help="the empty card's folder")
    sp.add_argument("--model", default="6x-ce", help="6x-ce (default), 4k-pro or 4k-ce")
    sp.add_argument("--image", help="a stock SD image zip you already have")
    sp.add_argument("--firmware", default="latest",
                    help="latest (default; download newest), image (keep the image's), or a "
                         "zip/folder/card to copy firmware from (e.g. your old card)")
    sp.add_argument("--carry-from", help="an old card to copy your own profiles, buttons and setup from")
    sp.add_argument("--running", help="the firmware version your RetroTINK runs now (menu footer, e.g. "
                                      "1.99.29), so the card boots and you can update from the menu")
    sp.set_defaults(func=cmd_init)

    sp = add("pack", help="load a profile pack (e.g. matty) onto the remote's buttons",
             description="Builds a pack's profiles from the stock ones on the card, fitted to your "
                         "setup, and puts them on buttons. 'tinklebud pack --list' shows the packs.")
    sp.add_argument("card", nargs="?")
    sp.add_argument("name", nargs="?", help="the pack, e.g. matty")
    sp.add_argument("--list", action="store_true", help="list the packs")
    sp.add_argument("--first", type=int, default=1, help="first button to use (default 1)")
    sp.add_argument("--no-power-on", action="store_true", help="don't change the power-on profile")
    sp.add_argument("--no-stretch", action="store_true",
                    help="leave out the pack's 16:9 stretch versions (included by default)")
    sp.set_defaults(func=cmd_pack)

    sp = add("buttons", help="list or change the remote's profile buttons",
                        description="Examples: buttons CARD | buttons CARD set 3 'Folder/P.rt6' | "
                                    "buttons CARD set power-on 'Folder/P.rt6' | buttons CARD clear 3")
    sp.add_argument("card")
    sp.add_argument("action", nargs="?", default="list", choices=["list", "set", "clear"])
    sp.add_argument("rest", nargs="*")
    sp.add_argument("--no-backup", action="store_true", help="don't back up prof.map first")
    sp.set_defaults(func=cmd_buttons)

    return ap


def _fw_error():
    from .firmware import FirmwareError
    return FirmwareError


def _pack_error():
    from .packs import PackError
    return PackError


def run_wizard() -> int:
    """No command given: start the guided wizard."""
    try:
        from . import wizard
    except ImportError:
        build_parser().print_help()
        return 0
    return wizard.main()


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        return run_wizard()
    try:
        return args.func(args)
    except (card.CardError, KeyError, ValueError, _fw_error(), _pack_error()) as e:
        msg = e.args[0] if isinstance(e, KeyError) and e.args else e
        print(f"error: {msg}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
