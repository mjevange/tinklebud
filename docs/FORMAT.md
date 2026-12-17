# RetroTINK SD card and profile format notes

What tinklebud relies on, and how sure we are of each piece. Offsets are given both as **file**
offsets and as **body** offsets (body = file − 128), because the settings map uses body offsets.

Most of the settings knowledge comes from the settings map in
[Cruller](https://github.com/margaale/Cruller), measured on a RetroTINK-4K Pro over its serial
port. The notes below add what we checked on a **RetroTINK 6X CE**, which has no
serial-over-USB, so offline editing is the only option there.

## Profile files (`.rt4`, `.rt6`)

| File offset | Size | Meaning | Confidence |
|---|---|---|---|
| 0 | 12 | Magic `RT4K Profile` | certain |
| 12–31, 34–127 | | Header scratch space. The device leaves stale memory here, often including the **folder path and name** the profile was saved under. | observed |
| 32 (0x20) | 2 | CRC-16/XMODEM of the body, little-endian | verified on every profile of a full 6X CE card (500+ files, stock and device-saved); matches Cruller |
| 128 | rest | Settings body (22 876 bytes on current firmware; whole file 23 004) | certain |

CRC-16/XMODEM: polynomial 0x1021, initial value 0, no reflection, no final XOR
(check value for `123456789` is 0x31C3). Any edit to the body needs the CRC recomputed, or the
device may reject the profile.

> **Sharing tip:** because the header can contain the path a profile was saved under, zero
> bytes 12–31 and 34–127 if you share profiles and care about folder names. The CRC doesn't
> cover the header, so this is safe.

`.rt4` and `.rt6` use the same container. The 6X CE loads RT4K `.rt4` profiles and rescales
resolution-dependent values on import; when it saves, it writes `.rt6`.

### Settings on the 6X CE

The 6X CE's body layout matches Cruller's RT4K map wherever we've checked. Checks were made on firmware **1.99.29**. "Test save" means
one setting changed between two consecutive device saves, and that setting was the only mapped
difference (see [MAPPING-METHOD.md](MAPPING-METHOD.md)); "menu" means the value TINKleBUD
decodes matched what the device's menu showed.

**Read: the device saved it, TINKleBUD decoded it**

| Setting (key) | Body offset | Checked by |
|---|---|---|
| HDR (`hdmi-output.hdr`) | 592 | test save |
| Scaling mode (`scaling-crop-setup.scaling-mode`) | 2084 + mode | test save (Proportional → Auto Fill) |
| Aspect correction (`scaling-crop-setup.aspect-correction`) | 1956 + mode | test save (16:9 → 1:1) |
| Top crop (`scaling-crop-setup.top-trim`) | 1316 + 2 × mode | test save, menu (−8 → +2) |
| Saturation (`color-correction-setup.saturation`) | 7780 (float) | test save, menu (0.75 → 1.00) |
| Mask enable (`processing-effects-setup.mask.enable`) | 12 | test save, menu (Off → Multiply) |
| Scanline function (`processing-effects-setup.scanline.function`) | 0 | test save, menu (Off → Exponential) |
| Scanline strength, modulation, normalize, convergence, pseudo-interlace; mask strength | various | menu |
| Output resolution (`hdmi-output.output-resolution`) | 748 | decodes to the configured 1080p120 |
| BFI strobe (`black-frame-insertion-setup.strobe`) | 616 | on in BFI-derived profiles, off otherwise |
| HDR peak (`color-correction-setup.smpte-2084-pq`) | 588 | matches a CRT pack's BFI vs non-BFI variants |
| Deep Color, Colorimetry | 596, 7752 | decode to the values set on the device |

"+ mode" settings are kept once per input mode; on the 6X CE a console on the HD-15 RGB input
uses mode 2 (CP 240p). Re-saving a profile with no changes leaves every mapped setting as it was.

**Black frame insertion differs on the 6X CE.** In Cruller's RT4K map, body 616 is BFI
"Strobe" and body 680 is "Blur". On a 6X CE (fw 1.99.29) the menu's Strobe and Blur switch
on and off together, and **only body 680 changes** (0 = Off, 1 = On); body 616 stays as it
was and has no visible effect. So on the 6X CE, BFI is turned on by writing
`black-frame-insertion-setup.blur=1`. BFI is also unavailable (Strobe shows N/A) while
**Sync Lock** is set to Triple Buffer; Frame or Gen allows it.

**Write: TINKleBUD edited it, the device loaded it**

| Edit | Result on a 6X CE |
|---|---|
| Any edit (new CRC) | all edited profiles loaded |
| Input source (`main-menu.input-source`) → HD15/RGBS on profiles made for HDMI, composite and SCART | all four then showed a picture from an HD-15 RGB console |
| Aspect correction → 1:1 | menu showed 1:1, picture narrower |

**Not in Cruller's map:**

| Field | Body offset | Checked by |
|---|---|---|
| Mask image file (Processing/Effects → Mask → Load from File) | 16 (file 144) | test save: loading `GBC/GBA_06x.bmp` wrote that path, relative to `mask/`, NUL-terminated; empty when no file is loaded |
| Unknown, changed with the mask file load (0 → 4) | 7156 | test save; possibly a property of the loaded mask |
| Overlay/banner image file | 5572 | card data only |

Still unknown: body 624 (file 752) differed between two saves of an imported 4K profile (not
seen when re-saving a native 6X profile); the scaler
factors around body 3240–3267 are derived by the device from other settings; the last few
hundred bytes of the body (around body 22 500+) look like measurements captured at save time
(e.g. the input refresh rate and audio sample rate), not settings.

## Remote-button map: `profile/prof.map`

Not documented elsewhere as far as we know.

| Slot | Bytes | Meaning |
|---|---|---|
| 0–11 | 1040 each | Remote buttons 1–12 |
| 12 | 1040 | Profile loaded at power-on |

Total 13 520 bytes. Each slot is a NUL-terminated UTF-8 path **relative to `profile/`**, with
forward slashes (e.g. `My Folder/My Profile.rt6`); an empty slot is all zeros. When the device
writes a shorter path over a longer one, the old tail can remain after the NUL; it's ignored.

Confirmed on a 6X CE by remapping slots on a PC and pressing the buttons, and by changing the
power-on profile from the device menu and reading the file back.

## Other card files

| File | Notes | Confidence |
|---|---|---|
| `z_keep_cur_input`, `z_keep_cur_res` | 1-byte files at the card root, matching Manage Profiles → Keep Cur. Input / Keep Cur. Res; both read `01` with both options On | observed |
| `z_power_init_state` | 1 byte; read `01` with OSD/Firmware → Power Control → Auto Power Up Off | observed (meaning of the value unconfirmed) |
| `*.rbf`, `rt4kup.bin` | Firmware; the device loads its FPGA image from the card at every boot, so it won't start without the card | observed |
| `._*` | macOS AppleDouble files that ship inside some official card images; not profiles | certain |
| `tinklebud.json` | TINKleBUD's setup (Tink model, display, sources), written by `tinklebud setup`; the device has no use for it | not yet confirmed harmless on a device |

Files the 6X CE writes are dated 2020-01-01 00:00 UTC (2019-12-31 in American time zones; it
has no clock), which makes your own saves easy to spot among stock files. `setup --detect` uses
this: those saves record the input and output actually in use.
