"""Process tools/assets/manifest.toml: `uv run --directory tools python -m sitetools.import_all`."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path

from sitetools.assets import (
    GITHUB_SPEC,
    copy_document,
    fetch_source,
    import_image,
    redact_phone,
    render_pdf_page,
    transcode_video,
    video_poster,
)

SITETOOLS_DIR = Path(__file__).resolve().parent
TOOLS_DIR = SITETOOLS_DIR.parent
REPO_ROOT = TOOLS_DIR.parent
DEFAULT_MANIFEST = TOOLS_DIR / "assets" / "manifest.toml"
DEFAULT_CACHE = TOOLS_DIR / ".cache" / "sources"
DEFAULT_STATE = TOOLS_DIR / ".cache" / "import_state.json"


def _resolve_spec(spec: str, root: Path) -> str:
    """A local source under `~/` is in the user's home folder, which keeps the user's name out of the manifest;
    any other relative local source is relative to `root` (the repo), like `dest`, not to the working directory."""
    if GITHUB_SPEC.match(spec):
        return spec
    local = Path(spec).expanduser()
    if local.is_absolute():
        return str(local)
    return str(root / spec)


def _poster_path(dest: Path) -> Path:
    return dest.with_suffix(".jpg")


def _image(entry: dict, src: Path, dest: Path) -> None:
    crop = entry.get("crop")
    import_image(
        src,
        dest,
        max_width=entry.get("max_width", 1600),
        crop=tuple(crop) if crop else None,
        flip=entry.get("flip"),
        blur=[tuple(box) for box in entry.get("blur", [])],
    )


def _video(entry: dict, src: Path, dest: Path) -> None:
    crop = entry.get("crop")
    transcode_video(
        src,
        dest,
        start_s=entry.get("start_s", 0),
        duration_s=entry.get("duration_s"),
        max_width=entry.get("max_width", 1280),
        max_mb=entry.get("max_mb", 10.0),
        boomerang=entry.get("boomerang", False),
        crop=tuple(crop) if crop else None,
    )
    video_poster(dest, _poster_path(dest), at_s=entry.get("poster_s", 0.5))


def _pdf_page(entry: dict, src: Path, dest: Path) -> None:
    clip = entry.get("clip")
    render_pdf_page(
        src,
        entry.get("page", 0),
        dest,
        dpi=entry.get("dpi", 200),
        clip=tuple(clip) if clip else None,
        blur=[tuple(box) for box in entry.get("blur", [])],
    )


def _cv(entry: dict, src: Path, dest: Path) -> None:
    redact_phone(
        src,
        dest,
        pages=entry.get("pages"),
        title=entry.get("title"),
        redact=entry.get("redact"),
        has_phone=entry.get("has_phone", True),
    )


def _document(entry: dict, src: Path, dest: Path) -> None:
    copy_document(src, dest)


OPERATIONS: dict[str, Callable[[dict, Path, Path], None]] = {
    "image": _image,
    "video": _video,
    "pdf_page": _pdf_page,
    "cv": _cv,
    "document": _document,
}

# The options each table's entries take besides `src` and `dest` (see the manifest's header). Any other key is refused
# before anything is imported, so a misspelled option fails instead of being ignored: an ignored `blur` would publish
# the faces it was meant to hide.
ENTRY_OPTIONS: dict[str, frozenset[str]] = {
    "image": frozenset({"max_width", "crop", "flip", "blur"}),
    "video": frozenset({"start_s", "duration_s", "max_width", "max_mb", "poster_s", "boomerang", "crop"}),
    "pdf_page": frozenset({"page", "dpi", "clip", "blur"}),
    "cv": frozenset({"pages", "title", "redact", "has_phone"}),
    "document": frozenset(),
}


def _entry_name(kind: str, entry: dict) -> str:
    """How an error names a manifest entry: by its table and its `dest`, which no two entries share."""
    return f"[[{kind}]] entry {entry.get('dest', '(no dest)')}"


def _check_entry(kind: str, entry: dict) -> None:
    """Refuse an entry without `src` or `dest`, with an option its table does not take (ENTRY_OPTIONS), or with a
    `blur` that is not a list of boxes, a `redact` that is not a list of areas, or a `has_phone` that is not a boolean. Each box's and each area's numbers,
    and whether it is inside its image or page, are checked on import."""
    name = _entry_name(kind, entry)
    missing = [key for key in ("src", "dest") if key not in entry]
    if missing:
        raise ValueError(f"{name} has no {' or '.join(missing)}")
    unknown = sorted(set(entry) - {"src", "dest"} - ENTRY_OPTIONS[kind])
    if unknown:
        taken = ", ".join(["src", "dest", *sorted(ENTRY_OPTIONS[kind])])
        raise ValueError(f"{name} has options its table does not take: {unknown}; [[{kind}]] takes {taken}")
    blur = entry.get("blur", [])
    if not isinstance(blur, list) or not all(isinstance(box, list) for box in blur):
        raise ValueError(f"{name}: blur must be a list of boxes, each [left, top, right, bottom], not {blur!r}")
    redact = entry.get("redact", [])
    if not isinstance(redact, list) or not all(isinstance(area, list) for area in redact):
        raise ValueError(f"{name}: redact must be a list of areas, each [page, left, top, right, bottom], not {redact!r}")
    if not isinstance(entry.get("has_phone", True), bool):
        raise ValueError(f"{name}: has_phone must be true or false, not {entry['has_phone']!r}")


def _outputs(kind: str, dest: Path) -> list[Path]:
    """Every file an entry writes; a video also writes its poster."""
    if kind == "video":
        return [dest, _poster_path(dest)]
    return [dest]


def _tool_version() -> str:
    """A fingerprint of the sitetools code, so a fix to the pipeline (say, the phone redaction) rebuilds every output."""
    digest = hashlib.sha256()
    for module in sorted(SITETOOLS_DIR.glob("*.py")):
        digest.update(module.name.encode())
        # Normalise line endings so a checkout with CRLF gives the same fingerprint.
        digest.update(module.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def _build_record(entry: dict, tool_version: str) -> dict:
    return {"entry": entry, "tool_version": tool_version}


def _is_fresh(outputs: list[Path], src: Path, expected_record: dict, recorded: dict | None) -> bool:
    """Fresh when every output exists, is newer than the source, and was built from these options by this code."""
    if recorded != expected_record:
        return False
    source_mtime = src.stat().st_mtime
    return all(output.exists() and output.stat().st_mtime > source_mtime for output in outputs)


def _load_state(state_file: Path) -> dict:
    if not state_file.exists():
        return {}
    return json.loads(state_file.read_text(encoding="utf-8"))


def _save_state(state_file: Path, state: dict) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


def import_all(manifest: Path, root: Path, cache_dir: Path, state_file: Path = DEFAULT_STATE) -> int:
    """Run every manifest entry that is missing an output, has a newer source, or changed options; return how many ran.

    `state_file` records the options and the sitetools code each output was built with, so editing an
    entry or the pipeline rebuilds it.
    """
    with open(manifest, "rb") as manifest_file:
        tables = tomllib.load(manifest_file)

    unknown = set(tables) - set(OPERATIONS)
    if unknown:
        raise ValueError(f"unknown manifest tables: {sorted(unknown)}")
    for kind, entries in tables.items():
        for entry in entries:
            _check_entry(kind, entry)

    state = _load_state(state_file)
    tool_version = _tool_version()
    processed = 0
    for kind, operation in OPERATIONS.items():
        for entry in tables.get(kind, []):
            src = fetch_source(_resolve_spec(entry["src"], root), cache_dir)
            dest = root / entry["dest"]
            state_key = f"{kind}:{entry['dest']}"
            record = _build_record(entry, tool_version)
            if _is_fresh(_outputs(kind, dest), src, record, state.get(state_key)):
                print(f"skip {kind} {entry['dest']}")
                continue
            print(f"{kind} {entry['src']} -> {entry['dest']}")
            try:
                operation(entry, src, dest)
            except ValueError as error:
                raise ValueError(f"{_entry_name(kind, entry)}: {error}") from error
            state[state_key] = record
            # Save after each entry so an interrupted run keeps the work already done.
            _save_state(state_file, state)
            processed += 1
    return processed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="destinations are relative to this directory")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE, help="records the options and code each output was built with")
    arguments = parser.parse_args(argv)
    processed = import_all(arguments.manifest, arguments.root, arguments.cache, arguments.state)
    print(f"done: {processed} processed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
