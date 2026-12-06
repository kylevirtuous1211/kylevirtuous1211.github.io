"""Check that every box of a diagram is backed by the code it cites.

    uv run --directory tools python -m sitetools.diagrams.verify_sources \\
        --repo butterfly=<checkout> --repo meichu=<checkout> butterfly meichu

Each box's `source`, and each entry of its `evidence`, is `<repo-key>@<short-sha>:<path>#<needle>`.
The file is read from that commit with `git show`, so the checkout's working tree and current branch
do not matter, and `needle` is searched as bytes, so a binary file such as a pickle can be checked
for a class name without being loaded. A box with a note but no evidence fails too, so no accent
figure goes unchecked. What is checked is that each cited needle is in the code; that the label,
detail, and note say what those needles show is still a reviewer's call. Exits 1 and lists every
failure, or 0 when all pass.

A diagram whose sources are private (it sets `PRIVATE_EVIDENCE = True`, as `wafer` does) holds no
sources itself: they are in an evidence file kept outside the repo and passed with `--evidence <file>`.
Without that file the diagram is skipped, and the output says so. The file is TOML:

    module = "wafer"
    allowed_files = ["<repo-key>@<short-sha>:<path>", ...]  # optional: every source must cite one of these

    [[boxes]]
    label = "<the box's label, as drawn>"
    source = "<repo-key>@<short-sha>:<path>#<needle>"
    evidence = ["<repo-key>@<short-sha>:<path>#<needle>", ...]  # optional

Every box of the diagram needs exactly one entry, and every entry needs a box. A file with any other key, a value
of another type, or a `module` that names no diagram is refused by name before anything is checked, as is a
module argument that names no diagram. A diagram is a module of sitetools.diagrams that has LANES, named by its bare
name (`wafer`) or in full; no other module is imported, so a wrong name runs none of its code.
"""

from __future__ import annotations

import argparse
import dataclasses
import importlib
import importlib.util
import re
import subprocess
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

from sitetools.diagrams.box import Box

SOURCE_PATTERN = re.compile(r"^(?P<repo>[a-z]+)@(?P<sha>[0-9a-f]{7}):(?P<path>[^#]+)#(?P<needle>.+)$")
# The keys an evidence file and each of its [[boxes]] entries may hold (see the module docstring).
EVIDENCE_FILE_KEYS = frozenset({"module", "allowed_files", "boxes"})
BOX_ENTRY_KEYS = frozenset({"label", "source", "evidence"})
# The package whose modules draw the diagrams. `load_diagram` imports no module outside it, so an evidence file or an
# argument that names another module (a typo, or a module that prints or writes when imported) runs none of its code.
DIAGRAMS_PACKAGE = "sitetools.diagrams"
# A diagram's name: a module of DIAGRAMS_PACKAGE by its bare name (`butterfly`) or in full
# (`sitetools.diagrams.butterfly`), never a relative or a file name.
DIAGRAM_NAME = re.compile(rf"(?:{re.escape(DIAGRAMS_PACKAGE)}\.)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)")

Lanes = list[tuple[str, list[Box]]]


@dataclass(frozen=True)
class Evidence:
    """A diagram's private sources, read from an evidence file."""

    module: str
    # The box's label -> its source and its evidence.
    boxes: dict[str, tuple[str, tuple[str, ...]]]
    # `<repo-key>@<short-sha>:<path>` files that every source must cite one of; empty allows any file.
    allowed_files: frozenset[str] = frozenset()


def load_diagram(module_name: str) -> ModuleType:
    """Import the diagram module `module_name` names (DIAGRAM_NAME), which must draw a diagram (it has LANES). Raise
    ValueError when it names none, before importing anything outside DIAGRAMS_PACKAGE. A diagram module that cannot
    import one of its own dependencies is a real error, and its traceback says which."""
    name = DIAGRAM_NAME.fullmatch(module_name)
    if name is None:
        raise ValueError(f"{module_name!r} names no diagram")
    qualified_name = f"{DIAGRAMS_PACKAGE}.{name['name']}"
    if importlib.util.find_spec(qualified_name) is None:
        raise ValueError(f"{module_name!r} names no diagram")
    module = importlib.import_module(qualified_name)
    if not hasattr(module, "LANES"):
        raise ValueError(f"{module_name!r} names no diagram")
    return module


def _is_string_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def load_evidence(path: Path) -> Evidence:
    """Read an evidence file (see the module docstring); raise ValueError when it is malformed.

    A key the format does not know is malformed too: a misspelled `allowed_files` would otherwise allow any file.
    """
    with open(path, "rb") as evidence_file:
        table = tomllib.load(evidence_file)
    unknown_keys = sorted(set(table) - EVIDENCE_FILE_KEYS)
    if unknown_keys:
        raise ValueError(f"unknown keys {unknown_keys}; the file holds only {sorted(EVIDENCE_FILE_KEYS)}")
    module = table.get("module")
    if not isinstance(module, str) or not module:
        raise ValueError("the file names no `module`")
    allowed_files = table.get("allowed_files", [])
    if not _is_string_list(allowed_files):
        raise ValueError(f"`allowed_files` must be a list of strings, got {allowed_files!r}")
    entries = table.get("boxes", [])
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise ValueError(f"`boxes` must be [[boxes]] tables, got {entries!r}")
    boxes: dict[str, tuple[str, tuple[str, ...]]] = {}
    for entry in entries:
        unknown_keys = sorted(set(entry) - BOX_ENTRY_KEYS)
        if unknown_keys:
            raise ValueError(
                f"unknown keys {unknown_keys} in a [[boxes]] entry, which holds only {sorted(BOX_ENTRY_KEYS)}"
            )
        label, source, evidence = entry.get("label"), entry.get("source"), entry.get("evidence", [])
        if not isinstance(label, str) or not isinstance(source, str):
            raise ValueError(f"a [[boxes]] entry needs a `label` and a `source`, got {entry!r}")
        if not _is_string_list(evidence):
            raise ValueError(f"the box {label!r} needs a list of strings as `evidence`, got {evidence!r}")
        if label in boxes:
            raise ValueError(f"two entries for the box {label!r}")
        boxes[label] = (source, tuple(evidence))
    return Evidence(module, boxes, frozenset(allowed_files))


def apply_evidence(lanes: Lanes, evidence: Evidence) -> tuple[Lanes, list[str]]:
    """The lanes with each box's source and evidence taken from `evidence`, and every mismatch between the
    two: a box with no entry, a label drawn twice, or an entry for a box the diagram does not draw."""
    label_counts = Counter(box.label for _, boxes in lanes for box in boxes)
    problems = [f"the box {label!r} is drawn {count} times" for label, count in label_counts.items() if count > 1]
    undrawn = [label for label in evidence.boxes if label not in label_counts]
    problems += [f"an entry for {label!r}, which the diagram does not draw" for label in undrawn]
    filled_lanes = []
    for lane_name, boxes in lanes:
        filled_boxes = []
        for box in boxes:
            if box.label not in evidence.boxes:
                problems.append(f"no entry for the box {box.label!r}")
                filled_boxes.append(box)
                continue
            source, box_evidence = evidence.boxes[box.label]
            filled_boxes.append(dataclasses.replace(box, source=source, evidence=box_evidence))
        filled_lanes.append((lane_name, filled_boxes))
    return filled_lanes, problems


def _file_at_commit(checkout: Path, sha: str, path: str) -> bytes | None:
    result = subprocess.run(["git", "-C", str(checkout), "show", f"{sha}:{path}"], capture_output=True)
    if result.returncode != 0:
        return None
    return result.stdout


def _commit_exists(checkout: Path, sha: str) -> bool:
    result = subprocess.run(
        ["git", "-C", str(checkout), "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"], capture_output=True,
    )
    return result.returncode == 0


def check_box(box: Box, repos: dict[str, Path], allowed_files: frozenset[str] = frozenset()) -> list[str]:
    """Return why `box` is not backed by its source and evidence; an empty list when it is.

    When `allowed_files` is not empty, every source must also cite one of those files.
    """
    reasons = []
    if box.note and not box.evidence:
        reasons.append(f"note {box.note!r} cites no evidence")
    for source in (box.source, *box.evidence):
        reason = check_source(source, repos)
        if reason:
            reasons.append(reason)
        cited_file = source.partition("#")[0]
        if source and allowed_files and cited_file not in allowed_files:
            reasons.append(f"{cited_file!r} is not one of the evidence file's allowed_files")
    return reasons


def check_source(source: str, repos: dict[str, Path]) -> str | None:
    """Return why `source` does not hold, or None when the cited file contains its needle."""
    if not source:
        return "cites no source"
    match = SOURCE_PATTERN.match(source)
    if not match:
        return f"malformed source {source!r}"
    checkout = repos.get(match["repo"])
    if checkout is None:
        return f"no --repo given for {match['repo']!r}"
    if not _commit_exists(checkout, match["sha"]):
        return f"commit {match['sha']} is not in {checkout}"
    content = _file_at_commit(checkout, match["sha"], match["path"])
    if content is None:
        return f"{match['path']} does not exist at {match['sha']}"
    if match["needle"].encode("utf-8") not in content:
        return f"{match['path']} at {match['sha']} does not contain {match['needle']!r}"
    return None


def find_failures(
    lanes: Lanes, repos: dict[str, Path], allowed_files: frozenset[str] = frozenset(),
) -> dict[str, list[str]]:
    """Map `<lane> / <box label>` to its reasons, for every box that fails."""
    failures = {}
    for lane_name, boxes in lanes:
        # A lane name may break over two lines in the figure; here it is one line.
        one_line_name = lane_name.replace("\n", " ")
        for box in boxes:
            reasons = check_box(box, repos, allowed_files)
            if reasons:
                failures[f"{one_line_name} / {box.label!r}"] = reasons
    return failures


def _parse_repo(value: str) -> tuple[str, Path]:
    key, separator, directory = value.partition("=")
    if not separator or not key or not directory:
        raise argparse.ArgumentTypeError(f"expected <key>=<dir>, got {value!r}")
    return key, Path(directory)


def verify_module(module_name: str, module: ModuleType, repos: dict[str, Path], evidence: Evidence | None) -> int:
    """Print the result for one diagram; return how many failures it had (boxes plus evidence file mismatches)."""
    lanes = module.LANES
    box_count = sum(len(boxes) for _, boxes in lanes)
    has_private_evidence = getattr(module, "PRIVATE_EVIDENCE", False)
    if has_private_evidence and evidence is None:
        print(f"{module_name}: skipped, its sources are private; pass --evidence <file> to verify its {box_count} boxes")
        return 0
    if not has_private_evidence and evidence is not None:
        print(f"{module_name}: FAIL its sources are in the module, so it takes no --evidence file")
        return 1
    problems: list[str] = []
    allowed_files: frozenset[str] = frozenset()
    if evidence is not None:
        lanes, problems = apply_evidence(lanes, evidence)
        allowed_files = evidence.allowed_files
    failures = find_failures(lanes, repos, allowed_files)
    print(f"{module_name}: {box_count - len(failures)}/{box_count} boxes verified")
    for problem in problems:
        print(f"  FAIL evidence file: {problem}")
    for box_name, reasons in failures.items():
        for reason in reasons:
            print(f"  FAIL {box_name}: {reason}")
    return len(failures) + len(problems)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", action="append", type=_parse_repo, default=[], help="<key>=<checkout dir>")
    parser.add_argument(
        "--evidence", action="append", type=Path, default=[], help="the private evidence file of one diagram",
    )
    parser.add_argument("modules", nargs="+", help="diagram modules, e.g. butterfly meichu")
    args = parser.parse_args(argv)
    repos = dict(args.repo)

    modules = {}
    for module_name in args.modules:
        try:
            modules[module_name] = load_diagram(module_name)
        except ValueError as error:
            parser.error(str(error))
    evidence_by_module: dict[str, Evidence] = {}
    for path in args.evidence:
        try:
            evidence = load_evidence(path)
        except (OSError, ValueError, tomllib.TOMLDecodeError) as error:
            parser.error(f"cannot read the evidence file {path}: {error}")
        try:
            module_name = load_diagram(evidence.module).__name__
        except ValueError as error:
            parser.error(f"cannot read the evidence file {path}: its `module` {error}")
        if module_name in evidence_by_module:
            parser.error(f"two evidence files for {evidence.module!r}")
        evidence_by_module[module_name] = evidence
    unchecked = set(evidence_by_module) - {module.__name__ for module in modules.values()}
    if unchecked:
        parser.error(f"an evidence file for {', '.join(sorted(unchecked))}, which is not among the modules")

    failure_count = 0
    for module_name, module in modules.items():
        failure_count += verify_module(module_name, module, repos, evidence_by_module.get(module.__name__))
    return 1 if failure_count else 0


if __name__ == "__main__":
    sys.exit(main())
