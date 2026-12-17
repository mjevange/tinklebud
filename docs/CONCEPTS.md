# What's in a profile

A RetroTINK profile is one file, but its settings belong to five different things. Mixing
them up is the main reason a profile someone else made doesn't work on your setup.

| Layer | What it is | Examples of its settings | Changes when… |
|---|---|---|---|
| **Tink** | Your RetroTINK model | which output modes exist; how some settings are stored (BFI on the 6X CE) | you change scaler |
| **Display** | Your TV or monitor | output resolution and refresh (1080p120…), HDR | you change TV |
| **Source** | A console and how it's connected | input source (HD15/RGBS, SCART/RGBS, composite…), sampling | you change console or cable |
| **Look** | Taste: how the picture looks | scanlines, mask, mask file, saturation, brightness, BFI | you change your mind |
| **Fit** | Taste: how the picture sits on screen | aspect (4:3, 16:9), scaling mode, crop | you change your mind |

**Your setup** is the first three: which Tink, which display, which sources. TINKleBUD keeps it
in `tinklebud.json` on the card (`tinklebud setup`). A profile works for you when its source
and display settings match your setup; whether you *like* it is down to its look and fit.

So:

- A community CRT profile with a beautiful **look** may ask for the wrong **source** (made
  for SCART when you use HD15) or **display** (4K on a 1080p TV). `tinklebud check` finds
  that; `tinklebud retarget` fixes it without touching the look.
- Your favourite **fit** can be copied to every profile with
  `copy-settings --group fit`, and the same for `--group look` and `--group colour`.
- The **Tink** layer is mostly invisible: TINKleBUD detects the model from the firmware file
  on the card and uses the right storage for it.

## Words used in the menus and this tool

- **Input source**: the Tink port and signal type, e.g. `HD15/RGBS` (RGB with sync on the VGA
  port), `SCART/RGBS`, `Front/CVBS` (composite), `Front/YC` (S-Video), `HDMI`.
- **Output**: what the Tink sends to the TV, e.g. `1080p120`. The TV has to accept it, or it
  says "Invalid Format".
- **Mask**: the pattern of tiny red/green/blue phosphor stripes or dots a CRT has. Stronger
  looks more like a real CRT but darker.
- **Scanlines**: the dark gaps between a CRT's lines.
- **BFI** (black frame insertion): a black frame between real ones, for CRT-like motion
  clarity. Halves brightness; needs 120 Hz output and Frame or Gen sync lock.
- **Sync lock**: how output timing follows the console. Frame or Gen for lowest lag and BFI;
  Triple Buffer is the most compatible but adds lag and blocks BFI.
