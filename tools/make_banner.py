#!/usr/bin/env python3
"""Generate docs/banner.svg: the TINKleBUD README banner.

Original pixel lettering and a pixel "bud" logo on dark grey, with an RGB-split glitch and
CRT scanlines. Everything is drawn as rectangles, so the SVG needs no fonts and renders the
same everywhere (GitHub included). Deterministic: rerun to regenerate after tweaks.

    python3 tools/make_banner.py
"""

from pathlib import Path

W, H = 1280, 300
BG = "#26262b"
INK = "#f2f2f2"
PX = 15  # size of one font pixel

GLYPHS = {
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "I": ["###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"],
    "N": ["#...#", "##..#", "#.#.#", "#.#.#", "#..##", "#...#", "#...#"],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "l": ["#.", "#.", "#.", "#.", "#.", "#.", ".#"],
    "e": [".....", ".....", ".###.", "#...#", "#####", "#....", ".###."],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
}

# The bud: stem, two leaves, and a closed bud on top. g = leaf, w = bud/stem.
LOGO = [
    "...www...",
    "..wwwww..",
    "..wwwww..",
    "...www...",
    "....w....",
    "gg..w....",
    "ggg.w..gg",
    ".gggw.ggg",
    "....wggg.",
    "....w....",
    "....w....",
]
LOGO_COLORS = {"w": INK, "g": "#8be38b"}


def pixels(text):
    """(x, y) cells for the word, one blank column between letters."""
    cells, x = [], 0
    for ch in text:
        rows = GLYPHS[ch]
        for y, row in enumerate(rows):
            for dx, c in enumerate(row):
                if c == "#":
                    cells.append((x + dx, y))
        x += len(rows[0]) + 1
    return cells, x - 1


def rects(cells, ox, oy, size, fill, extra=""):
    return "".join(
        f'<rect x="{ox + x * size}" y="{oy + y * size}" width="{size}" height="{size}" fill="{fill}"{extra}/>'
        for x, y in cells)


def main():
    cells, cols = pixels("TINKleBUD")
    logo_px = 12
    logo_w = len(LOGO[0]) * logo_px
    gap = 40
    text_w = cols * PX
    total = logo_w + gap + text_w
    ox = (W - total) // 2
    tx = ox + logo_w + gap
    ty = (H - 7 * PX) // 2 - 14
    ly = ty + 7 * PX - len(LOGO) * logo_px

    word = rects(cells, tx, ty, PX, INK)
    red = rects(cells, tx - 5, ty, PX, "#ff2e4d", ' opacity="0.85"')
    cyan = rects(cells, tx + 5, ty + 1, PX, "#2ee6ff", ' opacity="0.85"')

    logo = "".join(
        f'<rect x="{ox + x * logo_px}" y="{ly + y * logo_px}" width="{logo_px}" height="{logo_px}" '
        f'fill="{LOGO_COLORS[c]}"/>'
        for y, row in enumerate(LOGO) for x, c in enumerate(row) if c != ".")

    # glitch slices: horizontal bands of the word, shifted sideways
    slices = [(ty + 4 * PX + 4, 7, 16)]
    defs, glitch = [], []
    for i, (y, h, dx) in enumerate(slices):
        defs.append(f'<clipPath id="band{i}"><rect x="0" y="{y}" width="{W}" height="{h}"/></clipPath>')
        glitch.append(f'<rect x="{tx - 20}" y="{y}" width="{text_w + 40}" height="{h}" fill="{BG}"/>')
        glitch.append(f'<g clip-path="url(#band{i})" transform="translate({dx} 0)">{word}</g>')

    # a few stray pixels of noise, fixed positions
    noise = "".join(
        f'<rect x="{x}" y="{y}" width="{w}" height="3" fill="{c}" opacity="0.7"/>'
        for x, y, w, c in [(tx + text_w + 18, ty + 30, 26, "#2ee6ff"),
                           (tx - 60, ty + 4 * PX, 34, "#ff2e4d"),
                           (tx + 3 * PX * 6, ty + 7 * PX + 20, 40, "#2ee6ff")])

    tagline = ("offline profile &amp; remote-button editor for RetroTINK SD cards")
    tag_y = ty + 7 * PX + 62

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="TINKleBUD">
<defs>
<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#000" opacity="0.22"/></pattern>
<radialGradient id="vig" cx="50%" cy="50%" r="75%"><stop offset="60%" stop-color="#000" stop-opacity="0"/><stop offset="100%" stop-color="#000" stop-opacity="0.55"/></radialGradient>
{''.join(defs)}
</defs>
<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>
{logo}
<g>{red}{cyan}{word}</g>
{''.join(glitch)}
{noise}
<text x="{W // 2}" y="{tag_y}" text-anchor="middle" fill="#b9b9c2" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="22" letter-spacing="1">{tagline}</text>
<rect width="{W}" height="{H}" rx="14" fill="url(#scan)"/>
<rect width="{W}" height="{H}" rx="14" fill="url(#vig)"/>
</svg>
'''
    out = Path(__file__).resolve().parent.parent / "docs" / "banner.svg"
    out.write_text(svg, encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
