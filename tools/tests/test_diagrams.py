"""Tests for the code-traced diagrams: real figures drawn, real git checkouts verified, no mocks."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import tomllib
from pathlib import Path

import pytest
from PIL import Image

from sitetools.diagrams import NAMES, butterfly, dalabx_backend, fias, meichu, schematic, wafer
from sitetools.import_all import DEFAULT_MANIFEST, OPERATIONS, _outputs
from sitetools.tree_guard import review_decisions

SOURCE = re.compile(r"^[a-z]+@[0-9a-f]{7}:[^#]+#.+$")
TOOLS_DIR = Path(__file__).resolve().parents[1]
DIAGRAMS = [butterfly, meichu, wafer, dalabx_backend, fias]
# Every figure the diagram modules draw: (module, stem, svg), the card thumbnails included.
SCHEMATIC_OUTPUTS = [(module, stem, svg) for module in DIAGRAMS for stem, svg in schematic.outputs(module)]
OUTPUT_IDS = [stem.name for _, stem, _ in SCHEMATIC_OUTPUTS]
REPO_ROOT = TOOLS_DIR.parent
RECORD_DIR = TOOLS_DIR / "sitetools" / "diagrams" / "rendered"
# The diagrams whose sources are in the module; the wafer figure's are in a private evidence file.
PUBLICLY_TRACED_DIAGRAMS = [module for module in DIAGRAMS if not getattr(module, "PRIVATE_EVIDENCE", False)]
# The wafer figure's private evidence file and a clone of the internship repo, for the opt-in check below.
WAFER_EVIDENCE_ENV = "SITE_WAFER_EVIDENCE"
WAFER_REPO_ENV = "SITE_WAFER_REPO"


def test_only_the_wafer_figure_keeps_its_sources_private():
    assert PUBLICLY_TRACED_DIAGRAMS == [butterfly, meichu, dalabx_backend, fias]


@pytest.mark.parametrize("module", PUBLICLY_TRACED_DIAGRAMS)
def test_every_box_cites_a_source(module):
    boxes = [box for _, lane in module.LANES for box in lane]
    assert boxes and all(SOURCE.match(box.source) for box in boxes)
    assert all(SOURCE.match(evidence) for box in boxes for evidence in box.evidence)


@pytest.mark.parametrize("module", PUBLICLY_TRACED_DIAGRAMS)
def test_every_note_cites_evidence(module):
    assert all(box.evidence for _, lane in module.LANES for box in lane if box.note)


def test_the_wafer_module_holds_no_source():
    """The wafer figure's sources quote the internship's private reports, so they never come back into this
    public module: every box's source and evidence are empty, and the private evidence file supplies them."""
    boxes = [box for _, lane in wafer.LANES for box in lane]
    assert wafer.PRIVATE_EVIDENCE is True
    assert boxes and all(box.source == "" and box.evidence == () for box in boxes)
    # The evidence file finds each box by its label.
    labels = [box.label for box in boxes]
    assert len(set(labels)) == len(labels)


def test_wafer_figure_matches_its_private_evidence():
    """Opt-in: verify the wafer figure against its private evidence file and a clone of the internship repo.

    Neither is in this repo, and CI has neither, so this skips there and says why.
    """
    evidence_file, repo = os.environ.get(WAFER_EVIDENCE_ENV), os.environ.get(WAFER_REPO_ENV)
    if not evidence_file or not repo:
        pytest.skip(
            f"the wafer figure's sources are private: set {WAFER_EVIDENCE_ENV}=<evidence file> and "
            f"{WAFER_REPO_ENV}=<clone of the internship repo> to verify it"
        )
    command = [
        sys.executable, "-m", "sitetools.diagrams.verify_sources",
        "--repo", f"wafer={repo}", "--evidence", evidence_file, "wafer",
    ]
    result = subprocess.run(command, capture_output=True, text=True, cwd=TOOLS_DIR)
    assert result.returncode == 0, result.stdout + result.stderr
    box_count = sum(len(boxes) for _, boxes in wafer.LANES)
    assert f"wafer: {box_count}/{box_count} boxes verified" in result.stdout


def test_butterfly_preprocess_cites_both_submission_model_files():
    """The repo has two submission `model.py` files, one with the white background step and one
    without, and the code does not say which was uploaded, so the step that draws the background cites
    both and marks the white background as a training step only."""
    preprocess = next(box for _, boxes in butterfly.LANES for box in boxes if box.label == "Preprocess")
    cited = [preprocess.source, *preprocess.evidence]
    assert any(":submission/submission_DINO_svm/model.py#" in source for source in cited)
    assert any(":submission/model.py#transforms.Lambda(transform_replace_background)" in source for source in cited)
    assert preprocess.note == "white background in training"


# The wafer project's client, its data, and its images stay private. The words that name them are never written in
# this repo: they come only from $SITE_PRIVATE_WORDS, and the tree guard (sitetools.tree_guard) searches every
# published file for them, this module included. What is checked here needs none of them: an image file's name, by
# its extension, and (below) any CJK character at all.
WAFER_IMAGE_NAME = re.compile(r"\.(?:jpe?g|png|bmp|tiff?)\b", re.IGNORECASE)
# Any character a Chinese or Japanese label could use: CJK punctuation, kana, and the unified ideographs
# (U+3000-9FFF, which holds Extension A at U+3400-4DBF), the compatibility ideographs (U+F900-FAFF), the
# fullwidth and halfwidth forms (U+FF00-FFEF), and the supplementary ideograph planes (U+20000-3FFFF).
# Escapes, so the ranges read the same in any editor and font.
CJK = re.compile(r"[\u3000-\u9fff\uf900-\ufaff\uff00-\uffef\U00020000-\U0003ffff]")


def test_wafer_module_names_no_client_data():
    """The module never names the client's data or an image, and quotes no report.

    The reports, and the client's class and file names, are Chinese, so the module holds no CJK character at
    all: every drawn word is English, and no needle has crept back from the private evidence file.
    """
    module_text = Path(wafer.__file__).read_text(encoding="utf-8")
    assert not WAFER_IMAGE_NAME.search(module_text)
    assert not CJK.search(module_text)


def test_the_wafer_image_name_pattern_finds_image_names():
    for leak in ("a.jpg", "b.PNG", "scan.tiff"):
        assert WAFER_IMAGE_NAME.search(leak), leak
    assert not WAFER_IMAGE_NAME.search("conf 0.001, mAP50, 178 images, 26 boxes, a.json")


# One character from each block the CJK class covers: an ideographic comma, hiragana, Extension A, a unified
# ideograph, a compatibility ideograph, a fullwidth letter, a halfwidth katakana, and an Extension B ideograph.
@pytest.mark.parametrize(
    "character", ["\u3001", "\u3042", "\u3400", "\u4e00", "\uf900", "\uff21", "\uff76", "\U00020000"]
)
def test_cjk_class_finds_every_block(character):
    assert CJK.search(f"Clean dataset {character}")


# The non-ASCII symbols the figures do draw: a no-break space, a middle dot, a multiplication sign, delta, sigma,
# and greater-or-equal.
@pytest.mark.parametrize("character", ["\u00a0", "\u00b7", "\u00d7", "\u0394", "\u03c3", "\u2265"])
def test_cjk_class_passes_the_symbols_the_figures_draw(character):
    assert not CJK.search(f"recall {character} 0.95")


def test_dalabx_backend_traces_the_pushed_demo_commit():
    """The backend figure cites the commit CI ran, which is the one the public demo repo serves."""
    assert dalabx_backend.COMMIT == "aba68ff"
    sources = [source for _, boxes in dalabx_backend.LANES for box in boxes for source in (box.source, *box.evidence)]
    assert all(source.startswith(f"demo@{dalabx_backend.COMMIT}:") for source in sources)


def test_fias_traces_the_public_repo_and_the_submodule_it_pins():
    """FIAS's figure cites the public repo's HEAD and the mmaction2 commit that HEAD pins as its submodule."""
    assert (fias.COMMIT, fias.FORK_COMMIT) == ("7d63142", "5064d34")
    sources = [source for _, boxes in fias.LANES for box in boxes for source in (box.source, *box.evidence)]
    assert all(source.startswith((f"fias@{fias.COMMIT}:", f"mmaction@{fias.FORK_COMMIT}:")) for source in sources)


def test_every_diagram_module_is_listed_once():
    assert sorted(NAMES) == sorted(module.__name__.rsplit(".", 1)[1] for module in DIAGRAMS)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rerender_hint(stem: Path) -> str:
    return f"run `pnpm diagrams {stem.name}`"


@pytest.mark.parametrize(("module", "stem", "drawn"), SCHEMATIC_OUTPUTS, ids=OUTPUT_IDS)
def test_committed_schematic_is_what_its_module_draws(module, stem, drawn):
    """The SVG the repo holds is, byte for byte, what the module draws now."""
    committed = stem.with_suffix(".svg")
    assert drawn.encode("utf-8") == committed.read_bytes(), f"{committed} is stale; {rerender_hint(stem)}"


@pytest.mark.parametrize(("module", "stem", "drawn"), SCHEMATIC_OUTPUTS, ids=OUTPUT_IDS)
def test_committed_png_is_the_render_of_the_committed_svg(module, stem, drawn):
    """CI has no browser to render with, so the render's record vouches for the PNG: the record must name the very
    SVG, PNG, and pictures the repo holds, and the PNG must be the SVG at the record's scale."""
    record = json.loads((RECORD_DIR / f"{stem.name}.json").read_text(encoding="utf-8"))
    svg, png = stem.with_suffix(".svg"), stem.with_suffix(".png")
    assert record["svg"] == sha256(svg), f"{svg} changed after its last render; {rerender_hint(stem)}"
    assert record["png"] == sha256(png), f"{png} is not the last render; {rerender_hint(stem)}"
    width, height = (float(value) for value in re.search(r'viewBox="0 0 ([0-9.]+) ([0-9.]+)"', svg.read_text(encoding="utf-8")).groups())
    assert (record["width"], record["height"]) == (round(width), round(height))
    # Up to twice the drawn size, and never over the 1600px the site ships an image at.
    assert record["scale"] == min(2, 1600 / width)
    with Image.open(png) as image:
        assert image.size[0] <= 1600
        assert abs(image.size[0] - width * record["scale"]) <= 1 and abs(image.size[1] - height * record["scale"]) <= 1
    drawn = {
        (svg.parent / href).resolve().relative_to(REPO_ROOT).as_posix(): sha256((svg.parent / href).resolve())
        for href in schematic.image_hrefs(svg.read_text(encoding="utf-8"))
    }
    assert record["pictures"] == drawn, f"a picture changed after the last render; {rerender_hint(stem)}"


@pytest.mark.parametrize(("module", "stem", "drawn"), SCHEMATIC_OUTPUTS, ids=OUTPUT_IDS)
def test_every_text_on_a_schematic_is_a_box_a_lane_or_a_picture_word(module, stem, drawn):
    """Nothing on a figure is said without a box, whose source and evidence the verifier checks, or the module's
    short list of words inside its pictures; and the page's figure draws every box."""
    boxes = [box for _, lane in module.LANES for box in lane]
    allowed = {name for name, _ in module.LANES} | set(module.PICTURE_WORDS) | {schematic.KEY_TEXT}
    allowed |= {str(number) for number in range(1, len(boxes) + 1)}
    allowed |= {text for box in boxes for text in (box.label, box.detail, box.note) if text}
    texts = schematic.texts(drawn)
    assert [text for text in texts if text not in allowed] == []
    if stem == module.DEST_STEM:
        assert [text for box in boxes for text in (box.label, box.detail, box.note) if text and text not in texts] == []


@pytest.mark.parametrize(("module", "stem", "drawn"), SCHEMATIC_OUTPUTS, ids=OUTPUT_IDS)
def test_schematic_text_reads_at_12px_where_the_site_shows_it(module, stem, drawn):
    """A page's figure is drawn at the 870px of a project page's column, and a card thumbnail at 480px for a card
    about 285px wide, so a laptop shows every text at least at the site's 12 px."""
    width, floor = (870, schematic.MIN_TEXT_SIZE) if stem == module.DEST_STEM else (480, schematic.CARD_MIN_TEXT_SIZE)
    assert re.search(rf'viewBox="0 0 {width} ', drawn)
    assert min(schematic.font_sizes(drawn)) >= floor


@pytest.mark.parametrize(("module", "stem", "drawn"), SCHEMATIC_OUTPUTS, ids=OUTPUT_IDS)
def test_every_picture_on_a_schematic_is_a_reviewed_import(module, stem, drawn):
    """A photo on a figure went through the asset manifest and a human said Publish in the review log, like every
    other photo on the site."""
    with open(DEFAULT_MANIFEST, "rb") as manifest_file:
        tables = tomllib.load(manifest_file)
    imported = {
        output.as_posix()
        for kind, entries in tables.items()
        for entry in entries
        for output in _outputs(kind, Path(entry["dest"]))
    }
    assert set(tables) <= set(OPERATIONS)
    published = {file for _line, file, decision in review_decisions(REPO_ROOT) if decision.startswith("Publish")}
    svg_path = stem.with_suffix(".svg")
    pictures = [(svg_path.parent / href).resolve().relative_to(REPO_ROOT).as_posix() for href in schematic.image_hrefs(drawn)]
    assert [picture for picture in pictures if picture not in imported or picture not in published] == []


def test_schematic_text_reads_back_as_drawn():
    svg = schematic.document(870, 40, [schematic.label(0, 20, "R&D <and> 'quotes'")])
    assert schematic.texts(svg) == ["R&D <and> 'quotes'"]


def git(directory: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(directory), *args], check=True, capture_output=True, text=True)
    return result.stdout.strip()


def make_repo(directory: Path, files: dict[str, bytes]) -> str:
    directory.mkdir()
    git(directory, "init", "-q")
    for name, content in files.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    git(directory, "add", ".")
    git(directory, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "init")
    return git(directory, "rev-parse", "--short=7", "HEAD")


def run_verifier(
    tmp_path: Path, lanes_source: str, *repos: str, evidence_files: tuple[Path, ...] = (),
) -> subprocess.CompletedProcess:
    """Run the verifier on `fake_diagram`, a diagram module drawn from `lanes_source`. The verifier loads a diagram
    only from sitetools.diagrams, so the module goes into a copy of the package, which the run imports instead of this
    one."""
    tools_copy = tmp_path / "tools"
    package_copy = tools_copy / "sitetools"
    shutil.copytree(
        TOOLS_DIR / "sitetools", package_copy, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True
    )
    (package_copy / "diagrams" / "fake_diagram.py").write_text(textwrap.dedent(lanes_source))
    command = [sys.executable, "-m", "sitetools.diagrams.verify_sources"]
    for repo in repos:
        command += ["--repo", repo]
    for evidence_file in evidence_files:
        command += ["--evidence", str(evidence_file)]
    command.append("fake_diagram")
    environment = {**os.environ, "PYTHONPATH": str(tools_copy)}
    return subprocess.run(command, capture_output=True, text=True, env=environment, cwd=tmp_path)


def test_verify_sources_passes_when_every_needle_is_at_the_pinned_commit(tmp_path):
    sha = make_repo(tmp_path / "demo", {"src/a.py": b"def train():\n    pass\n", "m.pkl": b"\x80\x04SGDClassifier\x00"})
    result = run_verifier(
        tmp_path,
        f"""
        from sitetools.diagrams.box import Box
        LANES = [("L", [
            Box("a", "", "demo@{sha}:src/a.py#def train", note="n", evidence=("demo@{sha}:src/a.py#pass",)),
            Box("b", "", "demo@{sha}:m.pkl#SGDClassifier"),
        ])]
        """,
        f"demo={tmp_path / 'demo'}",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_verify_sources_lists_every_failure(tmp_path):
    sha = make_repo(tmp_path / "demo", {"a.py": b"alpha\n"})
    result = run_verifier(
        tmp_path,
        f"""
        from sitetools.diagrams.box import Box
        LANES = [("L", [
            Box("needle missing", "", "demo@{sha}:a.py#beta"),
            Box("file missing", "", "demo@{sha}:b.py#alpha"),
            Box("wrong commit", "", "demo@0000000:a.py#alpha"),
            Box("unknown repo", "", "other@{sha}:a.py#alpha"),
            Box("malformed", "", "not a source"),
            Box("note without evidence", "", "demo@{sha}:a.py#alpha", note="42"),
            Box("evidence missing", "", "demo@{sha}:a.py#alpha", note="42", evidence=("demo@{sha}:a.py#gamma",)),
            Box("passes", "", "demo@{sha}:a.py#alpha", note="42", evidence=("demo@{sha}:a.py#alpha",)),
        ])]
        """,
        f"demo={tmp_path / 'demo'}",
    )
    assert result.returncode != 0
    labels = (
        "needle missing", "file missing", "wrong commit", "unknown repo", "malformed", "note without evidence",
        "evidence missing",
    )
    for label in labels:
        assert f"FAIL L / {label!r}" in result.stdout, result.stdout
    assert "'passes'" not in result.stdout
    assert "does not contain 'gamma'" in result.stdout
    assert "fake_diagram: 1/8 boxes verified" in result.stdout


# A diagram whose sources are private: its boxes cite nothing, and an evidence file supplies their sources.
PRIVATE_LANES = """
    from sitetools.diagrams.box import Box
    PRIVATE_EVIDENCE = True
    LANES = [("L", [Box("a", "", note="n"), Box("b", "")])]
    """


def write_evidence(tmp_path: Path, body: str) -> Path:
    evidence_file = tmp_path / "evidence.toml"
    evidence_file.write_text(textwrap.dedent(body), encoding="utf-8")
    return evidence_file


@pytest.mark.parametrize("module", ["fake_diagram", "sitetools.diagrams.fake_diagram"])
def test_verify_sources_reads_a_private_diagrams_sources_from_its_evidence_file(tmp_path, module):
    """The evidence file names its diagram by its bare name, or in full."""
    sha = make_repo(tmp_path / "demo", {"report.md": "Ergebnis (結果): 0.590\n".encode()})
    evidence_file = write_evidence(
        tmp_path,
        f"""
        module = "{module}"
        allowed_files = ["demo@{sha}:report.md"]

        [[boxes]]
        label = "a"
        source = "demo@{sha}:report.md#Ergebnis (結果)"
        evidence = ["demo@{sha}:report.md#: 0.590"]

        [[boxes]]
        label = "b"
        source = "demo@{sha}:report.md#0.590"
        """,
    )
    result = run_verifier(tmp_path, PRIVATE_LANES, f"demo={tmp_path / 'demo'}", evidence_files=(evidence_file,))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "fake_diagram: 2/2 boxes verified" in result.stdout


def test_verify_sources_skips_a_private_diagram_without_its_evidence_file_and_says_why(tmp_path):
    result = run_verifier(tmp_path, PRIVATE_LANES)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip() == (
        "fake_diagram: skipped, its sources are private; pass --evidence <file> to verify its 2 boxes"
    )


def test_verify_sources_lists_every_evidence_file_mismatch(tmp_path):
    sha = make_repo(tmp_path / "demo", {"report.md": b"alpha\n", "code.py": b"alpha\n"})
    evidence_file = write_evidence(
        tmp_path,
        f"""
        module = "fake_diagram"
        allowed_files = ["demo@{sha}:report.md"]

        [[boxes]]
        label = "a"
        source = "demo@{sha}:code.py#alpha"
        evidence = ["demo@{sha}:report.md#gamma"]

        [[boxes]]
        label = "not drawn"
        source = "demo@{sha}:report.md#alpha"
        """,
    )
    result = run_verifier(tmp_path, PRIVATE_LANES, f"demo={tmp_path / 'demo'}", evidence_files=(evidence_file,))
    assert result.returncode == 1, result.stdout + result.stderr
    expected_lines = [
        "fake_diagram: 0/2 boxes verified",
        "  FAIL evidence file: an entry for 'not drawn', which the diagram does not draw",
        "  FAIL evidence file: no entry for the box 'b'",
        f"  FAIL L / 'a': 'demo@{sha}:code.py' is not one of the evidence file's allowed_files",
        f"  FAIL L / 'a': report.md at {sha} does not contain 'gamma'",
        "  FAIL L / 'b': cites no source",
    ]
    for line in expected_lines:
        assert line in result.stdout.splitlines(), result.stdout


# A [[boxes]] entry with a label and a source, for the cases below that add a line to it.
BOX_ENTRY = '[[boxes]]\nlabel = "a"\nsource = "s"'


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        pytest.param('allowed_files = "a.md"', "`allowed_files` must be a list of strings, got 'a.md'", id="string"),
        pytest.param("allowed_files = [1]", "`allowed_files` must be a list of strings, got [1]", id="number"),
        pytest.param('allowed_file = ["a.md"]', "unknown keys ['allowed_file']", id="misspelled key"),
        pytest.param('boxes = "a"', "`boxes` must be [[boxes]] tables, got 'a'", id="boxes as a string"),
        pytest.param(
            '[[boxes]]\nlabel = "a"\nsource = 1', "a [[boxes]] entry needs a `label` and a `source`", id="number source"
        ),
        pytest.param(
            f"{BOX_ENTRY}\nevidence = [1]", "the box 'a' needs a list of strings as `evidence`", id="number evidence"
        ),
        pytest.param(
            f'{BOX_ENTRY}\nevidence = "e"', "the box 'a' needs a list of strings as `evidence`", id="string evidence"
        ),
        pytest.param(
            f'{BOX_ENTRY}\nevidance = ["e"]', "unknown keys ['evidance'] in a [[boxes]] entry", id="misspelled entry"
        ),
    ],
)
def test_verify_sources_refuses_a_malformed_evidence_file_by_name(tmp_path, body, reason):
    """A value of the wrong type stops the run with the file's name and what is wrong, never a traceback."""
    evidence_file = write_evidence(tmp_path, f'module = "fake_diagram"\n{body}\n')
    result = run_verifier(tmp_path, PRIVATE_LANES, evidence_files=(evidence_file,))
    assert result.returncode == 2, result.stdout + result.stderr
    assert f"cannot read the evidence file {evidence_file}: {reason}" in result.stderr, result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "module",
    [
        pytest.param("nosuch_diagram", id="no module of that name"),
        pytest.param("box", id="a diagrams module that draws no diagram"),
        pytest.param("os", id="a module that draws no diagram"),
        pytest.param("../wafer", id="a path"),
        pytest.param(".wafer", id="a relative module name"),
        pytest.param("wafer.py", id="a file name"),
        pytest.param("diagrams.wafer", id="a dotted name outside the package"),
        pytest.param("sitetools.diagrams.box.Box", id="a name inside a diagrams module"),
    ],
)
def test_verify_sources_refuses_an_evidence_file_whose_module_names_no_diagram(tmp_path, module):
    """It once stopped with a ModuleNotFoundError traceback."""
    evidence_file = write_evidence(tmp_path, f'module = "{module}"\n')
    result = run_verifier(tmp_path, PRIVATE_LANES, evidence_files=(evidence_file,))
    assert result.returncode == 2, result.stdout + result.stderr
    reason = f"its `module` {module!r} names no diagram"
    assert f"cannot read the evidence file {evidence_file}: {reason}" in result.stderr, result.stderr
    assert "Traceback" not in result.stderr


def test_verify_sources_runs_no_code_of_a_module_outside_the_diagrams_package(tmp_path):
    """It once imported whatever module an evidence file named and refused it only then: `this` printed the Zen of
    Python first, and a module beside the evidence file that draws lanes was read as a diagram."""
    (tmp_path / "leaky.py").write_text(
        "import pathlib\npathlib.Path(__file__).with_name('imported.txt').write_text('ran')\nLANES = []\n"
    )
    for module in ("this", "leaky"):
        evidence_file = write_evidence(tmp_path, f'module = "{module}"\n')
        result = run_verifier(tmp_path, PRIVATE_LANES, evidence_files=(evidence_file,))
        assert result.returncode == 2, result.stdout + result.stderr
        assert f"its `module` {module!r} names no diagram" in result.stderr, result.stderr
        assert "Beautiful is better than ugly" not in result.stdout
    assert not (tmp_path / "imported.txt").exists()


def test_verify_sources_refuses_a_module_argument_that_names_no_diagram(tmp_path):
    command = [sys.executable, "-m", "sitetools.diagrams.verify_sources", "nosuch_diagram"]
    result = subprocess.run(command, capture_output=True, text=True, cwd=TOOLS_DIR)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "error: 'nosuch_diagram' names no diagram" in result.stderr, result.stderr
    assert "Traceback" not in result.stderr


def test_verify_sources_shows_a_diagram_modules_own_import_error(tmp_path):
    """A diagram that cannot import one of its dependencies is a real error, not a wrong name."""
    result = run_verifier(tmp_path, "import nosuch_dependency\nLANES = []\n")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "No module named 'nosuch_dependency'" in result.stderr, result.stderr


def test_verify_sources_refuses_an_evidence_file_for_a_diagram_with_public_sources(tmp_path):
    sha = make_repo(tmp_path / "demo", {"a.py": b"alpha\n"})
    evidence_file = write_evidence(
        tmp_path,
        f"""
        module = "fake_diagram"

        [[boxes]]
        label = "a"
        source = "demo@{sha}:a.py#alpha"
        """,
    )
    public_lanes = f"""
        from sitetools.diagrams.box import Box
        LANES = [("L", [Box("a", "", "demo@{sha}:a.py#alpha")])]
        """
    result = run_verifier(tmp_path, public_lanes, f"demo={tmp_path / 'demo'}", evidence_files=(evidence_file,))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "fake_diagram: FAIL its sources are in the module, so it takes no --evidence file" in result.stdout


def test_verify_sources_refuses_an_evidence_file_for_a_diagram_it_was_not_asked_to_check(tmp_path):
    evidence_file = write_evidence(tmp_path, 'module = "meichu"\n')
    result = run_verifier(tmp_path, PRIVATE_LANES, evidence_files=(evidence_file,))
    assert result.returncode == 2
    assert "an evidence file for sitetools.diagrams.meichu, which is not among the modules" in result.stderr
