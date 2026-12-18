"""End-to-end tests for the asset pipeline: real files in, real files out, no mocks."""

import base64
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tomllib
import uuid
from pathlib import Path, PurePosixPath, PureWindowsPath
from statistics import NormalDist

import imageio_ffmpeg
import pymupdf
import pytest
from PIL import Image, ImageChops

from planted_phones import (
    INTERNATIONAL_MOBILE,
    INTERNATIONAL_MOBILE_DASHED,
    INTERNATIONAL_MOBILE_DIGITS_ONLY,
    INTERNATIONAL_MOBILE_DOTTED,
    INTERNATIONAL_MOBILE_PARENTHESIZED,
    INTERNATIONAL_MOBILE_WITH_ZERO,
    INTERNATIONAL_MOBILE_WITH_ZERO_DASHED,
    INTERNATIONAL_MOBILE_WITH_ZERO_PARENTHESIZED,
    LOCAL_MOBILE,
    LOCAL_MOBILE_DASHED,
    LOCAL_MOBILE_DOTTED,
    LOCAL_MOBILE_EN_DASHED,
    LOCAL_MOBILE_FULLWIDTH,
    LOCAL_MOBILE_PARENTHESIZED,
    LOCAL_MOBILE_SLASHED,
    LOCAL_MOBILE_SPACED,
    OTHER_INTERNATIONAL_MOBILE,
    TEL_URI,
    US_FICTIONAL,
)
from sitetools.assets import (
    BLUR_FEATHER_SHARE,
    GITHUB_SPEC,
    _decode_hex_string,
    contact_sheet,
    copy_document,
    fetch_source,
    image_pixels_under,
    import_image,
    phone_spans,
    redact_phone,
    render_pdf_page,
    transcode_video,
    video_poster,
)
from sitetools.import_all import DEFAULT_MANIFEST, OPERATIONS, _outputs
from sitetools.media_metadata import metadata_problems
from sitetools.privacy import fold_text
from sitetools.tree_guard import REPO_ROOT, review_decisions


def make_pdf(path: Path, lines: list[str]) -> Path:
    document = pymupdf.open()
    page = document.new_page()
    for line_index, line in enumerate(lines):
        page.insert_text((72, 72 + 24 * line_index), line, fontsize=12)
    document.save(path)
    return path


def make_video(
    path: Path,
    seconds: float = 3.0,
    fps: int = 24,
    size: tuple[int, int] = (1920, 1080),
    pix_fmt: str = "yuv420p",
) -> Path:
    width, height = size
    writer = imageio_ffmpeg.write_frames(
        str(path), (width, height), fps=fps, codec="libx264", pix_fmt_out=pix_fmt, macro_block_size=1
    )
    writer.send(None)
    for frame_index in range(int(seconds * fps)):
        split = (frame_index * 20) % width
        row = bytes([(frame_index * 7) % 256, 0, 90]) * split + bytes([(frame_index * 7) % 256, 200, 90]) * (width - split)
        writer.send(row * height)
    writer.close()
    return path


def probe_codec(path: Path) -> str:
    result = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
    )
    return result.stderr


def test_redact_phone_removes_the_number_but_keeps_the_email(tmp_path):
    src = make_pdf(tmp_path / "cv.pdf", ["AN KAI CHEN", INTERNATIONAL_MOBILE_WITH_ZERO, "kylechen.ankai@gmail.com"])
    count = redact_phone(src, tmp_path / "out.pdf")
    text = pymupdf.open(tmp_path / "out.pdf")[0].get_text()
    assert count == 1
    assert LOCAL_MOBILE not in text and "+886" not in text
    assert "kylechen.ankai@gmail.com" in text


def test_redact_phone_removes_the_number_from_the_text_a_tagged_pdf_keeps_for_screen_readers(tmp_path):
    """Canva's tagged export repeats a heading's text in its structure element (/T, /E, /Alt, /ActualText), which no
    page-text check reads."""
    contact = f"{INTERNATIONAL_MOBILE_WITH_ZERO}  |  kylechen.ankai@gmail.com"
    src = make_pdf(tmp_path / "cv.pdf", ["AN KAI CHEN", contact])
    with pymupdf.open(src) as document:
        quoted = pymupdf.get_pdf_str(contact)
        element = document.get_new_xref()
        document.update_object(
            element, f"<< /Type /StructElem /S /H4 /T {quoted} /E {quoted} /Alt {quoted} /ActualText {quoted} >>"
        )
        tree = document.get_new_xref()
        document.update_object(tree, f"<< /Type /StructTreeRoot /K [ {element} 0 R ] >>")
        document.xref_set_key(document.pdf_catalog(), "StructTreeRoot", f"{tree} 0 R")
        document.save(tmp_path / "tagged.pdf")

    assert redact_phone(tmp_path / "tagged.pdf", tmp_path / "out.pdf") == 1
    saved = every_stream_and_object(tmp_path / "out.pdf")
    assert not phone_spans(saved)
    assert saved.count("kylechen.ankai@gmail.com") >= 4


def every_stream_and_object(path: Path) -> str:
    """Every object of a saved PDF and every stream in it, decompressed, as text: what the file holds, shown or not."""
    with pymupdf.open(path) as document:
        parts = []
        for xref in range(1, document.xref_length()):
            parts.append(document.xref_object(xref))
            if document.xref_is_stream(xref):
                parts.append(document.xref_stream(xref).decode("latin-1"))
    return "\n".join(parts)


def test_redact_phone_keeps_only_the_pages_asked_for_and_nothing_of_the_others(tmp_path):
    """A CV entry that names its pages publishes those alone (the CV was its first page only from 2026-11-17 to
    2026-11-20): its other pages, their text, their images, and the bookmarks to them must not be in the file at all,
    not merely hidden."""
    src = tmp_path / "cv.pdf"
    document = pymupdf.open()
    first = document.new_page()
    first.insert_text((72, 72), "AN KAI CHEN", fontsize=12)
    first.insert_text((72, 96), INTERNATIONAL_MOBILE_WITH_ZERO, fontsize=12)
    first.insert_text((72, 120), "kylechen.ankai@gmail.com", fontsize=12)
    for number in (2, 3):
        page = document.new_page()
        page.insert_text((72, 72), f"Planted page {number} text", fontsize=12)
        photo = Image.new("RGB", (32, 24), (number * 40, 7, 99))
        stream = tmp_path / f"photo-{number}.png"
        photo.save(stream)
        page.insert_image(pymupdf.Rect(72, 100, 200, 196), filename=str(stream))
    document.set_toc([[1, "Contact", 1], [1, "Planted page 2 heading", 2], [1, "Planted page 3 heading", 3]])
    document.save(src)
    document.close()

    assert redact_phone(src, tmp_path / "out.pdf", pages=[0]) == 1
    with pymupdf.open(tmp_path / "out.pdf") as published:
        assert published.page_count == 1
        assert "kylechen.ankai@gmail.com" in published[0].get_text()
        assert [title for _level, title, _page in published.get_toc()] == ["Contact"]
        image_objects = [
            xref for xref in range(1, published.xref_length()) if published.xref_get_key(xref, "Subtype")[1] == "/Image"
        ]
        assert image_objects == []
    assert "Planted" not in every_stream_and_object(tmp_path / "out.pdf")
    # Every page, as before, when no pages are named.
    redact_phone(src, tmp_path / "whole.pdf")
    assert "Planted page 3" in every_stream_and_object(tmp_path / "whole.pdf")


@pytest.mark.parametrize("pages", [[], [3], [-1], [0, 0]], ids=["none", "past the end", "negative", "twice"])
def test_redact_phone_refuses_pages_the_pdf_does_not_have(tmp_path, pages):
    src = make_pdf(tmp_path / "cv.pdf", ["AN KAI CHEN", INTERNATIONAL_MOBILE_WITH_ZERO])
    with pytest.raises(ValueError, match="pages"):
        redact_phone(src, tmp_path / "out.pdf", pages=pages)


CERTIFICATE_RED = (200, 30, 30)
CERTIFICATE_WHITE = (250, 250, 250)
CERTIFICATE_BLUE = (30, 30, 200)
# An area over the left half of the certificate below, where the made-up date is printed: 3 points a pixel, so pixels
# 2 to 26 across and 4 to 32 down.
CERTIFICATE_AREA = [1, 78, 112, 150, 196]


def make_cv_with_a_certificate(tmp_path: Path) -> Path:
    """A two-page CV: the phone on page 1; on page 2 a made-up certificate image, its left half checkered red and
    white (so that no area over it is one color before it is redacted) and its right half blue, drawn at 3 points a
    pixel, and a made-up date printed over its left half."""
    certificate = Image.new("RGB", (64, 48), CERTIFICATE_BLUE)
    for x in range(32):
        for y in range(48):
            certificate.putpixel((x, y), CERTIFICATE_RED if (x // 2 + y // 2) % 2 == 0 else CERTIFICATE_WHITE)
    certificate.save(tmp_path / "certificate.png")
    src = tmp_path / "cv.pdf"
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), f"AN KAI CHEN {INTERNATIONAL_MOBILE_WITH_ZERO}", fontsize=12)
    second = document.new_page()
    second.insert_image(pymupdf.Rect(72, 100, 264, 244), filename=str(tmp_path / "certificate.png"))
    second.insert_text((84, 160), "Planted 01/02/2003", fontsize=6)
    document.save(src)
    document.close()
    return src


def placed_image(page: pymupdf.Page) -> Image.Image:
    """The one image `page` shows, as its own pixels."""
    ((xref, *_rest),) = page.get_images(full=True)
    pixmap = pymupdf.Pixmap(page.parent, xref)
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def test_redact_phone_deletes_the_image_pixels_and_the_text_under_each_redact_area(tmp_path):
    """A date of birth on a scanned certificate is in an image, which no text check reads: an area over it must delete
    the image's own pixels there, not only draw a box that a viewer shows on top of them."""
    src = make_cv_with_a_certificate(tmp_path)
    area = pymupdf.Rect(CERTIFICATE_AREA[1:])
    with pymupdf.open(src) as source:
        assert [blank for _xref, blank in image_pixels_under(source[1], area)] == [False]

    assert redact_phone(src, tmp_path / "out.pdf", redact=[CERTIFICATE_AREA]) == 1
    with pymupdf.open(tmp_path / "out.pdf") as published:
        page = published[1]
        assert "Planted" not in page.get_text()
        assert [blank for _xref, blank in image_pixels_under(page, area)] == [True]
        certificate = placed_image(page)
        shown = page.get_pixmap(dpi=72, clip=pymupdf.Rect(110, 150, 120, 160))
    under = certificate.crop((3, 5, 26, 32))
    assert len(under.getcolors()) == 1 and under.getpixel((0, 0)) not in (CERTIFICATE_RED, CERTIFICATE_WHITE)
    # Nothing outside the area is touched: the checkers below it, and the blue half.
    assert len(certificate.crop((0, 34, 32, 48)).getcolors()) == 2
    assert certificate.getpixel((40, 2)) == CERTIFICATE_BLUE
    # A viewer shows a black box over the area.
    assert set(shown.samples) == {0}
    assert "Planted" not in every_stream_and_object(tmp_path / "out.pdf")


def test_redact_phone_finds_a_redact_area_on_its_source_page_when_pages_are_left_out(tmp_path):
    # Page 2 of the source is the first page of the output once page 1 is left out.
    src = tmp_path / "cv-with-a-cover.pdf"
    with pymupdf.open(make_cv_with_a_certificate(tmp_path)) as document:
        document.new_page(0).insert_text((72, 72), "Planted cover page", fontsize=12)
        document.save(src)
    area = [CERTIFICATE_AREA[0] + 1, *CERTIFICATE_AREA[1:]]
    assert redact_phone(src, tmp_path / "out.pdf", pages=[1, 2], redact=[area]) == 1
    with pymupdf.open(tmp_path / "out.pdf") as published:
        assert published.page_count == 2
        assert [blank for _xref, blank in image_pixels_under(published[1], pymupdf.Rect(area[1:]))] == [True]


def test_redact_phone_refuses_output_whose_image_still_holds_the_pixels_under_an_area(tmp_path, monkeypatch):
    # As if the redaction only drew its box, as the phone redaction does (PDF_REDACT_IMAGE_NONE).
    monkeypatch.setattr(pymupdf, "PDF_REDACT_IMAGE_PIXELS", pymupdf.PDF_REDACT_IMAGE_NONE)
    src = make_cv_with_a_certificate(tmp_path)
    with pytest.raises(ValueError, match="still holds its pixels"):
        redact_phone(src, tmp_path / "out.pdf", redact=[CERTIFICATE_AREA])
    assert not (tmp_path / "out.pdf").exists()


@pytest.mark.parametrize(
    ("area", "pages", "problem"),
    [
        ([2, 78, 112, 150, 196], None, "names page 2"),
        ([1, 78, 112, 150, 196], [0], "which pages [0] leaves out"),
        ([1, 150, 112, 78, 196], None, "is empty"),
        ([1, 500, 112, 700, 196], None, "reaches past its page"),
        ([1, 78, 112, 150], None, "is not [page, left, top, right, bottom]"),
        ([1.0, 78, 112, 150, 196], None, "a whole page number"),
        ([1, 78, "112", 150, 196], None, "four numbers in PDF points"),
    ],
    ids=["past the last page", "on a page left out", "upside down", "past the page's edge", "four numbers", "a fraction",
         "a string"],
)
def test_redact_phone_refuses_a_redact_area_that_is_not_a_box_on_a_published_page(tmp_path, area, pages, problem):
    src = make_cv_with_a_certificate(tmp_path)
    with pytest.raises(ValueError, match=re.escape(problem)):
        redact_phone(src, tmp_path / "out.pdf", pages=pages, redact=[area])
    assert not (tmp_path / "out.pdf").exists()
    assert not (tmp_path / "out.pdf").exists()


def test_redact_phone_is_deterministic(tmp_path):
    # A rebuild with unchanged input must not churn the committed PDF.
    src = make_pdf(tmp_path / "cv.pdf", ["AN KAI CHEN", INTERNATIONAL_MOBILE_WITH_ZERO])
    redact_phone(src, tmp_path / "first.pdf")
    redact_phone(src, tmp_path / "second.pdf")
    assert (tmp_path / "first.pdf").read_bytes() == (tmp_path / "second.pdf").read_bytes()


@pytest.mark.parametrize("number", [LOCAL_MOBILE_FULLWIDTH, LOCAL_MOBILE_EN_DASHED])
def test_redact_phone_handles_a_number_typed_with_fullwidth_digits_or_dashes(tmp_path, number):
    """As a zh-TW CV may hold it. The page uses a built-in CJK font, which has the fullwidth digits."""
    src = tmp_path / "cv.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "AN KAI CHEN", fontsize=12)
    page.insert_text((72, 96), f"手機：{number}", fontsize=12, fontname="china-t")
    page.insert_text((72, 120), "kylechen.ankai@gmail.com", fontsize=12)
    document.save(src)
    document.close()
    assert number in pymupdf.open(src)[0].get_text()

    count = redact_phone(src, tmp_path / "out.pdf")
    text = pymupdf.open(tmp_path / "out.pdf")[0].get_text()
    assert count == 1
    assert number[-3:] not in text and "kylechen.ankai@gmail.com" in text


def test_redact_phone_handles_a_local_format_number(tmp_path):
    src = make_pdf(tmp_path / "cv.pdf", [f"Phone: {LOCAL_MOBILE_DASHED}", "kylechen.ankai@gmail.com"])
    count = redact_phone(src, tmp_path / "out.pdf")
    text = pymupdf.open(tmp_path / "out.pdf")[0].get_text()
    assert count == 1
    assert "345" not in text
    assert "kylechen.ankai@gmail.com" in text


@pytest.mark.parametrize(
    "number",
    [
        INTERNATIONAL_MOBILE,
        INTERNATIONAL_MOBILE_DASHED,
        INTERNATIONAL_MOBILE_PARENTHESIZED,
        INTERNATIONAL_MOBILE_WITH_ZERO_DASHED,
        US_FICTIONAL,
    ],
)
def test_redact_phone_handles_grouped_international_formats(tmp_path, number):
    src = make_pdf(tmp_path / "cv.pdf", ["AN KAI CHEN", f"Phone: {number}", "kylechen.ankai@gmail.com"])
    count = redact_phone(src, tmp_path / "out.pdf")
    text = pymupdf.open(tmp_path / "out.pdf")[0].get_text()
    assert count == 1
    assert "+" not in text
    assert not any(group in text for group in number.replace("-", " ").split() if group.strip("()+").isdigit())
    assert "Phone:" in text and "kylechen.ankai@gmail.com" in text


REGROUPED_MOBILES = [
    LOCAL_MOBILE_DOTTED,
    LOCAL_MOBILE_PARENTHESIZED,
    LOCAL_MOBILE_SLASHED,
    INTERNATIONAL_MOBILE_DOTTED,
    INTERNATIONAL_MOBILE_WITH_ZERO_PARENTHESIZED,
    INTERNATIONAL_MOBILE_DIGITS_ONLY,
]


@pytest.mark.parametrize("number", REGROUPED_MOBILES)
def test_phone_spans_finds_a_taiwan_mobile_number_however_its_digits_are_grouped(number):
    text = f"Phone: {number}, or write."
    assert [text[start:end] for start, end in phone_spans(text)] == [number]


@pytest.mark.parametrize(
    "text",
    [
        # A color channel or a coordinate with nine or ten decimals, as a typeset PDF or an SVG writes it.
        "q 0.941176471 0.2 0.5 rg",
        "0.0941176471 0.07 0.09 RG",
        "on 2025/09/12, v0.9.12, id 1234567890",
        "Skills: C++17 2019 2020, 124 / 27 / 27",
        # The digits of a mobile number inside a longer run of letters and digits, as in a hash.
        f"sha a{LOCAL_MOBILE}b, 7{LOCAL_MOBILE}",
    ],
)
def test_phone_spans_passes_numbers_that_are_not_phones(text):
    assert phone_spans(text) == []


def test_phone_spans_finds_no_phone_in_random_hashes():
    """Random hex and base64 spell a mobile number's digits by chance, and a phone may now start right after letters:
    a lockfile's sha256 and integrity hashes, commit ids, UUIDs, and hashes after a lone letter (git describe's
    `-g<hash>`, a hex literal's `0x`), 20,000 of each from a fixed seed, hold none. (200,000 of each held none either;
    the rule before the hash blanking flagged 35 of 200,000 UUIDs, and one that read the lone letter as a word, as it
    reads "Phone", 2 and 9 of 20,000 hashes after it.)"""
    generator = random.Random(20261117)
    samples = 20_000
    makers = [
        lambda: f'hash = "sha256:{generator.randbytes(32).hex()}" }}',
        lambda: f"integrity: sha512-{base64.b64encode(generator.randbytes(64)).decode()}",
        lambda: f"commit {generator.randbytes(20).hex()}",
        lambda: str(uuid.UUID(bytes=generator.randbytes(16))),
        lambda: f"v1.2.3-14-g{generator.randbytes(20).hex()}",
        lambda: f"0x{generator.randbytes(20).hex()}",
    ]
    assert [text for make in makers for text in (make() for _ in range(samples)) if phone_spans(text)] == []


# The phone rule's cases, which tests/rules/phones.spec.ts runs against the dist guard's copy (tests/phones.ts).
PHONE_CASES = json.loads((REPO_ROOT / "tests" / "phone-cases.json").read_text("utf-8"))["cases"]


@pytest.mark.parametrize("case", PHONE_CASES, ids=lambda case: case["why"])
def test_phone_spans_finds_each_shared_case_where_the_dist_guard_does(case):
    text = "".join(case["text"])
    assert [text[start:end] for start, end in phone_spans(text)] == ["".join(parts) for parts in case["phones"]]


def test_the_shared_phone_cases_write_no_phone_out():
    """Each case joins its text from parts, so the file itself holds no phone (the tree guard checks it too)."""
    raw = (REPO_ROOT / "tests" / "phone-cases.json").read_text("utf-8")
    assert len(PHONE_CASES) > 20
    assert phone_spans(raw) == []


def test_fold_text_reads_a_phone_typed_in_fullwidth_digits_or_with_en_dashes_one_character_for_one():
    folded = fold_text(f"手機 {LOCAL_MOBILE_FULLWIDTH}\u3000(\uff0b886) {LOCAL_MOBILE_EN_DASHED} \U0001d7ce")
    assert folded == f"手機 {LOCAL_MOBILE} (+886) {LOCAL_MOBILE_DASHED} 0"


@pytest.mark.parametrize("number", REGROUPED_MOBILES)
def test_redact_phone_handles_any_grouping_of_a_taiwan_mobile_number(tmp_path, number):
    src = make_pdf(tmp_path / "cv.pdf", ["AN KAI CHEN", f"Phone: {number}", "kylechen.ankai@gmail.com"])
    count = redact_phone(src, tmp_path / "out.pdf")
    text = pymupdf.open(tmp_path / "out.pdf")[0].get_text()
    assert count == 1
    assert "345" not in text
    assert "Phone:" in text and "kylechen.ankai@gmail.com" in text


def test_redact_phone_stops_at_the_end_of_the_line(tmp_path):
    src = make_pdf(tmp_path / "cv.pdf", [f"Phone: {INTERNATIONAL_MOBILE}", "2024 Taipei", LOCAL_MOBILE_SPACED, "2023 Hsinchu"])
    count = redact_phone(src, tmp_path / "out.pdf")
    text = pymupdf.open(tmp_path / "out.pdf")[0].get_text()
    assert count == 2
    assert "2024 Taipei" in text and "2023 Hsinchu" in text
    assert "912" not in text and "345" not in text


def test_redact_phone_keeps_digit_runs_that_are_not_phones(tmp_path):
    src = make_pdf(tmp_path / "cv.pdf", [f"Phone: {INTERNATIONAL_MOBILE}", "Skills: C++17 2019 2020 projects", "Rank +12 34 56"])
    count = redact_phone(src, tmp_path / "out.pdf")
    text = pymupdf.open(tmp_path / "out.pdf")[0].get_text()
    assert count == 1
    assert "C++17 2019 2020 projects" in text
    assert "+12 34 56" in text


def test_redact_phone_refuses_output_that_still_holds_the_known_digits(tmp_path, monkeypatch):
    # The second copy is spelled out with underscores, which no phone pattern matches (a letter or an underscore is
    # no separator a phone number is typed with).
    src = make_pdf(tmp_path / "cv.pdf", [INTERNATIONAL_MOBILE_WITH_ZERO, "mobile 0_9_1_2_3_4_5_6_7_8"])
    monkeypatch.setenv("SITETOOLS_PHONE_DIGITS", INTERNATIONAL_MOBILE)
    with pytest.raises(ValueError, match="SITETOOLS_PHONE_DIGITS"):
        redact_phone(src, tmp_path / "out.pdf")
    assert not (tmp_path / "out.pdf").exists()

    monkeypatch.setenv("SITETOOLS_PHONE_DIGITS", OTHER_INTERNATIONAL_MOBILE)
    assert redact_phone(src, tmp_path / "out.pdf") == 1


def test_redact_phone_scrubs_bookmarks_annotations_and_metadata(tmp_path):
    # Canva exports every text block as a bookmark, so the phone also sits in the outline.
    src = tmp_path / "cv.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "AN KAI CHEN", fontsize=12)
    page.insert_text((72, 96), INTERNATIONAL_MOBILE_WITH_ZERO, fontsize=12)
    page.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(72, 84, 200, 100), "uri": TEL_URI})
    page.add_text_annot((300, 300), f"call {LOCAL_MOBILE_SPACED}")
    document.set_toc([[1, "AN KAI CHEN", 1], [2, INTERNATIONAL_MOBILE_WITH_ZERO, 1], [2, "EDUCATION", 1]])
    # Canva writes its design IDs into Keywords, which the import always empties.
    document.set_metadata({"title": "CV", "subject": INTERNATIONAL_MOBILE_WITH_ZERO, "keywords": "DAFake123,BAFake456"})
    document.save(src)

    redact_phone(src, tmp_path / "out.pdf")

    out = pymupdf.open(tmp_path / "out.pdf")
    assert [entry[1] for entry in out.get_toc()] == ["AN KAI CHEN", "EDUCATION"]
    assert out.metadata["title"] == "CV"
    assert out.metadata["subject"] == ""
    assert out.metadata["keywords"] == ""
    every_object = "".join(out.xref_object(xref) for xref in range(1, out.xref_length()))
    assert "Fake" not in every_object
    assert "345678" not in every_object
    assert "345 678" not in every_object
    assert "tel:" not in every_object


def test_redact_phone_gives_the_pdf_the_title_it_is_asked_for_and_keeps_none_of_the_old_one(tmp_path):
    # Canva writes its design's name as the title, which a browser's tab shows when it opens the PDF.
    src = tmp_path / "cv.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), f"AN KAI CHEN {INTERNATIONAL_MOBILE_WITH_ZERO}", fontsize=12)
    document.set_metadata({"title": "Planted design name", "author": "Planted Canva account"})
    document.save(src)
    document.close()

    redact_phone(src, tmp_path / "out.pdf", title="Planted Resume")

    with pymupdf.open(tmp_path / "out.pdf") as published:
        assert published.metadata["title"] == "Planted Resume"
        assert published.metadata["author"] == ""
    saved = every_stream_and_object(tmp_path / "out.pdf")
    assert "Planted design name" not in saved and "Planted Canva account" not in saved


# An XMP packet whose dc:title is a design's name, as Canva and other editors write one beside the Info dictionary's
# title. Its root element is joined from parts, so this file, which the metadata check reads as text, holds no XMP.
PLANTED_TITLE_XMP = (
    "<" + 'x:xmpmeta xmlns:x="adobe:ns:meta/">'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
    '<dc:title><rdf:Alt><rdf:li xml:lang="x-default">Planted design name</rdf:li></rdf:Alt></dc:title>'
    "</rdf:Description></rdf:RDF></x:xmpmeta>"
)


def test_redact_phone_with_a_title_drops_the_xmp_packet_and_its_old_title(tmp_path):
    # A viewer may show the packet's dc:title in place of the Info dictionary's title, so a new title must not leave the
    # old one behind there.
    src = tmp_path / "cv.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), f"AN KAI CHEN {INTERNATIONAL_MOBILE_WITH_ZERO}", fontsize=12)
    document.set_metadata({"title": "Planted design name"})
    document.set_xml_metadata(PLANTED_TITLE_XMP)
    document.save(src)
    document.close()
    with pymupdf.open(src) as planted:
        assert "Planted design name" in planted.get_xml_metadata()

    redact_phone(src, tmp_path / "out.pdf", title="Planted Resume")

    with pymupdf.open(tmp_path / "out.pdf") as published:
        assert published.metadata["title"] == "Planted Resume"
        assert published.get_xml_metadata() == ""
    every_object = every_stream_and_object(tmp_path / "out.pdf")
    assert "Planted design name" not in every_object
    assert "dc:title" not in every_object


def test_redact_phone_keeps_words_that_end_in_tel(tmp_path):
    # Canva turns every text block into a bookmark, so ordinary words like "Intel:" sit in the outline.
    src = tmp_path / "cv.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Intel: Software Intern", fontsize=12)
    page.insert_text((72, 96), "Hotel: Grand", fontsize=12)
    page.insert_text((72, 120), f"Tel: {INTERNATIONAL_MOBILE_WITH_ZERO}", fontsize=12)
    document.set_toc([[1, "Intel: Software Intern", 1], [1, "Hotel: Grand", 1], [1, f"Tel: {INTERNATIONAL_MOBILE_WITH_ZERO}", 1]])
    document.save(src)

    assert redact_phone(src, tmp_path / "out.pdf") == 1

    out = pymupdf.open(tmp_path / "out.pdf")
    assert [entry[1] for entry in out.get_toc()] == ["Intel: Software Intern", "Hotel: Grand", "Tel:"]
    assert LOCAL_MOBILE not in out[0].get_text()


def test_redact_phone_refuses_a_phone_left_in_an_embedded_stream(tmp_path):
    src = make_pdf(tmp_path / "cv.pdf", ["AN KAI CHEN", INTERNATIONAL_MOBILE_WITH_ZERO])
    document = pymupdf.open(src)
    document.embfile_add("contact.txt", f"mobile {INTERNATIONAL_MOBILE}".encode())
    document.saveIncr()
    document.close()

    with pytest.raises(ValueError, match="saved PDF objects"):
        redact_phone(src, tmp_path / "out.pdf")
    assert not (tmp_path / "out.pdf").exists()


@pytest.mark.parametrize(
    ("hex_digits", "expected"),
    [
        ("FEFF002B0038", "+8"),
        ("2B383836", "+886"),
        ("2B3", "+0"),  # odd length: the PDF spec treats the missing final digit as 0
        ("2B 38\n38", "+88"),
    ],
)
def test_decode_hex_string(hex_digits, expected):
    assert _decode_hex_string(hex_digits) == expected


def test_redact_phone_refuses_a_pdf_without_a_phone(tmp_path):
    with pytest.raises(ValueError):
        redact_phone(make_pdf(tmp_path / "a.pdf", ["no phone here"]), tmp_path / "b.pdf")
    assert not (tmp_path / "b.pdf").exists()


def test_import_image_caps_width_and_drops_exif(tmp_path):
    src = tmp_path / "big.jpg"
    exif = Image.Exif()
    exif[0x010F] = "CameraMaker"
    exif[0x8825] = {1: "N", 2: (25.0, 2.0, 0.0)}  # GPS IFD
    Image.new("RGB", (3000, 2000), (200, 120, 40)).save(src, exif=exif)
    assert Image.open(src).getexif()

    out = import_image(src, tmp_path / "nested" / "out.jpg")

    with Image.open(out) as image:
        assert image.format == "JPEG"
        assert image.size == (1600, 1067)
        assert not image.getexif()
        assert "exif" not in image.info


def test_import_image_never_upscales(tmp_path):
    src = tmp_path / "small.png"
    Image.new("RGBA", (800, 600), (10, 20, 30, 255)).save(src)
    out = import_image(src, tmp_path / "out.png")
    with Image.open(out) as image:
        assert image.format == "PNG"
        assert image.size == (800, 600)


def test_import_image_crops_before_capping_the_width(tmp_path):
    # A 2400x1000 image: left half red, right half blue. Cropping to the right half keeps only blue,
    # and the 1200-wide crop is then within the width cap, so it is not resized.
    src = tmp_path / "wide.png"
    image = Image.new("RGB", (2400, 1000), (255, 0, 0))
    image.paste((0, 0, 255), (1200, 0, 2400, 1000))
    image.save(src)

    out = import_image(src, tmp_path / "out.png", crop=(1200, 100, 2400, 900))

    with Image.open(out) as cropped:
        assert cropped.size == (1200, 800)
        assert cropped.convert("RGB").getcolors() == [(1200 * 800, (0, 0, 255))]


def test_import_image_refuses_a_crop_outside_the_image(tmp_path):
    src = tmp_path / "small.png"
    Image.new("RGB", (100, 100)).save(src)
    with pytest.raises(ValueError, match="crop"):
        import_image(src, tmp_path / "out.png", crop=(0, 0, 120, 100))
    assert not (tmp_path / "out.png").exists()


def test_import_image_flattens_a_multi_picture_jpeg(tmp_path):
    # Many phone and camera JPEGs open in Pillow as MPO, with a second (depth or preview) frame.
    src = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"
    first = Image.new("RGB", (2000, 1500), (200, 120, 40))
    second = Image.new("RGB", (2000, 1500), (10, 20, 30))
    first.save(src, format="MPO", save_all=True, append_images=[second], exif=exif)
    with Image.open(src) as original:
        assert original.format == "MPO"
        assert original.n_frames == 2

    out = import_image(src, tmp_path / "out.jpg")

    with Image.open(out) as image:
        assert image.format == "JPEG"
        assert getattr(image, "n_frames", 1) == 1
        assert image.size == (1600, 1200)
        assert image.getpixel((10, 10)) == pytest.approx((200, 120, 40), abs=4)
        assert not image.getexif()
        assert "exif" not in image.info


def test_import_image_still_refuses_an_animated_gif(tmp_path):
    src = tmp_path / "anim.gif"
    frames = [Image.new("RGB", (40, 40), color) for color in ((255, 0, 0), (0, 0, 255))]
    frames[0].save(src, save_all=True, append_images=frames[1:], duration=100, loop=0)
    with pytest.raises(ValueError, match="animated"):
        import_image(src, tmp_path / "out.gif")


def make_thirds_image(path: Path) -> Path:
    """A 300x100 image whose left, middle, and right thirds are red, green, and blue."""
    image = Image.new("RGB", (300, 100))
    for index, color in enumerate((RED, GREEN, BLUE)):
        image.paste(color, (100 * index, 0, 100 * (index + 1), 100))
    image.save(path)
    return path


def make_checkerboard(size: tuple[int, int], square: int) -> Image.Image:
    """Black and white squares `square` pixels wide."""
    width, height = size
    board = Image.new("L", size, 255)
    for top in range(0, height, square):
        for left in range((top // square) % 2 * square, width, 2 * square):
            board.paste(0, (left, top, left + square, top + square))
    return board.convert("RGB")


def gray_spread(image: Image.Image, box: tuple[int, int, int, int]) -> int:
    """How far apart the darkest and the lightest gray in `box` are: 255 on a black and white checkerboard."""
    darkest, lightest = image.crop(box).convert("L").getextrema()
    return lightest - darkest


def blurred_in_full(box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """The part of a blur box inside the ring along its edge where the blur fades in (BLUR_FEATHER_SHARE)."""
    left, top, right, bottom = box
    ring = round(BLUR_FEATHER_SHARE * min(right - left, bottom - top))
    return (left + ring, top + ring, right - ring, bottom - ring)


# Squares a fifth of a blur box's longer side, about the size of a face's eyes and mouth in a box drawn around the face:
# a blur too light to hide a face leaves them apart.
FACE_FEATURE_SHARE = 0.2
# The most the grays may spread where a box is blurred in full, of the 255 between the board's black and white squares.
# On these tests' boards, a blur radius of a quarter of the box's longer side (BLUR_RADIUS_SHARE) leaves 1 or 2, and
# an eighth leaves 5 on the board on gray and 29 on the first box of the full board. A sixth still leaves 3 or less,
# so the radius itself is pinned by the edge test below.
MAX_BLURRED_SPREAD = 3
# The blur the selfie's faces were checked at (REVIEW.md): a Gaussian radius of a quarter of a box's longer side. A
# lighter one would need the photo checked again, so it is pinned here, not read from BLUR_RADIUS_SHARE.
CHECKED_BLUR_RADIUS_SHARE = 0.25


def test_import_all_flips_an_image_left_to_right_before_its_crop(tmp_path):
    # A phone's front camera saves a selfie mirrored, so the text on a shirt reads backwards. The crop box is in the
    # source's pixels, on the flipped image: [0, 0, 100, 100] is its left third, which the flip made blue.
    src = make_thirds_image(tmp_path / "thirds.png")
    manifest_lines = [
        "[[image]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/flipped.png"',
        'flip = "horizontal"',
        "[[image]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/flipped-cropped.png"',
        'flip = "horizontal"',
        "crop = [0, 0, 100, 100]",
    ]
    run_import_all(tmp_path, manifest_lines)

    with Image.open(tmp_path / "out" / "flipped.png") as flipped:
        assert flipped.size == (300, 100)
        assert [flipped.getpixel((x, 50)) for x in (50, 150, 250)] == [BLUE, GREEN, RED]
    with Image.open(tmp_path / "out" / "flipped-cropped.png") as cropped:
        assert cropped.size == (100, 100)
        assert cropped.getcolors() == [(100 * 100, BLUE)]


def test_import_all_blurs_each_blur_box_past_recognition_and_nothing_else(tmp_path):
    # Two strangers' faces, as two boxes on a checkerboard whose squares are as big as a face's features in them.
    # Inside the ring along its edge, each box comes out one smooth patch, no square of it told apart from the next; in
    # the ring the blur fades in, so the box's outermost pixels are still nearly the board's, and the patch has no hard
    # edge; and every pixel outside the boxes is as it was.
    boxes = [(96, 64, 256, 264), (416, 32, 536, 352)]
    square = round(FACE_FEATURE_SHARE * min(max(right - left, bottom - top) for left, top, right, bottom in boxes))
    src = tmp_path / "board.png"
    make_checkerboard((640, 400), square).save(src)
    manifest_lines = [
        "[[image]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/blurred.png"',
        f"blur = {json.dumps([list(box) for box in boxes])}",
    ]
    run_import_all(tmp_path, manifest_lines)

    with Image.open(src) as original, Image.open(tmp_path / "out" / "blurred.png") as blurred:
        assert blurred.size == original.size
        changes = ImageChops.difference(original, blurred)
        for box in boxes:
            left, top, right, bottom = box
            assert gray_spread(original, box) == 255
            assert gray_spread(blurred, blurred_in_full(box)) <= MAX_BLURRED_SPREAD
            ring = blurred_in_full(box)[0] - left
            edges = [
                (left, top, right, top + 1),
                (left, bottom - 1, right, bottom),
                (left, top, left + 1, bottom),
                (right - 1, top, right, bottom),
            ]
            for edge in edges:
                assert max(high for _low, high in changes.crop(edge).getextrema()) <= math.ceil(255 / ring)
            changes.paste((0, 0, 0), box)
        assert changes.getbbox() is None


def test_import_all_blurs_a_box_at_least_as_strongly_as_the_selfie_was_checked_at(tmp_path):
    # A sharp edge from black to white runs down the image at x 400, through two boxes: one wider than tall and one
    # taller than wide, so the radius must follow each box's longer side. Inside the ring along a box's edge, every
    # pixel of its middle row is at least as close to mid-gray as a Gaussian blur of a quarter of the box's longer side
    # leaves it (within 1 level, for the rounding to whole grays): a heavier blur passes, and a radius cut by a
    # twenty-fifth, to 0.24, fails.
    edge = 400
    boxes = [(280, 40, 520, 200), (325, 250, 475, 470)]
    src = tmp_path / "edge.png"
    image = Image.new("RGB", (800, 500), (0, 0, 0))
    image.paste((255, 255, 255), (edge, 0, 800, 500))
    image.save(src)
    manifest_lines = [
        "[[image]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/blurred.png"',
        f"blur = {json.dumps([list(box) for box in boxes])}",
    ]
    run_import_all(tmp_path, manifest_lines)

    with Image.open(tmp_path / "out" / "blurred.png") as blurred:
        grays = blurred.convert("L")
    for box in boxes:
        left, top, right, bottom = box
        radius = CHECKED_BLUR_RADIUS_SHARE * max(right - left, bottom - top)
        full_left, full_top, full_right, full_bottom = blurred_in_full(box)
        row = (full_top + full_bottom) // 2
        for column in range(full_left, full_right):
            gaussian = 255 * NormalDist().cdf((column + 0.5 - edge) / radius)
            assert abs(grays.getpixel((column, row)) - 127.5) <= abs(gaussian - 127.5) + 1, (box, column)


def test_import_all_places_blur_boxes_on_the_flipped_source_before_the_crop(tmp_path):
    # A plain gray image with a checkerboard at x 80 to 400, which the flip moves to x 400 to 720. The blur box is
    # there, in the flipped source's pixels, and the crop then keeps x 240 to 800 and y 50 to 550: the output is 160 px
    # of untouched gray, then the blurred board, its squares no longer told apart where it is blurred in full.
    src = tmp_path / "board-on-gray.png"
    image = Image.new("RGB", (800, 600), (128, 128, 128))
    image.paste(make_checkerboard((320, 320), round(FACE_FEATURE_SHARE * 320)), (80, 100))
    image.save(src)
    manifest_lines = [
        "[[image]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/blurred.png"',
        'flip = "horizontal"',
        "blur = [[400, 100, 720, 420]]",
        "crop = [240, 50, 800, 550]",
    ]
    run_import_all(tmp_path, manifest_lines)

    with Image.open(tmp_path / "out" / "blurred.png") as blurred:
        assert blurred.size == (560, 500)
        assert blurred.crop((0, 0, 160, 500)).getcolors() == [(160 * 500, (128, 128, 128))]
        left, top, right, bottom = blurred_in_full((400, 100, 720, 420))
        assert gray_spread(blurred, (left - 240, top - 50, right - 240, bottom - 50)) <= MAX_BLURRED_SPREAD


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"blur": [(0, 0, 120, 50)]}, "blur"),
        ({"blur": [(40, 40, 40, 60)]}, "blur"),
        ({"flip": "vertical"}, "flip"),
    ],
)
def test_import_image_refuses_a_blur_box_outside_the_image_or_an_unknown_flip(tmp_path, options, message):
    src = tmp_path / "small.png"
    Image.new("RGB", (100, 100)).save(src)
    with pytest.raises(ValueError, match=message):
        import_image(src, tmp_path / "out.png", **options)
    assert not (tmp_path / "out.png").exists()


@pytest.mark.parametrize(("mode", "suffix"), [("P", "png"), ("P", "gif"), ("1", "png")])
def test_import_all_blurs_a_palette_or_one_bit_image(tmp_path, mode, suffix):
    # A palette image's pixels are indexes into its palette and a 1-bit image's are black or white, neither of which a
    # blur can average: the box comes out a smooth patch all the same, and every pixel outside it is as it was.
    box = (80, 40, 240, 200)
    src = tmp_path / f"board.{suffix}"
    make_checkerboard((320, 240), round(FACE_FEATURE_SHARE * 160)).convert(mode).save(src)
    manifest_lines = [
        "[[image]]",
        f"src = {json.dumps(str(src))}",
        f'dest = "out/blurred.{suffix}"',
        f"blur = [{list(box)}]",
    ]
    run_import_all(tmp_path, manifest_lines)

    with Image.open(src) as original, Image.open(tmp_path / "out" / f"blurred.{suffix}") as blurred:
        assert gray_spread(original, box) == 255
        assert gray_spread(blurred, blurred_in_full(box)) <= MAX_BLURRED_SPREAD
        changes = ImageChops.difference(original.convert("RGB"), blurred.convert("RGB"))
        changes.paste((0, 0, 0), box)
        assert changes.getbbox() is None


def make_half_transparent(mode: str, size: tuple[int, int], edge: int) -> Image.Image:
    """An image in `mode`, transparent left of x `edge` and opaque white from there on; the transparent pixels' own
    color is black, as an editor often leaves it."""
    width, height = size
    if mode == "P":
        image = Image.new("P", size, 0)
        image.putpalette([0, 0, 0, 255, 255, 255])
        image.paste(1, (edge, 0, width, height))
        image.info["transparency"] = 0
        return image
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    image.paste((255, 255, 255, 255), (edge, 0, width, height))
    return image.convert(mode)


@pytest.mark.parametrize("mode", ["RGBA", "LA", "P"])
def test_import_all_blurs_a_transparent_image_without_darkening_it(tmp_path, mode):
    # A box across the edge between transparent black and opaque white: its alpha is blurred, but the black of the
    # transparent pixels never bleeds into the white, so every pixel in the box that shows at all is white.
    box = (100, 40, 300, 200)
    src = tmp_path / "half.png"
    original = make_half_transparent(mode, (400, 240), 200)
    original.save(src)
    manifest_lines = [
        "[[image]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/blurred.png"',
        f"blur = [{list(box)}]",
    ]
    run_import_all(tmp_path, manifest_lines)

    with Image.open(tmp_path / "out" / "blurred.png") as output:
        blurred = output.convert("RGBA")
    patch = blurred.crop(box)
    lowest_alpha, highest_alpha = patch.getchannel("A").crop(blurred_in_full((0, 0, 200, 160))).getextrema()
    assert 0 < lowest_alpha and highest_alpha < 255
    shown = [color for *color, alpha in patch.get_flattened_data() if alpha > 0]
    assert set(map(tuple, shown)) == {(255, 255, 255)}
    changes = ImageChops.difference(original.convert("RGBA"), blurred)
    changes.paste((0, 0, 0, 0), box)
    assert changes.getbbox() is None


def test_import_image_refuses_a_blur_box_on_an_image_of_more_than_8_bits_a_channel(tmp_path):
    # Pillow blurs only 8 bits a channel, and turning a 16-bit image into an 8-bit one is a choice for whoever saves it.
    src = tmp_path / "deep.png"
    Image.new("I;16", (100, 100), 40000).save(src)
    with pytest.raises(ValueError, match="8 bits a channel"):
        import_image(src, tmp_path / "out.png", blur=[(10, 10, 50, 50)])
    assert not (tmp_path / "out.png").exists()


# A phone photo of a crowd, as the hero's Louvre photo is: a JPEG, cropped and scaled down by its entry, with a box over
# a stranger's face. Its pixels are a checkerboard whose squares are a fifth of the face box's side (FACE_FEATURE_SHARE).
PHOTO_SIZE = (1200, 900)
PHOTO_CROP = (240, 180, 1040, 780)
PHOTO_MAX_WIDTH = 400
FACE_BOX = (480, 360, 640, 520)
# A box outside the crop, which blurs nothing the output shows. Were the boxes placed on the cropped image instead of
# the source, it would land inside the output.
CROPPED_OUT_BOX = (40, 40, 200, 160)
# How far, in output pixels, a change to the source's pixels reaches once the image is scaled down: the Lanczos
# filter's three lobes.
LANCZOS_REACH = 3
# And once it is saved as a JPEG: a changed pixel changes the block it is in, 16 px square since the JPEG keeps its
# color at half resolution (4:2:0), and the decoder's smooth upsampling of that color reads 2 px into the next block.
JPEG_BLOCK = 16
UPSAMPLING_REACH = 2
# The most the grays may spread where the face box is blurred in full, once scaled down and saved as a JPEG: the
# quantization's noise on a smooth patch, against 255 on the board.
MAX_JPEG_BLURRED_SPREAD = 8


def make_phone_jpeg(path: Path, size: tuple[int, int], square: int) -> Path:
    """A checkerboard saved as a phone saves a photo: a JPEG whose EXIF holds a GPS IFD, with an XMP packet and a
    comment."""
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"
    exif[0x8825] = {1: "N", 2: (25.0, 2.0, 0.0)}  # GPS IFD
    board = make_checkerboard(size, square)
    board.save(path, quality=95, exif=exif, xmp=PLANTED_TITLE_XMP.encode(), comment="Planted Person")
    return path


def in_output(box: tuple[int, int, int, int], crop: tuple[int, int, int, int], scale: float) -> tuple[int, ...]:
    """Where a box in the source's pixels lands in an output cropped to `crop`, then scaled by `scale`."""
    return tuple(round((value - origin) * scale) for value, origin in zip(box, crop[:2] * 2))


def grown(box: tuple[int, ...], by: int) -> tuple[int, int, int, int]:
    """`box` with `by` pixels more on every side (fewer, if `by` is negative)."""
    left, top, right, bottom = box
    return (left - by, top - by, right + by, bottom + by)


def jpeg_reach(box: tuple[int, ...]) -> tuple[int, int, int, int]:
    """The pixels of a scaled-down JPEG that a change to the pixels of `box` (in output pixels) can change: every block
    the box touches once grown by LANCZOS_REACH, and UPSAMPLING_REACH more."""
    left, top, right, bottom = grown(box, LANCZOS_REACH)
    blocks = (
        left // JPEG_BLOCK * JPEG_BLOCK,
        top // JPEG_BLOCK * JPEG_BLOCK,
        -(-right // JPEG_BLOCK) * JPEG_BLOCK,
        -(-bottom // JPEG_BLOCK) * JPEG_BLOCK,
    )
    return grown(blocks, UPSAMPLING_REACH)


def test_import_all_blurs_a_jpeg_in_source_pixels_then_crops_it_scales_it_and_strips_its_metadata(tmp_path):
    # The face box is in the source's pixels, before the crop and the width cap: the output shows it scaled from where
    # the crop starts, one smooth patch where it is blurred in full, and every pixel beyond the reach of the scaling and
    # the JPEG's blocks the same as in the entry imported without its boxes. The box outside the crop changes nothing.
    # The source's EXIF (with its GPS IFD), XMP, and comment are gone, and the metadata check finds nothing.
    side = max(FACE_BOX[2] - FACE_BOX[0], FACE_BOX[3] - FACE_BOX[1])
    src = make_phone_jpeg(tmp_path / "photo.jpg", PHOTO_SIZE, round(FACE_FEATURE_SHARE * side))
    assert {"EXIF", "a GPS IFD in its EXIF", "XMP", "a comment"} <= set(metadata_problems(src))
    options = [
        f"src = {json.dumps(str(src))}",
        f"crop = {json.dumps(list(PHOTO_CROP))}",
        f"max_width = {PHOTO_MAX_WIDTH}",
    ]
    manifest_lines = [
        "[[image]]",
        'dest = "out/blurred.jpg"',
        *options,
        f"blur = {json.dumps([list(FACE_BOX), list(CROPPED_OUT_BOX)])}",
        "[[image]]",
        'dest = "out/plain.jpg"',
        *options,
    ]
    run_import_all(tmp_path, manifest_lines)

    scale = PHOTO_MAX_WIDTH / (PHOTO_CROP[2] - PHOTO_CROP[0])
    face = in_output(FACE_BOX, PHOTO_CROP, scale)
    blurred_in_full_in_output = grown(in_output(blurred_in_full(FACE_BOX), PHOTO_CROP, scale), -LANCZOS_REACH)
    with Image.open(tmp_path / "out" / "blurred.jpg") as blurred, Image.open(tmp_path / "out" / "plain.jpg") as plain:
        assert blurred.format == plain.format == "JPEG"
        assert blurred.size == plain.size == (400, 300)
        assert gray_spread(plain, blurred_in_full_in_output) > 200
        assert gray_spread(blurred, blurred_in_full_in_output) <= MAX_JPEG_BLURRED_SPREAD
        changes = ImageChops.difference(plain, blurred)
        changes.paste((0, 0, 0), jpeg_reach(face))
        assert changes.getbbox() is None
        assert not blurred.getexif()
        assert not {"exif", "xmp", "comment"} & set(blurred.info)
    assert metadata_problems(tmp_path / "out" / "blurred.jpg") == []


@pytest.mark.parametrize(
    ("blur", "problem"),
    [
        ("[[1100, 100, 1201, 200]]", "is not inside the 1200x900 image"),
        ("[[300, -1, 400, 200]]", "is not inside the 1200x900 image"),
        ("[[300, 100, 300, 200]]", "is empty"),
        ("[[300, 200, 400, 100]]", "is empty"),
        ("[[300, 100, 400]]", "is not four whole numbers"),
        ("[[300, 100, 400.5, 200]]", "is not four whole numbers"),
        ("[300, 100, 400, 200]", "must be a list of boxes"),
    ],
    ids=["past the right edge", "above the top", "no width", "upside down", "three numbers", "a fraction", "not nested"],
)
def test_import_all_names_the_entry_whose_blur_box_is_not_a_box_inside_the_image(tmp_path, blur, problem):
    src = tmp_path / "photo.jpg"
    make_checkerboard(PHOTO_SIZE, 40).save(src)
    manifest_lines = ["[[image]]", f"src = {json.dumps(str(src))}", 'dest = "out/faces.jpg"', f"blur = {blur}"]
    result = run_import_all(tmp_path, manifest_lines, check=False)
    assert result.returncode != 0
    assert "[[image]] entry out/faces.jpg" in result.stderr
    assert problem in result.stderr
    assert not (tmp_path / "out" / "faces.jpg").exists()


def test_import_all_refuses_an_option_its_table_does_not_take_before_it_imports_anything(tmp_path):
    # Ignored, a misspelled `blur` would publish the faces it was meant to hide.
    src = tmp_path / "photo.jpg"
    make_checkerboard(PHOTO_SIZE, 40).save(src)
    manifest_lines = [
        "[[image]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/first.jpg"',
        "[[image]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/faces.jpg"',
        "blurs = [[300, 100, 400, 200]]",
    ]
    result = run_import_all(tmp_path, manifest_lines, check=False)
    assert result.returncode != 0
    assert "[[image]] entry out/faces.jpg" in result.stderr
    assert "'blurs'" in result.stderr
    assert not (tmp_path / "out").exists()


def test_transcode_video_is_h264_and_under_limit(tmp_path):
    src = make_video(tmp_path / "in.mp4")
    out = transcode_video(src, tmp_path / "out" / "clip.mp4")
    info = probe_codec(out)
    assert "Video: h264" in info
    assert "Audio:" not in info
    assert "1280x720" in info
    assert out.stat().st_size <= 10 * 1024 * 1024


def test_transcode_video_evens_out_an_odd_width(tmp_path):
    # Screen recordings and cropped clips often have odd sizes, which libx264 with yuv420p rejects.
    # The source is yuv444p because an odd-sized yuv420p clip cannot be written in the first place.
    src = make_video(tmp_path / "odd.mp4", seconds=1.0, size=(641, 361), pix_fmt="yuv444p")
    out = transcode_video(src, tmp_path / "out.mp4")
    info = probe_codec(out)
    assert "Video: h264" in info
    assert "640x360" in info


def make_tagged_video(tmp_path: Path) -> Path:
    """A one-second clip whose container holds a title, a comment, an artist, and a chapter title, as a phone or an
    editor writes them."""
    tags = tmp_path / "tags.txt"
    tags.write_text(
        ";FFMETADATA1\ntitle=planted title\ncomment=planted comment\nartist=planted artist\n"
        "[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=500\ntitle=planted chapter\n",
        encoding="utf-8",
    )
    src = tmp_path / "tagged.mp4"
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "testsrc=size=320x240:rate=10:duration=1", "-i", str(tags),
        "-map", "0", "-map_metadata", "1", "-map_chapters", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src),
    ]  # fmt: skip
    subprocess.run(command, check=True, capture_output=True)
    for tag in (b"planted title", b"planted comment", b"planted artist", b"planted chapter"):
        assert tag in src.read_bytes(), tag
    return src


def test_transcode_video_and_its_poster_drop_the_sources_metadata(tmp_path):
    src = make_tagged_video(tmp_path)
    video = transcode_video(src, tmp_path / "out.mp4")
    poster = video_poster(src, tmp_path / "poster.jpg")
    assert b"planted" not in video.read_bytes()
    assert b"planted" not in poster.read_bytes()
    assert "Video: h264" in probe_codec(video)


def test_transcode_video_raises_when_it_cannot_fit(tmp_path):
    src = make_video(tmp_path / "in.mp4", seconds=1.0)
    with pytest.raises(ValueError):
        transcode_video(src, tmp_path / "out.mp4", max_mb=0.0001)


RED, GREEN, BLUE, WHITE = (230, 30, 30), (30, 200, 30), (30, 30, 230), (240, 240, 240)


def make_halves_video(path: Path, seconds: float, fps: int, size: tuple[int, int], colors_by_second: list) -> Path:
    """A clip whose left half and right half each show a solid color that changes every second: `colors_by_second[n]`
    is the (left, right) pair of second n."""
    width, height = size
    writer = imageio_ffmpeg.write_frames(str(path), size, fps=fps, codec="libx264", macro_block_size=1)
    writer.send(None)
    for frame_index in range(int(seconds * fps)):
        left, right = colors_by_second[frame_index // fps]
        row = bytes(left) * (width // 2) + bytes(right) * (width - width // 2)
        writer.send(row * height)
    writer.close()
    return path


def frame_colors(path: Path) -> tuple[tuple[int, int], list[list[tuple[int, int, int]]]]:
    """The size of a video as a player shows it, and, for every frame, the colors at the middles of its four quarters
    (top left, top right, bottom left, bottom right)."""
    reader = imageio_ffmpeg.read_frames(str(path))
    width, height = next(reader)["size"]
    points = [(column * width // 4, row * height // 4) for row in (1, 3) for column in (1, 3)]
    samples = []
    for frame in reader:
        samples.append([tuple(frame[3 * (y * width + x) : 3 * (y * width + x) + 3]) for x, y in points])
    return (width, height), samples


def nearest(color: tuple[int, int, int], palette: tuple) -> tuple[int, int, int]:
    return min(palette, key=lambda candidate: sum(abs(channel - other) for channel, other in zip(color, candidate)))


def test_import_all_cuts_a_video_to_its_entrys_start_s_and_duration_s(tmp_path):
    # Four seconds, one color a second: red, green, blue, white. The entry keeps 1.0 s to 3.0 s, green then blue.
    colors_by_second = [(color, color) for color in (RED, GREEN, BLUE, WHITE)]
    src = make_halves_video(tmp_path / "clip.mp4", 4.0, 10, (320, 180), colors_by_second)
    manifest_lines = [
        "[[video]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/cut.mp4"',
        "start_s = 1.0",
        "duration_s = 2.0",
        "poster_s = 0.5",
    ]
    run_import_all(tmp_path, manifest_lines)

    _size, samples = frame_colors(tmp_path / "out" / "cut.mp4")
    colors = [nearest(frame[0], (RED, GREEN, BLUE, WHITE)) for frame in samples]
    assert len(colors) == 20
    assert colors == [GREEN] * 10 + [BLUE] * 10
    # The poster is taken from the cut clip, 0.5 s into it.
    with Image.open(tmp_path / "out" / "cut.jpg") as poster:
        assert nearest(poster.convert("RGB").getpixel((80, 45)), (RED, GREEN, BLUE, WHITE)) == GREEN


def test_import_all_crops_a_video_to_its_entrys_crop(tmp_path):
    # A screen recording of a web player: the clip is the left half (red), and the right half (blue) stands for the
    # page around it, such as a live chat with other people's names. The entry keeps the left half only.
    src = make_halves_video(tmp_path / "recording.mp4", 1.0, 10, (320, 180), [(RED, BLUE)])
    manifest_lines = [
        "[[video]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/player.mp4"',
        "crop = [0, 20, 144, 160]",
    ]
    run_import_all(tmp_path, manifest_lines)

    size, samples = frame_colors(tmp_path / "out" / "player.mp4")
    assert size == (144, 140)
    assert samples
    assert all(nearest(color, (RED, BLUE)) == RED for frame in samples for color in frame)
    with Image.open(tmp_path / "out" / "player.jpg") as poster:
        assert poster.size == (144, 140)


def test_import_all_refuses_a_video_crop_that_is_not_four_numbers(tmp_path):
    src = make_halves_video(tmp_path / "recording.mp4", 1.0, 10, (320, 180), [(RED, BLUE)])
    result = run_import_all(
        tmp_path,
        ["[[video]]", f"src = {json.dumps(str(src))}", 'dest = "out/player.mp4"', "crop = [0, 20, 144]"],
        check=False,
    )
    assert result.returncode != 0
    assert "crop" in result.stderr
    assert not (tmp_path / "out" / "player.mp4").exists()


def test_transcode_video_turns_a_phone_video_upright_and_keeps_no_rotation(tmp_path):
    # A phone stores a portrait video as landscape frames with a display matrix that says to turn them a quarter turn
    # clockwise (ffmpeg shows it as a rotation of -90 degrees). The output must be upright portrait frames with no
    # rotation left in it, or a player would turn them again.
    landscape = make_halves_video(tmp_path / "landscape.mp4", 1.0, 10, (320, 180), [(RED, BLUE)])
    rotated = tmp_path / "rotated.mp4"
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
        "-display_rotation", "-90", "-i", str(landscape), "-c", "copy", str(rotated),
    ]  # fmt: skip
    subprocess.run(command, check=True, capture_output=True)
    assert "rotation of -90" in probe_codec(rotated)

    out = transcode_video(rotated, tmp_path / "upright.mp4")

    info = probe_codec(out)
    assert "180x320" in info
    assert "rotation" not in info.lower()
    size, samples = frame_colors(out)
    assert size == (180, 320)
    # A quarter turn clockwise puts the left half (red) on top and the right half (blue) at the bottom.
    assert [nearest(color, (RED, BLUE)) for color in samples[0]] == [RED, RED, BLUE, BLUE]


RAMP_FIRST_LEVEL, RAMP_STEP = 10, 12


def make_ramp_video(path: Path, frames: int, fps: int, size: tuple[int, int]) -> Path:
    """A clip whose every frame is one solid gray, a step lighter than the frame before: frame n is
    RAMP_FIRST_LEVEL + RAMP_STEP * n, so each frame's number can be read back from its color."""
    width, height = size
    writer = imageio_ffmpeg.write_frames(str(path), size, fps=fps, codec="libx264", macro_block_size=1)
    writer.send(None)
    for frame_index in range(frames):
        writer.send(bytes([RAMP_FIRST_LEVEL + RAMP_STEP * frame_index]) * (3 * width * height))
    writer.close()
    return path


def test_import_all_plays_a_boomerang_video_forward_then_back_with_no_seam(tmp_path):
    # Twenty frames at 10 fps; the entry keeps 0.25 s to 1.25 s, frames 3 to 12, and plays them forward, then back.
    src = make_ramp_video(tmp_path / "ramp.mp4", 20, 10, (160, 90))
    manifest_lines = [
        "[[video]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/boomerang.mp4"',
        "start_s = 0.25",
        "duration_s = 1.0",
        "boomerang = true",
    ]
    run_import_all(tmp_path, manifest_lines)

    _size, samples = frame_colors(tmp_path / "out" / "boomerang.mp4")
    frame_numbers = [round((frame[0][0] - RAMP_FIRST_LEVEL) / RAMP_STEP) for frame in samples]
    # Back from frame 11, not 12, and only to frame 4, not 3: the turn is not shown twice, and neither is frame 3 when
    # the loop starts again, so every step, the one from the last frame back to the first included, is one frame.
    assert frame_numbers == list(range(3, 13)) + list(range(11, 3, -1))
    looped = frame_numbers + frame_numbers[:1]
    assert all(abs(after - before) == 1 for before, after in zip(looped, looped[1:]))
    info = probe_codec(tmp_path / "out" / "boomerang.mp4")
    assert "Video: h264" in info
    assert "Audio:" not in info
    assert "10 fps" in info


def test_import_all_takes_the_poster_at_its_entrys_poster_s_of_the_cut_clip(tmp_path):
    # The ramp's frames 3 to 12 and back to 4, as a boomerang. `poster_s = 0` is the first frame the page plays,
    # frame 3, so the still a page shows before the clip starts is the frame it starts on; the default, 0.5 s, is
    # frame 8.
    src = make_ramp_video(tmp_path / "ramp.mp4", 20, 10, (160, 90))
    manifest_lines = [
        "[[video]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/boomerang.mp4"',
        "start_s = 0.25",
        "duration_s = 1.0",
        "boomerang = true",
        "poster_s = 0",
    ]
    run_import_all(tmp_path, manifest_lines)

    _size, samples = frame_colors(tmp_path / "out" / "boomerang.mp4")
    first_frame_level = samples[0][0][0]
    with Image.open(tmp_path / "out" / "boomerang.jpg") as poster:
        poster_level = poster.convert("L").getpixel((80, 45))
    assert round((poster_level - RAMP_FIRST_LEVEL) / RAMP_STEP) == 3
    assert abs(poster_level - first_frame_level) <= 3


def test_video_poster_and_contact_sheet(tmp_path):
    src = make_video(tmp_path / "in.mp4", seconds=2.0, size=(640, 360))
    poster = video_poster(src, tmp_path / "poster.jpg")
    with Image.open(poster) as image:
        assert image.format == "JPEG"
        assert image.size == (640, 360)
    sheet = contact_sheet(src, tmp_path / "sheet.jpg", frames=6)
    with Image.open(sheet) as image:
        assert image.width > 640


def test_contact_sheet_reads_a_gif_without_frame_delays(tmp_path):
    # A GIF with no Graphic Control Extensions, so no frame delays (some tools export a rendered clip so): ffmpeg
    # reports its duration as N/A and plays each frame for its default 0.1 s.
    src = tmp_path / "anim.gif"
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)] * 3
    frames = [Image.new("RGB", (64, 64), color) for color in colors]
    frames[0].save(src, save_all=True, append_images=frames[1:], loop=0)
    # Each extension is 21 F9 04, four bytes of fields, and a 00 terminator; one-color frames compress
    # to a few bytes, so the pattern cannot also match inside the image data.
    src.write_bytes(re.sub(rb"\x21\xf9\x04.{4}\x00", b"", src.read_bytes(), flags=re.DOTALL))
    assert "Duration: N/A" in probe_codec(src)
    sheet = contact_sheet(src, tmp_path / "sheet.jpg", frames=4)
    with Image.open(sheet) as image:
        assert image.size == (640, 640)
        # Spread over the 1.2 s the GIF plays, the four tiles are four different frames of the cycle.
        tiles = [image.getpixel((160 + 320 * (index % 2), 160 + 320 * (index // 2))) for index in range(4)]
        def channel_distance(color, tile):
            return sum(abs(color_channel - tile_channel) for color_channel, tile_channel in zip(color, tile))

        nearest = [min(set(colors), key=lambda color: channel_distance(color, tile)) for tile in tiles]
        assert len(set(nearest)) == 4


def test_render_pdf_page_with_clip(tmp_path):
    src = make_pdf(tmp_path / "doc.pdf", ["hello"])
    full = render_pdf_page(src, 0, tmp_path / "full.png", dpi=72)
    clipped = render_pdf_page(src, 0, tmp_path / "clip.png", dpi=144, clip=(0, 0, 100, 50))
    with Image.open(full) as image:
        assert image.size == (595, 842)
    with Image.open(clipped) as image:
        assert image.size == (200, 100)


def make_photo_pdf(path: Path, photo: Image.Image, rect: tuple[float, float, float, float]) -> Path:
    """A PDF page that shows `photo` in `rect`, in PDF points, as a CV shows one."""
    photo_path = path.with_suffix(".png")
    photo.save(photo_path)
    document = pymupdf.open()
    document.new_page().insert_image(pymupdf.Rect(rect), filename=str(photo_path))
    document.save(path)
    return path


# A 400x300 photo in a 200x150 point box: at 144 dpi it renders pixel for pixel, while a box read in points (or in
# pixels at 72 dpi) would land somewhere else.
PDF_PHOTO_RECT = (100, 100, 300, 250)
PDF_PHOTO_DPI = 144


def test_import_all_blurs_a_box_of_a_rendered_pdf_page_and_nothing_else(tmp_path):
    # A photo in a CV with a projector screen behind the people: the box, measured on the rendered output, comes out one
    # smooth patch, every pixel outside it is as the same render without the box has it, and a .jpg dest with boxes is
    # written as a JPEG, blurred in its box too.
    box = (120, 60, 280, 220)
    square = round(FACE_FEATURE_SHARE * (box[2] - box[0]))
    src = make_photo_pdf(tmp_path / "cv.pdf", make_checkerboard((400, 300), square), PDF_PHOTO_RECT)
    entry = [f"src = {json.dumps(str(src))}", f"clip = {list(PDF_PHOTO_RECT)}", f"dpi = {PDF_PHOTO_DPI}"]
    manifest_lines = [
        "[[pdf_page]]",
        *entry,
        'dest = "out/plain.png"',
        "[[pdf_page]]",
        *entry,
        'dest = "out/blurred.png"',
        f"blur = [{list(box)}]",
        "[[pdf_page]]",
        *entry,
        'dest = "out/blurred.jpg"',
        f"blur = [{list(box)}]",
    ]
    run_import_all(tmp_path, manifest_lines)

    with Image.open(tmp_path / "out" / "plain.png") as plain, Image.open(tmp_path / "out" / "blurred.png") as blurred:
        assert plain.size == blurred.size == (400, 300)
        assert gray_spread(plain, box) == 255
        assert gray_spread(blurred, blurred_in_full(box)) <= MAX_BLURRED_SPREAD
        changes = ImageChops.difference(plain, blurred)
        changes.paste((0, 0, 0), box)
        assert changes.getbbox() is None
    with Image.open(tmp_path / "out" / "blurred.jpg") as photo:
        assert photo.format == "JPEG"
        assert photo.size == (400, 300)
        # A JPEG's 8 px blocks ring a little around the board's hard edges; the patch itself stays smooth.
        assert gray_spread(photo, blurred_in_full(box)) <= 4 * MAX_BLURRED_SPREAD


def test_import_all_names_the_pdf_page_entry_whose_blur_box_reaches_past_the_render(tmp_path):
    src = make_photo_pdf(tmp_path / "cv.pdf", make_checkerboard((400, 300), 40), PDF_PHOTO_RECT)
    manifest_lines = [
        "[[pdf_page]]",
        f"src = {json.dumps(str(src))}",
        'dest = "out/faces.png"',
        f"clip = {list(PDF_PHOTO_RECT)}",
        f"dpi = {PDF_PHOTO_DPI}",
        "blur = [[300, 100, 401, 200]]",
    ]
    result = run_import_all(tmp_path, manifest_lines, check=False)
    assert result.returncode != 0
    assert "[[pdf_page]] entry out/faces.png" in result.stderr
    assert "is not inside the 400x300 rendered page" in result.stderr
    assert not (tmp_path / "out" / "faces.png").exists()


def test_copy_document_copies_a_pdf_without_a_phone_byte_for_byte(tmp_path):
    src = make_pdf(tmp_path / "factsheet.pdf", ["TwinWorld factsheet", "kylechen.ankai@gmail.com"])
    dest = copy_document(src, tmp_path / "files" / "factsheet.pdf")
    assert dest.read_bytes() == src.read_bytes()


def test_copy_document_refuses_a_pdf_that_holds_a_phone(tmp_path):
    src = make_pdf(tmp_path / "factsheet.pdf", ["TwinWorld factsheet", INTERNATIONAL_MOBILE])
    with pytest.raises(ValueError, match="phone"):
        copy_document(src, tmp_path / "files" / "factsheet.pdf")
    assert not (tmp_path / "files" / "factsheet.pdf").exists()


def test_copy_document_refuses_a_phone_hidden_in_a_link_or_the_metadata(tmp_path):
    with_link = make_pdf(tmp_path / "link.pdf", ["call me"])
    document = pymupdf.open(with_link)
    document[0].insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(72, 60, 200, 80), "uri": TEL_URI})
    document.saveIncr()
    document.close()
    with_metadata = make_pdf(tmp_path / "meta.pdf", ["plain page"])
    document = pymupdf.open(with_metadata)
    document.set_metadata({"subject": f"Kyle {INTERNATIONAL_MOBILE}"})
    document.saveIncr()
    document.close()
    # A comment's author and subject are readable text too, though no page shows them.
    with_comment = make_pdf(tmp_path / "comment.pdf", ["plain page"])
    document = pymupdf.open(with_comment)
    note = document[0].add_text_annot((100, 100), "see the subject")
    note.set_info(title="Reviewer", subject=f"call {LOCAL_MOBILE}")
    note.update()
    document.saveIncr()
    document.close()

    for src in (with_link, with_metadata, with_comment):
        with pytest.raises(ValueError, match="phone"):
            copy_document(src, tmp_path / "files" / src.name)


def test_copy_document_ignores_drawing_numbers_that_look_like_a_local_phone(tmp_path):
    src = tmp_path / "typeset.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "TwinWorld factsheet", fontsize=12)
    # The fill color #111318 written with ten decimals, as xdvipdfmx does: its blue, 24/255, reads "0.09" and
    # eight more digits, the shape of a local phone number.
    fill_color = " ".join(f"{channel / 255:.10f}" for channel in (0x11, 0x13, 0x18))
    content_xref = page.get_contents()[0]
    drawing = f"\nq {fill_color} rg 72 100 128 40 re f Q\n".encode()
    document.update_stream(content_xref, document.xref_stream(content_xref) + drawing)
    document.save(src)
    document.close()
    with pymupdf.open(src) as saved:
        assert f"{0x18 / 255:.10f}" in saved.xref_stream(saved[0].get_contents()[0]).decode("latin-1")
    assert copy_document(src, tmp_path / "files" / "typeset.pdf").exists()


# `sitetools` is not installed, so `python -m sitetools.import_all` must run from here.
TOOLS_DIR = Path(__file__).resolve().parent.parent


def run_import_all(
    tmp_path: Path, manifest_lines: list[str], home: Path | None = None, check: bool = True
) -> subprocess.CompletedProcess:
    """Run import_all on these manifest lines; `home` stands in for the user's home folder when given. With `check`, a
    failed run raises; without it, the caller reads its return code and stderr."""
    manifest = tmp_path / "manifest.toml"
    manifest.write_text("\n".join(manifest_lines), encoding="utf-8")
    environment = dict(os.environ)
    if home is not None:
        # Python expands `~` from USERPROFILE on Windows and from HOME elsewhere.
        environment.update(HOME=str(home), USERPROFILE=str(home))
    command = [
        sys.executable,
        "-m",
        "sitetools.import_all",
        "--manifest",
        str(manifest),
        "--root",
        str(tmp_path),
        "--cache",
        str(tmp_path / "cache"),
        "--state",
        str(tmp_path / "state.json"),
    ]
    return subprocess.run(command, capture_output=True, text=True, check=check, cwd=TOOLS_DIR, env=environment)


def test_import_all_processes_the_manifest_and_skips_fresh_outputs(tmp_path):
    image_src = tmp_path / "photo.jpg"
    Image.new("RGB", (2000, 1000)).save(image_src)
    cv_src = make_pdf(tmp_path / "cv.pdf", ["AN KAI CHEN", INTERNATIONAL_MOBILE_WITH_ZERO])
    document_src = make_pdf(tmp_path / "factsheet.pdf", ["TwinWorld factsheet"])
    manifest_lines = [
        "[[image]]",
        f"src = {json.dumps(str(image_src))}",
        'dest = "out/photo.jpg"',
        "[[cv]]",
        f"src = {json.dumps(str(cv_src))}",
        'dest = "out/cv.pdf"',
        "[[document]]",
        f"src = {json.dumps(str(document_src))}",
        'dest = "out/files/factsheet.pdf"',
    ]
    first = run_import_all(tmp_path, manifest_lines)
    assert (tmp_path / "out" / "photo.jpg").exists()
    assert (tmp_path / "out" / "files" / "factsheet.pdf").read_bytes() == document_src.read_bytes()
    assert LOCAL_MOBILE not in pymupdf.open(tmp_path / "out" / "cv.pdf")[0].get_text()
    assert "skip" not in first.stdout

    second = run_import_all(tmp_path, manifest_lines)
    assert second.stdout.count("skip") == 3


def test_import_all_publishes_only_the_cv_pages_its_entry_names(tmp_path):
    cv_src = tmp_path / "cv.pdf"
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), f"AN KAI CHEN {INTERNATIONAL_MOBILE_WITH_ZERO}", fontsize=12)
    document.new_page().insert_text((72, 72), "Planted second page", fontsize=12)
    document.save(cv_src)
    document.close()
    manifest_lines = ["[[cv]]", f"src = {json.dumps(str(cv_src))}", 'dest = "out/cv.pdf"', "pages = [0]"]
    run_import_all(tmp_path, manifest_lines)
    with pymupdf.open(tmp_path / "out" / "cv.pdf") as published:
        assert published.page_count == 1
        assert "AN KAI CHEN" in published[0].get_text()
    assert "Planted" not in every_stream_and_object(tmp_path / "out" / "cv.pdf")


def test_import_all_deletes_the_cv_areas_its_entry_names(tmp_path):
    src = make_cv_with_a_certificate(tmp_path)
    manifest_lines = ["[[cv]]", f"src = {json.dumps(str(src))}", 'dest = "out/cv.pdf"', f"redact = [{CERTIFICATE_AREA}]"]
    run_import_all(tmp_path, manifest_lines)
    with pymupdf.open(tmp_path / "out" / "cv.pdf") as published:
        under = image_pixels_under(published[1], pymupdf.Rect(CERTIFICATE_AREA[1:]))
        assert "Planted" not in published[1].get_text()
    assert [blank for _xref, blank in under] == [True]


@pytest.mark.parametrize(
    ("redact", "problem"),
    [
        (f"{CERTIFICATE_AREA}", "redact must be a list of areas"),
        ('"page 3"', "redact must be a list of areas"),
        ("[[5, 78, 112, 150, 196]]", "names page 5"),
    ],
    ids=["one area, unwrapped", "a word", "past the last page"],
)
def test_import_all_names_the_cv_entry_whose_redact_is_not_a_list_of_areas_on_its_pages(tmp_path, redact, problem):
    src = make_cv_with_a_certificate(tmp_path)
    manifest_lines = ["[[cv]]", f"src = {json.dumps(str(src))}", 'dest = "out/cv.pdf"', f"redact = {redact}"]
    result = run_import_all(tmp_path, manifest_lines, check=False)
    assert result.returncode != 0
    assert "[[cv]] entry out/cv.pdf" in result.stderr
    assert problem in result.stderr
    assert not (tmp_path / "out" / "cv.pdf").exists()


def test_import_all_publishes_a_cv_made_without_a_phone_only_when_its_entry_says_it_has_none(tmp_path):
    src = make_pdf(tmp_path / "site-copy.pdf", ["AN KAI CHEN", "kylechen.ankai@gmail.com"])
    lines = ["[[cv]]", f"src = {json.dumps(str(src))}", 'dest = "out/cv.pdf"']
    refused = run_import_all(tmp_path, lines, check=False)
    assert refused.returncode != 0
    assert "no phone number found" in refused.stderr
    assert not (tmp_path / "out" / "cv.pdf").exists()
    run_import_all(tmp_path, [*lines, "has_phone = false"])
    with pymupdf.open(tmp_path / "out" / "cv.pdf") as published:
        assert "kylechen.ankai@gmail.com" in published[0].get_text()


def test_import_all_names_the_cv_entry_whose_has_phone_is_not_true_or_false(tmp_path):
    src = make_pdf(tmp_path / "site-copy.pdf", ["AN KAI CHEN"])
    lines = ["[[cv]]", f"src = {json.dumps(str(src))}", 'dest = "out/cv.pdf"', 'has_phone = "no"']
    result = run_import_all(tmp_path, lines, check=False)
    assert result.returncode != 0
    assert "[[cv]] entry out/cv.pdf" in result.stderr
    assert "has_phone must be true or false" in result.stderr


def test_import_all_gives_the_cv_the_title_its_entry_names(tmp_path):
    cv_src = tmp_path / "cv.pdf"
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), f"AN KAI CHEN {INTERNATIONAL_MOBILE_WITH_ZERO}", fontsize=12)
    document.set_metadata({"title": "Planted design name"})
    document.save(cv_src)
    document.close()
    manifest_lines = ["[[cv]]", f"src = {json.dumps(str(cv_src))}", 'dest = "out/cv.pdf"']
    run_import_all(tmp_path, manifest_lines)
    with pymupdf.open(tmp_path / "out" / "cv.pdf") as published:
        assert published.metadata["title"] == "Planted design name"

    # A changed entry rebuilds the output (see test_import_all_rebuilds_an_entry_whose_options_changed).
    retitled = run_import_all(tmp_path, [*manifest_lines, 'title = "Planted Resume"'])
    assert "skip" not in retitled.stdout
    with pymupdf.open(tmp_path / "out" / "cv.pdf") as published:
        assert published.metadata["title"] == "Planted Resume"
    assert "Planted design name" not in every_stream_and_object(tmp_path / "out" / "cv.pdf")


def test_import_all_resolves_a_relative_local_source_against_the_root(tmp_path):
    # run_import_all runs from tools/, so a cwd-relative lookup would miss this file.
    (tmp_path / "photos").mkdir()
    Image.new("RGB", (40, 20)).save(tmp_path / "photos" / "photo.png")
    manifest_lines = ["[[image]]", 'src = "photos/photo.png"', 'dest = "out/photo.png"']
    run_import_all(tmp_path, manifest_lines)
    assert (tmp_path / "out" / "photo.png").exists()


def test_import_all_expands_a_source_under_the_home_folder(tmp_path):
    # The manifest writes Kyle's own files as `~/Downloads/...`, so the public repo names no local user.
    home = tmp_path / "someone"
    (home / "Downloads").mkdir(parents=True)
    Image.new("RGB", (40, 20)).save(home / "Downloads" / "photo one.png")
    manifest_lines = ["[[image]]", 'src = "~/Downloads/photo one.png"', 'dest = "out/photo.png"']
    run_import_all(tmp_path, manifest_lines, home=home)
    assert (tmp_path / "out" / "photo.png").exists()


def test_the_manifest_names_no_absolute_local_path():
    """Every local source is relative to the repo or under `~`, on Windows and POSIX alike: an absolute path would
    publish the local user's name."""
    with open(DEFAULT_MANIFEST, "rb") as manifest_file:
        tables = tomllib.load(manifest_file)
    local_sources = [
        entry["src"] for entries in tables.values() for entry in entries if not GITHUB_SPEC.match(entry["src"])
    ]
    assert any(source.startswith("~/") for source in local_sources)
    absolute = [
        source for source in local_sources if PureWindowsPath(source).anchor or PurePosixPath(source).is_absolute()
    ]
    assert absolute == []


def test_every_file_the_manifest_writes_has_a_row_in_the_review_log():
    """The README and the log promise a human review of every imported file, a video's poster included."""
    with open(DEFAULT_MANIFEST, "rb") as manifest_file:
        tables = tomllib.load(manifest_file)
    outputs = [
        output.as_posix()
        for kind, entries in tables.items()
        for entry in entries
        for output in _outputs(kind, PurePosixPath(entry["dest"]))
    ]
    reviewed = {file for _line, file, _decision in review_decisions(REPO_ROOT)}
    # Every table of the manifest, so no kind of import is left out of the check.
    assert set(tables) == set(OPERATIONS)
    assert [output for output in outputs if output not in reviewed] == []


def test_import_all_rebuilds_an_entry_whose_options_changed(tmp_path):
    image_src = tmp_path / "photo.png"
    Image.new("RGB", (2000, 1000)).save(image_src)
    manifest_lines = ["[[image]]", f"src = {json.dumps(str(image_src))}", 'dest = "out/photo.png"']
    run_import_all(tmp_path, manifest_lines)
    with Image.open(tmp_path / "out" / "photo.png") as image:
        assert image.width == 1600

    rebuilt = run_import_all(tmp_path, [*manifest_lines, "max_width = 800"])
    assert "skip" not in rebuilt.stdout
    with Image.open(tmp_path / "out" / "photo.png") as image:
        assert image.width == 800


def test_import_all_rebuilds_outputs_made_by_older_tool_code(tmp_path):
    image_src = tmp_path / "photo.png"
    Image.new("RGB", (2000, 1000)).save(image_src)
    manifest_lines = ["[[image]]", f"src = {json.dumps(str(image_src))}", 'dest = "out/photo.png"']
    run_import_all(tmp_path, manifest_lines)
    assert "skip" in run_import_all(tmp_path, manifest_lines).stdout

    # Simulate outputs built before a change to sitetools: the recorded code fingerprint differs.
    state_file = tmp_path / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    for record in state.values():
        record["tool_version"] = "older"
    state_file.write_text(json.dumps(state), encoding="utf-8")
    assert "skip" not in run_import_all(tmp_path, manifest_lines).stdout
    assert "skip" in run_import_all(tmp_path, manifest_lines).stdout


def test_import_all_rebuilds_a_video_whose_poster_is_missing(tmp_path):
    video_src = make_video(tmp_path / "clip.mp4", seconds=1.0, size=(320, 180))
    manifest_lines = ["[[video]]", f"src = {json.dumps(str(video_src))}", 'dest = "out/clip.mp4"']
    run_import_all(tmp_path, manifest_lines)
    poster = tmp_path / "out" / "clip.jpg"
    assert poster.exists()

    assert "skip" in run_import_all(tmp_path, manifest_lines).stdout
    poster.unlink()
    rebuilt = run_import_all(tmp_path, manifest_lines)
    assert "skip" not in rebuilt.stdout
    assert poster.exists()


# CI sets this so the gh path is always exercised there: a missing or unauthenticated gh fails instead of skipping.
REQUIRE_GH_ENV = "SITETOOLS_REQUIRE_GH"


def _gh_is_ready() -> bool:
    if os.environ.get(REQUIRE_GH_ENV):
        return True
    if shutil.which("gh") is None:
        return False
    # An API call rather than `gh auth status`, which can fail for a working Actions token.
    return subprocess.run(["gh", "api", "rate_limit", "--silent"], capture_output=True).returncode == 0


# octocat/Hello-World is GitHub's tiny official sample repo; this commit is its long-standing master head.
HELLO_WORLD_SHA = "7fd1a60b01f91b314f59955a4e4d4e80d8edf11d"


@pytest.mark.skipif(not _gh_is_ready(), reason="needs an authenticated gh CLI and network access")
def test_fetch_source_caches_a_commit_but_refreshes_a_branch(tmp_path):
    pinned = fetch_source(f"gh:octocat/Hello-World@{HELLO_WORLD_SHA}:README", tmp_path)
    assert pinned.read_text().strip() == "Hello World!"

    # A commit SHA is immutable, so the cached copy is trusted and not refetched.
    pinned.write_text("cached copy")
    assert fetch_source(f"gh:octocat/Hello-World@{HELLO_WORLD_SHA}:README", tmp_path).read_text() == "cached copy"

    # A branch can move, so it is refetched and a stale cached copy is replaced.
    branch = fetch_source("gh:octocat/Hello-World@master:README", tmp_path)
    branch.write_text("stale copy")
    assert fetch_source("gh:octocat/Hello-World@master:README", tmp_path).read_text().strip() == "Hello World!"
