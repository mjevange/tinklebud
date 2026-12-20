<p align="center"><img src="docs/banner.svg" alt="TINKleBUD" width="100%"></p>

# TINKleBUD

Edit **RetroTINK profiles** (`.rt4` / `.rt6`) and the **remote's profile buttons** straight
from the SD card on your computer. No serial cable, Wi-Fi bridge or extra hardware needed.

Built for the **RetroTINK 6X CE**, which has no serial-over-USB, so tools that talk to a live
scaler can't reach it. It also handles the RetroTINK-4K Pro and 4K CE, which use the same
profile format (tested by us on a 6X CE; the 4K support follows Cruller's map, measured on a
4K Pro).

- Read any profile as plain settings: `HDR: HDR10 [8-bit]`, `Output Resolution: 1080p120`, …
- Change settings, or copy whole groups (your fit, look or colour) from one profile to many,
  and the checksum is fixed for you
- Describe your setup once (Tink, TV, consoles), then **check** which profiles won't work with
  it and **retarget** community packs to it
- Build comparison rounds with **variants** and map them straight to remote buttons
- Compare two profiles setting by setting
- Assign profiles to remote buttons 1–12 and the power-on profile

> **Status:** early (0.3). Settings come from a map measured on an RT4K Pro; the ones listed in
> [docs/FORMAT.md](docs/FORMAT.md) have been checked on a 6X CE, and 6X CE differences (like
> how BFI is switched) are handled. Keep backups.

## Quick start

Put your RetroTINK's SD card in your computer, then run it once (nothing is installed):

```bash
curl -fsSL https://mjevange.github.io/tinklebud/run.sh | bash
```

Or install a `tinklebud` command (in `~/.local/bin`; run it again to update):

```bash
curl -fsSL https://mjevange.github.io/tinklebud/install.sh | bash
```

Works in any shell (bash, zsh, fish). Tested on Linux; macOS should work but hasn't been
tested yet. It needs `git` and Python 3.10+.
Prefer to read before you run? `curl -fsSL https://mjevange.github.io/tinklebud/run.sh -o run.sh
&& less run.sh && bash run.sh`.

<p align="center"><img src="docs/screenshot.svg" alt="The TINKleBUD wizard in a terminal" width="720"></p>

The **wizard** finds your card, reads what's already on it, and asks you to confirm:

1. **Your RetroTINK**: detected from the firmware on the card.
2. **Your consoles**: the console, then *how it's connected* (an SNES can be composite,
   S-Video, RGB SCART or RGB over HD-15), which decides the RetroTINK input.
3. **Your TV**: the output mode and HDR. Not sure which modes your TV takes? The wizard can
   put a test profile per mode on spare remote buttons; next time you run it, it asks which
   showed a picture and puts your buttons back.

Then it offers the everyday jobs: check your buttons, fit a community profile pack to your
setup, set buttons, load a ready-made **profile pack** onto your buttons, update the card's
firmware, and make comparison rounds to find your favourite look
([docs/DIAL-IN.md](docs/DIAL-IN.md)).

It can also start from scratch: **format a new SD card** for the RetroTINK (FAT32, after you
type the device name to confirm), lay down RetroTINK's stock image with the newest firmware,
and load a pack, so a card straight out of the packet boots with favourites on the remote
([docs/FIRMWARE.md](docs/FIRMWARE.md)).

### Profile packs

A pack is a recipe, not a bundle of files: it takes stock profiles that ship on every
RetroTINK card, fits them to *your* setup (input, output, and a crop for your console so
games fill the screen top to bottom) and puts them on buttons, each 4:3 fill with its 16:9
stretch version right after it.

| Pack | What you get |
|---|---|
| **Matty Pack** (`matty`, recommended) | Our tested and workshopped setup: the looks we liked best after seven rounds of side-by-side comparisons. Kuro Houou's Sony KV-FV310 (consumer Trinitron) and JVC TM-H150CG (pro monitor), with a touch more colour, bright HDR and Gen sync. Tuned on an SNES (RGB over HD-15) and an LG OLED. |
| **Pro Monitors** (`pro-monitors`) | The sharp studio look: Kuro Houou's Sony PVM 20L5 and JVC TM-H1950CG, as their author tuned them. |
| **Living-Room TVs** (`living-room`) | The softer consumer-TV look: Kuro Houou's Toshiba AF44 and JVC D-Series D200. |
| **RetroTINK Classics** (`retrotink-classics`) | RetroTINK's own 6X CE looks: Classic PVM and Classic Consumer (6X CE cards only). |
| **Taster: try them all** (`taster`) | A dozen-or-so different looks, one per button, all 4:3 fill: flip through to find what you like, then load that pack. |

Packs work on the 6X CE and the RetroTINK-4K Pro and CE: every profile they use ships on that
model's stock card (checked against RetroTINK's images), and the list only offers packs your
model has.

```sh
tinklebud pack --list
tinklebud pack CARD matty               # fill, stretch, fill, stretch on 1-4, plus power-on
tinklebud pack CARD matty --no-stretch  # just the two fills on 1-2
tinklebud pack CARD taster              # twelve looks on 1-12
```

New here? [docs/CONCEPTS.md](docs/CONCEPTS.md) explains what's in a profile.

## Install with pip instead

Python 3.10 or newer, no other dependencies.

```sh
git clone https://github.com/mjevange/tinklebud.git
cd tinklebud
pip install .          # or: pipx install .
```

Or run it without installing: `PYTHONPATH=src python3 -m tinklebud.cli …`

## Commands

Everything the wizard does is also a command, for scripting or if you prefer typing.

### Typical session

Take the SD card out of the RetroTINK (power it off first) and mount it on your computer.
`CARD` below is the card's mount point, e.g. `/media/you/SDCARD` or `E:\`.

```sh
tinklebud backup CARD                      # copy the whole card to ~/tinklebud-backups/
tinklebud verify CARD                      # every profile's checksum
tinklebud buttons CARD                     # what buttons 1-12 and power-on load
```

### Describe your setup

```sh
tinklebud setup CARD --detect          # what the card says: Tink model, firmware, the input
                                       # and output your own saved profiles use
tinklebud setup CARD --detect --save   # keep it (tinklebud.json on the card)
tinklebud setup CARD --source "SNES=HD15/RGBS" --output 1080p120 --hdr on   # adjust
```

Then:

```sh
tinklebud check CARD                   # profiles on buttons that won't work with your setup
tinklebud check CARD --all             # every profile on the card
tinklebud retarget CARD "CARD/profile/Some Pack" --out-dir "CARD/profile/Mine"
```

`retarget` sets input, output and HDR to your setup (and swaps Triple Buffer sync for Frame)
and leaves the look and fit alone.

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
tinklebud copy-settings "CARD/profile/Mine/Good.rt6" CARD/profile/Trial/*.rt6 --group fit
tinklebud copy-settings "CARD/profile/Mine/Good.rt6" CARD/profile/Trial/*.rt6 \
  -k hdmi-output.hdr,color-correction-setup.saturation
tinklebud groups                     # fit, look, colour, bfi, sync, sampling, source, display
```

Targets are edited in place after a backup, or written to `--out-dir` instead.

### Comparison rounds

```sh
tinklebud variants "CARD/profile/Mine/Fav.rt6" processing-effects-setup.mask.strength=-6,0,6 \
  --card CARD --buttons 7-9
```

One profile per value, each with a single change, mapped to buttons 7–9. Flip between them at
the TV and keep the winner. See [docs/DIAL-IN.md](docs/DIAL-IN.md).

Handy extra settings: `bfi=On` switches black frame insertion the right way for your model, and
`mask-file="RGB Masks/Slot Mask Medium RGB.bmp"` picks the mask image.

### Compare two profiles

```sh
tinklebud diff A.rt6 B.rt6
```

Lists every mapped setting that differs, then the byte ranges the map doesn't cover (bytes that
change on every save are hidden; `--raw` shows them). That's how you find unknown settings; see
[docs/MAPPING-METHOD.md](docs/MAPPING-METHOD.md).

### Firmware and fresh cards

```sh
tinklebud firmware CARD                 # what firmware the card has
tinklebud firmware CARD --latest        # add RetroTINK's newest release (SHA-256 checked)
tinklebud init /media/you/BLANK --carry-from CARD   # fresh card: stock image + firmware + your profiles
```

### Remote buttons

```sh
tinklebud buttons CARD                                   # list
tinklebud buttons CARD set 3 "My Folder/My Profile.rt6"  # path relative to profile/, or a full path
tinklebud buttons CARD set power-on "My Folder/My Profile.rt6"
tinklebud buttons CARD clear 3
```

Then put the card back in the RetroTINK and press the button to try it.

## Safety

- Nothing is written unless you pass `-o`, `--out-dir` or `--in-place` (and `setup` only writes
  `tinklebud.json`).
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

tinklebud's own additions are the `prof.map` button-map format, the 6X CE checks and
differences (BFI byte, mask file field), the setup/check/retarget model, and the one-change
test-save method.

## Licence

GPL-3.0-or-later, see [LICENSE](LICENSE). It is GPL because it includes and ports GPL-3.0 code
and data from Cruller.

Not affiliated with RetroTINK LLC.
