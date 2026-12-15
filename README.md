<p align="center"><img src="docs/banner.svg" alt="TINKleBUD" width="100%"></p>

# TINKleBUD

Edit **RetroTINK profiles** (`.rt4` / `.rt6`) and the **remote's profile buttons** straight
from the SD card on your computer. No serial cable, Wi-Fi bridge or extra hardware needed.

Built for the **RetroTINK 6X CE**, which has no serial-over-USB, so tools that talk to a live
scaler can't reach it. It works the same with RetroTINK-4K cards, since both use the same
profile format.

- Read any profile as plain settings: `HDR: HDR10 [8-bit]`, `Output Resolution: 1080p120`, …
- Change settings, or copy chosen settings from one profile to many, and the checksum is fixed
  for you
- Compare two profiles setting by setting
- Assign profiles to remote buttons 1–12 and the power-on profile
- Check every profile on a card, and back the card up before changing it

> **Status:** early (0.1). Settings come from a map measured on an RT4K Pro; the ones listed in
> [docs/FORMAT.md](docs/FORMAT.md) have been checked on a 6X CE. Keep backups.

## Install

Python 3.10 or newer, no other dependencies.

```sh
git clone https://github.com/<you>/tinklebud.git
cd tinklebud
pip install .          # or: pipx install .
```

Or run it without installing: `PYTHONPATH=src python3 -m tinklebud.cli …`

## Typical session

Take the SD card out of the RetroTINK (power it off first) and mount it on your computer.
`CARD` below is the card's mount point, e.g. `/media/you/SDCARD` or `E:\`.

```sh
tinklebud backup CARD                      # copy the whole card to ~/tinklebud-backups/
tinklebud verify CARD                      # every profile's checksum
tinklebud buttons CARD                     # what buttons 1-12 and power-on load
```

### Look at a profile

```sh
tinklebud show "CARD/profile/My Folder/My Profile.rt6"
tinklebud show "CARD/profile/My Folder/My Profile.rt6" --search hdmi
tinklebud settings --search hdr            # find setting keys and allowed values
```

Settings kept per input mode (crop, scaling, ADC) are shown for each mode the profile stores,
e.g. `CP 240p` for a console on the HD-15 input.

### Change settings

```sh
# write a new profile next to the original
tinklebud set "CARD/profile/A.rt6" hdmi-output.hdr=off -o "CARD/profile/A no HDR.rt6"

# or change it in place (a backup copy is made first)
tinklebud set "CARD/profile/A.rt6" hdmi-output.deep-color=on color-correction-setup.saturation=0.75 --in-place
```

List values are matched case-insensitively, and a unique prefix is enough (`hdr=hdr10`).
Numbers are clamped to the setting's range.

### Copy your tweaks to other profiles

Made one profile just right? Copy chosen settings to others:

```sh
tinklebud copy-settings "CARD/profile/Mine/Good.rt6" CARD/profile/Trial/*.rt6 \
  -k hdmi-output.hdr,hdmi-output.deep-color,hdmi-output.colorimetry,color-correction-setup.saturation
```

Targets are edited in place after a backup, or written to `--out-dir` instead.

### Compare two profiles

```sh
tinklebud diff A.rt6 B.rt6
```

Lists every mapped setting that differs, then the byte ranges the map doesn't cover. That's how
you find unknown settings; see [docs/MAPPING-METHOD.md](docs/MAPPING-METHOD.md).

### Remote buttons

```sh
tinklebud buttons CARD                                   # list
tinklebud buttons CARD set 3 "My Folder/My Profile.rt6"  # path relative to profile/, or a full path
tinklebud buttons CARD set power-on "My Folder/My Profile.rt6"
tinklebud buttons CARD clear 3
```

Then put the card back in the RetroTINK and press the button to try it.

## Safety

- Nothing is written unless you pass `-o` or `--in-place`.
- In-place edits and button changes copy the original to `~/tinklebud-backups/` first. Skip
  that with `--no-backup`.
- Files are written through a temporary file and renamed into place, after re-checking the CRC.
- Only the bytes of the settings you change, plus the CRC, are modified. Everything else in the
  file is kept byte for byte.
- Eject or unmount the card properly before removing it.

## How it works

A profile is a 128-byte header and a settings body; the header stores a CRC-16/XMODEM of the
body. Button assignments live in `profile/prof.map`. Details, and what's been verified on which
model, are in [docs/FORMAT.md](docs/FORMAT.md).

## Credits

tinklebud stands on other people's work:

- **[Cruller](https://github.com/margaale/Cruller)** by margaale (GPL-3.0). The settings map
  (`src/tinklebud/data/rt4k_settings.json`, vendored unmodified) and the decoding rules in
  `settings_map.py` (a Python port of Cruller's profile editor) come from it. Almost all of the
  per-setting knowledge here is theirs.
- **[RetroTINK Profiler / retro-bridge](https://github.com/SolidPIPe/retro-bridge)** by PIPe,
  the source of the input-mode names, and the note that the 6X CE has no serial-over-USB.
- **[rt4k-profile](https://github.com/boatmeme/rt4k-profile)** by boatmeme, an earlier
  TypeScript library for `.rt4` files.
- **[retrotink-profiles](https://github.com/Reefact/retrotink-profiles)** by Reefact, a .NET
  library with a format write-up.
- **RetroTINK** for the hardware, and the profile authors whose packs ship on the SD card
  (Wobbling Pixels, FirebrandX, Kuro Houou and others).

tinklebud's own additions are the `prof.map` button-map format, the 6X CE checks, and the
one-change test-save method.

## Licence

GPL-3.0-or-later, see [LICENSE](LICENSE). It is GPL because it includes and ports GPL-3.0 code
and data from Cruller.

Not affiliated with RetroTINK LLC.
