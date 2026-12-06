"""The Butterfly hybrid detector as four numbered columns, traced from
kylevirtuous1211/Hackathon-Butterfly-Hybrid-Detection@888048c.

Every photo takes the same four steps in training (`DINO_train/`) and in the submission Codabench calls one photo at a
time, so one lane runs through all four columns. Training replaces the background with white
(`DINO_train/data_utils.py`); the repo holds two submission `model.py` files that differ only in that step:
`submission/submission_DINO_svm/model.py` has no background step, while `submission/model.py`, the one the README tells
teammates to zip and upload, has it. Which one went to Codabench is not in the code, so the figure says the background
turns white in training and says nothing of the submission's. The submission folder is named `submission_DINO_svm`, but
its `clf.pkl` holds a `CalibratedClassifierCV` over an `SGDClassifier` (read from the pickle's bytes, never loaded). The
wings are generic glyphs laid out like the challenge's photos, not a dataset photo. Accent marks Kyle's decisions: the
white background in training, a frozen DINOv2 chosen over BioCLIP, the CLS token joined with the patch mean, and the
classifiers compared at the operating point that counts; the last three are the page's hard parts.

    uv run --directory tools python -m sitetools.diagrams.butterfly
"""

from __future__ import annotations

import math
import sys

from sitetools.diagrams import OUTPUT_DIR
from sitetools.diagrams import schematic
from sitetools.diagrams.box import Box
from sitetools.diagrams.schematic import (
    ACCENT, CAPTION, CARD, COLUMN, COLUMNS, INK, MUTED, OLIVE, PALE_OLIVE, TINT, WIDTH,
    arrow, decision, document, frame, heading, key, label, line,
)

COMMIT = "888048c"
REPO = f"butterfly@{COMMIT}"
DEST_STEM = OUTPUT_DIR / "butterfly"
SUBMISSION = "submission/submission_DINO_svm"
DATA = "DINO_train/data_utils.py"
FEATURES = "DINO_train/model_utils.py"
TRAINING = "DINO_train/training.py"
EVALUATION = "DINO_train/evaluation.py"

LANE = "Each photo, in training and in the submission"

LANES: list[tuple[str, list[Box]]] = [
    (LANE, [
        Box(
            "Preprocess",
            "resized to a square",
            f"{REPO}:{DATA}#transforms.Lambda(transform_replace_background)",
            note="white background in training",
            evidence=(
                f"{REPO}:{DATA}#transforms.Resize((224, 224))",
                f"{REPO}:DINO_notebook/DINO_notebook.ipynb#Lambda()",
                f"{REPO}:{SUBMISSION}/model.py#transforms.Resize((224, 224))",
                f"{REPO}:submission/model.py#transforms.Lambda(transform_replace_background)",
            ),
        ),
        Box(
            "DINOv2, frozen",
            "turns the photo into tokens",
            f"{REPO}:{FEATURES}#def get_dino_model(dino_name='facebook/dinov2-base')",
            note="chosen over BioCLIP",
            evidence=(
                f"{REPO}:{FEATURES}#with torch.no_grad():",
                f"{REPO}:{FEATURES}#feats = model(img.to(device))[0]",
                f"{REPO}:{SUBMISSION}/model.py#self.dino_name = 'facebook/dinov2-base'",
                # open-clip-torch, the library BioCLIP loads through, is pinned beside the DINOv2 submission, whose
                # model.py never imports it: what is left of the BioCLIP attempt.
                f"{REPO}:{SUBMISSION}/requirements.txt#open-clip-torch",
            ),
        ),
        Box(
            "Embedding",
            "joins CLS to the patch mean",
            f"{REPO}:{FEATURES}#torch.cat([cls_token, patch_tokens.mean(dim=1)], dim=1)",
            note="global token and local detail",
            evidence=(
                f"{REPO}:{FEATURES}#cls_token = feats[:, 0]",
                f"{REPO}:{FEATURES}#patch_tokens = feats[:, 1:]",
                f"{REPO}:{SUBMISSION}/model.py#torch.cat([cls_token, patch_tokens.mean(dim=1)], dim=1)",
            ),
        ),
        Box(
            "Linear classifier",
            "a calibrated hybrid probability",
            f"{REPO}:{SUBMISSION}/model.py#self.clf.predict_proba(np_features)[0, 1]",
            note="compared at the operating point",
            evidence=(
                f"{REPO}:{SUBMISSION}/clf.pkl#CalibratedClassifierCV",
                f"{REPO}:{SUBMISSION}/clf.pkl#SGDClassifier",
                f'{REPO}:DINO_train/classifier.py#loss="log_loss"',
                f'{REPO}:{TRAINING}#configs = ["svm","sgd","knn"]',
                f"{REPO}:{TRAINING}#eval_scores = evaluate(scores, test_labels, reversed=False)",
                # The operating point: the first cut at which 95% of non-hybrids (class 0) are still called non-hybrid.
                f"{REPO}:{EVALUATION}#recall = recall_score(combined[:, 1], preds, pos_label=0)",
                f"{REPO}:{EVALUATION}#if recall >= 0.95",
            ),
        ),
    ]),
]

# Words drawn inside the pictures; every other text on the figure is the lane, a box, or the key.
PICTURE_WORDS = ["CLS", "mean"]

PHASE_Y = 18
TITLE_Y, RULE_Y = 52, 62
BAND_MID = 146
PIC_BOTTOM = 214
CAPTION_Y = PIC_BOTTOM + 22
TAG_Y = CAPTION_Y + 30
KEY_Y = TAG_Y + 28
HEIGHT = KEY_Y + 12

# The lane's name in DM Sans 500 at 13 px, measured in Chromium, where its rule begins.
LANE_TEXT_WIDTH = 273.6

GRAY_CARD = "#c9c3b6"
WHITE = "#ffffff"
PATCH = PALE_OLIVE


def between(left_column: int) -> str:
    """The main-path arrow from one column's picture to the next."""
    return arrow(COLUMNS[left_column] + COLUMN + 4, BAND_MID, COLUMNS[left_column + 1] - 4, BAND_MID, width=2)


def phase() -> str:
    """The lane's name, with a rule out to the end of the last column."""
    rule_y = PHASE_Y - 4.5
    start, end = COLUMNS[0], COLUMNS[-1] + COLUMN
    return ('<g id="phase">' + label(start, PHASE_Y, LANE, size=CAPTION, weight=500)
            + line(start + LANE_TEXT_WIDTH + 8, rule_y, end, rule_y, width=1, color=MUTED)
            + line(end - 0.5, rule_y, end - 0.5, rule_y + 6, width=1, color=MUTED) + "</g>")


# One side's two wings, detached and laid flat as in the challenge's photos, in units of half the picture's width.
FOREWING = ("M0.07,-0.10 C0.22,-0.34 0.62,-0.47 0.90,-0.41 C1.00,-0.38 0.99,-0.27 0.89,-0.21 "
            "C0.64,-0.07 0.30,-0.03 0.11,-0.05 C0.06,-0.06 0.05,-0.08 0.07,-0.10 Z")
FOREWING_PATCHES = ("M0.60,-0.33 C0.68,-0.39 0.80,-0.38 0.83,-0.32 C0.80,-0.26 0.69,-0.24 0.61,-0.27 Z "
                    "M0.42,-0.25 C0.48,-0.30 0.57,-0.29 0.58,-0.24 C0.55,-0.19 0.47,-0.18 0.42,-0.21 Z")
HINDWING = ("M0.11,0.05 C0.30,0.02 0.54,0.03 0.64,0.08 C0.70,0.13 0.68,0.24 0.60,0.33 "
            "C0.48,0.45 0.28,0.47 0.18,0.40 C0.09,0.33 0.07,0.16 0.11,0.05 Z")
HINDWING_RAYS = [((0.16, 0.10), (0.30, 0.40)), ((0.18, 0.08), (0.46, 0.38)), ((0.20, 0.07), (0.58, 0.27))]


def wings(cx: float, cy: float, scale_x: float, scale_y: float) -> str:
    """Four detached wings, forewings above and hindwings below, centered on (cx, cy)."""
    rays = "".join(f'<line x1="{start[0]}" y1="{start[1]}" x2="{end[0]}" y2="{end[1]}" stroke="{PATCH}" '
                   f'stroke-width="0.022" stroke-linecap="round"/>' for start, end in HINDWING_RAYS)
    side = (f'<path d="{FOREWING}" fill="{INK}"/><path d="{FOREWING_PATCHES}" fill="{PATCH}"/>'
            f'<path d="{HINDWING}" fill="{INK}"/>{rays}')
    return (f'<g transform="translate({cx:g},{cy:g}) scale({scale_x:g},{scale_y:g})">{side}</g>'
            f'<g transform="translate({cx:g},{cy:g}) scale({-scale_x:g},{scale_y:g})">{side}</g>')


PHOTO_W, PHOTO_H = 104, 70
SQUARE = 58
WING_SPAN = 0.46


def photo(x: float, y: float, w: float, h: float, background: str) -> str:
    """The photo at (x, y), its wings stretched as the photo is: a square photo is the resized one."""
    scale_x, scale_y = WING_SPAN * w, WING_SPAN * PHOTO_W * h / PHOTO_H
    return (f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{background}"/>'
            + wings(x + w / 2, y + h / 2, scale_x, scale_y))


def block_preprocess(box: Box) -> str:
    x0 = COLUMNS[0]
    square_x = x0 + COLUMN - SQUARE
    parts = [heading(x0, TITLE_Y, RULE_Y, 1, box.label),
             f'<g id="pic-photo">{photo(x0, BAND_MID - PHOTO_H / 2, PHOTO_W, PHOTO_H, GRAY_CARD)}'
             f'{frame(x0, BAND_MID - PHOTO_H / 2, PHOTO_W, PHOTO_H)}</g>',
             arrow(x0 + PHOTO_W + 4, BAND_MID, square_x - 4, BAND_MID),
             f'<g id="pic-white">{photo(square_x, BAND_MID - SQUARE / 2, SQUARE, SQUARE, WHITE)}'
             f'{frame(square_x, BAND_MID - SQUARE / 2, SQUARE, SQUARE)}</g>',
             label(x0, CAPTION_Y, box.detail, size=CAPTION),
             f'<g id="c:background">{decision(x0, TAG_Y, box.note)}</g>',
             f'<g id="e:1-2">{between(0)}</g>']
    return f'<g id="b:preprocess">{"".join(parts)}</g>'


def snowflake(cx: float, cy: float, radius: float, color: str) -> str:
    """Frozen weights, as papers mark them: six spokes, each with a pair of short branches."""
    caps = 'stroke-linecap="round"'
    parts = []
    for spoke in range(6):
        angle = math.radians(90 + spoke * 60)
        tip_x, tip_y = cx + radius * math.cos(angle), cy - radius * math.sin(angle)
        parts.append(line(cx, cy, tip_x, tip_y, width=1.8, color=color, extra=caps))
        fork_x, fork_y = cx + 0.58 * radius * math.cos(angle), cy - 0.58 * radius * math.sin(angle)
        for turn in (-1, 1):
            branch = angle + turn * math.radians(45)
            parts.append(line(fork_x, fork_y, fork_x + 0.34 * radius * math.cos(branch),
                              fork_y - 0.34 * radius * math.sin(branch), width=1.8, color=color, extra=caps))
    return f'<g id="icon-frozen">{"".join(parts)}</g>'


PATCH_GRID = 4


def patch_lines(x: float, y: float, size: float) -> str:
    """The photo cut into a grid of patches, the way a vision transformer reads it."""
    step = size / PATCH_GRID
    parts = []
    for index in range(1, PATCH_GRID):
        parts.append(line(x + index * step, y, x + index * step, y + size, width=0.9, color=MUTED))
        parts.append(line(x, y + index * step, x + size, y + index * step, width=0.9, color=MUTED))
    return "".join(parts)


def block_backbone(box: Box) -> str:
    x0 = COLUMNS[1]
    size = SQUARE
    top = BAND_MID - size / 2
    parts = [heading(x0, TITLE_Y, RULE_Y, 2, box.label),
             f'<g id="pic-patches">{photo(x0, top, size, size, WHITE)}{patch_lines(x0, top, size)}'
             f'{frame(x0, top, size, size)}</g>']
    left, right, wide, narrow = x0 + 84, x0 + COLUMN, 108, 54
    parts.append(arrow(x0 + size + 4, BAND_MID, left - 4, BAND_MID))
    points = [(left, BAND_MID - wide / 2), (right, BAND_MID - narrow / 2),
              (right, BAND_MID + narrow / 2), (left, BAND_MID + wide / 2)]
    path = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
    parts.append(f'<polygon id="n:dinov2" points="{path}" fill="{TINT}" stroke="{INK}" stroke-width="1.25"/>')
    parts.append(snowflake(left + (right - left) * 0.42, BAND_MID, 19, ACCENT))
    parts.append(label(x0, CAPTION_Y, box.detail, size=CAPTION))
    parts.append(f'<g id="c:backbone">{decision(x0, TAG_Y, box.note)}</g>')
    parts.append(f'<g id="e:2-3">{between(1)}</g>')
    return f'<g id="b:dinov2">{"".join(parts)}</g>'


def chip(x: float, y_mid: float, w: float, content: str, fill: str) -> str:
    return (f'<rect x="{x:g}" y="{y_mid - 11:g}" width="{w:g}" height="22" rx="5" fill="{fill}" stroke="{INK}" '
            f'stroke-width="1.25"/>' + label(x + w / 2, y_mid + 4, content, anchor="middle"))


CELL, CELL_PITCH = 10, 12
TOKEN_PAD, TOKEN_GAP = 6, 7


def block_embedding(box: Box) -> str:
    x0 = COLUMNS[2]
    grid_size = PATCH_GRID * CELL_PITCH - (CELL_PITCH - CELL)
    group_w = grid_size + 2 * TOKEN_PAD
    group_h = 22 + TOKEN_GAP + grid_size + 2 * TOKEN_PAD
    group_top = BAND_MID - group_h / 2
    cls_mid = group_top + TOKEN_PAD + 11
    grid_left = x0 + TOKEN_PAD
    grid_top = cls_mid + 11 + TOKEN_GAP
    grid_mid = grid_top + grid_size / 2
    cells = "".join(
        f'<rect x="{grid_left + column * CELL_PITCH}" y="{grid_top + row * CELL_PITCH:g}" width="{CELL}" '
        f'height="{CELL}" rx="1.5" fill="{PATCH}" stroke="{INK}" stroke-width="0.9"/>'
        for row in range(PATCH_GRID) for column in range(PATCH_GRID)
    )
    mean_x, mean_w = x0 + 84, 46
    bar_w = 20
    bar_x = x0 + COLUMN - bar_w
    bar_top, bar_split, bar_bottom = cls_mid - 18, (cls_mid + grid_mid) / 2, grid_mid + 18
    parts = [heading(x0, TITLE_Y, RULE_Y, 3, box.label),
             f'<rect id="pic-token-group" x="{x0}" y="{group_top:g}" width="{group_w}" height="{group_h:g}" rx="6" '
             f'fill="{TINT}"/>',
             f'<g id="pic-cls">{chip(grid_left, cls_mid, grid_size, "CLS", CARD)}</g>',
             f'<g id="pic-tokens">{cells}</g>',
             arrow(x0 + group_w + 4, grid_mid, mean_x - 4, grid_mid),
             f'<g id="pic-mean">{chip(mean_x, grid_mid, mean_w, "mean", PATCH)}</g>',
             arrow(x0 + group_w + 4, cls_mid, bar_x - 4, cls_mid),
             arrow(mean_x + mean_w + 4, grid_mid, bar_x - 4, grid_mid),
             f'<g id="pic-vector">'
             f'<rect x="{bar_x}" y="{bar_top:g}" width="{bar_w}" height="{bar_split - bar_top:g}" fill="{CARD}"/>'
             f'<rect x="{bar_x}" y="{bar_split:g}" width="{bar_w}" height="{bar_bottom - bar_split:g}" '
             f'fill="{PATCH}"/>'
             + line(bar_x, bar_split, bar_x + bar_w, bar_split, width=1.25)
             + frame(bar_x, bar_top, bar_w, bar_bottom - bar_top, width=1.25) + "</g>",
             label(x0, CAPTION_Y, box.detail, size=CAPTION),
             f'<g id="c:embedding">{decision(x0, TAG_Y, box.note)}</g>',
             f'<g id="e:3-4">{between(2)}</g>']
    return f'<g id="b:embedding">{"".join(parts)}</g>'


# Two classes in a cartoon of the embedding space, split by a straight line: hollow non-hybrids, filled hybrids.
NON_HYBRIDS = [(0.18, 0.62), (0.30, 0.80), (0.14, 0.86), (0.40, 0.66), (0.28, 0.46), (0.50, 0.86)]
HYBRIDS = [(0.62, 0.24), (0.80, 0.36), (0.74, 0.14), (0.86, 0.60), (0.58, 0.44)]


def scatter(x: float, y: float, size: float) -> str:
    dots = [f'<circle cx="{x + u * size:.1f}" cy="{y + v * size:.1f}" r="3" fill="{CARD}" stroke="{INK}" '
            f'stroke-width="1.2"/>' for u, v in NON_HYBRIDS]
    dots += [f'<circle cx="{x + u * size:.1f}" cy="{y + v * size:.1f}" r="3.2" fill="{INK}"/>' for u, v in HYBRIDS]
    boundary = line(x + 0.10 * size, y + 0.10 * size, x + 0.92 * size, y + 0.94 * size, width=1.5, color=OLIVE)
    return (f'<g id="pic-linear">{frame(x, y, size, size, color=MUTED, width=1, fill=CARD)}'
            f'{boundary}{"".join(dots)}</g>')


DIAL_RADIUS = 38
DIAL_BAND = 10
DIAL_READING = 0.72
OPERATING_POINT = 0.42


def dial(cx: float, cy: float) -> str:
    """The hybrid probability as a needle on a half dial, its operating point marked in the accent color."""
    radius = DIAL_RADIUS
    outer, inner = radius + DIAL_BAND / 2, radius - DIAL_BAND / 2

    def at(fraction: float, distance: float) -> tuple[float, float]:
        angle = math.pi * (1 - fraction)
        return cx + distance * math.cos(angle), cy - distance * math.sin(angle)

    track = (f'<path d="M{cx - radius:g},{cy:g} A{radius},{radius} 0 0 1 {cx + radius:g},{cy:g}" fill="none" '
             f'stroke="{PALE_OLIVE}" stroke-width="{DIAL_BAND}"/>'
             f'<path d="M{cx - outer:g},{cy:g} A{outer:g},{outer:g} 0 0 1 {cx + outer:g},{cy:g} '
             f'L{cx + inner:g},{cy:g} A{inner:g},{inner:g} 0 0 0 {cx - inner:g},{cy:g} Z" '
             f'fill="none" stroke="{INK}" stroke-width="1.25" stroke-linejoin="round"/>')
    mark = line(*at(OPERATING_POINT, radius - 9), *at(OPERATING_POINT, radius + 9), width=2.5, color=ACCENT,
                extra='stroke-linecap="round"')
    needle = (line(cx, cy, *at(DIAL_READING, radius - 10), width=2, extra='stroke-linecap="round"')
              + f'<circle cx="{cx:g}" cy="{cy:g}" r="3.5" fill="{INK}"/>')
    return f'<g id="pic-dial">{track}<g id="c:operating-point">{mark}</g>{needle}</g>'


def block_classifier(box: Box) -> str:
    x0 = COLUMNS[3]
    size = 70
    outer = DIAL_RADIUS + DIAL_BAND / 2
    dial_cx = x0 + COLUMN - outer - 1
    dial_cy = BAND_MID + 18
    dial_left = dial_cx - math.sqrt(outer ** 2 - (dial_cy - BAND_MID) ** 2)
    parts = [heading(x0, TITLE_Y, RULE_Y, 4, box.label),
             scatter(x0, BAND_MID - size / 2, size),
             arrow(x0 + size + 4, BAND_MID, dial_left - 4, BAND_MID),
             dial(dial_cx, dial_cy),
             label(x0, CAPTION_Y, box.detail, size=CAPTION),
             f'<g id="c:operating">{decision(x0, TAG_Y, box.note)}</g>']
    return f'<g id="b:classifier">{"".join(parts)}</g>'


def build_svg() -> str:
    (_, (preprocess, backbone, embedding, classifier)), = LANES
    blocks = [phase(), block_preprocess(preprocess), block_backbone(backbone), block_embedding(embedding),
              block_classifier(classifier), key(COLUMNS[0], KEY_Y)]
    return document(WIDTH, HEIGHT, blocks)


def main() -> None:
    for path in schematic.render(sys.modules[__name__]):
        print(path)


if __name__ == "__main__":
    main()
