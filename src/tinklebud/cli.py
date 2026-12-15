"""tinklebud command-line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, card
from .profile import Profile, ProfileError
from .settings_map import SettingsMap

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


def mode_name(k: int) -> str:
    return f"mode {k}" + (f" ({MODE_NAMES[k]})" if k in MODE_NAMES else "")


def _fmt(value, setting, body, el=0) -> str:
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
    smap = SettingsMap.bundled()
    settings = smap.search(args.search) if args.search else smap.settings
    for s in settings:
        scope = " (per input mode)" if s.per_mode else ""
        print(f"{s.key}{scope}\n    {s.raw['path']} > {s.label}: {s.describe_values()}")
    return 0


def cmd_show(args) -> int:
    smap = SettingsMap.bundled()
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
    smap = SettingsMap.bundled()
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
    unmapped = _diff_ranges(a.body, b.body, smap.covered())
    if unmapped:
        print(f"\nbytes the map doesn't cover that differ (body offsets; file offset = +128):")
        for lo, hi in unmapped:
            span = f"{lo}" if lo == hi else f"{lo}-{hi}"
            print(f"  {span}: {a.body[lo:hi + 1].hex()} -> {b.body[lo:hi + 1].hex()}")
    print(f"\n{changed} mapped setting(s) differ, {len(unmapped)} unmapped byte range(s) differ")
    return 0


# --- parser -----------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="tinklebud",
        description="Edit RetroTINK profiles and remote-button maps on the SD card.")
    ap.add_argument("--version", action="version", version=f"tinklebud {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("verify", help="check every profile's CRC on a card")
    sp.add_argument("card", help="SD card folder (or any folder inside it)")
    sp.set_defaults(func=cmd_verify)

    sp = sub.add_parser("backup", help="copy the whole card to a timestamped folder")
    sp.add_argument("card")
    sp.add_argument("dest", nargs="?", help="parent folder (default ~/tinklebud-backups)")
    sp.set_defaults(func=cmd_backup)

    sp = sub.add_parser("settings", help="list setting keys and their values")
    sp.add_argument("--search", "-s", help="filter by text")
    sp.set_defaults(func=cmd_settings)

    sp = sub.add_parser("show", help="show a profile's settings")
    sp.add_argument("profile")
    sp.add_argument("--search", "-s", help="only settings matching this text")
    sp.add_argument("--mode", type=int, help="input mode for per-mode settings")
    sp.set_defaults(func=cmd_show)

    sp = sub.add_parser("diff", help="compare two profiles setting by setting")
    sp.add_argument("a")
    sp.add_argument("b")
    sp.set_defaults(func=cmd_diff)

    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (card.CardError, KeyError, ValueError) as e:
        msg = e.args[0] if isinstance(e, KeyError) and e.args else e
        print(f"error: {msg}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
