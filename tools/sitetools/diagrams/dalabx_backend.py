"""The probe card diagnostics backend demo as four numbered columns, traced from
kylevirtuous1211/probe-card-diagnostics-demo@aba68ff.

That commit is the one pushed to the public repo and the one CI run 43831406359 tested, so the figure and the captured
test output on the page describe the same code. The demo is my rewrite of the internship system's backend shape, not
company code.

The columns follow one call: Nginx, the only public entry, hands it to the FastAPI app, which checks the caller's
token; Casbin checks the caller's role; the data layer answers, with a stand-in for the LLM. Under them, one bar per
test layer spans the columns it exercises: unit tests take each part alone, API tests drive the app without Nginx, and
end-to-end tests send every call through the real Nginx. Accent marks that last layer, for the page's hard part about
testing an API.

    uv run --directory tools python -m sitetools.diagrams.dalabx_backend
"""

from __future__ import annotations

import sys

from sitetools.diagrams import OUTPUT_DIR
from sitetools.diagrams import schematic
from sitetools.diagrams.box import Box
from sitetools.diagrams.schematic import (
    ACCENT, ACCENT_TEXT, CAPTION, CARD, COLUMN, COLUMNS, HIGHLIGHT, INK, LABEL, MARGIN, MUTED, OLIVE, PALE_OLIVE, TINT,
    WIDTH, arrow, document, heading, key, label, line,
)

COMMIT = "aba68ff"
REPO = f"demo@{COMMIT}"
DEST_STEM = OUTPUT_DIR / "dalabx-backend"
E2E = "tests/e2e/test_through_nginx.py"

REQUEST = "One call"
TESTS = "Tests"

LANES: list[tuple[str, list[Box]]] = [
    (REQUEST, [
        Box(
            "Nginx",
            "the only public entry",
            f"{REPO}:deploy/nginx.conf## Anything outside /api/ never reaches the app.",
            evidence=(f"{REPO}:deploy/nginx.conf#proxy_pass http://api/;", f'{REPO}:compose.yaml#"8080:80"'),
        ),
        Box(
            "FastAPI",
            "checks the caller's token",
            f"{REPO}:app/auth.py#def current_user(request: Request) -> User:",
            evidence=(
                f'{REPO}:app/main.py#app = FastAPI(title="Probe Card Diagnostics Demo", redirect_slashes=False)',
                f'{REPO}:app/auth.py#if scheme.lower() != "bearer" or not token:',
            ),
        ),
        Box(
            "Casbin",
            "checks the caller's role",
            f"{REPO}:app/rbac.py#def require(obj: str, act: str)",
            evidence=(
                f"{REPO}:app/rbac.py#if not enforcer.enforce(user.role, obj, act):",
                f'{REPO}:app/routers/probe_cards.py#@router.get("", dependencies=[Depends(require("probe_cards", "read"))])',
            ),
        ),
        Box(
            "Data and LLM stub",
            "in-memory data, no real LLM",
            f'{REPO}:app/llm.py#print("")',
            evidence=(
                f"{REPO}:app/store.py#class ProbeCardRepository:",
                f'{REPO}:app/llm.py#"""Stand-in for the LLM call. The demo never contacts a model."""',
            ),
        ),
    ]),
    (TESTS, [
        Box(
            "Unit tests",
            "each part alone",
            f"{REPO}:tests/unit/test_policy.py#def test_policy_matrix(role, obj, act):",
            evidence=(
                f"{REPO}:tests/unit/test_auth.py#def test_issued_token_maps_back_to_its_user(store):",
                f"{REPO}:tests/unit/test_llm.py#def test_diagnose_prints_an_empty_line_and_returns_the_placeholder(capsys):",
            ),
        ),
        Box(
            "API tests",
            "the app, without Nginx",
            f"{REPO}:tests/conftest.py#with TestClient(app) as test_client:",
            evidence=(
                f'{REPO}:tests/api/test_probe_cards_api.py#assert [card["card_id"] for card in response.json()] == ["PC-001", "PC-002"]',
            ),
        ),
        Box(
            "End-to-end tests",
            "Nginx and the app in Docker Compose",
            f"{REPO}:{E2E}#def test_rbac_enforced_through_nginx(base_url):",
            note="every call through Nginx",
            evidence=(
                f"{REPO}:.github/workflows/ci.yml#run: docker compose up -d --build --wait",
                f"{REPO}:.github/workflows/ci.yml#- name: Run e2e tests through Nginx",
                f'{REPO}:{E2E}#f"{{base_url}}/api/auth/token",',
                f"{REPO}:{E2E}#def test_paths_outside_api_never_reach_the_app(base_url):",
            ),
        ),
    ]),
]

# The pictures draw no words; every text on the figure is a box or the key.
PICTURE_WORDS: list[str] = []

TITLE_Y, RULE_Y = 29, 39
PIC_Y, PIC_BOTTOM = 49, 135
BAND_MID = (PIC_Y + PIC_BOTTOM) / 2
CAPTION_Y = PIC_BOTTOM + 22
ROW_TOP, ROW_H, ROW_PITCH = CAPTION_Y + 15, 20, 26
TAG_Y = ROW_TOP + 2 * ROW_PITCH + ROW_H + 26
HEIGHT = TAG_Y + 12
ROW_INSET = 10
# Widths of the test layers' names in DM Sans 700 at 12 px, measured in Chromium, where each layer's line begins.
ROW_LABEL_WIDTHS = {"Unit tests": 57.0, "API tests": 52.0, "End-to-end tests": 103.8}


def between(left_column: int, tail: float) -> str:
    """The main-path arrow from the end of one column's picture, at `tail`, to the next column."""
    return arrow(tail, BAND_MID, COLUMNS[left_column + 1] - 4, BAND_MID, width=2)


def cross(x: float, y: float, color: str = INK) -> str:
    return (f'<path d="M{x - 3.5:.1f},{y - 3.5:.1f} l7,7 M{x + 3.5:.1f},{y - 3.5:.1f} l-7,7" fill="none" '
            f'stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>')


def check(x: float, y: float, color: str = OLIVE) -> str:
    return (f'<path d="M{x - 4:.1f},{y:.1f} l3,3.2 l5.6,-7" fill="none" stroke="{color}" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round"/>')


def laptop(x: float, cy: float) -> str:
    """The caller: a laptop seen from the front."""
    screen_w, screen_h = 40, 28
    top = cy - screen_h / 2 - 3
    return (f'<g id="icon-caller"><rect x="{x + 4}" y="{top:g}" width="{screen_w}" height="{screen_h}" rx="3" '
            f'fill="{PALE_OLIVE}" stroke="{INK}" stroke-width="1.5"/>'
            f'<path d="M{x},{top + screen_h + 2:g} h{screen_w + 8} l-3,5 h{-(screen_w + 2)} Z" fill="{CARD}" '
            f'stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/></g>')


def key_glyph(cx: float, cy: float) -> str:
    """A bearer token, drawn as a key riding on the request."""
    bow = 5.5
    left = cx - 11
    return (f'<g id="icon-token"><circle cx="{left + bow:.1f}" cy="{cy:.1f}" r="{bow}" fill="{HIGHLIGHT}" '
            f'stroke="{INK}" stroke-width="1.5"/>'
            f'<path d="M{left + 2 * bow:.1f},{cy:.1f} h12 M{left + 2 * bow + 8:.1f},{cy:.1f} v4.5 '
            f'M{left + 2 * bow + 12:.1f},{cy:.1f} v3.5" fill="none" stroke="{INK}" stroke-width="1.8" '
            f'stroke-linecap="round"/></g>')


WALL_X, WALL_W, DOOR = 128, 6, 13


def block_nginx(column: Box) -> str:
    x0 = COLUMNS[0]
    parts = [heading(x0, TITLE_Y, RULE_Y, 1, column.label), laptop(x0, BAND_MID)]
    wall_x = x0 + WALL_X
    pieces = "".join(f'<rect x="{wall_x}" y="{top:g}" width="{WALL_W}" height="{bottom - top:g}" rx="1.5" '
                     f'fill="{MUTED}"/>' for top, bottom in ((PIC_Y, BAND_MID - DOOR), (BAND_MID + DOOR, PIC_BOTTOM)))
    parts.append(f'<g id="n:nginx">{pieces}</g>')
    stopped_y = PIC_Y + 17
    parts.append(arrow(x0 + 52, BAND_MID - 14, wall_x - 12, stopped_y, width=1.5, color=MUTED))
    parts.append(cross(wall_x - 5, stopped_y - 0.5))
    parts.append(label(x0, CAPTION_Y, column.detail, size=CAPTION))
    tail = x0 + 54
    parts.append(f'<g id="e:1-2">{arrow(tail, BAND_MID, COLUMNS[1] - 4, BAND_MID, width=2)}'
                 f'{key_glyph((wall_x + WALL_W + COLUMNS[1]) / 2, BAND_MID - 10)}</g>')
    return f'<g id="b:nginx">{"".join(parts)}</g>'


def padlock(cx: float, cy: float) -> str:
    body_w, body_h = 28, 22
    top = cy - body_h / 2 + 5
    return (f'<g id="icon-lock"><path d="M{cx - 8:.1f},{top:.1f} v-7 a8,8 0 0 1 16,0 v7" fill="none" stroke="{INK}" '
            f'stroke-width="2.2"/>'
            f'<rect x="{cx - body_w / 2:.1f}" y="{top:.1f}" width="{body_w}" height="{body_h}" rx="3" '
            f'fill="{PALE_OLIVE}" stroke="{INK}" stroke-width="1.5"/>'
            f'<circle cx="{cx:.1f}" cy="{top + 9:.1f}" r="2.6" fill="{INK}"/>'
            f'<path d="M{cx:.1f},{top + 10:.1f} v6" stroke="{INK}" stroke-width="2" stroke-linecap="round"/></g>')


def app_window(x: float, top: float, w: float, h: float) -> str:
    bar = 15
    dots = "".join(f'<circle cx="{x + 10 + index * 9}" cy="{top + bar / 2 + 0.5}" r="2.4" fill="{MUTED}"/>'
                   for index in range(3))
    return (f'<rect x="{x + 0.75}" y="{top + 0.75}" width="{w - 1.5}" height="{h - 1.5}" rx="6" fill="{CARD}" '
            f'stroke="{INK}" stroke-width="1.5"/>'
            f'<path d="M{x + 0.75},{top + bar} H{x + w - 0.75}" stroke="{INK}" stroke-width="1.25"/>{dots}')


APP_W = 132


def block_fastapi(column: Box) -> str:
    x0 = COLUMNS[1]
    top = PIC_Y + 4
    height = PIC_BOTTOM - 4 - top
    parts = [heading(x0, TITLE_Y, RULE_Y, 2, column.label), f'<g id="n:app">{app_window(x0, top, APP_W, height)}</g>']
    inside_mid = top + 15 + (height - 15) / 2
    parts.append(padlock(x0 + APP_W / 2 - 10, inside_mid))
    parts.append(check(x0 + APP_W / 2 + 20, inside_mid + 4))
    parts.append(label(x0, CAPTION_Y, column.detail, size=CAPTION))
    parts.append(f'<g id="e:2-3">{between(1, tail=x0 + APP_W + 4)}</g>')
    return f'<g id="b:fastapi">{"".join(parts)}</g>'


def person(cx: float, top: float) -> str:
    """The caller, wearing the badge of a role."""
    return (f'<circle cx="{cx}" cy="{top + 8}" r="7.5" fill="{PALE_OLIVE}" stroke="{INK}" stroke-width="1.5"/>'
            f'<path d="M{cx - 13},{top + 38} v-6 a9,9 0 0 1 9,-9 h8 a9,9 0 0 1 9,9 v6 Z" fill="{PALE_OLIVE}" '
            f'stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>'
            f'<rect x="{cx + 1}" y="{top + 27}" width="7" height="6" rx="1" fill="{OLIVE}"/>')


SHEET_X, SHEET_W = 46, 92
POLICY = [True, True, False, True]


def block_casbin(column: Box) -> str:
    x0 = COLUMNS[2]
    parts = [heading(x0, TITLE_Y, RULE_Y, 3, column.label), f'<g id="icon-role">{person(x0 + 14, BAND_MID - 21)}</g>']
    sheet_x, top = x0 + SHEET_X, PIC_Y + 4
    height = PIC_BOTTOM - 4 - top
    fold = 12
    parts.append(f'<path id="n:policy" d="M{sheet_x + 0.75},{top + 0.75} H{sheet_x + SHEET_W - fold} '
                 f'L{sheet_x + SHEET_W - 0.75},{top + fold} V{top + height - 0.75} H{sheet_x + 0.75} Z" '
                 f'fill="{CARD}" stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>')
    parts.append(f'<path d="M{sheet_x + SHEET_W - fold},{top + 0.75} V{top + fold} H{sheet_x + SHEET_W - 0.75}" '
                 f'fill="none" stroke="{INK}" stroke-width="1.25" stroke-linejoin="round"/>')
    pitch = (height - 18) / len(POLICY)
    for index, allowed in enumerate(POLICY):
        row_y = top + 16 + pitch * (index + 0.5)
        parts.append(line(sheet_x + 12, row_y, sheet_x + SHEET_W - 32, row_y, width=2.5, color=MUTED,
                          extra='stroke-linecap="round"'))
        mark_x = sheet_x + SHEET_W - 18
        parts.append(check(mark_x, row_y) if allowed else cross(mark_x, row_y))
    parts.append(label(x0, CAPTION_Y, column.detail, size=CAPTION))
    parts.append(f'<g id="e:3-4">{between(2, tail=sheet_x + SHEET_W + 4)}</g>')
    return f'<g id="b:casbin">{"".join(parts)}</g>'


def store(x: float, cy: float, w: float = 52, h: float = 62, lip: float = 8) -> str:
    """In-memory data, drawn as a database cylinder."""
    top, bottom = cy - h / 2, cy + h / 2
    rings = "".join(f'<path d="M{x},{top + lip + step * (h - 2 * lip) / 3:.1f} a{w / 2},{lip} 0 0 0 {w},0" '
                    f'fill="none" stroke="{INK}" stroke-width="1.25"/>' for step in (1, 2))
    return (f'<g id="icon-store"><path d="M{x},{top + lip} V{bottom - lip} a{w / 2},{lip} 0 0 0 {w},0 V{top + lip}" '
            f'fill="{PALE_OLIVE}" stroke="{INK}" stroke-width="1.5"/>{rings}'
            f'<ellipse cx="{x + w / 2}" cy="{top + lip}" rx="{w / 2}" ry="{lip}" fill="{TINT}" stroke="{INK}" '
            f'stroke-width="1.5"/></g>')


def stub_robot(cx: float, cy: float) -> str:
    """The LLM, as a robot drawn in dashes: a stand-in that never calls a model."""
    head_w, head_h = 34, 26
    left, top = cx - head_w / 2, cy - head_h / 2
    dashed = 'stroke-dasharray="3.5 2.5"'
    return (f'<g id="icon-llm">'
            f'<line x1="{cx}" y1="{top}" x2="{cx}" y2="{top - 7}" stroke="{INK}" stroke-width="1.5"/>'
            f'<circle cx="{cx}" cy="{top - 9}" r="2.6" fill="{INK}"/>'
            f'<rect x="{left}" y="{top}" width="{head_w}" height="{head_h}" rx="6" fill="{CARD}" stroke="{INK}" '
            f'stroke-width="1.5" {dashed}/>'
            f'<circle cx="{cx - 7}" cy="{cy - 2}" r="2.6" fill="{INK}"/>'
            f'<circle cx="{cx + 7}" cy="{cy - 2}" r="2.6" fill="{INK}"/>'
            f'<line x1="{cx - 5}" y1="{cy + 6}" x2="{cx + 5}" y2="{cy + 6}" stroke="{INK}" stroke-width="1.5" '
            f'stroke-linecap="round"/></g>')


def block_data(column: Box) -> str:
    x0 = COLUMNS[3]
    parts = [heading(x0, TITLE_Y, RULE_Y, 4, column.label), store(x0, BAND_MID)]
    robot_x = x0 + 112
    parts.append(stub_robot(robot_x, BAND_MID + 4))
    parts.append(line(x0 + 58, BAND_MID, robot_x - 23, BAND_MID, width=1.5, color=MUTED,
                      extra='stroke-dasharray="3 3"'))
    parts.append(label(x0, CAPTION_Y, column.detail, size=CAPTION))
    return f'<g id="b:data">{"".join(parts)}</g>'


def row(index: int, columns: list[tuple[int, int]], box: Box, accent: bool = False) -> str:
    """One test layer: a bar under each run of columns it exercises, its name and line in the first bar."""
    top = ROW_TOP + index * ROW_PITCH
    stroke, fill, width = (ACCENT, CARD, 1.5) if accent else (MUTED, TINT, 1)
    parts = []
    for first, last in columns:
        left, right = COLUMNS[first], COLUMNS[last] + COLUMN
        parts.append(f'<rect x="{left + width / 2:g}" y="{top + width / 2:g}" width="{right - left - width:g}" '
                     f'height="{ROW_H - width:g}" rx="{ROW_H / 2}" fill="{fill}" stroke="{stroke}" '
                     f'stroke-width="{width}"/>')
    text_x, baseline = COLUMNS[columns[0][0]] + ROW_INSET, top + 14.2
    parts.append(label(text_x, baseline, box.label, size=LABEL, weight=700))
    parts.append(label(text_x + ROW_LABEL_WIDTHS[box.label] + 7, baseline, box.detail, size=LABEL))
    if box.note:
        last_right = COLUMNS[columns[-1][1]] + COLUMN
        parts.append(label(last_right - ROW_INSET - 2, baseline, box.note, size=LABEL, weight=500, fill=ACCENT_TEXT,
                           anchor="end"))
    return "".join(parts)


def tests_band(unit: Box, api: Box, end_to_end: Box) -> str:
    rows = [row(0, [(1, 1), (2, 2), (3, 3)], unit),
            row(1, [(1, 3)], api),
            f'<g id="c:end-to-end">{row(2, [(0, 3)], end_to_end, accent=True)}</g>']
    return f'<g id="b:tests">{"".join(rows)}</g>'


def build_svg() -> str:
    (_, (nginx, fastapi, casbin, data)), (_, (unit, api, end_to_end)) = LANES
    blocks = [block_nginx(nginx), block_fastapi(fastapi), block_casbin(casbin), block_data(data),
              tests_band(unit, api, end_to_end), key(MARGIN, TAG_Y)]
    return document(WIDTH, HEIGHT, blocks)


def main() -> None:
    for path in schematic.render(sys.modules[__name__]):
        print(path)


if __name__ == "__main__":
    main()
