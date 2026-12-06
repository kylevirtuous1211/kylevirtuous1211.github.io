"""Draw an architecture figure as numbered columns, the style of the NCHC page's figure (Kyle's choice of 2026-12-04).

A figure is up to four columns on an 870 px grid, the width of a project page's column. Each column has a numbered
title over an olive rule, a picture, one plain line on what the step does, and, in the accent color, the design
decision Kyle made there. Text is DM Sans, the site's own font, at 12 px or more, so a figure shown at its own width on
a laptop reads at the size it was drawn. The figure is plain SVG text, built with the standard library only, so the
same module always writes the same bytes; `scripts/render-diagrams.mjs` turns it into the PNG the site shows.

    uv run --directory tools python -m sitetools.diagrams.schematic --list
"""

from __future__ import annotations

import importlib
import math
import re
import sys
from collections.abc import Iterable
from pathlib import Path
from xml.sax.saxutils import escape

from sitetools.diagrams import NAMES

INK = "#3b2a1e"
MUTED = "#58493d"
OLIVE = "#5b6b2e"
ACCENT = "#c4622d"
ACCENT_TEXT = "#a34c1e"
CARD = "#fff8ea"
TINT = "#f3e9d2"
PALE_OLIVE = "#e6e8d2"
HIGHLIGHT = "#e0a526"

SANS = "DM Sans"
LABEL = 12
CAPTION = 13
TITLE = 14
MIN_TEXT_SIZE = LABEL

WIDTH = 870
# A card thumbnail (a module's optional CARD_STEM) is 16:9 and shown about 285px wide on the homepage, so its text is
# drawn at least this large to read at the site's 12 px there.
CARD_WIDTH, CARD_HEIGHT = 480, 270
CARD_MIN_TEXT_SIZE = 20
MARGIN, COLUMN, GAP = 15, 186, 32
COLUMNS = [MARGIN + index * (COLUMN + GAP) for index in range(4)]

KEY_TEXT = "my design decisions"
PICTURE_SCALE = 2

TEXT_ELEMENT = re.compile(r"<text\b[^>]*>(.*?)</text>", re.S)
FONT_SIZE = re.compile(r'\bfont-size="([0-9.]+)"')
IMAGE_HREF = re.compile(r'<image\b[^>]*\bhref="([^"]+)"')
ENTITIES = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&apos;": "'"}


def label(x: float, y: float, content: str, size: float = LABEL, weight: int = 400, fill: str = INK,
          anchor: str = "start", style: str = "normal") -> str:
    italic = ' font-style="italic"' if style == "italic" else ""
    return (f'<text x="{x:g}" y="{y:g}" font-family="{SANS}" font-size="{size}" font-weight="{weight}"{italic} '
            f'fill="{fill}" text-anchor="{anchor}">{escape(content)}</text>')


def line(x1: float, y1: float, x2: float, y2: float, width: float = 1.25, color: str = INK, extra: str = "") -> str:
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" '
            f'stroke-width="{width}" {extra}/>')


def arrow(x1: float, y1: float, x2: float, y2: float, width: float = 1.5, color: str = INK, head: float = 7.0) -> str:
    angle = math.atan2(y2 - y1, x2 - x1)
    back_x, back_y = x2 - head * math.cos(angle), y2 - head * math.sin(angle)
    half = head * 0.45
    left = (back_x + half * math.sin(angle), back_y - half * math.cos(angle))
    right = (back_x - half * math.sin(angle), back_y + half * math.cos(angle))
    # The shaft stops inside the head, so its square end never shows past the point.
    end_x, end_y = x2 - (head - 1) * math.cos(angle), y2 - (head - 1) * math.sin(angle)
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{end_x:.1f}" y2="{end_y:.1f}" stroke="{color}" '
            f'stroke-width="{width}"/>'
            f'<path d="M{x2:.1f},{y2:.1f} L{left[0]:.1f},{left[1]:.1f} L{right[0]:.1f},{right[1]:.1f} Z" '
            f'fill="{color}"/>')


def frame(x: float, y: float, w: float, h: float, color: str = INK, width: float = 1.25, fill: str = "none") -> str:
    """A stroke drawn inside the box, so its outer edge is the picture's edge."""
    return (f'<rect x="{x + width / 2:g}" y="{y + width / 2:g}" width="{w - width:g}" height="{h - width:g}" '
            f'fill="{fill}" stroke="{color}" stroke-width="{width}"/>')


def heading(x: float, title_y: float, rule_y: float, number: int, title: str) -> str:
    """A column's number in an olive disc, its title, and the olive rule under them."""
    return (f'<circle cx="{x + 9}" cy="{title_y - 5}" r="9" fill="{OLIVE}"/>'
            + label(x + 9, title_y - 0.8, str(number), weight=700, fill=CARD, anchor="middle")
            + label(x + 25, title_y, title, size=TITLE, weight=700)
            + line(x, rule_y, x + COLUMN, rule_y, width=1.5, color=OLIVE))


def decision(x: float, y: float, content: str) -> str:
    return label(x, y, content, weight=500, fill=ACCENT_TEXT)


def key(x: float, y: float) -> str:
    """The accent square that says what the accent color marks."""
    return (f'<g id="key"><rect x="{x}" y="{y - 10}" width="10" height="10" fill="{ACCENT}"/>'
            + label(x + 16, y, KEY_TEXT) + "</g>")


def document(width: float, height: float, parts: Iterable[str]) -> str:
    """The whole figure on the card color: opaque, so it looks the same on any background."""
    body = [f'<rect width="{width:g}" height="{height:g}" fill="{CARD}"/>', *parts]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}px" height="{height:g}px" '
            f'viewBox="0 0 {width:g} {height:g}">\n' + "\n".join(body) + "\n</svg>\n")


def write(svg: str, dest_stem: Path) -> Path:
    """Write the figure's SVG with LF line endings on every OS."""
    path = dest_stem.with_suffix(".svg")
    path.write_bytes(svg.encode("utf-8"))
    return path


def texts(svg: str) -> list[str]:
    """Every text the figure draws, as a reader sees it."""
    contents = []
    for match in TEXT_ELEMENT.finditer(svg):
        content = match[1]
        for entity, character in ENTITIES.items():
            content = content.replace(entity, character)
        contents.append(content)
    return contents


def font_sizes(svg: str) -> list[float]:
    return [float(size) for size in FONT_SIZE.findall(svg)]


def image_hrefs(svg: str) -> list[str]:
    return IMAGE_HREF.findall(svg)


def outputs(module) -> list[tuple[Path, str]]:
    """Each figure a module draws: its stem and the SVG it writes there, the card thumbnail last if it has one."""
    drawn = [(module.DEST_STEM, module.build_svg())]
    if hasattr(module, "CARD_STEM"):
        drawn.append((module.CARD_STEM, module.build_card_svg()))
    return drawn


def render(module) -> list[Path]:
    """Write every figure `module` draws."""
    return [write(svg, stem) for stem, svg in outputs(module)]


def main(argv: list[str]) -> int:
    """Print each diagram module and the name of each figure it draws, for `scripts/render-diagrams.mjs`."""
    if argv != ["--list"]:
        print("usage: python -m sitetools.diagrams.schematic --list", file=sys.stderr)
        return 2
    for name in NAMES:
        for stem, _ in outputs(importlib.import_module(f"sitetools.diagrams.{name}")):
            print(name, stem.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
