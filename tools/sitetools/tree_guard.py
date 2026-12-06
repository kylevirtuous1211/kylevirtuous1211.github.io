"""Privacy guard over every file the public repo would publish.

    uv run --directory tools python -m sitetools.tree_guard [--root <repo>]

It reads every path that `git ls-files` lists, tracked or untracked but not ignored (so a file is checked before
anyone commits it), except under docs/superpowers/, the development notes that stay out of the public repo. It
fails on:

- an absolute path in a user's home folder, which names a local user: Windows (`C:\\Users\\<name>`, and as Git
  Bash, WSL, or Cygwin writes it, `/c/Users/<name>`, `/mnt/c/...`, `/cygdrive/c/...`), macOS (`/Users/<name>`),
  Linux (`/home/<name>`), and a WSL distro's Linux home as Windows writes it
  (`\\\\wsl.localhost\\<distro>\\home\\<name>`, `\\\\wsl$\\...`), also in a JSON string (`\\/home\\/<name>`), right
  after a string's escape (`\\n/home/<name>`), or URL-encoded; write `~/...` instead. The GitHub Actions runner's `/home/runner` names no person and is allowed;
- the em dash (U+2014), which the site never uses;
- a phone number (sitetools.assets.phone_spans: PHONE_PATTERNS with at least MIN_PHONE_DIGITS digits, and a Taiwan
  mobile number in any grouping of its digits);
- an email address other than the public one, apart from the domains reserved for examples and tests;
- a private word from $SITE_PRIVATE_WORDS (see sitetools.privacy), when it is set.

In the public repo, where CI sets $SITE_PUBLIC_REPO, it also fails on any path under docs/superpowers/, and on any
asset whose decision in tools/assets/REVIEW.md is still Pending: an asset waits on one when it may hold what must not
be published, so the site cannot ship until it is decided. The development repo, which keeps its notes and its open
decisions, never sets that variable; a run there prints how many decisions are pending.

A text file is read as UTF-8. A binary file (one with a NUL byte or that is not UTF-8) is read as Latin-1 and as
UTF-16LE, and searched only for what random bytes cannot spell by chance: home paths, addresses that look like one
people write (BINARY_EMAIL_PATTERN), phone numbers, and the long private words in each encoding that writes them in
MIN_BINARY_WORD_BYTES or more (see sitetools.privacy). What a data URI in a text holds (base64 or percent-encoded, see
sitetools.privacy.data_uris) is read too, as text when it decodes as text and else as a binary file, and reported at
the URI's line. File names are checked like text. Each problem is printed as
`<path>:<line>: <what>`, and since CI logs are public, never with a private word, a home folder's user name, a
whole phone number, or a whole address in it, nor in its path; the exit code is 1 when there is one, else 0.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from sitetools.assets import phone_spans
from sitetools.privacy import (
    PRIVATE_WORDS_ENV,
    PUBLIC_EMAIL,
    data_uris,
    masked_address,
    masked_phone,
    masked_private_words,
    private_word_offsets,
    private_words,
    private_words_in_bytes,
    private_words_required,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
# Set (to anything) in the public repo's CI, and nowhere else: it marks the repo the site is published from.
PUBLIC_REPO_ENV = "SITE_PUBLIC_REPO"
# The development plan and spec, which stay in the local repo and are never published: the public repo ignores the
# folder, and its CI fails on any file in it.
PRIVATE_NOTES_DIR = "docs/superpowers/"
# The asset review log: one table row per published file (or rejected candidate), its last cell the decision.
REVIEW_LOG = "tools/assets/REVIEW.md"
PENDING_DECISION = "Pending"
EM_DASH = "\u2014"
# A path separator: a slash or a backslash, doubled in an escaped string, or URL-encoded.
SEPARATOR = r"(?:[\\/]|%2[Ff]|%5[Cc])+"
# A forward slash, also as a JSON string escapes it (`\/`, or `\\\/` escaped twice), or URL-encoded.
SLASH = r"(?:\\*/|%2[Ff])"
# A string's escape (`\n`, `\t`), which JSON.stringify writes between the lines of a log or a list of files
# ("first line\n/home/<name>/x"), so a path may start right after one, as a private word may (sitetools.privacy).
AFTER_ESCAPE = r"(?<=\\[A-Za-z])"
# A URL-encoded separator, after which a path may start too (`file%3A%2F%2F%2FUsers%2F<name>`).
AFTER_ENCODED_SEPARATOR = r"(?<=%2[Ff]|%5[Cc])"
# Where a path from a root starts: not inside a word, a dotted name, or a longer path, but maybe after an escape or an
# encoded separator.
PATH_START = rf"(?:(?<![\w.\\-])|{AFTER_ESCAPE}|{AFTER_ENCODED_SEPARATOR})"
# A home folder with a user's name in it. The separator before `Users` or `home` must start the path, so a relative
# `src/assets/home/photo.jpg` or `src/c/Users-guide` is not one, nor is it in a JSON string (`src\/assets\/home\/x`,
# where the letter before `\/home` ends a folder's name, not an escape).
HOME_PATH_PATTERNS = (
    # Windows: `C:\Users\<name>`, also with forward or doubled slashes, or URL-encoded (`C%3A%5CUsers%5C<name>`).
    re.compile(
        rf"(?:(?<![A-Za-z0-9])|{AFTER_ESCAPE}|{AFTER_ENCODED_SEPARATOR})[A-Za-z](?::|%3A){SEPARATOR}Users{SEPARATOR}"
        r"(?P<user>[^\\/\s\"'`<>|:*?%]+)",
        re.IGNORECASE,
    ),
    # Windows as Git Bash (MSYS), WSL, and Cygwin mount it: `/c/Users/<name>`, `/mnt/c/...`, `/cygdrive/c/...`, also
    # in a JSON string (`\/c\/Users\/<name>`).
    re.compile(
        rf"{PATH_START}(?:{SLASH}mnt|{SLASH}cygdrive)?{SLASH}[A-Za-z]{SLASH}Users{SLASH}(?P<user>[\w.-]+)",
        re.IGNORECASE,
    ),
    # Windows without a drive letter: `\Users\<name>`.
    re.compile(rf"{PATH_START}\\+Users\\+(?P<user>[\w.-]+)", re.IGNORECASE),
    # macOS (`/Users/<name>`) and Linux (`/home/<name>`), also in a JSON string (`\/Users\/<name>`) or URL-encoded.
    re.compile(rf"{PATH_START}{SLASH}Users{SLASH}(?P<user>[\w.-]+)"),
    re.compile(rf"{PATH_START}{SLASH}home{SLASH}(?P<user>[\w.-]+)"),
    # A WSL distro's Linux home folder as Windows (Explorer, VS Code, Docker Desktop) writes it:
    # `\\wsl.localhost\<distro>\home\<name>` or `\\wsl$\<distro>\home\<name>`, also with forward or doubled slashes,
    # or URL-encoded. It starts with two separators, as every network path does, so a relative `notes\wsl$\...` is not
    # one.
    re.compile(
        rf"(?:(?<![\w.\\/%-])|{AFTER_ESCAPE})(?:[\\/]|%2[Ff]|%5[Cc]){{2,}}wsl(?:\.localhost|\$|%24){SEPARATOR}"
        rf"[^\\/\s\"'`<>|:*?%]+{SEPARATOR}home{SEPARATOR}(?P<user>[\w.-]+)",
        re.IGNORECASE,
    ),
)
# GitHub-hosted runners run as `runner`, so CI output captured on the site shows `/home/runner/work/...`.
ALLOWED_HOME_USERS = frozenset({"runner"})
# A domain must end in letters, so a package pin such as `astro@7.4.10` is not an address.
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
# RFC 2606 reserves these for examples and tests, so an address there belongs to no one.
RESERVED_EMAIL_DOMAINS = frozenset({"example.com", "example.net", "example.org"})
RESERVED_EMAIL_TOP_LEVEL_DOMAINS = frozenset({"example", "invalid", "localhost", "test"})
# In a binary file the pattern above matches random bytes (it does in one of this site's photos), so there an address
# must look like one people write: two or more ASCII characters before the @, ASCII domain labels, and a top-level
# domain that mail uses. Random bytes do not spell that by chance in any file here. tests/dist/dist-guards.spec.ts
# searches the built site's files with the same pattern.
MAIL_TOP_LEVEL_DOMAINS = (
    "com", "net", "org", "edu", "gov", "info", "io", "ai", "dev", "app", "me", "co",
    "tw", "cn", "hk", "jp", "kr", "sg", "uk", "de", "us",
)  # fmt: skip
BINARY_EMAIL_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._%+-]*[A-Za-z0-9]@(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+"
    rf"(?:{'|'.join(MAIL_TOP_LEVEL_DOMAINS)})(?![A-Za-z0-9-])",
    re.IGNORECASE,
)


def _listed_paths(root: Path) -> list[str]:
    """Every path git would commit: tracked, or untracked but not ignored."""
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True,
        check=True,
    )
    return sorted({path.decode("utf-8") for path in result.stdout.split(b"\0") if path})


def published_paths(root: Path) -> list[str]:
    """Every path the public repo would hold: tracked, or untracked but not ignored, outside PRIVATE_NOTES_DIR."""
    return [path for path in _listed_paths(root) if not path.startswith(PRIVATE_NOTES_DIR)]


def published_files(root: Path) -> list[str]:
    """Every path of `published_paths` that is a file on disk: a tracked file deleted in the working tree but not yet
    from the index (as after deleting an asset, before `git rm`) has nothing to read."""
    return [path for path in published_paths(root) if (root / path).is_file()]


def private_notes_paths(root: Path) -> list[str]:
    """Every path under PRIVATE_NOTES_DIR that git would commit, which the public repo must not hold."""
    return [path for path in _listed_paths(root) if path.startswith(PRIVATE_NOTES_DIR)]


def _is_allowed_email(address: str) -> bool:
    if address.lower() == PUBLIC_EMAIL:
        return True
    domain = address.rpartition("@")[2].lower()
    return domain in RESERVED_EMAIL_DOMAINS or domain.rpartition(".")[2] in RESERVED_EMAIL_TOP_LEVEL_DOMAINS


def _home_paths(text: str) -> list[re.Match[str]]:
    """Every home folder path in `text`, each once: `/Users/<name>` inside `C:/Users/<name>` is the same path."""
    matches = sorted(
        (match for pattern in HOME_PATH_PATTERNS for match in pattern.finditer(text)),
        key=lambda match: (match.start(), -match.end()),
    )
    paths: list[re.Match[str]] = []
    for match in matches:
        if paths and match.start() < paths[-1].end():
            continue
        paths.append(match)
    return [match for match in paths if match["user"] not in ALLOWED_HOME_USERS]


def _home_path_problem(match: re.Match[str]) -> str:
    """A home folder path with its user name starred out (see sitetools.privacy on why guards mask what they find)."""
    return f"home folder path {match.string[match.start() : match.start('user')] + '***'!r}"


def shown_path(path: str, words: list[str]) -> str:
    """A path as the guard prints it: with every home folder's user name and every private word in it starred out,
    since a file's name can hold either, and CI logs are public."""
    shown = path
    for match in reversed(_home_paths(path)):
        shown = shown[: match.start("user")] + "***" + shown[match.end("user") :]
    return masked_private_words(shown, words)


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _data_uri_problems(text: str, words: list[str]) -> list[tuple[int, str]]:
    """(line, what) for every problem in what the data URIs in `text` hold (sitetools.privacy.data_uris), at the line
    each starts on: a payload that decodes as text is read by the text rules (its own data URIs too), and any other by
    the binary rules. The outer text's rules read the URI as written, and the private-word rule blanks a base64 one as
    random text, so neither sees what it holds."""
    problems = []
    for uri in data_uris(text):
        if uri.data is None:
            continue
        payload_text = decoded_text(uri.data)
        if payload_text is None:
            found = binary_problems(uri.data, words)
        else:
            found = [what for _, what in text_problems(payload_text, words)]
        problems += [(_line_of(text, uri.start), f"{what} in a data URI") for what in found]
    return problems


def text_problems(text: str, words: list[str]) -> list[tuple[int, str]]:
    """(line, what) for every problem in a text file's content or a path, and in what its data URIs hold."""
    problems = [(_line_of(text, match.start()), _home_path_problem(match)) for match in _home_paths(text)]
    problems += [(_line_of(text, match.start()), "em dash (U+2014)") for match in re.finditer(EM_DASH, text)]
    problems += [
        (_line_of(text, start), f"phone number {masked_phone(text[start:end])}") for start, end in phone_spans(text)
    ]
    problems += [
        (_line_of(text, match.start()), f"address {masked_address(match[0])}")
        for match in EMAIL_PATTERN.finditer(text)
        if not _is_allowed_email(match[0])
    ]
    # The line is enough to find a private word; the output never spells it.
    problems += [(_line_of(text, offset), label) for offset, label in private_word_offsets(text, words)]
    problems += _data_uri_problems(text, words)
    return sorted(problems)


def _binary_views(data: bytes) -> list[tuple[str, str]]:
    """(suffix, text): a binary file's bytes read as text in each encoding its metadata may use. Latin-1 reads one
    character per byte, so ASCII and UTF-8 text reads as written; UTF-16LE, how Windows writes a photo's EXIF title,
    comment, and author, is read from an even and from an odd byte."""
    as_utf16 = [data[start:].decode("utf-16-le", errors="replace") for start in (0, 1)]
    return [("", data.decode("latin-1"))] + [(" in UTF-16LE", text) for text in as_utf16]


def binary_problems(data: bytes, words: list[str]) -> list[str]:
    """What a binary file's bytes hold: home paths, addresses but the allowed ones, phones, longer private words."""
    problems = []
    for suffix, text in _binary_views(data):
        found = [_home_path_problem(match) for match in _home_paths(text)]
        found += [
            f"address {masked_address(match[0])}"
            for match in BINARY_EMAIL_PATTERN.finditer(text)
            if not _is_allowed_email(match[0])
        ]
        found += [f"phone number {masked_phone(text[start:end])}" for start, end in phone_spans(text)]
        problems += [what + suffix for what in found]
    return problems + private_words_in_bytes(data, words)


def decoded_text(data: bytes) -> str | None:
    """The file's text, or None for a binary file."""
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def find_problems(root: Path, paths: list[str], words: list[str]) -> list[str]:
    """Every problem in these files of `root`, as `<path>:<line>: <what>` (or `<path>: <what>` for a binary file)."""
    problems = []
    for path in paths:
        shown = shown_path(path, words)
        problems += [f"{shown} (its name): {what}" for _, what in text_problems(path, words)]
        file = root / path
        if not file.is_file():
            # Deleted in the working tree, or a submodule: nothing to read.
            continue
        data = file.read_bytes()
        text = decoded_text(data)
        if text is None:
            problems += [f"{shown}: {what}" for what in binary_problems(data, words)]
            continue
        problems += [f"{shown}:{line}: {what}" for line, what in text_problems(text, words)]
    return problems


def in_public_repo() -> bool:
    """Whether this is the public repo ($SITE_PUBLIC_REPO set, as its CI sets it), not the development repo."""
    return bool(os.environ.get(PUBLIC_REPO_ENV))


def review_decisions(root: Path) -> list[tuple[int, str, str]]:
    """(line, file, decision) for every row of REVIEW_LOG's table; none if the repo has no log."""
    log = root / REVIEW_LOG
    if not log.is_file():
        return []
    decisions = []
    for line_number, line in enumerate(log.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        # The header row and the row of dashes under it.
        if cells[0] == "File" or set(cells[0]) <= {"-", ":"}:
            continue
        decisions.append((line_number, cells[0].strip("`"), cells[-1]))
    return decisions


def pending_reviews(root: Path) -> list[tuple[int, str]]:
    """(line, file) for every asset in REVIEW_LOG whose decision is still pending."""
    return [(line, file) for line, file, decision in review_decisions(root) if decision.startswith(PENDING_DECISION)]


def public_repo_problems(root: Path, words: list[str]) -> list[str]:
    """In the public repo (see `in_public_repo`), one problem per path under PRIVATE_NOTES_DIR and one per asset still
    pending review; elsewhere none, since the development repo keeps its notes and its open decisions."""
    if not in_public_repo():
        return []
    problems = [
        f"{shown_path(path, words)}: development notes, which the public repo must not hold"
        for path in private_notes_paths(root)
    ]
    problems += [
        f"{REVIEW_LOG}:{line}: {masked_private_words(file, words)} is pending review, so the site cannot ship it yet"
        for line, file in pending_reviews(root)
    ]
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="the repo to check (default: this one)")
    arguments = parser.parse_args(argv)
    # A problem quotes text in any script; a console that cannot show a character gets an escape, not a crash.
    sys.stdout.reconfigure(errors="backslashreplace")

    try:
        words, word_list_problems = private_words(), []
    except ValueError as error:
        # The rest still runs; the list's own problem fails the guard.
        words, word_list_problems = [], [str(error)]
    paths = published_paths(arguments.root)
    problems = word_list_problems + public_repo_problems(arguments.root, words)
    problems += find_problems(arguments.root, paths, words)
    if not words and not word_list_problems and private_words_required():
        problems.append(f"${PRIVATE_WORDS_ENV} is empty; CI sets it from the repository secret of that name")
    if words:
        # A count, never a word: a list that is not comma-separated shows here as fewer words than the secret holds.
        print(f"private words: searching for {len(words)}")
    elif not word_list_problems:
        print(f"private words: not searched; set {PRIVATE_WORDS_ENV} (comma-separated) to search for them")
    pending = pending_reviews(arguments.root)
    if pending and not in_public_repo():
        plural = "" if len(pending) == 1 else "s"
        lines = ", ".join(str(line) for line, _ in pending)
        print(
            f"asset review: {len(pending)} decision{plural} pending in {REVIEW_LOG} (line{plural} {lines}); "
            "the public repo fails until each is decided"
        )
    for problem in problems:
        print(f"FAIL {problem}")
    files = f"{len(paths)} file{'' if len(paths) == 1 else 's'}"
    print(f"tree guard: {files} checked, {len(problems)} problem{'' if len(problems) == 1 else 's'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
