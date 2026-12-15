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

The 6X CE's body layout matches Cruller's RT4K map wherever we've checked:

| Setting (tinklebud key) | Body offset | How it was checked on a 6X CE |
|---|---|---|
| HDR (`hdmi-output.hdr`) | 592 | **Test save pair:** the same profile saved twice with only HDR toggled; only this byte changed among mapped settings |
| Output resolution (`hdmi-output.output-resolution`) | 748 | Decodes to the configured 1080p120 on every saved profile |
| BFI strobe (`black-frame-insertion-setup.strobe`) | 616 | On in profiles derived from BFI variants, Off otherwise |
| HDR peak / PQ nits (`color-correction-setup.smpte-2084-pq`) | 588 | Matches the known difference between a CRT pack's BFI and non-BFI variants |
| Deep Color, Colorimetry, Saturation | 596, 7752, 7780 | Decode to the values set on the device |

Still unknown: body 624 (file 752) changes between saves of the same profile; the scaler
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
| `z_keep_cur_input`, `z_keep_cur_res`, `z_power_init_state` | 1-byte files at the card root; their names match the "keep current input", "keep current output resolution" and power-on behaviour options | unconfirmed |
| `*.rbf`, `rt4kup.bin` | Firmware; the device loads its FPGA image from the card at every boot, so it won't start without the card | observed |
| `._*` | macOS AppleDouble files that ship inside some official card images; not profiles | certain |

Files the 6X CE writes are dated 2019-12-31 (it has no clock), which makes your own saves easy
to spot among stock files.
