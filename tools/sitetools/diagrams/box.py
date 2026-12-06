"""A numbered column of a code-traced figure, and the code that backs it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Box:
    """One numbered column of a figure drawn with `sitetools.diagrams.schematic`.

    `label` is the column's title, `detail` the plain line under its picture, and `note` an optional design decision of
    Kyle's, drawn in the accent color. `source` is `<repo-key>@<short-sha>:<path>#<needle>`: the file, at a pinned
    commit, whose text contains `needle` and so proves the step exists in the code. `evidence` holds more sources in the
    same format, one for each thing the note or detail states that `source` does not already prove; a box with a note
    must have at least one. They are checked like `source` and never drawn.

    A diagram whose sources are private (it sets `PRIVATE_EVIDENCE = True`) leaves `source` and `evidence` empty;
    `verify_sources --evidence <file>` reads them from a file kept outside the repo.
    """

    label: str
    detail: str
    source: str = ""
    note: str = ""
    evidence: tuple[str, ...] = ()
