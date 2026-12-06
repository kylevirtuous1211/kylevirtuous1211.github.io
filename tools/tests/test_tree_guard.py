"""The tree guard (sitetools.tree_guard): this repo's own files, and a throwaway git repo with every kind of leak
planted in it. Every planted value is joined from parts, so this file holds none of them itself."""

import base64
import os
import subprocess
import sys
import urllib.parse
from pathlib import Path

import pytest

from planted_phones import (
    LOCAL_MOBILE,
    LOCAL_MOBILE_EN_DASHED,
    LOCAL_MOBILE_FULLWIDTH,
    LOCAL_MOBILE_PARENTHESIZED,
    LOCAL_MOBILE_SPACED,
    OTHER_INTERNATIONAL_MOBILE,
)
from sitetools.privacy import (
    MISFORMATTED_WORD,
    PRIVATE_WORDS_ENV,
    REQUIRE_PRIVATE_WORDS_ENV,
    masked_private_words,
    private_words,
    private_words_required,
)
from sitetools.tree_guard import (
    PUBLIC_REPO_ENV,
    REPO_ROOT,
    REVIEW_LOG,
    find_problems,
    in_public_repo,
    pending_reviews,
    public_repo_problems,
    published_paths,
    review_decisions,
)

TOOLS_DIR = Path(__file__).resolve().parents[1]
BACKSLASH = "\\"
WINDOWS_HOME = "C:" + BACKSLASH + "Users" + BACKSLASH + "someone" + BACKSLASH + "Downloads" + BACKSLASH + "cv.pdf"
ESCAPED_WINDOWS_HOME = "D:" + BACKSLASH * 2 + "Users" + BACKSLASH * 2 + "someone"
FORWARD_SLASH_WINDOWS_HOME = "c:/" + "users/someone/site"
MACOS_HOME = "/" + "Users/someone/notes.txt"
LINUX_HOME = "/" + "home/someone/.bashrc"
# Windows home folders as Git Bash (MSYS), WSL, and Cygwin write them, without a drive letter, and URL-encoded.
MSYS_HOME = "/" + "c/Users/someone/personal-site"
WSL_HOME = "/mnt/" + "c/users/someone/Downloads"
CYGWIN_HOME = "/cygdrive/" + "c/Users/someone/x"
DRIVELESS_HOME = BACKSLASH + "Users" + BACKSLASH + "someone" + BACKSLASH + "x"
URL_ENCODED_HOME = "C%3A%5C" + "Users%5Csomeone%5Ccv.pdf"
# A WSL distro's Linux home folder as Windows Explorer, VS Code, and Docker Desktop write it.
WSL_UNC_HOME = BACKSLASH * 2 + "wsl.localhost" + BACKSLASH + "Ubuntu" + BACKSLASH + "home" + BACKSLASH + "someone"
WSL_DOLLAR_HOME = BACKSLASH * 2 + "wsl$" + BACKSLASH + "Ubuntu-22.04" + BACKSLASH + "home" + BACKSLASH + "someone"
WSL_FORWARD_SLASH_HOME = "//" + "wsl.localhost/Debian/" + "home/someone/site"
# Home folders in a JSON string, which escapes every forward slash (`\/`), as a captured config or log may hold them.
JSON_MACOS_HOME = BACKSLASH + "/" + "Users" + BACKSLASH + "/someone" + BACKSLASH + "/notes.txt"
JSON_LINUX_HOME = BACKSLASH + "/" + "home" + BACKSLASH + "/someone" + BACKSLASH + "/.bashrc"
JSON_MSYS_HOME = BACKSLASH + "/c" + BACKSLASH + "/" + "Users" + BACKSLASH + "/someone"
# A string's escape before a home folder, as JSON.stringify writes a multi-line log or a list of files.
LINE_BREAK_ESCAPE = BACKSLASH + "n"
TAB_ESCAPE = BACKSLASH + "t"
# Home folders in a URL-encoded file URL.
ENCODED_FILE_URL_HOME = "%2F" + "Users%2Fsomeone%2Fnotes.txt"
ENCODED_WINDOWS_FILE_URL_HOME = "C%3A%2F" + "Users%2Fsomeone%2Fcv.pdf"
EM_DASH = "\u2014"
OTHER_ADDRESS = "someone" + "@" + "elsewhere.com"
OTHER_GMAIL = "someone.else" + "@" + "gmail.com"
PUBLIC_ADDRESS = "kylechen.ankai" + "@" + "gmail.com"


def starred(home_path: str) -> str:
    """How the guard prints a planted home path: up to the user name, which it stars out."""
    return home_path.partition("someone")[0] + "***"


def run_guard(
    root: Path, words: str | None = None, require: bool = False, public: bool = False
) -> subprocess.CompletedProcess:
    settings = (PRIVATE_WORDS_ENV, REQUIRE_PRIVATE_WORDS_ENV, PUBLIC_REPO_ENV)
    environment = {key: value for key, value in os.environ.items() if key not in settings}
    # The output names files and text in any script; read it as UTF-8 whatever the console's code page.
    environment["PYTHONIOENCODING"] = "utf-8"
    if words is not None:
        environment[PRIVATE_WORDS_ENV] = words
    if require:
        environment[REQUIRE_PRIVATE_WORDS_ENV] = "1"
    if public:
        environment[PUBLIC_REPO_ENV] = "1"
    command = [sys.executable, "-m", "sitetools.tree_guard", "--root", str(root)]
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", env=environment, cwd=TOOLS_DIR)


def make_repo(root: Path, files: dict[str, bytes], untracked: dict[str, bytes] | None = None) -> Path:
    """A git repo with `files` committed and `untracked` left in the working tree."""
    root.mkdir()
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    # Store the files as written, whatever the machine's line-ending setting.
    subprocess.run(["git", "-C", str(root), "config", "core.autocrlf", "false"], check=True)
    for name, content in {**files, **(untracked or {})}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    subprocess.run(["git", "-C", str(root), "add", "--", *files], check=True)
    return root


def masked_tree_problems(root: Path, paths: list[str]) -> list[str]:
    """Every problem but a private word in `paths`, as the public-tree test prints it. The search runs without the
    private words (test_the_public_tree_names_no_private_word looks for them), but a path can still hold one, and CI
    logs are public, so each problem is printed with the private words starred out."""
    words = private_words()
    return [masked_private_words(problem, words) for problem in find_problems(root, paths, words=[])]


def test_the_public_tree_has_no_home_path_em_dash_phone_or_private_address():
    paths = published_paths(REPO_ROOT)
    # The listing must see the repo: the site, the tools, and this file, but nothing under docs/superpowers/.
    assert "src/pages/index.astro" in paths and "tools/tests/test_tree_guard.py" in paths
    assert not any(path.startswith("docs/superpowers/") for path in paths)
    problems = masked_tree_problems(REPO_ROOT, paths)
    if problems:
        # No traceback: pytest would print the unmasked problems with it.
        pytest.fail("\n".join(problems), pytrace=False)


def test_the_public_tree_test_stars_out_a_private_word_in_a_path(tmp_path, monkeypatch):
    monkeypatch.setenv(PRIVATE_WORDS_ENV, "zorblat")
    name = "notes/zorblat-plan.md"
    repo = make_repo(tmp_path / "repo", {name: "a \u2014 b\n".encode()})
    problems = masked_tree_problems(repo, [name])
    assert len(problems) == 1
    assert "zorblat" not in problems[0] and "***" in problems[0]


def test_the_public_repo_holds_no_development_note_and_no_asset_pending_review():
    # The review log must parse, or a pending decision would slip past: it has a row for every published asset.
    assert len(review_decisions(REPO_ROOT)) >= 30
    pending = pending_reviews(REPO_ROOT)
    if pending and not in_public_repo():
        lines = ", ".join(str(line) for line, _ in pending)
        pytest.skip(f"asset decisions pending in {REVIEW_LOG}, lines {lines}: the public repo fails until each is decided")
    # Locally this holds trivially; in the public repo, where CI sets the variable, it is the launch gate.
    assert public_repo_problems(REPO_ROOT, private_words()) == []


def test_the_public_tree_names_no_private_word():
    words = private_words()
    if not words:
        if private_words_required():
            pytest.fail(f"${PRIVATE_WORDS_ENV} is empty; CI sets it from the repository secret of that name")
        pytest.skip(f"set {PRIVATE_WORDS_ENV} (comma-separated) to search the public tree for the private words")
    assert find_problems(REPO_ROOT, published_paths(REPO_ROOT), words) == []


def test_the_guard_finds_every_kind_of_leak(tmp_path):
    leaky_text = "\n".join(
        [
            f"cv: {WINDOWS_HOME}",
            f"json: {ESCAPED_WINDOWS_HOME}",
            f"forward slashes: {FORWARD_SLASH_WINDOWS_HOME}",
            f"mac: {MACOS_HOME}",
            f"linux: file://{LINUX_HOME}",
            f"git bash: cd {MSYS_HOME}",
            f"wsl: {WSL_HOME}",
            f"cygwin: {CYGWIN_HOME}",
            f"no drive: {DRIVELESS_HOME}",
            f"url: ?file={URL_ENCODED_HOME}",
            f"a{EM_DASH}b",
            f"call {LOCAL_MOBILE_SPACED}",
            f"write to {OTHER_ADDRESS}",
            "the Zorblat_notes file",
            f"wsl from windows: {WSL_UNC_HOME}",
            f"older wsl: {WSL_DOLLAR_HOME}",
            f"wsl, forward slashes: file:{WSL_FORWARD_SLASH_HOME}",
            f"wsl, escaped: {WSL_UNC_HOME.replace(BACKSLASH, BACKSLASH * 2)}",
            f"phone, regrouped: {LOCAL_MOBILE_PARENTHESIZED} 2026",
            f"phone, fullwidth: 電話：{LOCAL_MOBILE_FULLWIDTH}",
            f"phone, en dashes: {LOCAL_MOBILE_EN_DASHED}",
            f"phone, after Chinese text: 手機{LOCAL_MOBILE}",
            f'json: {{"mac": "{JSON_MACOS_HOME}", "linux": "{JSON_LINUX_HOME}", "git bash": "{JSON_MSYS_HOME}"}}',
            f'json, after a line break: {{"log": "first line{LINE_BREAK_ESCAPE}{JSON_LINUX_HOME}"}}',
            f'a string, after a line break: "error{LINE_BREAK_ESCAPE}{MACOS_HOME}"',
            f'json, after a tab: "a{TAB_ESCAPE}{JSON_MSYS_HOME}"',
            f'json, windows: "a{LINE_BREAK_ESCAPE}{ESCAPED_WINDOWS_HOME}"',
            f'json, no drive: "a{LINE_BREAK_ESCAPE}{DRIVELESS_HOME.replace(BACKSLASH, BACKSLASH * 2)}"',
            f'json, wsl: "a{LINE_BREAK_ESCAPE}{WSL_UNC_HOME.replace(BACKSLASH, BACKSLASH * 2)}"',
            f"encoded file urls: file%3A%2F%2F{ENCODED_FILE_URL_HOME}, file%3A%2F%2F%2F{ENCODED_WINDOWS_FILE_URL_HOME}",
        ]
    )
    repo = make_repo(
        tmp_path / "repo",
        {
            "notes.md": leaky_text.encode(),
            "photo.jpg": b"\xff\xd8\x00 " + OTHER_GMAIL.encode() + b" \x00" + "zorblat".encode("utf-16-le") + b"\xff",
            # EXIF and XMP text: an address in plain bytes, and a home path and an address in UTF-16LE (as Windows
            # writes a photo's title and author), the address starting on an odd byte.
            "scan.png": (
                b"\x89PNG\x00 author: "
                + OTHER_ADDRESS.encode()
                + b" \x00"
                + WINDOWS_HOME.encode("utf-16-le")
                + b"\x00\x07"
                + OTHER_ADDRESS.encode("utf-16-le")
                + b"\xff"
            ),
            f"a{EM_DASH}name.txt": b"fine\n",
            # A file's name can hold a private word or a user name too, which the guard prints starred out.
            "Zorblat-notes.txt": f"a{EM_DASH}b\n".encode(),
            URL_ENCODED_HOME.replace(".pdf", ".txt"): b"fine\n",
        },
        untracked={"draft.txt": f"phone {OTHER_INTERNATIONAL_MOBILE}\n".encode()},
    )
    result = run_guard(repo, words="qz-unused,zorblat")
    assert result.returncode == 1, result.stdout + result.stderr
    expected = [
        f"FAIL notes.md:1: home folder path {starred(WINDOWS_HOME)!r}",
        f"FAIL notes.md:2: home folder path {starred(ESCAPED_WINDOWS_HOME)!r}",
        f"FAIL notes.md:3: home folder path {starred(FORWARD_SLASH_WINDOWS_HOME)!r}",
        f"FAIL notes.md:4: home folder path {starred(MACOS_HOME)!r}",
        f"FAIL notes.md:5: home folder path {starred(LINUX_HOME)!r}",
        f"FAIL notes.md:6: home folder path {starred(MSYS_HOME)!r}",
        f"FAIL notes.md:7: home folder path {starred(WSL_HOME)!r}",
        f"FAIL notes.md:8: home folder path {starred(CYGWIN_HOME)!r}",
        f"FAIL notes.md:9: home folder path {starred(DRIVELESS_HOME)!r}",
        f"FAIL notes.md:10: home folder path {starred(URL_ENCODED_HOME)!r}",
        "FAIL notes.md:11: em dash (U+2014)",
        f"FAIL notes.md:12: phone number ending in {LOCAL_MOBILE_SPACED[-2:]}",
        "FAIL notes.md:13: address ***@***.com",
        "FAIL notes.md:14: private word 2 of 2",
        f"FAIL notes.md:15: home folder path {starred(WSL_UNC_HOME)!r}",
        f"FAIL notes.md:16: home folder path {starred(WSL_DOLLAR_HOME)!r}",
        f"FAIL notes.md:17: home folder path {starred(WSL_FORWARD_SLASH_HOME)!r}",
        f"FAIL notes.md:18: home folder path {starred(WSL_UNC_HOME.replace(BACKSLASH, BACKSLASH * 2))!r}",
        f"FAIL notes.md:19: phone number ending in {LOCAL_MOBILE_PARENTHESIZED[-2:]}",
        f"FAIL notes.md:20: phone number ending in {LOCAL_MOBILE[-2:]}",
        f"FAIL notes.md:21: phone number ending in {LOCAL_MOBILE[-2:]}",
        f"FAIL notes.md:22: phone number ending in {LOCAL_MOBILE[-2:]}",
        f"FAIL notes.md:23: home folder path {starred(JSON_MACOS_HOME)!r}",
        f"FAIL notes.md:23: home folder path {starred(JSON_LINUX_HOME)!r}",
        f"FAIL notes.md:23: home folder path {starred(JSON_MSYS_HOME)!r}",
        f"FAIL notes.md:24: home folder path {starred(JSON_LINUX_HOME)!r}",
        f"FAIL notes.md:25: home folder path {starred(MACOS_HOME)!r}",
        f"FAIL notes.md:26: home folder path {starred(JSON_MSYS_HOME)!r}",
        f"FAIL notes.md:27: home folder path {starred(ESCAPED_WINDOWS_HOME)!r}",
        f"FAIL notes.md:28: home folder path {starred(DRIVELESS_HOME.replace(BACKSLASH, BACKSLASH * 2))!r}",
        f"FAIL notes.md:29: home folder path {starred(WSL_UNC_HOME.replace(BACKSLASH, BACKSLASH * 2))!r}",
        f"FAIL notes.md:30: home folder path {starred(ENCODED_FILE_URL_HOME)!r}",
        f"FAIL notes.md:30: home folder path {starred(ENCODED_WINDOWS_FILE_URL_HOME)!r}",
        "FAIL photo.jpg: address ***@***.com",
        "FAIL photo.jpg: private word 2 of 2",
        "FAIL scan.png: address ***@***.com",
        f"FAIL scan.png: home folder path {starred(WINDOWS_HOME)!r} in UTF-16LE",
        "FAIL scan.png: address ***@***.com in UTF-16LE",
        f"FAIL a{EM_DASH}name.txt (its name): em dash (U+2014)",
        "FAIL ***-notes.txt (its name): private word 2 of 2",
        "FAIL ***-notes.txt:1: em dash (U+2014)",
        f"FAIL {starred(URL_ENCODED_HOME)}%5Ccv.txt (its name): home folder path {starred(URL_ENCODED_HOME)!r}",
        f"FAIL draft.txt:1: phone number ending in {OTHER_INTERNATIONAL_MOBILE[-2:]}",
    ]
    output_lines = result.stdout.splitlines()
    for line in expected:
        assert line in output_lines, result.stdout
    assert f"tree guard: 7 files checked, {len(expected)} problems" in output_lines
    # CI logs are public: no output line spells a private word, a user name, or a whole phone number or address.
    for planted in ("zorblat", "someone", "elsewhere", "345", "654"):
        assert planted not in result.stdout.lower(), planted


def test_the_guard_finds_a_private_word_of_two_words_however_a_file_writes_its_space(tmp_path):
    """A name listed with its space ("first last") matched only that one space, so a YAML folded scalar or a comment
    that wraps the name onto its next line, or a file name that joins it, passed. Each is reported at the line the
    name starts on."""
    wrapped = "\n".join(
        [
            "summary: >",
            "  the report by Glorm",
            "  Vesh, as folded",
            "# a comment that names glorm",
            "# vesh across its lines",
            "// and glorm",
            "//   VESH again",
            "fine: glorm, then vesh",
        ]
    )
    repo = make_repo(tmp_path / "repo", {"notes.yml": wrapped.encode(), "glorm_vesh.txt": b"fine\n"})
    result = run_guard(repo, words="qz, glorm vesh")
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        "private words: searching for 2",
        "FAIL ***.txt (its name): private word 2 of 2",
        "FAIL notes.yml:2: private word 2 of 2",
        "FAIL notes.yml:4: private word 2 of 2",
        "FAIL notes.yml:6: private word 2 of 2",
        "tree guard: 2 files checked, 4 problems",
    ]


def test_the_guard_reads_what_a_data_uri_holds(tmp_path):
    """A stylesheet or a page can hold a whole file as a data URI, base64 or percent-encoded, and the guard read only
    its outer text, where it blanks a base64 payload as random text: a home path in an SVG in a stylesheet passed. A
    payload that decodes as text is read by the text rules, and any other by the binary rules, each at the line of
    the URI that holds it. A percent-encoded payload in a quoted url() runs to its quote: one cut at its first space
    or quote, as SVG encoders keep both, hid the rest, and the text rules miss it there too (a letter before the home
    path's slash, `%40` for the @)."""

    def base64_uri(media_type: str, data: bytes) -> str:
        return f"data:{media_type};base64,{base64.b64encode(data).decode()}"

    svg = f'<svg xmlns="http://www.w3.org/2000/svg"><text>{WINDOWS_HOME}</text></svg>'
    signed_svg = f"<svg><desc>by Zorblat, {OTHER_ADDRESS}, {LOCAL_MOBILE_SPACED}</desc></svg>"
    percent_encoded_svg = urllib.parse.quote(f"<svg><desc>{OTHER_ADDRESS}</desc></svg>", safe="")
    # As Bootstrap and the CSS SVG encoders write an SVG (spaces and single quotes kept), and as encodeURIComponent
    # does (single quotes and parentheses kept).
    svg_namespace = "xmlns='http://www.w3.org/2000/svg'"
    encoder_svg = f"%3csvg {svg_namespace} viewBox='0 0 16 16'%3e%3cdesc%3e{MACOS_HOME}%3c/desc%3e%3c/svg%3e"
    component_svg = urllib.parse.quote(f"<svg {svg_namespace}><desc>{OTHER_ADDRESS} (a)</desc></svg>", safe="-_.!~*'()")
    # A JPEG whose EXIF names its author's home folder in UTF-16LE, as Windows writes it.
    photo = b"\xff\xd8\xff\xe1\x00" + WINDOWS_HOME.encode("utf-16-le") + b"\x00\xff\xd9"
    # An SVG whose image is a data URI too.
    nested_svg = f'<svg><image href="{base64_uri("image/svg+xml", svg.encode())}"/></svg>'
    stylesheet = "\n".join(
        [
            f".logo {{ background: url({base64_uri('image/svg+xml', svg.encode())}); }}",
            f'.mark {{ background: url("{base64_uri("image/svg+xml;charset=utf-8", signed_svg.encode())}"); }}',
            f".icon {{ background: url(data:image/svg+xml,{percent_encoded_svg}); }}",
            f".photo {{ background: url({base64_uri('image/jpeg', photo)}); }}",
            f".nested {{ background: url({base64_uri('image/svg+xml', nested_svg.encode())}); }}",
            f'.encoder {{ background-image: url("data:image/svg+xml,{encoder_svg}"); }}',
            f'.component {{ background-image: url("data:image/svg+xml,{component_svg}"); }}',
        ]
    )
    repo = make_repo(tmp_path / "repo", {"public/plant.css": stylesheet.encode()})
    result = run_guard(repo, words="qz-unused, zorblat")
    assert result.returncode == 1, result.stdout + result.stderr
    in_uri = " in a data URI"
    assert result.stdout.splitlines() == [
        "private words: searching for 2",
        f"FAIL public/plant.css:1: home folder path {starred(WINDOWS_HOME)!r}{in_uri}",
        f"FAIL public/plant.css:2: address ***@***.com{in_uri}",
        f"FAIL public/plant.css:2: phone number ending in {LOCAL_MOBILE_SPACED[-2:]}{in_uri}",
        f"FAIL public/plant.css:2: private word 2 of 2{in_uri}",
        f"FAIL public/plant.css:3: address ***@***.com{in_uri}",
        f"FAIL public/plant.css:4: home folder path {starred(WINDOWS_HOME)!r} in UTF-16LE{in_uri}",
        f"FAIL public/plant.css:5: home folder path {starred(WINDOWS_HOME)!r}{in_uri}{in_uri}",
        f"FAIL public/plant.css:6: home folder path {starred(MACOS_HOME)!r}{in_uri}",
        f"FAIL public/plant.css:7: address ***@***.com{in_uri}",
        "tree guard: 1 file checked, 9 problems",
    ]
    for planted in ("zorblat", "someone", "elsewhere"):
        assert planted not in result.stdout.lower(), planted


def test_the_guard_passes_what_is_not_a_leak(tmp_path):
    clean_text = "\n".join(
        [
            "captured CI output: /" + "home/runner/work/demo/demo/.venv/bin/python",
            "relative paths: src/assets/home/photo.jpg, ../" + "home/x, ~/Downloads/cv.pdf, $HOME/.cache",
            "more relative paths: src/c/Users-guide.md, docs/c/" + "Users/notes.md, a" + BACKSLASH + "Users" + BACKSLASH + "b",
            # Backslash relative paths, one through a folder named after WSL's share.
            "backslash paths: src" + BACKSLASH + "assets" + BACKSLASH + "home" + BACKSLASH + "photo.jpg, notes"
            + BACKSLASH + "wsl.localhost" + BACKSLASH + "Ubuntu" + BACKSLASH + "home" + BACKSLASH + "x, a" + BACKSLASH
            + "wsl$" + BACKSLASH + "home" + BACKSLASH + "b",
            "a web address: https://api.github.com/" + "users/someone",
            f"addresses: {PUBLIC_ADDRESS}, test" + "@" + "example.org, t" + "@" + "example.invalid",
            "package pins: astro@7.4.10, pnpm@9.15.0",
            "short words inside longer runs: description, xqz, qz9",
            "a lockfile hash: integrity: sha512-AbC9+qz/Xy8w==",
            "scores, not phones: 2025 AAAI, mAP50 0.590, 124 / 27 / 27",
            # A hex hash whose first digits spell a mobile number, as about 1.7% of a lockfile's worth of hashes do.
            'a lockfile hash: hash = "sha256:09' + '48296974d7a1c2e5f0"',
            # Relative paths in a JSON string, which escapes every forward slash.
            "json relative paths: "
            + '"src' + BACKSLASH + "/assets" + BACKSLASH + "/home" + BACKSLASH + '/photo.jpg", "docs'
            + BACKSLASH + "/" + "Users" + BACKSLASH + '/notes.md"',
            # A relative path after a string's escape: the letter before `\/home` ends a folder's name.
            '"a' + BACKSLASH + "nsrc" + BACKSLASH + "/assets" + BACKSLASH + "/home" + BACKSLASH + '/photo.jpg"',
        ]
    )
    repo = make_repo(
        tmp_path / "repo",
        {
            "notes.md": clean_text.encode(),
            # Random bytes can spell a two-letter word: binary files are searched only for longer words. They also
            # spell short address-like runs (these three are from this site's images), but not an address with a
            # mail top-level domain; the public address and a reserved example domain are allowed in any encoding.
            "photo.jpg": (
                b"\xff\xd8\x00 qz \x00 "
                + PUBLIC_ADDRESS.encode()
                + b"@".join([b"\x00Qs", b"98.HN\x00e", b"t.Kr\x00\xaa\xf2bl", b"A.iRo\xff"])
                + ("scanner" + "@" + "example.com").encode("utf-16-le")
            ),
            ".gitignore": b"ignored/\n",
        },
        untracked={"ignored/leak.txt": f"{WINDOWS_HOME}\n".encode()},
    )
    (repo / "docs" / "superpowers").mkdir(parents=True)
    (repo / "docs" / "superpowers" / "plan.md").write_text(f"{WINDOWS_HOME} {EM_DASH} {OTHER_ADDRESS}\n", encoding="utf-8")
    result = run_guard(repo, words="qz")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == ["private words: searching for 1", "tree guard: 3 files checked, 0 problems"]


def test_the_guard_says_when_it_did_not_search_for_private_words_and_fails_when_they_are_required(tmp_path):
    repo = make_repo(tmp_path / "repo", {"notes.md": b"fine\n"})
    skipped = run_guard(repo)
    assert skipped.returncode == 0, skipped.stdout + skipped.stderr
    assert f"private words: not searched; set {PRIVATE_WORDS_ENV} (comma-separated) to search for them" in skipped.stdout
    required = run_guard(repo, require=True)
    assert required.returncode == 1
    assert f"FAIL ${PRIVATE_WORDS_ENV} is empty; CI sets it from the repository secret of that name" in required.stdout


def test_the_guard_fails_on_a_word_list_that_is_not_comma_separated_and_counts_the_words_it_searches_for(tmp_path):
    # Separated by line breaks, the list is one long word that matches nothing, so the planted word would pass.
    repo = make_repo(tmp_path / "repo", {"notes.md": b"the zorblat batch\n"})
    misformatted = run_guard(repo, words="qz\nzorblat", require=True)
    assert misformatted.returncode == 1, misformatted.stdout + misformatted.stderr
    assert misformatted.stdout.splitlines() == [
        f"FAIL ${PRIVATE_WORDS_ENV}: private word 1 of 1 holds {MISFORMATTED_WORD}",
        "tree guard: 1 file checked, 1 problem",
    ]
    # So is a fullwidth semicolon, which a zh-TW input method types for ';'.
    semicolons = run_guard(repo, words="qz\uff1bzorblat", require=True)
    assert semicolons.returncode == 1, semicolons.stdout + semicolons.stderr
    assert f"FAIL ${PRIVATE_WORDS_ENV}: private word 1 of 1 holds {MISFORMATTED_WORD}" in semicolons.stdout
    # A final line break, as `echo` writes one, is stripped; a fullwidth comma (U+FF0C) or an enumeration comma
    # (U+3001), as a zh-TW input method types a comma, separates words as the ASCII comma does. Before they did, the
    # list below was one word, and the planted word passed.
    for words in ("qz,zorblat\n", "qz\uff0czorblat", "qz\u3001 zorblat"):
        comma_separated = run_guard(repo, words=words, require=True)
        assert comma_separated.returncode == 1, comma_separated.stdout + comma_separated.stderr
        assert comma_separated.stdout.splitlines() == [
            "private words: searching for 2",
            "FAIL notes.md:1: private word 2 of 2",
            "tree guard: 1 file checked, 1 problem",
        ], repr(words)


def test_in_the_public_repo_the_guard_fails_on_any_development_note(tmp_path):
    # The development repo keeps its notes in docs/superpowers/, which a local run skips; the public repo must not
    # hold them at all, tracked or about to be. Requiring the private words, as CI also does, is a separate setting:
    # the development repo can run with it.
    repo = make_repo(
        tmp_path / "repo",
        {"notes.md": b"fine\n", "docs/superpowers/plans/plan.md": b"fine\n"},
        untracked={"docs/superpowers/specs/spec.md": b"fine\n"},
    )
    local = run_guard(repo, words="zorblat", require=True)
    assert local.returncode == 0, local.stdout + local.stderr
    public = run_guard(repo, words="zorblat", require=True, public=True)
    assert public.returncode == 1, public.stdout + public.stderr
    assert public.stdout.splitlines() == [
        "private words: searching for 1",
        "FAIL docs/superpowers/plans/plan.md: development notes, which the public repo must not hold",
        "FAIL docs/superpowers/specs/spec.md: development notes, which the public repo must not hold",
        "tree guard: 1 file checked, 2 problems",
    ]


def test_in_the_public_repo_the_guard_fails_on_an_asset_pending_review(tmp_path):
    review_log = "\n".join(
        [
            "# Asset review log",
            "",
            "| File | Source | Checked | Decision |",
            "| --- | --- | --- | --- |",
            "| `public/a.pdf` | a source | Viewed in full | Publish |",
            "| `src/assets/home/b.jpg` | b source | Viewed in full; a bystander | Pending: Kyle decides whether to crop |",
            "| A candidate video | c source | Contact sheet viewed | Reject: never imported |",
            "",
        ]
    )
    repo = make_repo(tmp_path / "repo", {"tools/assets/REVIEW.md": review_log.encode()})
    local = run_guard(repo, words="zorblat")
    assert local.returncode == 0, local.stdout + local.stderr
    assert local.stdout.splitlines() == [
        "private words: searching for 1",
        "asset review: 1 decision pending in tools/assets/REVIEW.md (line 6); the public repo fails until each is decided",
        "tree guard: 1 file checked, 0 problems",
    ]
    public = run_guard(repo, words="zorblat", public=True)
    assert public.returncode == 1, public.stdout + public.stderr
    assert public.stdout.splitlines() == [
        "private words: searching for 1",
        "FAIL tools/assets/REVIEW.md:6: src/assets/home/b.jpg is pending review, so the site cannot ship it yet",
        "tree guard: 1 file checked, 1 problem",
    ]
