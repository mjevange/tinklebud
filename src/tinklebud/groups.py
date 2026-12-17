"""Named groups of settings, so related settings move together.

A profile mixes settings that belong to different things (see docs/CONCEPTS.md): the source
(console + connection), the display (TV), and taste: fit (how the picture sits on screen) and
look (CRT effects, colour). Groups name those sets.
"""

from __future__ import annotations

# Entries ending in "." are prefixes: every setting key starting with them.
GROUPS = {
    "fit": [
        "scaling-crop-setup.top-trim", "scaling-crop-setup.bottom-trim",
        "scaling-crop-setup.left-trim", "scaling-crop-setup.right-trim",
        "scaling-crop-setup.vert-pre-scale", "scaling-crop-setup.aspect-correction",
        "scaling-crop-setup.scaling-mode", "scaling-crop-setup.vert-pan",
        "scaling-crop-setup.vert-factor", "scaling-crop-setup.hori-factor",
        "main-menu.aspect-ratio",
    ],
    "look": ["processing-effects-setup.", "mask-file"],
    "colour": ["color-correction-setup.", "hdmi-output.colorimetry", "hdmi-output.deep-color"],
    "bfi": ["black-frame-insertion-setup.", "bfi"],
    "sync": ["hdmi-output.sync-lock", "scaling-crop-setup.buffer-length"],
    "sampling": ["rgb-component-adc-setup.", "sample-rate-detection."],
    "source": ["main-menu.input-source", "rgb-component-adc-setup.", "sample-rate-detection."],
    "display": ["hdmi-output.output-resolution", "hdmi-output.hdr", "hdmi-output.rgb-range",
                "hdmi-output.vrr-format"],
}

DESCRIPTIONS = {
    "fit": "aspect, scaling mode and crop: how the picture sits on screen",
    "look": "scanlines, mask (incl. mask file) and the other CRT effects",
    "colour": "saturation, gamma/PQ brightness, colour space, deep colour",
    "bfi": "black frame insertion",
    "sync": "sync lock and buffer (lag, smoothness; Triple Buffer blocks BFI)",
    "sampling": "ADC sampling and sample-rate detection",
    "source": "input source plus sampling: what your console connection needs",
    "display": "output resolution, HDR, RGB range, VRR: what your TV accepts",
}


def resolve(smap, name: str) -> list:
    """Setting keys in group ``name`` that exist in this map, in map order."""
    try:
        entries = GROUPS[name]
    except KeyError:
        raise ValueError(f"unknown group '{name}' (groups: {', '.join(GROUPS)})") from None
    keys = []
    for s in smap.settings:
        if any(s.key.startswith(e) if e.endswith(".") else s.key == e for e in entries):
            keys.append(s.key)
    return keys
