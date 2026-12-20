# Changelog

## 0.3.0

Usable by anyone: a guided wizard and a one-line install.

- **Wizard**: `tinklebud` with no command. Finds your card, auto-detects what it can, asks for
  each console *and how it's connected*, your TV's output and HDR, then offers the everyday
  jobs (check, fit a pack, buttons, packs, comparison rounds, output test, firmware).
- Confirmed end to end on a 6X CE: format a new card, stock image + firmware, setup, Matty
  Pack, boot with all buttons working; and a firmware update staged by TINKleBUD installed
  from the Tink's menu.
- **Output test**: test profiles per output mode on spare buttons; the next run asks which
  worked, saves them and restores your buttons. Warns about Keep Cur. Res.
- **`init`**: build a fresh card from RetroTINK's stock SD image, with the newest firmware or
  your old card's, optionally carrying over your profiles, buttons and setup.
- **`firmware`**: download RetroTINK's newest release (SHA-256 checked) or copy one onto a card,
  with menu vs Reset-button install guidance.
- **Profile packs**: recipes applied to stock profiles that ship on every card, fitted to your
  setup and cropped for your console; `tinklebud pack CARD matty`. Five packs: **Matty Pack**
  (recommended: our tested and workshopped setup), Pro Monitors, Living-Room TVs, RetroTINK
  Classics (6X CE) and a Taster with a dozen looks. Each look comes as 4:3 fill with its 16:9
  stretch right after it. Works on the 6X CE and the 4K Pro and CE. The wizard offers a pack
  after building a fresh card.
- **Fine-tune the fill**: crop variants on spare buttons, then the winner is applied to the
  whole pack. Per-console fill crops (SNES/Genesis 8 and 8, Master System 24 and 24, …).
- Fixed: RetroTINK-4K profiles overfilled a 6X CE screen when their output setting was changed
  (pack and retarget now let the 6X convert them).
- **Format**: the wizard can format a removable card as FAT32 for the RetroTINK (typed
  device-name confirmation; Linux).
- **Which firmware runs now?**: a known version makes a fresh card boot as normal (menu
  update, or nothing to install); unknown gets the Reset-button guide.
- **Firmware** copies only your model's bitstream (`--all-models` for all); install steps are
  explained in plain words after staging.
- RetroTINK-4K Pro and 4K CE listed separately.
- Wizard polish: goal-based first menu, arrow-key menus, cards named by reader and size,
  unmounted cards mounted for you, safe eject at the end, live download progress.
- Console connection table (`consoles.json`), card auto-discovery, `python -m tinklebud`.
- `run.sh` / `install.sh` for `curl … | bash`, served from GitHub Pages.
- Docs: FIRMWARE.md; README quick start with a generated wizard screenshot.

## 0.2.0

Lessons from the first real tuning session on a RetroTINK 6X CE.

- `setup`: describe your Tink, display and sources in `tinklebud.json`; `--detect` proposes it
  from the card (firmware file, and the input/output your own saved profiles use).
- `check`: find profiles on buttons (or anywhere) that won't work with your setup: wrong input,
  unaccepted output, BFI blocked by Triple Buffer, missing mask files or button targets.
- `retarget`: fit profiles or whole packs to your setup, keeping their look and fit.
- `variants`: one profile per value for side-by-side rounds, optionally mapped to buttons.
- `copy-settings --group fit|look|colour|bfi|sync|sampling|source|display`, and `groups`.
- Model detection and `--device`; `bfi` setting writes the byte each model uses (6X CE: body
  680, RT4K: 616). `mask-file` setting for the mask image path.
- `diff` hides bytes that change on every save (`--raw` shows them).
- Clearer keys for ambiguous settings (`processing-effects-setup.mask.enable`, `main-menu.*`).
- Docs: CONCEPTS.md, DIAL-IN.md; FORMAT.md records the 6X CE confirmations.

## 0.1.0

First version: read/write profiles with CRC, settings map from Cruller, `show`, `diff`, `set`,
`copy-settings`, `buttons`, `verify`, `backup`.
