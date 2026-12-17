# Dial in your favourite profiles

There are hundreds of settings and dozens of profiles. Comparing them one at a time with the
remote is slow, and it's hard to remember what you liked. This is the method that works:
**load a round of options onto the remote's number buttons, compare them in pairs at the TV,
keep the winners, repeat.** Each round changes only one or two things.

## Before you start

1. Power off the RetroTINK, take out the SD card, put it in your computer.
2. Back it up: `tinklebud backup CARD`
3. Describe your setup once: `tinklebud setup CARD --detect`, check what it found, then
   `tinklebud setup CARD --detect --save` (adjust with `--output`, `--hdr`, `--source`).

## Round 1: pick a look

Load a few candidate profiles onto buttons, fixed for your setup first:

```sh
tinklebud retarget CARD "CARD/profile/_CRT Emulation/CRT TV and PVM Emulation by Kuro Houou" \
  --out-dir "CARD/profile/Mine/Round 1"
tinklebud buttons CARD set 3 "Mine/Round 1/CRT TV and PVM Emulation by Kuro Houou/Sony PVM 20L5 - 4K HDR BFI.rt4"
tinklebud check CARD
```

At the TV, play something you know well and flip between buttons. Note **loves** and
**hates**. "Can't tell" is a useful answer too: that setting doesn't matter to you.

## Next rounds: one setting at a time

Take your favourite and vary one thing:

```sh
tinklebud variants "CARD/profile/Mine/Fav.rt4" processing-effects-setup.mask.strength=-6,0,6 \
  --card CARD --buttons 7-9
```

Good things to compare, roughly in this order:

| Round | Setting | What you're deciding |
|---|---|---|
| Fit | `scaling-crop-setup.aspect-correction`, `.scaling-mode` | 4:3 with borders, 4:3 filling the height, or 16:9 stretch |
| Scanlines | `processing-effects-setup.scanline.strength` | how strong the dark lines are |
| Mask | `processing-effects-setup.mask.strength` | how much CRT texture (and darkness) |
| Brightness | `color-correction-setup.smpte-2084-pq` | HDR peak brightness, to win back light lost to the mask |
| Colour | `color-correction-setup.saturation` | compare on a paused scene with faces, sky and grass |
| BFI | `bfi` (On/Off) | motion clarity vs brightness |

When you've settled your fit on one profile, give it to all of them:

```sh
tinklebud copy-settings "CARD/profile/Mine/Fav.rt4" CARD/profile/Mine/*.rt* --group fit
```

## Tips from real use

- **Compare only things that differ in one setting.** A brighter picture always looks better
  side by side ("brightness bias"), so a mask or colour test with different brightness is
  unfair.
- **Variants are cheap.** Make big steps (mask −6 / 0 / +6), then narrow down.
- **Keep a "fill" and a "stretch" version** of your favourite on adjacent buttons.
- **Profiles made for a RetroTINK-4K** usually ask for 4K output (harmless with Keep Cur. Res
  on) and switch BFI on the 4K way, which a 6X CE ignores. Use `bfi=On` if you want BFI.
- **Triple Buffer sync blocks BFI** (the menu shows Strobe N/A). `retarget` switches it to
  Frame; Gen is lowest lag if your TV is happy with it.
- When you're done, set the power-on profile: `tinklebud buttons CARD set power-on "Mine/Fav.rt4"`.
