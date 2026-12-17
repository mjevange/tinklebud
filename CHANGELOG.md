# Changelog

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
