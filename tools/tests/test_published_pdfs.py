"""Privacy guards over every PDF the public repo would hold, read the way a PDF viewer or a scraper reads them.

A PDF keeps its page text compressed and glyph-encoded, so a byte search over the file never sees it;
these tests extract the text with PyMuPDF instead. Every PDF is found by its bytes, wherever it is and whatever
its name (`media_kind`), as the metadata check finds it, not only those in public/ named `.pdf`. The dist guards in
tests/dist/dist-guards.spec.ts check that every PDF the built site serves is a byte-for-byte copy of one checked here.
"""

import hashlib
import re
import subprocess
from pathlib import Path

import pymupdf
import pytest

from planted_phones import INTERNATIONAL_MOBILE, OTHER_LOCAL_MOBILE
from sitetools.assets import (
    CV_DROPPED_METADATA,
    KNOWN_PHONE_DIGITS_ENV,
    _contains_known_phone,
    phone_spans,
    readable_pdf_text,
)
from sitetools.media_metadata import media_kind
from sitetools.privacy import (
    PRIVATE_WORDS_ENV,
    PUBLIC_EMAIL,
    masked_address,
    masked_phone,
    private_word_offsets,
    private_words,
    private_words_required,
)
from sitetools.tree_guard import REPO_ROOT, published_files, shown_path

CV = "public/An_Kai_Chen_Resume.pdf"
# Lines a published PDF may hold although a private word is in them, each by the SHA-256 of the line as
# readable_pdf_text gives it, stripped, so this file never spells the word: the TwinWorld factsheet's reference list
# cites a 2016 paper by its venue. Any other line with a private word still fails.
ALLOWED_PRIVATE_WORD_LINES = {
    "public/files/twinworld-factsheet.pdf": frozenset({"533215e8caef763ee0c29dd194aa4356317ee018f868d980ce88b3b816b39908"}),
}
# What a browser's tab shows when it opens the CV: the title set by the [[cv]] import's `title` (a wording the agent
# proposed on 2026-11-17, which Kyle did not object to), not Canva's design name.
CV_TITLE = "An Kai Chen Resume"
# Private addresses are never named here (this file ships in the public repo): every address but PUBLIC_EMAIL is
# flagged. Dot-separated labels after the @, so a sentence's final period is not read as part of the domain.
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Two looser phone shapes, which may span a line break, on top of the single-line phone_spans that the
# redaction uses: an international number written in one group, and a Taiwan mobile number written locally.
LINE_SPANNING_PHONE_PATTERNS = (
    re.compile(r"\+\d{1,3}[\s-]?\d{9,10}"),
    re.compile(r"\b09\d{2}[\s-]?\d{3}[\s-]?\d{3}\b"),
)


# The CV is the one-page resume Kyle sends to Google, without the old CV's photo and score-report pages. It still may
# not say a date of birth, by its label or as a full date with its day, or an exam's registration number, by its label
# or as a long number. A full date is written the Western way ("01/02/2003", "1 Feb 2003") or the CJK way, as a zh-TW
# certificate writes one: year, month, and day marked by 年, 月, and 日 (or 號), the year in the Western era or the ROC
# era (民國92年 is 2003); `\d` also reads fullwidth digits.
CV_PAGES = 1
MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
DATE_OF_BIRTH_LIKE = re.compile(
    r"birth|\bD\.?\s?O\.?\s?B\b|生日|出生"
    r"|\b\d{1,4}\s?[-/.]\s?\d{1,2}\s?[-/.]\s?\d{1,4}\b"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?\s?[-/ ]?\s?{MONTH}\s?[-/ ,]?\s?\d{{4}}\b"
    rf"|\b{MONTH}\s?\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b"
    r"|\d{2,4}\s?年\s?\d{1,2}\s?月\s?\d{1,2}",
    re.IGNORECASE,
)
REGISTRATION_NUMBER_LIKE = re.compile(
    r"regist|\breg\.?\s?no\b|candidate|test\s?taker|\bID\s?(?:no|number|#)|准考證|報名|編號|\d{7,}|\b[A-Z]{1,4}\s?\d{6,}\b",
    re.IGNORECASE,
)


def personal_detail_problems(text: str) -> list[str]:
    """What looks like a date of birth or a registration number in `text`, by kind, never by its value."""
    found = [(DATE_OF_BIRTH_LIKE, "a date-of-birth-like string"), (REGISTRATION_NUMBER_LIKE, "a registration number")]
    return [what for pattern, what in found if pattern.search(text)]


def cv_shown_text(document: pymupdf.Document) -> str:
    """What a reader of the CV sees: its page text, its bookmarks, its links, and the metadata a viewer shows (not the
    creation and change dates, which a PDF writes as a long run of digits)."""
    shown = [page.get_text() for page in document]
    shown += [title for _level, title, *_rest in document.get_toc()]
    shown += [link.get("uri") or "" for page in document for link in page.get_links()]
    shown += [document.metadata.get(key) or "" for key in ("title", "author", "subject", "keywords")]
    return "\n".join(shown)


def published_pdfs(root: Path) -> list[str]:
    """Every file the public repo would hold that is a PDF by its bytes, whatever its folder or its name."""
    return [path for path in published_files(root) if media_kind((root / path).read_bytes()) == "PDF"]


PUBLISHED_PDFS = published_pdfs(REPO_ROOT)


def pdf_test_ids(paths: list[str]) -> list[str]:
    """Each PDF's path as its test's id: with every private word and home folder user name in it starred out, as the
    tree guard prints a path (`shown_path`), since pytest prints an id in the public CI log whether the test passes or
    fails. A word list that does not parse names no path at all (test_the_private_words_are_set_when_required fails on
    it)."""
    try:
        words = private_words()
    except ValueError:
        return [f"PDF {number}" for number in range(1, len(paths) + 1)]
    return [shown_path(path, words) for path in paths]


def line_digest(text: str, offset: int) -> str:
    """The SHA-256 of the stripped line of `text` that holds `offset`."""
    start = text.rfind("\n", 0, offset) + 1
    end = text.find("\n", offset)
    line = text[start:] if end == -1 else text[start:end]
    return hashlib.sha256(line.strip().encode()).hexdigest()


def privacy_problems(pdf: Path, allowed_lines: frozenset[str] = frozenset()) -> list[str]:
    """Every phone number, tel: link, private word, and address but PUBLIC_EMAIL in the PDF's readable text, masked
    as sitetools.privacy masks them, since CI logs are public. A private word on a line in `allowed_lines` (by
    `line_digest`) is not one."""
    text, uris = readable_pdf_text(pdf)
    phones = [text[start:end] for start, end in phone_spans(text)]
    phones += [match.group() for pattern in LINE_SPANNING_PHONE_PATTERNS for match in pattern.finditer(text)]
    problems = [f"phone number {masked_phone(phone)}" for phone in phones]
    if _contains_known_phone(text):
        problems.append(f"the digits in ${KNOWN_PHONE_DIGITS_ENV}")
    problems += [f"tel: link {masked_phone(uri)}" for uri in uris if uri.lower().startswith("tel:")]
    problems += [
        f"address {masked_address(address)}"
        for address in EMAIL_PATTERN.findall(text)
        if address.lower() != PUBLIC_EMAIL
    ]
    # Each private word by its place in the list, never by its spelling (see sitetools.privacy).
    searched = "\n".join([text, *uris])
    problems += list(
        dict.fromkeys(
            label
            for offset, label in private_word_offsets(searched, private_words())
            if line_digest(searched, offset) not in allowed_lines
        )
    )
    return problems


def test_the_site_publishes_the_cv_and_its_page_text_is_readable():
    # The guard below would pass on an empty folder or on a PDF whose text it cannot read.
    assert CV in PUBLISHED_PDFS
    with pymupdf.open(REPO_ROOT / CV) as document:
        page_text = "".join(page.get_text() for page in document)
    assert PUBLIC_EMAIL in page_text


def test_the_published_cv_carries_none_of_the_metadata_its_import_drops():
    # Canva writes the IDs of its designs into Keywords; the [[cv]] import empties it (CV_DROPPED_METADATA).
    with pymupdf.open(REPO_ROOT / CV) as document:
        kept = {key: value for key, value in document.metadata.items() if key in CV_DROPPED_METADATA and value}
    assert list(kept) == []


def test_the_published_cv_has_the_title_its_entry_sets():
    with pymupdf.open(REPO_ROOT / CV) as document:
        title = document.metadata["title"]
    assert title == CV_TITLE


def test_the_published_cv_has_its_one_page_and_says_no_date_of_birth_or_registration_number():
    with pymupdf.open(REPO_ROOT / CV) as document:
        pages = document.page_count
        text = cv_shown_text(document)
        # Every image in the file is one a page shows: nothing from the source stayed behind as an unused object.
        page_images = {image[0] for page in document for image in page.get_images(full=True)}
        image_objects = {
            xref for xref in range(1, document.xref_length()) if document.xref_get_key(xref, "Subtype")[1] == "/Image"
        }
    assert pages == CV_PAGES
    assert image_objects == page_images
    assert personal_detail_problems(text) == []


def test_the_cv_check_finds_a_date_of_birth_and_a_registration_number_however_they_are_written():
    # Made up, and no phone number: none of these is anyone's.
    planted = [
        ("Date of Birth: 01/02/2003", ["a date-of-birth-like string"]),
        ("DOB 2003-02-01", ["a date-of-birth-like string"]),
        ("born 1 February 2003", ["a date-of-birth-like string"]),
        ("February 1, 2003", ["a date-of-birth-like string"]),
        ("2003年2月1日", ["a date-of-birth-like string"]),
        ("民國92年2月1日", ["a date-of-birth-like string"]),
        ("2003 年 2 月 1 號", ["a date-of-birth-like string"]),
        ("Registration Number: AB 123456", ["a registration number"]),
        ("Test Taker ID 87654321", ["a registration number"]),
        ("Candidate: X1234567", ["a registration number"]),
        # The CV's own dates and scores, and its dates as a zh-TW CV writes them (a month, no day).
        ("Sept 2022-June 2026, Mar 2025-Present, 945/990, 627/677", []),
        ("2022年9月-2026年6月", []),
    ]
    assert [personal_detail_problems(text) for text, _expected in planted] == [expected for _text, expected in planted]


def test_the_private_words_are_set_when_required():
    if private_words():
        return
    if private_words_required():
        pytest.fail(f"${PRIVATE_WORDS_ENV} is empty; CI sets it from the repository secret of that name")
    pytest.skip(f"set {PRIVATE_WORDS_ENV} (comma-separated) to search the published PDFs for the private words")


# By its place in PUBLISHED_PDFS, not its path: pytest prints a failed test's arguments as they are.
def published_pdf_problems(root: Path, path: str) -> list[str]:
    """privacy_problems for the published PDF at `path` under `root`. A PDF that PyMuPDF cannot open fails the test
    without a traceback, which would print the path and the runner's home folder unmasked into the public CI log."""
    try:
        return privacy_problems(root / path, ALLOWED_PRIVATE_WORD_LINES.get(path, frozenset()))
    except Exception as error:
        shown = shown_path(path, private_words())
        pytest.fail(f"{shown} does not open as a PDF ({type(error).__name__})", pytrace=False)


@pytest.mark.parametrize("pdf_index", range(len(PUBLISHED_PDFS)), ids=pdf_test_ids(PUBLISHED_PDFS))
def test_a_published_pdf_holds_no_phone_and_no_address_but_the_public_one(pdf_index):
    problems = published_pdf_problems(REPO_ROOT, PUBLISHED_PDFS[pdf_index])
    assert problems == []


def test_an_allowed_line_lets_only_that_line_hold_a_private_word(tmp_path, monkeypatch):
    # A made-up stand-in: the private words are never written in this repo.
    monkeypatch.setenv(PRIVATE_WORDS_ENV, "zorblat")
    planted = tmp_path / "planted.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Cited: Zorblat, 2016.", fontsize=12)
    page.insert_text((72, 96), "Ask Zorblat about it.", fontsize=12)
    document.save(planted)
    document.close()
    text, _uris = readable_pdf_text(planted)
    cited = line_digest(text, text.index("Cited"))
    assert privacy_problems(planted) == ["private word 1 of 1"]
    assert privacy_problems(planted, frozenset({cited})) == ["private word 1 of 1"]
    assert privacy_problems(planted, frozenset({cited, line_digest(text, text.index("Ask"))})) == []


def test_a_published_pdf_that_does_not_open_fails_with_its_path_masked(tmp_path, monkeypatch):
    monkeypatch.setenv(PRIVATE_WORDS_ENV, "zorblat")
    name = "public/files/zorblat-broken.pdf"
    (tmp_path / name).parent.mkdir(parents=True)
    (tmp_path / name).write_bytes(b"%PDF-1.7\nnot a real document\n")
    with pytest.raises(pytest.fail.Exception) as failure:
        published_pdf_problems(tmp_path, name)
    assert not failure.value.pytrace
    message = str(failure.value)
    assert "zorblat" not in message and "***" in message and str(tmp_path) not in message


def test_a_pdf_test_id_names_no_private_word_and_no_user_name(monkeypatch):
    # Made-up stand-ins: the private words are never written in this repo.
    monkeypatch.setenv(PRIVATE_WORDS_ENV, "zorblat, glorm vesh")
    home_path = "/" + "home/someone/cv.pdf"
    paths = ["public/files/zorblat-notes.pdf", "docs/Glorm_Vesh.pdf", home_path]
    assert pdf_test_ids(paths) == ["public/files/***-notes.pdf", "docs/***.pdf", "/" + "home/***/cv.pdf"]
    monkeypatch.setenv(PRIVATE_WORDS_ENV, "zorblat\nqz")
    assert pdf_test_ids(paths) == ["PDF 1", "PDF 2", "PDF 3"]


def test_every_pdf_is_read_wherever_it_is_and_whatever_its_name(tmp_path, monkeypatch):
    """Only public/**/*.pdf was read once (and on Linux, not `.PDF`), so a PDF under tools/ or docs/, or a manifest
    output named `.PDF`, shipped with its page text unread. The repo is a real one, so git lists the files as it lists
    this one's."""
    monkeypatch.setenv(PRIVATE_WORDS_ENV, "zorblat")
    planted = tmp_path / "planted.pdf"
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Ask Zorblat about it.", fontsize=12)
    document.save(planted, deflate=True)
    document.close()
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    paths = ["docs/notes.pdf", "public/scan.PDF", "src/assets/figure.png", "tools/report.pdf"]
    for path in paths:
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_bytes(planted.read_bytes())
    (repo / "README.md").write_text("A text file, which is no PDF.\n")
    assert published_pdfs(repo) == paths
    assert [privacy_problems(repo / path) for path in paths] == [["private word 1 of 1"]] * len(paths)


def test_the_guard_reads_compressed_page_text_that_a_byte_search_misses(tmp_path):
    pdf = tmp_path / "planted.pdf"
    document = pymupdf.open()
    page = document.new_page()
    lines = [
        f"Call {INTERNATIONAL_MOBILE}, or",
        "+886",
        f"{OTHER_LOCAL_MOBILE} on a second line.",
        f"Write to planted.person@example.org or {PUBLIC_EMAIL}.",
    ]
    for line_index, line in enumerate(lines):
        page.insert_text((72, 72 + 24 * line_index), line, fontsize=12)
    document.save(pdf, deflate=True)
    document.close()

    raw = pdf.read_bytes()
    assert b"planted.person" not in raw
    assert b"345 678" not in raw

    problems = privacy_problems(pdf)
    assert f"phone number ending in {INTERNATIONAL_MOBILE[-2:]}" in problems
    # The number written across two lines ends as its second line does.
    assert f"phone number ending in {OTHER_LOCAL_MOBILE[-2:]}" in problems
    assert "address ***@***.org" in problems
    # Masked, since CI logs are public: no problem spells the planted address or a whole number.
    assert not any("planted" in problem or "345" in problem or "654" in problem for problem in problems)


def test_the_guard_flags_a_tel_link(tmp_path):
    pdf = tmp_path / "link.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "call me", fontsize=12)
    page.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(72, 60, 200, 80), "uri": "tel:5550100"})
    document.save(pdf, deflate=True)
    document.close()
    assert privacy_problems(pdf) == ["tel: link ending in 00"]


def test_the_guard_flags_a_private_word_without_naming_it(tmp_path, monkeypatch):
    # Made-up stand-ins: the private words are never written in this repo. "qz" is a short word (see sitetools.privacy).
    monkeypatch.setenv(PRIVATE_WORDS_ENV, "qq-unused, zorblat, qz")
    pdf = tmp_path / "word.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Ask ZorBlat about it.", fontsize=12)
    document.save(pdf, deflate=True)
    document.close()
    assert b"ZorBlat" not in pdf.read_bytes()
    assert privacy_problems(pdf) == ["private word 2 of 3"]


def test_the_guard_finds_a_short_private_word_only_as_a_word_of_its_own(tmp_path, monkeypatch):
    monkeypatch.setenv(PRIVATE_WORDS_ENV, "qz")
    for text, expected in [("The QZ_notes file.", ["private word 1 of 1"]), ("A qzx, an xqz, a qz9.", [])]:
        pdf = tmp_path / "short-word.pdf"
        document = pymupdf.open()
        document.new_page().insert_text((72, 72), text, fontsize=12)
        document.save(pdf, deflate=True)
        document.close()
        assert privacy_problems(pdf) == expected, text
