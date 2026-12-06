"""The Meichu trajectory anomaly detector as four numbered columns, traced from
kylevirtuous1211/Meichu_Hackathon_Dementia_anomaly_pattern_analysis@d3d6640.

GPS fixes become steps the same way for the GeoLife trajectories the model learns from and for the phone GPS logs it
checks, so the first column draws both sources and one lane runs through all four columns. The model is the plain LSTM
autoencoder (`model/lstm.py`): every deploy script imports it and loads its
`checkpoints/lstm_deltas/checkpoint_epoch_23.pth`. The attention variant in `model/lstm_attn.py` was an experiment,
drawn as the crossed-out link. The threshold is a percentile of reconstruction error, drawn without a number: the
code's default is 99.9, but the two deploy scripts pass 90 and 50. The error histogram's long tail is the training
log's, whose standard deviation is hundreds of times its mean. The last column colors the trip like the code's
heatmaps, with the plasma map. Accent marks Kyle's decisions, the page's hard parts: steps instead of places, the plain
autoencoder, a percentile instead of mean + 3 SD, and one stretch for the caregiver to read.

    uv run --directory tools python -m sitetools.diagrams.meichu
"""

from __future__ import annotations

import math
import sys

from sitetools.diagrams import OUTPUT_DIR
from sitetools.diagrams import schematic
from sitetools.diagrams.box import Box
from sitetools.diagrams.schematic import (
    ACCENT, CARD, CAPTION, COLUMN, COLUMNS, INK, MUTED, PALE_OLIVE, TINT, WIDTH,
    arrow, decision, document, frame, heading, key, label, line,
)

COMMIT = "d3d6640"
REPO = f"meichu@{COMMIT}"
DEST_STEM = OUTPUT_DIR / "meichu"
GEOLIFE_PREP = "preprocess_data/preprocess_dataset.py"
PHONE_PREP = "preprocess_data/preprocess_phone_GPS.py"
MODEL = "model/lstm.py"
ATTENTION_MODEL = "model/lstm_attn.py"
TRAINING_LOG = "model/lstm.log"
THRESHOLD = "deploy/find_anomaly_threshold.py"
MEAN_PLUS_3SD = "deploy/anomaly_util.py"
HEATMAP = "deploy/anomaly_visualization.py"
EVENTS = "deploy/test_anomaly_with_percentile.py"

LANE = "From a GPS log to one flagged stretch"

LANES: list[tuple[str, list[Box]]] = [
    (LANE, [
        Box(
            "Step deltas",
            "GPS fixes become steps",
            f"{REPO}:{GEOLIFE_PREP}#delta_lat = points[i]['lat'] - points[i-1]['lat']",
            note="steps, not places",
            evidence=(
                f"{REPO}:{PHONE_PREP}#delta_lat = raw_data_points[i][0] - raw_data_points[i-1][0]",
                f"{REPO}:{HEATMAP}#as the absolute start point is not stored in the delta file.",
                f"{REPO}:{GEOLIFE_PREP}#RAW_DATA_PARENT_DIR = '../data/Geolife Trajectories 1.3/Data'",
                f"{REPO}:{GEOLIFE_PREP}#'Trajectory', '*.plt'",
                f"{REPO}:{PHONE_PREP}#parts = line.strip('[]').split(',')",
                f"{REPO}:{PHONE_PREP}#OUTPUT_PROCESSED_DIR = '../data/processed_testing_correct'",
                f"{REPO}:{EVENTS}#PROCESSED_DATA_DIR = os.path.join('../data', 'processed_testing_anomalous/')",
                f"{REPO}:{EVENTS}#PROCESSED_DATA_DIR = os.path.join('../data', 'processed_testing_correct')",
            ),
        ),
        Box(
            "LSTM autoencoder",
            "learns to rebuild ordinary trips",
            f"{REPO}:{MODEL}#class TrajectoryAutoencoder(nn.Module)",
            note="plain, not attention",
            evidence=(
                f"{REPO}:{MODEL}#loss = criterion(outputs, batch)",
                f"{REPO}:{MODEL}#PROCESSED_DATA_DIR = os.path.join('../data', 'processed_scaled_deltas')",
                f"{REPO}:{GEOLIFE_PREP}#PROCESSED_DATA_DIR = os.path.join('../data', 'processed_scaled_deltas')",
                f"{REPO}:{MODEL}#decoder_input = hidden[-1].unsqueeze(1).repeat(1, seq_len, 1)",
                f"{REPO}:{ATTENTION_MODEL}#A simple Bahdanau-style attention mechanism.",
                f"{REPO}:{HEATMAP}#from Dementia_Meichu.model.lstm import TrajectoryAutoencoder",
                f"{REPO}:{EVENTS}#from Dementia_Meichu.model.lstm import TrajectoryAutoencoder",
                f"{REPO}:{HEATMAP}#CHECKPOINT_DIR = '../checkpoints/lstm_deltas'",
                f"{REPO}:{HEATMAP}#checkpoint_epoch_23.pth",
            ),
        ),
        Box(
            "Reconstruction error",
            "badly rebuilt means unusual",
            f"{REPO}:{THRESHOLD}#errors = torch.mean((reconstructions - batch) ** 2, dim=[1, 2])",
            note="percentile, not mean + 3 SD",
            evidence=(
                f"{REPO}:{EVENTS}#is_anomaly = error.item() > threshold",
                f"{REPO}:{THRESHOLD}#threshold = np.percentile(all_errors, percentile)",
                f"{REPO}:{MEAN_PLUS_3SD}#threshold = np.mean(losses) + 3 * np.std(losses)",
                f"{REPO}:{TRAINING_LOG}#mean: 0.5189467668533325, std: 222.68325805664062",
                f"{REPO}:{HEATMAP}#find_anomaly_threshold(INPUT_DATA_DIR, percentile=50)",
                f"{REPO}:{EVENTS}#find_anomaly_threshold(PROCESSED_DATA_DIR, percentile=90)",
            ),
        ),
        Box(
            "Events and heatmap",
            "colors the trip by its error",
            f"{REPO}:{HEATMAP}#c=color_scores, cmap='plasma'",
            note="one stretch for the caregiver",
            evidence=(
                f"{REPO}:{HEATMAP}#point_scores[point_index] = max(point_scores[point_index], seq_error)",
                f"{REPO}:{EVENTS}#consecutive_threshold=10",
                f"{REPO}:{EVENTS}#if consecutive_anomalies == consecutive_threshold:",
            ),
        ),
    ]),
]

GEOLIFE, TRAINING, PHONE_LOG, DEPLOYED = "GeoLife", "training", "phone log", "deployed"
ATTENTION = "attention"
ERROR_AXIS = "error"
LESS, MORE = "less", "more"
# Words drawn inside the pictures; every other text on the figure is a box or the key.
PICTURE_WORDS = [GEOLIFE, TRAINING, PHONE_LOG, DEPLOYED, ATTENTION, ERROR_AXIS, LESS, MORE]

TITLE_Y, RULE_Y = 22, 32
BAND_MID = 116
PIC_BOTTOM = 196
CAPTION_Y = PIC_BOTTOM + 22
TAG_Y = CAPTION_Y + 30
KEY_Y = TAG_Y + 28
HEIGHT = KEY_Y + 12

# The plasma map, from low to high, which the code's heatmaps color each point with.
PLASMA = ["#0d0887", "#7e03a8", "#cc4778", "#f89540", "#f0f921"]


def plasma(level: float) -> str:
    position = min(max(level, 0.0), 1.0) * (len(PLASMA) - 1)
    index = min(int(position), len(PLASMA) - 2)
    fraction = position - index
    low, high = ([int(colour[offset:offset + 2], 16) for offset in (1, 3, 5)] for colour in PLASMA[index:index + 2])
    return "#" + "".join(f"{round(start + (end - start) * fraction):02x}" for start, end in zip(low, high))


def between(left_column: int) -> str:
    """The main-path arrow from one column's picture to the next."""
    return arrow(COLUMNS[left_column] + COLUMN + 4, BAND_MID, COLUMNS[left_column + 1] - 4, BAND_MID, width=2)


def polyline(points: list[tuple[float, float]], width: float = 1.25) -> str:
    path = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
    return (f'<polyline points="{path}" fill="none" stroke="{INK}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round"/>')


def dot(x: float, y: float, radius: float, fill: str) -> str:
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:g}" fill="{fill}"/>'


# One stretch of a walk as steps between fixes, in px from its first fix.
STEP_CHAIN = [(0, 0), (16, -12), (32, 2), (48, -10), (64, 4)]
FIX_RADIUS = 2.2


def step_chain(x: float, y: float, scale: float, dashed: bool = False) -> str:
    """The walk as arrows from fix to fix: what the model reads is the steps, never where the fixes are."""
    fixes = [(x + dx * scale, y + dy * scale) for dx, dy in STEP_CHAIN]
    radius = FIX_RADIUS * scale
    parts = []
    for (x1, y1), (x2, y2) in zip(fixes, fixes[1:]):
        length = math.hypot(x2 - x1, y2 - y1)
        pull = (radius + 1.5) / length
        start = (x1 + (x2 - x1) * pull, y1 + (y2 - y1) * pull)
        end = (x2 - (x2 - x1) * pull, y2 - (y2 - y1) * pull)
        if dashed:
            parts.append(line(*start, *end, width=1.25 * scale, extra='stroke-dasharray="3 2"'))
            continue
        parts.append(arrow(*start, *end, width=1.5 * scale, head=5.5 * scale))
    parts += [f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{radius:.1f}" fill="{CARD}" stroke="{MUTED}" '
              f'stroke-width="{1.1 * scale:.2f}"/>' for px, py in fixes]
    return "".join(parts)


SOURCE_W, SOURCE_H = 30, 26
SOURCE_SPREAD = 32
SOURCE_TEXT_X = 38
# Where the brace that joins the two sources begins, clear of the longest source word, and the radius of its curls.
BRACE_X, BRACE_RADIUS = 99, 5
# Where the step starts, and its scale, so its last fix stays inside the column, clear of the arrow to the next one.
CHAIN_X, CHAIN_SCALE = 124, 0.9


def map_tile(x: float, cy: float) -> str:
    """GeoLife's trajectories: fixes on a map."""
    top = cy - SOURCE_H / 2
    grid = "".join(line(x + offset, top, x + offset, top + SOURCE_H, width=0.75, color=PALE_OLIVE)
                   for offset in (10, 20))
    grid += "".join(line(x, top + offset, x + SOURCE_W, top + offset, width=0.75, color=PALE_OLIVE)
                    for offset in (9, 17))
    fixes = [(x + 5, top + 20), (x + 11, top + 14), (x + 18, top + 17), (x + 25, top + 7)]
    return (f'<g id="icon-geolife"><rect x="{x}" y="{top:g}" width="{SOURCE_W}" height="{SOURCE_H}" rx="3" '
            f'fill="{CARD}"/>' + grid + polyline(fixes, width=1.1) + "".join(dot(px, py, 1.7, INK) for px, py in fixes)
            + f'<rect x="{x + 0.7:g}" y="{top + 0.7:g}" width="{SOURCE_W - 1.4:g}" height="{SOURCE_H - 1.4:g}" rx="3" '
              f'fill="none" stroke="{INK}" stroke-width="1.4"/></g>')


def phone(cx: float, cy: float) -> str:
    """A phone with a location pin on its screen."""
    width, height = 18, 30
    left, top = cx - width / 2, cy - height / 2
    pin_y = cy - 2
    pin = (f'<path d="M{cx:.1f},{pin_y + 5.5:.1f} L{cx - 3.2:.1f},{pin_y - 0.6:.1f} '
           f'A3.6,3.6 0 1 1 {cx + 3.2:.1f},{pin_y - 0.6:.1f} Z" fill="{INK}"/>'
           + dot(cx, pin_y - 2.2, 1.3, CARD))
    button_y = top + height - 3.5
    return (f'<g id="icon-phone"><rect x="{left:g}" y="{top:g}" width="{width}" height="{height}" rx="3.5" '
            f'fill="{CARD}" stroke="{INK}" stroke-width="1.4"/>'
            + line(cx - 2.5, button_y, cx + 2.5, button_y, width=1.2, extra='stroke-linecap="round"')
            + pin + "</g>")


def merge(x0: float, source_y: float) -> str:
    """One source's line from its words into the step, as half of a brace."""
    toward = 1 if source_y < BAND_MID else -1
    start_x = x0 + BRACE_X
    bend_x, tip_x = start_x + BRACE_RADIUS, start_x + 2 * BRACE_RADIUS
    return (f'<path d="M{start_x},{source_y:g} Q{bend_x},{source_y:g} {bend_x},{source_y + toward * BRACE_RADIUS:g} '
            f'V{BAND_MID - toward * BRACE_RADIUS:g} Q{bend_x},{BAND_MID} {tip_x},{BAND_MID}" fill="none" '
            f'stroke="{INK}" stroke-width="1.25"/>')


def block_steps(box: Box) -> str:
    x0 = COLUMNS[0]
    parts = [heading(x0, TITLE_Y, RULE_Y, 1, box.label)]
    sources = [(map_tile(x0, BAND_MID - SOURCE_SPREAD), GEOLIFE, TRAINING, BAND_MID - SOURCE_SPREAD),
               (phone(x0 + SOURCE_W / 2, BAND_MID + SOURCE_SPREAD), PHONE_LOG, DEPLOYED, BAND_MID + SOURCE_SPREAD)]
    for icon, name, role, cy in sources:
        parts.append(icon)
        parts.append(label(x0 + SOURCE_TEXT_X, cy - 1, name))
        parts.append(label(x0 + SOURCE_TEXT_X, cy + 13, role, fill=MUTED))
        parts.append(merge(x0, cy + 2))
    brace_tip = x0 + BRACE_X + 2 * BRACE_RADIUS
    first_fix = x0 + CHAIN_X - FIX_RADIUS * CHAIN_SCALE
    parts.append(arrow(brace_tip - 1, BAND_MID, first_fix - 1.5, BAND_MID, width=1.25, head=5.5))
    parts.append(f'<g id="n:steps">{step_chain(x0 + CHAIN_X, BAND_MID, CHAIN_SCALE)}</g>')
    parts.append(label(x0, CAPTION_Y, box.detail, size=CAPTION))
    parts.append(f'<g id="c:steps">{decision(x0, TAG_Y, box.note)}</g>')
    parts.append(f'<g id="e:1-2">{between(0)}</g>')
    return f'<g id="b:steps">{"".join(parts)}</g>'


ENCODER_W, WIDE_HALF, NARROW_HALF = 70, 38, 13
CODE_W, CODE_HALF = 14, 15


def trapezoid(left: float, right: float, left_half: float, right_half: float, element_id: str) -> str:
    points = [(left, BAND_MID - left_half), (right, BAND_MID - right_half),
              (right, BAND_MID + right_half), (left, BAND_MID + left_half)]
    path = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
    return f'<polygon id="{element_id}" points="{path}" fill="{TINT}" stroke="{INK}" stroke-width="1.25"/>'


def cross(cx: float, cy: float, size: float, color: str) -> str:
    half = size / 2
    return (f'<path d="M{cx - half:.1f},{cy - half:.1f} l{size},{size} M{cx + half:.1f},{cy - half:.1f} '
            f'l{-size},{size}" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round"/>')


def block_model(box: Box) -> str:
    x0 = COLUMNS[1]
    parts = [heading(x0, TITLE_Y, RULE_Y, 2, box.label)]
    decoder_left = x0 + COLUMN - ENCODER_W
    code_x = x0 + (COLUMN - CODE_W) / 2
    parts.append(trapezoid(x0, x0 + ENCODER_W, WIDE_HALF, NARROW_HALF, "n:encoder"))
    parts.append(trapezoid(decoder_left, x0 + COLUMN, NARROW_HALF, WIDE_HALF, "n:decoder"))
    parts.append(f'<rect id="n:code" x="{code_x:g}" y="{BAND_MID - CODE_HALF:g}" width="{CODE_W}" '
                 f'height="{2 * CODE_HALF}" rx="3" fill="{PALE_OLIVE}" stroke="{INK}" stroke-width="1.25"/>')
    parts.append(arrow(x0 + ENCODER_W + 2, BAND_MID, code_x - 2, BAND_MID, width=1.25, head=5))
    parts.append(arrow(code_x + CODE_W + 2, BAND_MID, decoder_left - 2, BAND_MID, width=1.25, head=5))
    mini = 0.75
    chain_w = STEP_CHAIN[-1][0] * mini
    chain_y = BAND_MID + 4 * mini
    parts.append(f'<g id="trip-in">{step_chain(x0 + 8, chain_y, mini)}</g>')
    parts.append(f'<g id="trip-rebuilt">{step_chain(x0 + COLUMN - 8 - chain_w, chain_y, mini, dashed=True)}</g>')

    def top_edge(x: float) -> float:
        if x < x0 + COLUMN / 2:
            return BAND_MID - WIDE_HALF + (WIDE_HALF - NARROW_HALF) * (x - x0) / ENCODER_W
        return BAND_MID - WIDE_HALF + (WIDE_HALF - NARROW_HALF) * (x0 + COLUMN - x) / ENCODER_W

    start_x, end_x = x0 + 34, x0 + COLUMN - 34
    apex_y = 64
    control_y = 2 * apex_y - (top_edge(start_x) + top_edge(end_x)) / 2
    centre = x0 + COLUMN / 2
    parts.append(f'<g id="n:attention"><path d="M{start_x:.1f},{top_edge(start_x):.1f} '
                 f'Q{centre:.1f},{control_y:.1f} {end_x:.1f},{top_edge(end_x):.1f}" fill="none" stroke="{MUTED}" '
                 f'stroke-width="1.25" stroke-dasharray="4 3"/>'
                 + cross(centre, apex_y, 7, ACCENT)
                 + label(centre, apex_y - 9, ATTENTION, fill=MUTED, anchor="middle") + "</g>")
    parts.append(label(x0, CAPTION_Y, box.detail, size=CAPTION))
    parts.append(f'<g id="c:plain">{decision(x0, TAG_Y, box.note)}</g>')
    parts.append(f'<g id="e:2-3">{between(1)}</g>')
    return f'<g id="b:autoencoder">{"".join(parts)}</g>'


# How many windows land in each error bin, from small errors to large: a long tail to the right.
ERROR_BINS = [48, 72, 84, 68, 50, 35, 24, 17, 12, 9, 7, 5, 4, 3, 2]
BIN_W, BIN_GAP = 10, 2
THRESHOLD_BIN = 7
AXIS_Y = BAND_MID + 40


def block_error(box: Box) -> str:
    x0 = COLUMNS[2]
    parts = [heading(x0, TITLE_Y, RULE_Y, 3, box.label)]
    bars = []
    tail = len(ERROR_BINS) - 1 - THRESHOLD_BIN
    for index, count in enumerate(ERROR_BINS):
        left = x0 + index * (BIN_W + BIN_GAP)
        fill = plasma(0.75 + 0.25 * (index - THRESHOLD_BIN) / tail) if index >= THRESHOLD_BIN else TINT
        bars.append(f'<rect x="{left:g}" y="{AXIS_Y - count:g}" width="{BIN_W}" height="{count}" fill="{fill}" '
                    f'stroke="{INK}" stroke-width="0.75"/>')
    parts.append(f'<g id="n:errors">{"".join(bars)}</g>')
    parts.append(arrow(x0, AXIS_Y, x0 + COLUMN, AXIS_Y, width=1.25, head=6))
    parts.append(label(x0 + COLUMN, AXIS_Y + 16, ERROR_AXIS, anchor="end"))
    threshold_x = x0 + THRESHOLD_BIN * (BIN_W + BIN_GAP) - BIN_GAP / 2
    threshold = line(threshold_x, AXIS_Y, threshold_x, AXIS_Y - 92, width=2, color=ACCENT)
    parts.append(f'<g id="n:threshold">{threshold}</g>')
    parts.append(label(x0, CAPTION_Y, box.detail, size=CAPTION))
    parts.append(f'<g id="c:percentile">{decision(x0, TAG_Y, box.note)}</g>')
    parts.append(f'<g id="e:3-4">{between(2)}</g>')
    return f'<g id="b:error">{"".join(parts)}</g>'


MAP_H = 92
# The walk on the caregiver's map, in px from the map's top left: a few blocks, then it doubles back and forth.
WALK = [(10, 80), (40, 80), (40, 64), (70, 64), (70, 52), (118, 52), (118, 40), (88, 40), (88, 28), (140, 28),
        (140, 14), (178, 14)]
DOT_SPACING = 6.5
STRETCH = (0.4, 0.78)
STRETCH_LEVEL = 0.72


def along(points: list[tuple[float, float]], spacing: float) -> list[tuple[float, float]]:
    """Points every `spacing` px or so along the polyline, its ends included."""
    lengths = [math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(points, points[1:])]
    total = sum(lengths)
    count = round(total / spacing)
    samples = []
    for step in range(count + 1):
        distance = total * step / count
        segment = 0
        while segment < len(lengths) - 1 and distance > lengths[segment]:
            distance -= lengths[segment]
            segment += 1
        (x1, y1), (x2, y2) = points[segment], points[segment + 1]
        fraction = distance / lengths[segment]
        samples.append((x1 + (x2 - x1) * fraction, y1 + (y2 - y1) * fraction))
    return samples


def walk_level(fraction: float) -> float:
    """Each fix's worst window error as a plasma level: low along the walk, high where it doubles back."""
    start, end = STRETCH
    if start <= fraction <= end:
        return STRETCH_LEVEL + (1 - STRETCH_LEVEL) * math.sin(math.pi * (fraction - start) / (end - start))
    edge = min(abs(fraction - start), abs(fraction - end))
    return max(0.06, 0.5 - edge * 6)


# The width of "less" in DM Sans 400 at 12 px, measured in Chromium, where the key's swatches begin.
LESS_WIDTH = 21.5


def heat_key(x: float, y: float) -> str:
    swatch = 10
    left = x + LESS_WIDTH + 6
    cells = "".join(f'<rect x="{left + index * swatch:g}" y="{y - 9.5:g}" width="{swatch}" height="{swatch}" '
                    f'fill="{colour}"/>' for index, colour in enumerate(PLASMA))
    strip_w = len(PLASMA) * swatch
    outline = (f'<rect x="{left:g}" y="{y - 9.5:g}" width="{strip_w}" height="{swatch}" fill="none" '
               f'stroke="{INK}" stroke-width="0.75"/>')
    return f'<g id="key-heat">{label(x, y, LESS)}{cells}{outline}{label(left + strip_w + 6, y, MORE)}</g>'


def block_events(box: Box) -> str:
    x0 = COLUMNS[3]
    parts = [heading(x0, TITLE_Y, RULE_Y, 4, box.label)]
    top = BAND_MID - MAP_H / 2
    grid = "".join(line(x0 + offset, top, x0 + offset, top + MAP_H, width=0.75, color=PALE_OLIVE)
                   for offset in range(31, COLUMN, 31))
    grid += "".join(line(x0, top + offset, x0 + COLUMN, top + offset, width=0.75, color=PALE_OLIVE)
                    for offset in range(23, MAP_H, 23))
    fixes = along([(x0 + px, top + py) for px, py in WALK], DOT_SPACING)
    levels = [walk_level(index / (len(fixes) - 1)) for index in range(len(fixes))]
    stretch = [fix for fix, level in zip(fixes, levels) if level >= STRETCH_LEVEL]
    pad = 6
    stretch_left = min(px for px, _ in stretch) - pad
    stretch_top = min(py for _, py in stretch) - pad
    stretch_w = max(px for px, _ in stretch) + pad - stretch_left
    stretch_h = max(py for _, py in stretch) + pad - stretch_top
    parts.append(f'<rect x="{x0}" y="{top:g}" width="{COLUMN}" height="{MAP_H}" fill="{CARD}"/>' + grid)
    # Under the walk, so where its edge meets a fix outside the stretch, the fix stays whole.
    parts.append(f'<rect id="n:stretch" x="{stretch_left:.1f}" y="{stretch_top:.1f}" width="{stretch_w:.1f}" '
                 f'height="{stretch_h:.1f}" rx="8" fill="none" stroke="{ACCENT}" stroke-width="1.5"/>')
    walk = "".join(dot(px, py, 2.4, plasma(level)) for (px, py), level in zip(fixes, levels))
    parts.append(f'<g id="n:walk">{walk}</g>')
    parts.append(frame(x0, top, COLUMN, MAP_H, width=1.25))
    parts.append(heat_key(x0, top + MAP_H + 19))
    parts.append(label(x0, CAPTION_Y, box.detail, size=CAPTION))
    parts.append(f'<g id="c:stretch">{decision(x0, TAG_Y, box.note)}</g>')
    return f'<g id="b:events">{"".join(parts)}</g>'


def build_svg() -> str:
    ((_, (steps, model, error, events)),) = LANES
    blocks = [block_steps(steps), block_model(model), block_error(error), block_events(events), key(COLUMNS[0], KEY_Y)]
    return document(WIDTH, HEIGHT, blocks)


def main() -> None:
    for path in schematic.render(sys.modules[__name__]):
        print(path)


if __name__ == "__main__":
    main()
