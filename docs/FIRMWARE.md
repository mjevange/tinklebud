# Firmware and fresh cards

TINKleBUD can build a fresh SD card and put firmware on it. This page explains what it does
and how your RetroTINK then installs the firmware. RetroTINK's own instructions are at
<https://retrotink-llc.github.io/firmware/>.

## What's in a firmware release

One release zip serves every model. It holds `rt4kup.bin` (the updater, which decides what gets
installed) and one bitstream per model: `rt4k_<version>.rbf`, `rt4kce_<version>.rbf` and
`rt6x_<version>.rbf`. RetroTINK's instructions: copy everything to the card's root, replace
`rt4kup.bin`, and **keep the older `.rbf` files**.

`tinklebud firmware CARD --latest` downloads the newest release from RetroTINK's release page,
checks it against the SHA-256 RetroTINK publishes, and copies to the card `rt4kup.bin` (the
updater, shared by every model despite its name) plus **only your model's bitstream**
(`rt6x_*.rbf` for the 6X CE), keeping the older ones. Tested on a 6X CE: `rt4kup.bin` plus the
`rt6x_` file alone updates without a problem. Use `--all-models` to copy every model's file, as
RetroTINK's own notes suggest; if TINKleBUD can't tell the model, it copies them all.
For the 6X CE the newest firmware is on RetroTINK's *experimental* page (the "stable" page
predates the 6X CE).

## Two ways to install it on the RetroTINK

Your RetroTINK loads its running firmware from the card every time it starts, so which way to
use depends on what's on the card:

**From the menu** works when the card still has the `.rbf` of the firmware your RetroTINK runs
now (so it can boot first):

(Confirmed on a 6X CE: TINKleBUD staged a new release next to the running 1.99.29 and the
menu update installed it.)

1. Put the card in the RetroTINK and power it on.
2. Advanced Settings > OSD/Firmware > Check SD Card, and confirm.
3. About 40 seconds: the LED flashes pink, then blue, then turns green.

**With the Reset button** works whatever is installed, so it's the way to go for a fresh card or
when you're not sure which version your RetroTINK runs:

1. Put the card in with the power unplugged.
2. Hold down the Reset button, then plug the power back in. The install starts automatically.
3. About 40 seconds: pink, then blue, then green. If the LED blinks red, the install failed;
   check the card's files and try again.

Your profiles, masks, banners and other files live on the card and are not touched by an update.

## Building a fresh card

```sh
tinklebud init /media/you/BLANK                     # 6X CE, newest firmware
tinklebud init /media/you/BLANK --carry-from /media/you/OLDCARD
tinklebud init /media/you/BLANK --firmware /media/you/OLDCARD   # same firmware as your old card
```

- The card must be **formatted (FAT32) and empty**. `init` never formats; the wizard can
  format a removable card for you (Linux), after you type its device name to confirm.
  RetroTINK asks for FAT32; nothing says exFAT works. Cards above 32 GB are beyond RetroTINK's
  official limit but are reported to work once formatted FAT32.
- If you know which firmware your RetroTINK runs (`--running 1.99.29`, or the wizard's
  question), that version goes on the card too, so it boots as normal and you update from the
  menu; if it already runs the newest, there's nothing to install.
- It downloads RetroTINK's stock SD image for the model (for the 6X CE that image includes an
  older firmware, 1.77), then adds the firmware you chose.
- `--carry-from` copies your own profiles (the ones your RetroTINK saved, plus everything on
  your buttons), your button map and your TINKleBUD setup.
- Afterwards it lists which firmware versions are on the card. If your RetroTINK runs one of
  them it boots as normal; otherwise use the Reset button.

The wizard (`tinklebud`, option "Build a fresh card") asks the same questions.
