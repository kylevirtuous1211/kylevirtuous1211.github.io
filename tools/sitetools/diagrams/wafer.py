"""The DALABx wafer defect pre-label loop as four numbered columns, redrawn from my internship's reports.

The internship repo and its reports stay private. No wafer code is published, and the figure is based on the reports,
not on the code, so this module holds only what the figure draws: each box's label, detail, and note. The sources that
tie every box to the report prose live in a private evidence file outside this repo, which `verify_sources` reads with
`--evidence <file>` and checks against a clone of the internship repo made in a scratch folder; without that file it
skips this figure and says why. No drawn word names the client, a data folder, or an image, and every drawn word is
English (`tests/test_diagrams.py` checks both).

A new batch goes through two detectors, Weighted Boxes Fusion merges their boxes into pre-labels, the client corrects
them in X-AnyLabeling, and the corrected batch joins the dataset, which retrains both detectors. Every wafer is a
generic vector disc with a faint die grid; no real wafer appears. Accent marks Kyle's decisions, the page's hard parts:
recall first, because people review the output, and the pre-label and correction loop. The card thumbnail tells the
same loop with the same glyphs: a wafer, the two detectors, the fused box, and the accent arrow back.

    uv run --directory tools python -m sitetools.diagrams.wafer
"""

from __future__ import annotations

import math
import sys

from sitetools.diagrams import OUTPUT_DIR
from sitetools.diagrams import schematic
from sitetools.diagrams.box import Box
from sitetools.diagrams.schematic import (
    ACCENT, CAPTION, CARD, CARD_HEIGHT, CARD_MIN_TEXT_SIZE, CARD_WIDTH, COLUMN, COLUMNS, HIGHLIGHT, INK, MUTED, OLIVE,
    PALE_OLIVE, TINT, WIDTH, arrow, decision, document, heading, key, label, line,
)

DEST_STEM = OUTPUT_DIR / "wafer"
CARD_STEM = OUTPUT_DIR / "wafer-card"
# Every box's source and evidence come from the private evidence file (see the module docstring).
PRIVATE_EVIDENCE = True

LOOP = "Pre-label loop"

LANES: list[tuple[str, list[Box]]] = [
    (LOOP, [
        Box("YOLO + RT-DETR", "each finds defect boxes"),
        Box("Weighted Boxes Fusion", "merges both models' boxes", note="recall first"),
        Box("X-AnyLabeling", "the client fixes the pre-labels"),
        Box("Dataset", "the corrected batch joins it", note="build the loop"),
    ]),
]

NEW_BATCH = "new batch"
PRE_LABEL = "pre-label"
RETRAIN = "both models retrain"
YOLO, RT_DETR = "YOLO", "RT-DETR"
# Words drawn inside the pictures; every other text on the figure is a box or the key.
PICTURE_WORDS = [NEW_BATCH, YOLO, RT_DETR, PRE_LABEL, RETRAIN]

HEIGHT = 278
TITLE_Y, RULE_Y = 29, 39
PIC_Y, PIC_H = 49, 140
BAND_MID = PIC_Y + PIC_H / 2
LANE_Y = 212
CAPTION_Y = 236
TAG_Y = 265
SPLIT = 28

GRID = "#c9cfa6"
YOLO_HUE, DETR_HUE = OLIVE, HIGHLIGHT


def box(x: float, y: float, w: float, h: float, color: str = INK, width: float = 1.5, opacity: float = 1.0,
        fill: str = "none", dashed: bool = False) -> str:
    """A bounding box as a detector draws one: its stroke centred on the box's edge."""
    faded = f' stroke-opacity="{opacity}"' if opacity < 1 else ""
    dashes = ' stroke-dasharray="3 2.2"' if dashed else ""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:g}" height="{h:g}" fill="{fill}" stroke="{color}" '
            f'stroke-width="{width}"{faded}{dashes}/>')


def wafer_outline(cx: float, cy: float, radius: float) -> str:
    """A disc with a flat at the bottom, the way wafers are drawn."""
    turn = math.radians(24)
    left_x, right_x = cx - radius * math.sin(turn), cx + radius * math.sin(turn)
    flat_y = cy + radius * math.cos(turn)
    return f"M{left_x:.2f},{flat_y:.2f} A{radius},{radius} 0 1 1 {right_x:.2f},{flat_y:.2f} Z"


def wafer(defs: list[str], ident: str, cx: float, cy: float, radius: float, pitch: float = 8.0,
          grid_width: float = 0.75, edge_width: float = 1.25) -> str:
    """A generic wafer: the disc and its die grid, clipped to the disc."""
    outline = wafer_outline(cx, cy, radius)
    defs.append(f'<clipPath id="clip-{ident}"><path d="{outline}"/></clipPath>')
    grid = []
    steps = int(radius // pitch) + 1
    for step in range(-steps, steps + 1):
        offset = step * pitch
        grid.append(line(cx + offset, cy - radius, cx + offset, cy + radius, width=grid_width, color=GRID))
        grid.append(line(cx - radius, cy + offset, cx + radius, cy + offset, width=grid_width, color=GRID))
    return (f'<g id="{ident}"><path d="{outline}" fill="{PALE_OLIVE}"/>'
            f'<g clip-path="url(#clip-{ident})">{"".join(grid)}</g>'
            f'<path d="{outline}" fill="none" stroke="{INK}" stroke-width="{edge_width}"/></g>')


def speck(cx: float, cy: float, radius: float = 2.6) -> str:
    """A defect."""
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius}" fill="{INK}"/>'


def detector(x: float, cy: float, name: str, color: str, length: float = 66, wide: float = 40, narrow: float = 28,
             size: float = schematic.LABEL, weight: int = 500, stroke: float = 1.75, baseline: float = 4.2) -> str:
    """A detection model as a funnel, outlined in the hue its boxes are drawn in."""
    points = [(x, cy - wide / 2), (x + length, cy - narrow / 2), (x + length, cy + narrow / 2), (x, cy + wide / 2)]
    path = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
    return (f'<polygon points="{path}" fill="{TINT}" stroke="{color}" stroke-width="{stroke}"/>'
            + label(x + length / 2 - 1, cy + baseline, name, size=size, weight=weight, anchor="middle"))


def loop_back(start_x: float, start_y: float, end_x: float, end_y: float, lane_y: float, width: float = 1.75,
              head: float = 7, bend: float = 10) -> str:
    """The accent path down from `start`, along `lane_y`, and up into `end`, with its head at `end`."""
    return (f'<path d="M{start_x:.1f},{start_y:.1f} V{lane_y - bend} '
            f'Q{start_x:.1f},{lane_y} {start_x - bend:.1f},{lane_y} H{end_x + bend:.1f} '
            f'Q{end_x:.1f},{lane_y} {end_x:.1f},{lane_y - bend} V{end_y + head - 1:.1f}" '
            f'fill="none" stroke="{ACCENT}" stroke-width="{width}"/>'
            f'<path d="M{end_x:.1f},{end_y:.1f} l{-head * 0.45:.2f},{head} h{head * 0.9:.2f} Z" fill="{ACCENT}"/>')


DETECTOR_X, DETECTOR_LENGTH = 96, 66
YOLO_BOX_X, DETR_BOX_X, BOX_SIZE = 4, 18, 54
GROUP_LEFT, GROUP_RIGHT = 88, 170
GROUP_HALF = 54


def block_detectors(defs: list[str], column: Box) -> str:
    x0 = COLUMNS[0]
    parts = [heading(x0, TITLE_Y, RULE_Y, 1, column.label)]
    disc_x, radius = x0 + 34, 32
    parts.append(wafer(defs, "wafer-input", disc_x, BAND_MID, radius))
    parts.append(label(disc_x, BAND_MID + radius + 22, NEW_BATCH, anchor="middle"))
    stem_x = x0 + 80
    top, bottom = BAND_MID - SPLIT, BAND_MID + SPLIT
    parts.append(line(disc_x + radius + 4, BAND_MID, stem_x, BAND_MID, width=1.5))
    parts.append(line(stem_x, top, stem_x, bottom, width=1.5))
    parts.append(f'<circle cx="{stem_x}" cy="{BAND_MID}" r="2.5" fill="{INK}"/>')
    detector_left = x0 + DETECTOR_X
    parts.append(arrow(stem_x - 0.75, top, detector_left - 3, top))
    parts.append(arrow(stem_x - 0.75, bottom, detector_left - 3, bottom))
    group_top, group_bottom = BAND_MID - GROUP_HALF, BAND_MID + GROUP_HALF
    parts.append(f'<rect id="g:detectors" x="{x0 + GROUP_LEFT}" y="{group_top}" width="{GROUP_RIGHT - GROUP_LEFT}" '
                 f'height="{group_bottom - group_top}" rx="8" fill="none" stroke="{MUTED}" stroke-width="1"/>')
    parts.append(f'<g id="n:yolo">{detector(detector_left, top, YOLO, YOLO_HUE)}</g>')
    parts.append(f'<g id="n:rtdetr">{detector(detector_left, bottom, RT_DETR, DETR_HUE)}</g>')
    parts.append(label(x0, CAPTION_Y, column.detail, size=CAPTION))
    start = detector_left + DETECTOR_LENGTH + 3
    yolo_end, detr_end = COLUMNS[1] + YOLO_BOX_X - 4, COLUMNS[1] + DETR_BOX_X - 4
    parts.append(f'<g id="e:1-2">{arrow(start, top, yolo_end, top, width=2, color=YOLO_HUE)}'
                 f'{arrow(start, bottom, detr_end, bottom, width=2, color=DETR_HUE)}</g>')
    return f'<g id="b:detectors">{"".join(parts)}</g>'


def block_fusion(column: Box) -> str:
    x0 = COLUMNS[1]
    parts = [heading(x0, TITLE_Y, RULE_Y, 2, column.label)]
    size = BOX_SIZE
    yolo_x, yolo_y = x0 + YOLO_BOX_X, BAND_MID - SPLIT - size / 3
    detr_x, detr_y = x0 + DETR_BOX_X, BAND_MID + SPLIT - 2 * size / 3
    parts.append(box(yolo_x, yolo_y, size, size, color=YOLO_HUE, width=2))
    parts.append(box(detr_x, detr_y, size, size, color=DETR_HUE, width=2))
    parts.append(speck((detr_x + yolo_x + size) / 2, (detr_y + yolo_y + size) / 2))
    merged_x = x0 + COLUMN - size
    parts.append(arrow(detr_x + size + 6, BAND_MID, merged_x - 6, BAND_MID))
    merged_y = BAND_MID - size / 2
    parts.append(box(merged_x, merged_y, size, size, color=INK, width=2))
    parts.append(speck(merged_x + size / 2, BAND_MID))
    parts.append(label(merged_x + size / 2, merged_y + size + 18, PRE_LABEL, anchor="middle"))
    parts.append(label(x0, CAPTION_Y, column.detail, size=CAPTION))
    parts.append(f'<g id="c:recall">{decision(x0, TAG_Y, column.note)}</g>')
    parts.append(f'<g id="e:2-3">{arrow(x0 + COLUMN + 5, BAND_MID, COLUMNS[2] - 5, BAND_MID, width=2)}</g>')
    return f'<g id="b:fusion">{"".join(parts)}</g>'


def cursor(x: float, y: float) -> str:
    """A mouse pointer whose tip is at (x, y)."""
    path = f"M{x:.1f},{y:.1f} l0,15 l3.8,-3.6 l2.6,5.8 l2.6,-1.2 l-2.6,-5.6 l5.2,-0.4 Z"
    return f'<path d="{path}" fill="{CARD}" stroke="{INK}" stroke-width="1.1" stroke-linejoin="round"/>'


def person(cx: float, top: float) -> str:
    return (f'<g id="icon-client"><circle cx="{cx}" cy="{top + 8}" r="7.5" fill="{PALE_OLIVE}" stroke="{INK}" '
            f'stroke-width="1.5"/>'
            f'<path d="M{cx - 13},{top + 38} v-6 a9,9 0 0 1 9,-9 h8 a9,9 0 0 1 9,9 v6 Z" fill="{PALE_OLIVE}" '
            f'stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/></g>')


def block_labeling(defs: list[str], column: Box) -> str:
    x0 = COLUMNS[2]
    parts = [heading(x0, TITLE_Y, RULE_Y, 3, column.label)]
    window_top, window_h, bar = PIC_Y + 1, PIC_H - 2, 16
    window_bottom = window_top + window_h
    parts.append(f'<rect id="n:tool" x="{x0 + 0.75}" y="{window_top + 0.75}" width="{COLUMN - 1.5}" '
                 f'height="{window_h - 1.5}" rx="6" fill="{CARD}" stroke="{INK}" stroke-width="1.5"/>')
    parts.append(f'<path d="M{x0 + 0.75},{window_top + bar} H{x0 + COLUMN - 0.75}" stroke="{INK}" '
                 f'stroke-width="1.25"/>')
    for index in range(3):
        parts.append(f'<circle cx="{x0 + 10 + index * 9}" cy="{window_top + bar / 2 + 0.5}" r="2.4" '
                     f'fill="{MUTED}"/>')
    disc_x, disc_y, radius = x0 + 82, window_top + bar + (window_h - bar) / 2, 50
    parts.append(wafer(defs, "wafer-label", disc_x, disc_y, radius))
    parts.append(speck(disc_x - 20, disc_y - 18))
    parts.append(box(disc_x - 29, disc_y - 27, 18, 18))
    parts.append(speck(disc_x + 17, disc_y + 10))
    fixed_x, fixed_y = disc_x + 7, disc_y + 1
    parts.append(f'<g id="c:before">{box(fixed_x - 12, fixed_y - 11, 20, 18, opacity=0.55, dashed=True)}</g>')
    parts.append(box(fixed_x, fixed_y, 20, 18, width=2))
    parts.append(cursor(fixed_x + 18, fixed_y + 16))
    parts.append(person(x0 + COLUMN - 28, window_bottom - 46))
    parts.append(label(x0, CAPTION_Y, column.detail, size=CAPTION))
    tail = x0 + COLUMN + 5
    parts.append(f'<g id="e:3-4">{arrow(tail, BAND_MID, COLUMNS[3] - 5, BAND_MID, width=2)}</g>')
    return f'<g id="b:labeling">{"".join(parts)}</g>'


def block_dataset(defs: list[str], column: Box) -> str:
    x0 = COLUMNS[3]
    parts = [heading(x0, TITLE_Y, RULE_Y, 4, column.label)]
    card_w, card_h, offset = 92, 70, 8
    front_x, front_y = x0, BAND_MID - card_h / 2 + offset
    for depth in (2, 1):
        parts.append(f'<rect x="{front_x + depth * offset}" y="{front_y - depth * offset}" width="{card_w}" '
                     f'height="{card_h}" rx="4" fill="{CARD}" stroke="{MUTED}" stroke-width="1"/>')
    parts.append(f'<rect id="n:batch" x="{front_x}" y="{front_y}" width="{card_w}" height="{card_h}" rx="4" '
                 f'fill="{CARD}" stroke="{INK}" stroke-width="1.5"/>')
    disc_x, disc_y, radius = front_x + card_w / 2, front_y + card_h / 2, 27
    parts.append(wafer(defs, "wafer-batch", disc_x, disc_y, radius, pitch=6.5))
    for left, top, w, h in ((disc_x - 16, disc_y - 15, 11, 11), (disc_x + 4, disc_y + 1, 12, 11)):
        parts.append(box(left, top, w, h, width=1.25))
        parts.append(f'<circle cx="{left + w / 2:.1f}" cy="{top + h / 2:.1f}" r="1.9" fill="{INK}"/>')
    parts.append(label(x0, CAPTION_Y, column.detail, size=CAPTION))
    loop_start_x, loop_start_y = front_x + card_w / 2, front_y + card_h + 4
    loop_end_x = COLUMNS[0] + (GROUP_LEFT + GROUP_RIGHT) / 2
    loop_end_y = BAND_MID + GROUP_HALF + 3
    parts.append(f'<g id="c:loop">{loop_back(loop_start_x, loop_start_y, loop_end_x, loop_end_y, LANE_Y)}'
                 + label((loop_start_x + loop_end_x) / 2, LANE_Y - 9, RETRAIN, anchor="middle")
                 + decision(x0, TAG_Y, column.note) + "</g>")
    return f'<g id="b:dataset">{"".join(parts)}</g>'


def build_svg() -> str:
    defs: list[str] = []
    [(_, (detectors, fusion, labeling, dataset))] = LANES
    blocks = [block_detectors(defs, detectors), block_fusion(fusion), block_labeling(defs, labeling),
              block_dataset(defs, dataset), key(COLUMNS[0], TAG_Y)]
    return document(WIDTH, HEIGHT, [f'<defs>{"".join(defs)}</defs>', *blocks])


# The card thumbnail: the homepage shows it about 285px wide, so every stroke is drawn heavier than on the page's
# figure. Its bottom-left corner stays empty, where the card's round emoji badge sits.
CARD_MID = 112
CARD_SPLIT = 46
CARD_LOOP_Y = 236


def build_card_svg() -> str:
    defs: list[str] = []
    size = CARD_MIN_TEXT_SIZE
    parts: list[str] = []
    disc_x, radius = 78, 56
    parts.append(wafer(defs, "card-wafer", disc_x, CARD_MID, radius, pitch=12, grid_width=1.25, edge_width=2.5))
    parts += [speck(disc_x + dx, CARD_MID + dy, radius=4.5) for dx, dy in ((-20, -18), (17, 15))]
    stem_x = disc_x + radius + 22
    top, bottom = CARD_MID - CARD_SPLIT, CARD_MID + CARD_SPLIT
    parts.append(line(disc_x + radius + 6, CARD_MID, stem_x, CARD_MID, width=2.5))
    parts.append(line(stem_x, top, stem_x, bottom, width=2.5))
    parts.append(f'<circle cx="{stem_x}" cy="{CARD_MID}" r="4" fill="{INK}"/>')
    detector_left, length = stem_x + 24, 112
    parts.append(arrow(stem_x - 1.25, top, detector_left - 4, top, width=2.5, head=11))
    parts.append(arrow(stem_x - 1.25, bottom, detector_left - 4, bottom, width=2.5, head=11))
    group_left, group_right, group_half = detector_left - 12, detector_left + length + 12, CARD_SPLIT + 36
    parts.append(f'<rect id="g:card-detectors" x="{group_left}" y="{CARD_MID - group_half}" '
                 f'width="{group_right - group_left}" height="{2 * group_half}" rx="12" fill="none" stroke="{MUTED}" '
                 f'stroke-width="1.75"/>')
    for name, hue, mid in ((YOLO, YOLO_HUE, top), (RT_DETR, DETR_HUE, bottom)):
        parts.append(detector(detector_left, mid, name, hue, length=length, wide=62, narrow=44, size=size, weight=400,
                              stroke=3, baseline=7))
    merged = 74
    merged_x, merged_y = CARD_WIDTH - 22 - merged, CARD_MID - merged / 2
    for hue, mid in ((YOLO_HUE, top), (DETR_HUE, bottom)):
        parts.append(arrow(group_right + 6, mid, merged_x - 6, CARD_MID + (mid - CARD_MID) * 0.3, width=3, color=hue,
                           head=12))
    parts.append(box(merged_x, merged_y, merged, merged, width=3.5))
    parts.append(speck(merged_x + merged / 2, CARD_MID, radius=5))
    loop_end_x = (group_left + group_right) / 2
    parts.append(loop_back(merged_x + merged / 2, merged_y + merged + 6, loop_end_x, CARD_MID + group_half + 5,
                           CARD_LOOP_Y, width=3.25, head=13, bend=16))
    return document(CARD_WIDTH, CARD_HEIGHT, [f'<defs>{"".join(defs)}</defs>', *parts])


def main() -> None:
    for path in schematic.render(sys.modules[__name__]):
        print(path)


if __name__ == "__main__":
    main()
