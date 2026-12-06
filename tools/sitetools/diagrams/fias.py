"""The FIAS fitness feedback system as four numbered columns, traced from
kylevirtuous1211/FIAS-A-Framework-for-Explainable-Skeleton-based-Action-Recognition-to-Empower-LLM-Fitness-Coaches@7d63142
and the mmaction2 fork that commit pins as its `mmaction2` submodule, kylevirtuous1211/mmaction2@5064d34.

Two repos, so two keys: `fias` for the FIAS repo and `mmaction` for the fork, which holds the training config. Both
phases follow `inference/demo_combined.py`, the Streamlit demo the Dockerfile runs. Its webcam branch only recognizes:
RTMPose finds the joints and ST-GCN++ labels the exercise and form, or idle. Grad-CAM and the LLM coach run afterwards,
on the saved recording, when the user presses Run Full Analysis. One push-up runs through every column, and the
Grad-CAM picture is the push-up frame of the team's report, which shows Kyle. The coach's reply is the report's own
example, shortened. Accent marks Kyle's decisions, the page's hard parts: both camera sides in one training set, an
idle class, explaining afterward, and turning the joint map into words.

    uv run --directory tools python -m sitetools.diagrams.fias
"""

from __future__ import annotations

import math
import sys

from sitetools.diagrams import OUTPUT_DIR
from sitetools.diagrams import schematic
from sitetools.diagrams.box import Box
from sitetools.diagrams.schematic import (
    ACCENT, ACCENT_TEXT, CAPTION, CARD, COLUMN, COLUMNS, INK, MUTED, OLIVE, PALE_OLIVE, TINT, WIDTH,
    arrow, decision, document, frame, heading, key, label, line,
)

COMMIT = "7d63142"
FORK_COMMIT = "5064d34"
REPO = f"fias@{COMMIT}"
FORK = f"mmaction@{FORK_COMMIT}"
DEST_STEM = OUTPUT_DIR / "fias"
DEMO = "inference/demo_combined.py"
CONFIG = "configs/skeleton/custom_stgcnpp/stgcnpp_8xb16-joint-u100-80e_OurDataset-xsub-keypoint-2d.py"
PICKLE_BUILDER = "preprocess/pickle_annotation_generation/customized_annotation_example/json2pkl_2D_with_idle.py"
GRADCAM = "inference/module/inference_new_gradcam.py"
PROMPT = "inference/module/generate_prompt.py"
LLM = "inference/module/llm.py"

LIVE = "Live, from the webcam"
AFTER = "After a set, on the saved recording"

LANES: list[tuple[str, list[Box]]] = [
    (LIVE, [
        Box(
            "RTMPose",
            "finds the joints in each frame",
            f"{REPO}:{DEMO}#rtmpose/coco/rtmpose-l_8xb256-420e_aic-coco-256x192.py",
            evidence=(f"{REPO}:{DEMO}#keypoints = np.zeros((17, 2), dtype=np.float32)",),
        ),
        Box(
            "ST-GCN++",
            "labels exercise and form",
            f"{REPO}:{DEMO}#action_result = inference_recognizer(self.action_model, anno)",
            note="both camera sides",
            evidence=(
                f"{REPO}:{PICKLE_BUILDER}#default='../data/json/json_all_view_plus_idle'",
                f"{FORK}:{CONFIG}#data/pickle/rtmpose_2D_front.pkl'",
                f"{FORK}:{CONFIG}#data/pickle/rtmpose_2D_back.pkl'",
                f"{REPO}:{PICKLE_BUILDER}#if path_parts[0] == 'idle':",
                f'{REPO}:{DEMO}#"idle": 0, "lunge_correct": 1, "lunge_knee_pass_toe": 2, "lunge_too_high": 3,',
                f'{REPO}:{DEMO}#self.latest_action = "Idle"',
            ),
        ),
    ]),
    (AFTER, [
        Box(
            "Grad-CAM",
            "joints the model relied on",
            f"{REPO}:{GRADCAM}#weights = torch.mean(grads, dim=(2, 3), keepdim=True)",
            note="explain afterward",
            evidence=(
                f"{REPO}:{DEMO}#Run Full Analysis (Pose + Grad-CAM + LLM)",
                f"{REPO}:{DEMO}#success = save_webrtc_frames_to_mp4(frames, temp_path)",
                f"{REPO}:{DEMO}#gradcam = STGCNGradCAM(self.action_model, cfg.TARGET_LAYER)",
            ),
        ),
        Box(
            "LLM coach",
            "advice a person can read",
            f'{REPO}:{LLM}#model="llama-3.3-70b-versatile",',
            note="joint map to words",
            evidence=(
                f'{REPO}:{DEMO}#"top_3_focus_joints": [j[0] for j in sorted_joints[:3]]',
                f"{REPO}:{PROMPT}#prompt_parts.append(json.dumps(sequence_data, indent=2))",
                f"{REPO}:{DEMO}#llm_prompt = generate_llm_prompt_en_w_json_seq(sequence_for_llm)",
            ),
        ),
    ]),
]

REPLY = ["Keep your elbows", "directly in line", "with your", "shoulders."]
REPLY_SOURCE = "from the report"
# Words drawn inside the pictures; every other text on the figure is a lane, a box, or the key.
PICTURE_WORDS = ["exercise", "form", "or", "idle", "less", "more", REPLY_SOURCE, *REPLY]

PHASE_Y = 18
TITLE_Y, RULE_Y = 52, 62
BAND_MID = 146
PIC_BOTTOM = 226
CAPTION_Y = PIC_BOTTOM + 22
TAG_Y = CAPTION_Y + 30
HEIGHT = TAG_Y + 12

# The Grad-CAM crop's shape (tools/assets/manifest.toml), so the picture keeps its proportions in the column.
GRADCAM_ASPECT = 907 / 510
GRADCAM_HREF = "../fias/gradcam.jpg"
JET = ["#001aff", "#29ffce", "#f7ff00", "#ff0900"]
BODY = "#c9cfa6"
# Widths of the two phase names in DM Sans 500 at 13 px, measured in Chromium, where each phase's rule begins.
PHASE_TEXT_WIDTHS = {LIVE: 138.7, AFTER: 211.4}


def between(left_column: int) -> str:
    """The main-path arrow from one column's picture to the next."""
    return arrow(COLUMNS[left_column] + COLUMN + 4, BAND_MID, COLUMNS[left_column + 1] - 4, BAND_MID, width=2)


# A push-up seen from the side, facing right like the report's Grad-CAM frame, in units of about 1/100 body length.
NEAR = {"head": (88.5, 11.0), "shoulder": (78.0, 15.5), "elbow": (76.5, 27.5), "wrist": (79.0, 39.5),
        "hip": (50.0, 25.0), "knee": (27.0, 32.5), "ankle": (4.0, 39.5)}
FAR_SHIFT = (3.0, -2.2)
FLOOR = 41.0
POSE_LEFT, POSE_RIGHT, POSE_TOP = 1.0, 93.0, 6.5
HEAD_RADIUS = 4.5
LIMBS = [("shoulder", "elbow"), ("elbow", "wrist"), ("shoulder", "hip"), ("hip", "knee"), ("knee", "ankle")]


def pose_points(x: float, y: float, scale: float) -> tuple[dict[str, tuple[float, float]], dict[str, tuple[float, float]]]:
    """Near and far joints in figure px, with the pose's unit origin at (x, y)."""
    near = {name: (x + ux * scale, y + uy * scale) for name, (ux, uy) in NEAR.items()}
    far = {name: (px + FAR_SHIFT[0] * scale, py + FAR_SHIFT[1] * scale) for name, (px, py) in near.items()}
    return near, far


def body(x: float, y: float, scale: float) -> str:
    """The exerciser as a plain filled figure, what the webcam sees."""
    near, far = pose_points(x, y, scale)
    middle = {name: ((near[name][0] + far[name][0]) / 2, (near[name][1] + far[name][1]) / 2) for name in near}
    round_caps = 'stroke-linecap="round" stroke-linejoin="round"'

    def polyline(points: list[tuple[float, float]], width: float) -> str:
        path = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
        return f'<polyline points="{path}" fill="none" stroke="{BODY}" stroke-width="{width:.1f}" {round_caps}/>'

    parts = [polyline([far["shoulder"], far["elbow"], far["wrist"]], 5.0 * scale),
             polyline([middle["shoulder"], middle["hip"]], 11.0 * scale),
             polyline([middle["hip"], middle["knee"], middle["ankle"]], 7.4 * scale),
             polyline([near["shoulder"], near["elbow"], near["wrist"]], 5.4 * scale)]
    head_x, head_y = near["head"]
    parts.append(f'<circle cx="{head_x:.1f}" cy="{head_y:.1f}" r="{(HEAD_RADIUS + 2.0) * scale:.1f}" fill="{BODY}"/>')
    return "".join(parts)


def skeleton(x: float, y: float, scale: float, bone: float, dot: float, far_opacity: float = 0.4) -> str:
    """The push-up as joints and bones; the far limbs are fainter."""
    near, far = pose_points(x, y, scale)
    caps = 'stroke-linecap="round"'
    faded = f'stroke-opacity="{far_opacity}"'
    parts = [line(*far[first], *far[second], width=bone, extra=f"{caps} {faded}") for first, second in LIMBS]
    parts += [line(*near[name], *far[name], width=bone, extra=f"{caps} {faded}") for name in ("shoulder", "hip")]
    parts += [f'<circle cx="{far[name][0]:.1f}" cy="{far[name][1]:.1f}" r="{dot}" fill="{INK}" '
              f'fill-opacity="{far_opacity}"/>' for name in NEAR if name != "head"]
    parts += [line(*near[first], *near[second], width=bone, extra=caps) for first, second in LIMBS]
    neck_x = (near["shoulder"][0] + far["shoulder"][0]) / 2
    neck_y = (near["shoulder"][1] + far["shoulder"][1]) / 2
    head_x, head_y = near["head"]
    radius = HEAD_RADIUS * scale
    distance = math.hypot(head_x - neck_x, head_y - neck_y)
    edge_x = head_x - (head_x - neck_x) * radius / distance
    edge_y = head_y - (head_y - neck_y) * radius / distance
    parts.append(line(neck_x, neck_y, edge_x, edge_y, width=bone, extra=caps))
    parts.append(f'<circle cx="{head_x:.1f}" cy="{head_y:.1f}" r="{radius:.1f}" fill="{CARD}" stroke="{INK}" '
                 f'stroke-width="{bone}"/>')
    parts += [f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{dot}" fill="{INK}"/>'
              for name, (px, py) in near.items() if name != "head"]
    return "".join(parts)


def phases() -> str:
    """Each phase's name, with a rule out to the end of its two columns."""
    rule_y = PHASE_Y - 4.5
    parts = []
    for first_column, (name, _) in zip((0, 2), LANES):
        start, end = COLUMNS[first_column], COLUMNS[first_column + 1] + COLUMN
        parts.append(label(start, PHASE_Y, name, size=CAPTION, weight=500))
        parts.append(line(start + PHASE_TEXT_WIDTHS[name] + 8, rule_y, end, rule_y, width=1, color=MUTED))
        parts.append(line(end - 0.5, rule_y, end - 0.5, rule_y + 6, width=1, color=MUTED))
    return f'<g id="phases">{"".join(parts)}</g>'


STACK_OFFSET = 6
FRONT_W = COLUMN - 2 * STACK_OFFSET
FRONT_H = COLUMN / GRADCAM_ASPECT


def block_pose(box: Box) -> str:
    x0 = COLUMNS[0]
    top = BAND_MID - (FRONT_H + 2 * STACK_OFFSET) / 2
    front_y = top + 2 * STACK_OFFSET
    parts = [heading(x0, TITLE_Y, RULE_Y, 1, box.label)]
    parts += [frame(x0 + depth * STACK_OFFSET, front_y - depth * STACK_OFFSET, FRONT_W, FRONT_H, color=MUTED, width=1,
                    fill=CARD) for depth in (2, 1)]
    scale = 1.72
    pose_w = (POSE_RIGHT - POSE_LEFT) * scale
    origin_x = x0 + (FRONT_W - pose_w) / 2 - POSE_LEFT * scale
    floor_y = front_y + FRONT_H - 22
    origin_y = floor_y - FLOOR * scale
    scene = (f'<rect x="{x0}" y="{front_y:.1f}" width="{FRONT_W}" height="{FRONT_H:.1f}" fill="{CARD}"/>'
             f'<rect x="{x0}" y="{floor_y:.1f}" width="{FRONT_W}" height="{front_y + FRONT_H - floor_y:.1f}" '
             f'fill="{TINT}"/>'
             + line(x0, floor_y, x0 + FRONT_W, floor_y, width=1, color=MUTED)
             + body(origin_x, origin_y, scale))
    parts.append(f'<g id="pic-webcam">{scene}</g>')
    parts.append(f'<g id="skeleton">{skeleton(origin_x, origin_y, scale, 1.75, 2.5)}</g>')
    parts.append(frame(x0, front_y, FRONT_W, FRONT_H, width=1.25))
    parts.append(label(x0, CAPTION_Y, box.detail, size=CAPTION))
    parts.append(f'<g id="e:1-2">{between(0)}</g>')
    return f'<g id="b:rtmpose">{"".join(parts)}</g>'


def check(x: float, y: float, color: str) -> str:
    return (f'<path d="M{x:.1f},{y:.1f} l3,3.2 l5.6,-7" fill="none" stroke="{color}" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round"/>')


def cross(x: float, y: float, color: str) -> str:
    return (f'<path d="M{x:.1f},{y - 3.5:.1f} l6.5,6.5 M{x + 6.5:.1f},{y - 3.5:.1f} l-6.5,6.5" fill="none" '
            f'stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>')


def recording(cx: float, cy: float) -> str:
    """A saved video: a small screen with a play mark."""
    w, h = 17, 13
    return (f'<g id="icon-recording"><rect x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w}" height="{h}" rx="2.5" '
            f'fill="{CARD}" stroke="{INK}" stroke-width="1.4"/>'
            f'<path d="M{cx - 2.6:.1f},{cy - 3.6:.1f} l6.4,3.6 l-6.4,3.6 Z" fill="{INK}"/></g>')


CHIP_X, CHIP_W, CHIP_H = 104, 68, 40
# Widths of "form" and "or" in DM Sans 400 at 12 px, measured in Chromium, to center each row of the label chip.
FORM_WIDTH, OR_WIDTH = 26.1, 11.6


def block_action(box: Box) -> str:
    x0 = COLUMNS[1]
    parts = [heading(x0, TITLE_Y, RULE_Y, 2, box.label)]
    length, wide, narrow = 82, 116, 70
    left = x0
    points = [(left, BAND_MID - wide / 2), (left + length, BAND_MID - narrow / 2),
              (left + length, BAND_MID + narrow / 2), (left, BAND_MID + wide / 2)]
    path = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
    parts.append(f'<polygon id="n:stgcn" points="{path}" fill="{TINT}" stroke="{INK}" stroke-width="1.25"/>')
    mini = 0.6
    mini_h = (FLOOR - POSE_TOP) * mini
    for step, opacity in ((2, 0.25), (1, 0.5), (0, 1)):
        origin_x = left + 6 - POSE_LEFT * mini + step * 6
        origin_y = BAND_MID - mini_h / 2 - POSE_TOP * mini + (1 - step) * 10
        parts.append(f'<g id="time-{step}" opacity="{opacity}">{skeleton(origin_x, origin_y, mini, 1.25, 1.7)}</g>')
    chip_x = x0 + CHIP_X
    parts.append(arrow(left + length + 4, BAND_MID, chip_x - 4, BAND_MID))
    chip_top = BAND_MID - CHIP_H / 2
    parts.append(f'<rect x="{chip_x}" y="{chip_top:g}" width="{CHIP_W}" height="{CHIP_H}" rx="6" fill="{CARD}" '
                 f'stroke="{INK}" stroke-width="1.25"/>')
    centre = chip_x + CHIP_W / 2
    parts.append(label(centre, chip_top + 16, "exercise", anchor="middle"))
    mark_gap = 5
    row_left = centre - (FORM_WIDTH + mark_gap + 9 + 4 + 7) / 2
    parts.append(label(row_left, chip_top + 32, "form"))
    parts.append(check(row_left + FORM_WIDTH + mark_gap, chip_top + 28.5, OLIVE))
    parts.append(cross(row_left + FORM_WIDTH + mark_gap + 13, chip_top + 28.5, INK))
    idle_top = chip_top + CHIP_H + 10
    or_gap, idle_w = 6, 36
    row_x = centre - (OR_WIDTH + or_gap + idle_w) / 2
    parts.append(label(row_x, idle_top + 15, "or"))
    idle_x = row_x + OR_WIDTH + or_gap
    parts.append(f'<g id="c:idle"><rect x="{idle_x:.1f}" y="{idle_top:g}" width="{idle_w}" height="21" rx="6" '
                 f'fill="{CARD}" stroke="{ACCENT}" stroke-width="1.5"/>'
                 + label(idle_x + idle_w / 2, idle_top + 15, "idle", fill=ACCENT_TEXT, anchor="middle") + "</g>")
    parts.append(label(x0, CAPTION_Y, box.detail, size=CAPTION))
    parts.append(f'<g id="c:training">{decision(x0, TAG_Y, box.note)}</g>')
    tail = chip_x + CHIP_W + 4
    head = COLUMNS[2] - 4
    icon_x = (tail + head - 7) / 2
    parts.append(f'<g id="e:2-3">{arrow(tail, BAND_MID, head, BAND_MID, width=2)}{recording(icon_x, BAND_MID)}</g>')
    return f'<g id="b:stgcn">{"".join(parts)}</g>'


def colour_key(x: float, y: float) -> str:
    """Discrete steps of the jet map the Grad-CAM drawing uses, from little to much weight."""
    swatch = 10
    left = x + 21.5 + 6
    cells = "".join(f'<rect x="{left + index * swatch:g}" y="{y - 9.5:g}" width="{swatch}" height="{swatch}" '
                    f'fill="{colour}"/>' for index, colour in enumerate(JET))
    strip_w = len(JET) * swatch
    outline = (f'<rect x="{left:g}" y="{y - 9.5:g}" width="{strip_w}" height="{swatch}" fill="none" '
               f'stroke="{INK}" stroke-width="0.75"/>')
    return f'<g id="key-gradcam">{label(x, y, "less")}{cells}{outline}{label(left + strip_w + 6, y, "more")}</g>'


def block_gradcam(box: Box) -> str:
    x0 = COLUMNS[2]
    pic_h = COLUMN / GRADCAM_ASPECT
    pic_y = BAND_MID - pic_h / 2
    parts = [heading(x0, TITLE_Y, RULE_Y, 3, box.label),
             f'<image id="pic-gradcam" href="{GRADCAM_HREF}" x="{x0}" y="{pic_y:.2f}" width="{COLUMN}" '
             f'height="{pic_h:.2f}" preserveAspectRatio="xMidYMid slice"/>',
             colour_key(x0, pic_y + pic_h + 19),
             label(x0, CAPTION_Y, box.detail, size=CAPTION),
             f'<g id="c:afterward">{decision(x0, TAG_Y, box.note)}</g>',
             f'<g id="e:3-4">{between(2)}</g>']
    return f'<g id="b:gradcam">{"".join(parts)}</g>'


def robot(cx: float, cy: float) -> str:
    head_w, head_h = 32, 24
    left, top = cx - head_w / 2, cy - head_h / 2
    return (f'<g id="icon-coach">'
            f'<line x1="{cx}" y1="{top}" x2="{cx}" y2="{top - 7}" stroke="{INK}" stroke-width="1.5"/>'
            f'<circle cx="{cx}" cy="{top - 9}" r="2.6" fill="{INK}"/>'
            f'<rect x="{left - 3.5}" y="{cy - 5}" width="3.5" height="10" rx="1" fill="{INK}"/>'
            f'<rect x="{left + head_w}" y="{cy - 5}" width="3.5" height="10" rx="1" fill="{INK}"/>'
            f'<rect x="{left}" y="{top}" width="{head_w}" height="{head_h}" rx="6" fill="{PALE_OLIVE}" '
            f'stroke="{INK}" stroke-width="1.5"/>'
            f'<circle cx="{cx - 6.5}" cy="{cy - 2}" r="2.6" fill="{INK}"/>'
            f'<circle cx="{cx + 6.5}" cy="{cy - 2}" r="2.6" fill="{INK}"/>'
            f'<line x1="{cx - 5}" y1="{cy + 6}" x2="{cx + 5}" y2="{cy + 6}" stroke="{INK}" stroke-width="1.5" '
            f'stroke-linecap="round"/>'
            f'<path d="M{cx - 13},{cy + 28} v-6 a7,7 0 0 1 7,-7 h12 a7,7 0 0 1 7,7 v6 Z" fill="{PALE_OLIVE}" '
            f'stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>'
            f'</g>')


def block_coach(box: Box) -> str:
    x0 = COLUMNS[3]
    parts = [heading(x0, TITLE_Y, RULE_Y, 4, box.label), robot(x0 + 20, BAND_MID - 4)]
    bubble_x, bubble_right = x0 + 50, x0 + COLUMN
    pitch = 17
    bubble_h = pitch * len(REPLY) + 16
    bubble_top = BAND_MID - bubble_h / 2
    tail_y = BAND_MID - 4
    radius = 10
    bubble = (f'M{bubble_x + radius},{bubble_top:g} H{bubble_right - radius} '
              f'a{radius},{radius} 0 0 1 {radius},{radius} V{bubble_top + bubble_h - radius:g} '
              f'a{radius},{radius} 0 0 1 {-radius},{radius} H{bubble_x + radius} '
              f'a{radius},{radius} 0 0 1 {-radius},{-radius} V{tail_y + 6:g} L{bubble_x - 9},{tail_y:g} '
              f'L{bubble_x},{tail_y - 6:g} V{bubble_top + radius:g} a{radius},{radius} 0 0 1 {radius},{-radius} Z')
    parts.append(f'<path id="n:reply" d="{bubble}" fill="{PALE_OLIVE}" stroke="{INK}" stroke-width="1.25" '
                 f'stroke-linejoin="round"/>')
    parts += [label(bubble_x + 12, bubble_top + 21 + index * pitch, content, size=CAPTION)
              for index, content in enumerate(REPLY)]
    parts.append(label(bubble_right, bubble_top - 7, REPLY_SOURCE, style="italic", anchor="end"))
    parts.append(label(x0, CAPTION_Y, box.detail, size=CAPTION))
    parts.append(f'<g id="c:words">{decision(x0, TAG_Y, box.note)}</g>')
    return f'<g id="b:coach">{"".join(parts)}</g>'


def build_svg() -> str:
    (_, (pose, action)), (_, (gradcam, coach)) = LANES
    blocks = [phases(), block_pose(pose), block_action(action), block_gradcam(gradcam), block_coach(coach),
              key(COLUMNS[0], TAG_Y)]
    return document(WIDTH, HEIGHT, blocks)


def main() -> None:
    for path in schematic.render(sys.modules[__name__]):
        print(path)


if __name__ == "__main__":
    main()
