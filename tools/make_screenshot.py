#!/usr/bin/env python3
"""Generate docs/screenshot.svg: a real wizard session, rendered as a terminal window.

The wizard runs against a throwaway card with scripted answers, so the picture always matches
what the tool actually prints.

    PYTHONPATH=src python3 tools/make_screenshot.py
"""

import io
import os
import sys
import tempfile
from html import escape
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from tests.fixtures import make_profile  # noqa: E402
from tinklebud import devices, setup, wizard  # noqa: E402
from tinklebud.settings_map import SettingsMap  # noqa: E402
from tinklebud.ui import UI  # noqa: E402

ANSWERS = ["1", "", "n", "", "", "1", "", "LG C8", "", "", "", "", "n"]
SHOW = 58  # lines shown (from the top)


def session() -> list:
    with tempfile.TemporaryDirectory() as tmp:
        card = Path(tmp) / "SDCARD"
        (card / "profile" / "Mine").mkdir(parents=True)
        (card / "rt6x_199290.rbf").write_bytes(b"")
        (card / "rt4kup.bin").write_bytes(b"")
        m = SettingsMap.bundled(devices.get("6x-ce"))
        p = make_profile()
        m.get("main-menu.input-source").encode(p.body, "HD15/RGBS")
        m.get("hdmi-output.output-resolution").encode(p.body, "1080p120")
        fav = card / "profile" / "Mine" / "Favourite.rt6"
        fav.write_bytes(p.to_bytes())
        os.utime(fav, (setup.DEVICE_EPOCH, setup.DEVICE_EPOCH))
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            wizard.main(UI(answers=ANSWERS, out=out), candidates=[card])
        text = out.getvalue().replace(str(card), "/media/you/SDCARD")
    lines = text.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    return lines[:SHOW]


def render(lines: list) -> str:
    lh, cw, pad, top = 22, 8.6, 18, 40
    width = int(max(len(l) for l in lines) * cw + 2 * pad)
    height = top + len(lines) * lh + pad
    body = []
    for i, line in enumerate(lines):
        colour = "#e6e6ea"
        if line.startswith("=="):
            colour = "#5fd7ff"
        elif line.strip().startswith("✓"):
            colour = "#87d787"
        elif line.strip().startswith("›") or " › " in line[:4]:
            colour = "#ffffff"
        elif any(c in line for c in "_|\\/") and i < 6:
            colour = "#d787ff"
        body.append(f'<text x="{pad}" y="{top + (i + 1) * lh - 5}" fill="{colour}" '
                    f'xml:space="preserve">{escape(line)}</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="TINKleBUD wizard in a terminal">
<rect width="{width}" height="{height}" rx="10" fill="#1d1d22"/>
<rect width="{width}" height="30" rx="10" fill="#2c2c33"/><rect y="20" width="{width}" height="10" fill="#2c2c33"/>
<circle cx="18" cy="15" r="6" fill="#ff5f57"/><circle cx="38" cy="15" r="6" fill="#febc2e"/><circle cx="58" cy="15" r="6" fill="#28c840"/>
<text x="{width / 2}" y="20" text-anchor="middle" fill="#9a9aa5" font-family="ui-sans-serif, sans-serif" font-size="13">tinklebud</text>
<g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', monospace" font-size="14">
{chr(10).join(body)}
</g>
</svg>
'''


if __name__ == "__main__":
    out = ROOT / "docs" / "screenshot.svg"
    out.write_text(render(session()), encoding="utf-8")
    print(f"wrote {out}")
