"""Every image, video, and PDF the site publishes comes from the asset pipeline, and no file in the public repo carries
metadata that could identify a person or a place (sitetools.media_metadata).

The pipeline strips metadata on import, but a file copied into the repo by hand skips it, and so does a file the
pipeline wrote before a fix. So these tests read the files git would commit themselves, each known by its bytes, not
by its name (a JPEG saved as `.jfif` is a JPEG): every image, video, PDF, and other binary file under src/ or public/
(src/content/ included, where Astro's image() takes a photo beside a project's text) and every SVG there must be an
output of the asset manifest (which gives it a row in tools/assets/REVIEW.md), a diagram a module in
sitetools.diagrams draws, or a favicon; and no file anywhere in the repo (a README's screenshot too) may carry EXIF,
XMP, a GPS IFD, text beyond what its encoder writes about itself, or a PDF author other than the site's. The planted
files below are made by the real encoders (Pillow, ffmpeg, PyMuPDF).
"""

import base64
import importlib
import io
import pkgutil
import struct
import subprocess
import tomllib
import urllib.parse
import zipfile
import zlib
from collections import Counter
from pathlib import Path, PurePosixPath

import imageio_ffmpeg
import pymupdf
import pytest
from PIL import ExifTags, Image, PngImagePlugin

import sitetools.diagrams
from sitetools.assets import import_image, transcode_video, video_poster
from sitetools.import_all import DEFAULT_MANIFEST, _outputs
from sitetools.media_metadata import SITE_AUTHOR, is_text, media_kind, metadata_problems
from sitetools.privacy import PRIVATE_WORDS_ENV, private_words
from sitetools.tree_guard import REPO_ROOT, decoded_text, published_files, published_paths, shown_path

# Where the site's files come from: what Astro builds into pages (src/) and what it copies as is (public/).
SITE_FOLDERS = ("src/", "public/")
# favicon.svg is drawn by hand, and scripts/build-favicon-ico.mjs renders favicon.ico from it.
FAVICONS = frozenset({"public/favicon.svg", "public/favicon.ico"})
BACKSLASH = "\\"
PLANTED_HOME = "C:" + BACKSLASH + "Users" + BACKSLASH + "someone" + BACKSLASH + "cv.docx"
# Joined from parts, so this file, which the check reads as text, holds no XMP packet itself.
PLANTED_XMP = b"<" + b'x:xmpmeta xmlns:x="adobe:ns:meta/"><dc:creator>Planted Person</dc:creator></x:xmpmeta>'


def site_media(root: Path) -> list[str]:
    """Every file under SITE_FOLDERS that git would commit and that is no text file (an image, a video, a PDF, or any
    other binary file, whatever its name), and every SVG there: an SVG is text, which the tree guard reads in full, so
    only where it comes from is checked here."""
    return [
        path
        for path in published_files(root)
        if path.startswith(SITE_FOLDERS)
        and (PurePosixPath(path).suffix.lower() == ".svg" or not is_text((root / path).read_bytes()))
    ]


def published_media_kinds(root: Path) -> Counter:
    """How many files git would commit are of each media kind (`media_kind`; None for any other file)."""
    return Counter(media_kind((root / path).read_bytes()) for path in published_files(root))


def manifest_outputs() -> set[str]:
    with open(DEFAULT_MANIFEST, "rb") as manifest_file:
        tables = tomllib.load(manifest_file)
    return {
        output.as_posix()
        for kind, entries in tables.items()
        for entry in entries
        for output in _outputs(kind, PurePosixPath(entry["dest"]))
    }


def generated_diagrams() -> set[str]:
    """The SVG and PNG each diagram module in sitetools.diagrams draws (its DEST_STEM, and its CARD_STEM if it draws a
    card thumbnail too)."""
    outputs = set()
    for module_info in pkgutil.iter_modules(sitetools.diagrams.__path__):
        module = importlib.import_module(f"sitetools.diagrams.{module_info.name}")
        for stem in (getattr(module, "DEST_STEM", None), getattr(module, "CARD_STEM", None)):
            if stem is not None:
                outputs |= {stem.with_suffix(suffix).relative_to(REPO_ROOT).as_posix() for suffix in (".svg", ".png")}
    return outputs


def media_from_elsewhere(root: Path) -> list[str]:
    """Each file of `site_media` that is no manifest output, generated diagram, or favicon, as the tree guard prints a
    path: with every private word and user name in it starred out."""
    known = manifest_outputs() | generated_diagrams() | FAVICONS
    words = private_words()
    return [shown_path(path, words) for path in site_media(root) if path not in known]


def published_metadata_problems(root: Path) -> list[str]:
    """`<path>: <problem>` for every file git would commit, anywhere in the repo, that carries metadata (see
    sitetools.media_metadata: a text file carries none here)."""
    words = private_words()
    return [
        f"{shown_path(path, words)}: {problem}"
        for path in published_files(root)
        for problem in metadata_problems(root / path)
    ]


def test_every_published_image_video_and_pdf_comes_from_the_pipeline():
    """So each has been looked at: a manifest output has a row in the review log (test_assets.py checks that), a
    diagram matches its module (test_diagrams.py), and the favicons are drawn here."""
    # The listing must see the site's media: an empty list would pass.
    assert len(site_media(REPO_ROOT)) >= 30
    assert len(generated_diagrams()) >= 8
    assert media_from_elsewhere(REPO_ROOT) == []


def test_no_published_file_carries_metadata_beyond_its_encoder():
    # The check must read the site's media by their bytes: had it read none, it would pass.
    kinds = published_media_kinds(REPO_ROOT)
    assert all(kinds[kind] >= 2 for kind in ("JPEG", "PNG", "MP4", "PDF")), kinds
    assert published_metadata_problems(REPO_ROOT) == []


def test_a_tagged_photo_anywhere_in_the_repo_or_under_any_name_fails(tmp_path):
    """A GPS- and Artist-tagged JPEG where a person would put one: in public/ under the `.jfif` name Windows gives a
    saved JPEG, beside a project's text in src/content/ (a relative path image() takes), and as a README's screenshot.
    The repo is a real one, so git lists the files as it lists this one's."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    tagged = planted_jpeg_bytes(exif=planted_exif())
    planted = ["public/media/photo.jfif", "src/content/projects/photo.jpg", "docs/img/screenshot.jpg"]
    for path in planted:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_bytes(tagged)
    (tmp_path / "src/content/projects/notes.md").write_text("A project's text, which is no media.\n")
    assert media_from_elsewhere(tmp_path) == planted[:2]
    assert published_metadata_problems(tmp_path) == [
        f"{path}: {problem}" for path in sorted(planted) for problem in ("EXIF", "a GPS IFD in its EXIF")
    ]


def test_a_tracked_file_deleted_from_disk_is_skipped_not_crashed_on(tmp_path):
    """A developer who deletes an asset and runs the tests before `git rm` leaves a path git still lists."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for path in ("src/assets/old.jpg", "src/assets/kept.jpg"):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_bytes(planted_jpeg_bytes())
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    (tmp_path / "src/assets/old.jpg").unlink()
    assert "src/assets/old.jpg" in published_paths(tmp_path)
    assert media_from_elsewhere(tmp_path) == ["src/assets/kept.jpg"]
    assert published_media_kinds(tmp_path) == Counter({"JPEG": 1})
    assert published_metadata_problems(tmp_path) == []


def planted_exif() -> Image.Exif:
    """EXIF as a phone camera writes it: who took the photo, and where (a GPS IFD)."""
    exif = Image.Exif()
    exif[ExifTags.Base.Artist] = "Planted Person"
    exif[ExifTags.IFD.GPSInfo] = {ExifTags.GPS.GPSLatitudeRef: "N", ExifTags.GPS.GPSLatitude: (25.0, 2.0, 0.0)}
    return exif


def planted_image() -> Image.Image:
    return Image.new("RGB", (64, 48), (196, 98, 45))


def test_a_jpeg_with_exif_gps_xmp_and_a_comment_fails_and_the_import_cleans_it(tmp_path):
    planted = tmp_path / "planted.jpg"
    planted_image().save(planted, "JPEG", exif=planted_exif(), xmp=PLANTED_XMP, comment=b"shot by Planted Person")
    assert metadata_problems(planted) == ["EXIF", "a GPS IFD in its EXIF", "XMP", "a comment"]
    assert metadata_problems(import_image(planted, tmp_path / "imported.jpg")) == []


def test_a_jpeg_with_a_second_jpeg_after_its_end_fails(tmp_path):
    """A viewer shows only the first image, as a phone's motion photo or a hand-joined file shows its still: what
    follows it is published all the same."""
    clean = tmp_path / "clean.jpg"
    planted_image().save(clean, "JPEG")
    tagged = tmp_path / "tagged.jpg"
    planted_image().save(tagged, "JPEG", exif=planted_exif())
    joined = tmp_path / "joined.jpg"
    joined.write_bytes(clean.read_bytes() + tagged.read_bytes())
    with Image.open(joined) as image:
        assert image.size == (64, 48)
    assert metadata_problems(joined) == ["data after the end of the image"]
    # Fill bytes after the end hold nothing.
    padded = tmp_path / "padded.jpg"
    padded.write_bytes(clean.read_bytes() + b"\x00" * 16 + b"\xff" * 4)
    assert metadata_problems(padded) == []


def test_a_png_with_text_xmp_and_exif_fails_but_its_encoders_name_passes(tmp_path):
    planted = tmp_path / "planted.png"
    text = PngImagePlugin.PngInfo()
    # What matplotlib writes, which names the encoder and nothing else.
    text.add_text("Software", "Matplotlib version3.10.0, https://matplotlib.org/")
    text.add_text("Author", "Planted Person")
    text.add_itxt("XML:com.adobe.xmp", PLANTED_XMP.decode())
    text.add_text("planted-key", "x")
    planted_image().save(planted, "PNG", pnginfo=text, exif=planted_exif())
    assert sorted(metadata_problems(planted)) == sorted(
        ["a tEXt text chunk (Author)", "XMP", "a tEXt text chunk (custom)", "EXIF", "a GPS IFD in its EXIF"]
    )
    assert metadata_problems(import_image(planted, tmp_path / "imported.png")) == []


@pytest.mark.parametrize("kind", ["tEXt", "zTXt", "iTXt"])
def test_a_png_whose_software_text_names_no_known_encoder_fails_compressed_or_not(tmp_path, kind):
    """A screenshot or an editing tool may write a path or a user name as its Software text, and a compressed chunk
    hides it from the tree guard's byte search."""
    planted = tmp_path / "planted.png"
    text = PngImagePlugin.PngInfo()
    value = "Screenshot tool, saved to " + PLANTED_HOME
    if kind == "iTXt":
        text.add_itxt("Software", value, zip=True)
    else:
        text.add_text("Software", value, zip=kind == "zTXt")
    planted_image().save(planted, "PNG", pnginfo=text)
    assert metadata_problems(planted) == [f"a {kind} text chunk (Software) that names no encoder this check knows"]


@pytest.mark.parametrize("image_format", ["WEBP", "AVIF"])
def test_a_webp_or_avif_with_exif_and_xmp_fails(tmp_path, image_format):
    planted = tmp_path / f"planted.{image_format.lower()}"
    planted_image().save(planted, image_format, exif=planted_exif(), xmp=PLANTED_XMP)
    problems = metadata_problems(planted)
    assert "EXIF" in problems and "XMP" in problems, problems
    clean = tmp_path / f"clean.{image_format.lower()}"
    planted_image().save(clean, image_format)
    assert metadata_problems(clean) == []


@pytest.mark.parametrize(
    ("container", "expected"),
    [
        # An MP4 keeps the title among its iTunes-style tags and the location in a 3GPP box; a QuickTime file keeps
        # both as user data, the location as ISO 6709 text (`\xa9xyz`), as a phone writes it.
        ("mp4", ["a \xa9nam tag", "a loci user data box"]),
        ("mov", ["a \xa9nam user data box", "a \xa9xyz user data box"]),
    ],
)
def test_a_video_with_a_title_and_a_location_fails_and_the_import_cleans_it(tmp_path, container, expected):
    source = tmp_path / f"phone.{container}"
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-f", "lavfi",
        "-i", "testsrc=size=160x120:rate=10:duration=1", "-pix_fmt", "yuv420p",
        "-metadata", "title=Planted Person's walk", "-metadata", "location=+25.0330+121.5654/", str(source),
    ]  # fmt: skip
    subprocess.run(command, check=True, capture_output=True)
    assert sorted(metadata_problems(source)) == sorted(expected)
    published = transcode_video(source, tmp_path / "published.mp4")
    assert metadata_problems(published) == []
    # ffmpeg's poster keeps only the comment its encoder writes about itself.
    assert metadata_problems(video_poster(published, tmp_path / "poster.jpg", at_s=0.2)) == []


def test_a_pdf_with_an_author_keywords_xmp_a_custom_key_and_a_home_path_fails(tmp_path):
    planted = tmp_path / "planted.pdf"
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "cv", fontsize=12)
    document.set_metadata({"author": "Planted Person", "keywords": "design-id", "title": PLANTED_HOME})
    document.set_xml_metadata(PLANTED_XMP.decode())
    info_reference = document.xref_get_key(-1, "Info")[1]
    document.xref_set_key(int(info_reference.split()[0]), "Company", "(Planted Co)")
    document.save(planted)
    document.close()
    assert metadata_problems(planted) == [
        "an Info key Company that no standard defines",
        f"an author other than {SITE_AUTHOR}",
        "keywords",
        "XMP",
        "home folder path 'C:\\\\Users\\\\***' in its title",
    ]


def test_a_pdf_whose_info_names_a_private_word_fails_also_as_a_data_uri(tmp_path, monkeypatch):
    """A PDF that a text file holds as a data URI is read only here, so its Info values are searched for the private
    words here too, not only with the page text by test_published_pdfs.py."""
    # Made-up stand-ins: the private words are never written in this repo.
    monkeypatch.setenv(PRIVATE_WORDS_ENV, "qq-unused, zorblat")
    planted = tmp_path / "planted.pdf"
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "cv", fontsize=12)
    document.set_metadata({"author": SITE_AUTHOR, "subject": "Notes for Zorblat"})
    document.save(planted)
    document.close()
    assert metadata_problems(planted) == ["private word 2 of 2 in its subject"]
    notes = tmp_path / "notes.md"
    notes.write_text(f"[the notes](data:application/pdf;base64,{base64.b64encode(planted.read_bytes()).decode()})\n")
    assert metadata_problems(notes) == ["private word 2 of 2 in its subject in an embedded data URI"]


def test_a_pdf_by_the_site_author_with_its_tools_names_passes(tmp_path):
    clean = tmp_path / "clean.pdf"
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "cv", fontsize=12)
    document.set_metadata({"author": SITE_AUTHOR, "title": "My resume", "creator": "Canva", "producer": "iLovePDF"})
    document.save(clean)
    document.close()
    assert metadata_problems(clean) == []


def test_a_pdf_whose_creator_or_producer_is_no_known_tool_fails(tmp_path):
    planted = tmp_path / "planted.pdf"
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "cv", fontsize=12)
    # As a script or a print driver may fill them in: a person's or a computer's name, not a program's.
    document.set_metadata({"author": SITE_AUTHOR, "creator": "Planted Person's laptop", "producer": "Canva by Planted"})
    document.save(planted)
    document.close()
    assert metadata_problems(planted) == [
        "a creator other than the known PDF tools",
        "a producer other than the known PDF tools",
    ]


def planted_jpeg_bytes(**metadata) -> bytes:
    buffer = io.BytesIO()
    planted_image().save(buffer, "JPEG", **metadata)
    return buffer.getvalue()


def planted_pdf_problems(tmp_path, plant) -> list[str]:
    """The problems of a one-page PDF by the site's author with `plant(document, page)` done to it."""
    planted = tmp_path / "planted.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "cv", fontsize=12)
    document.set_metadata({"author": SITE_AUTHOR})
    plant(document, page)
    document.save(planted)
    document.close()
    return metadata_problems(planted)


def plant_tagged_photo(document, page):
    # As Word and most editors embed a photo: the JPEG file's bytes, segments and all.
    page.insert_image(pymupdf.Rect(72, 100, 200, 196), stream=planted_jpeg_bytes(exif=planted_exif()))


def plant_flate_wrapped_tagged_photo(document, page):
    # As the CV's images are stored: a JPEG compressed once more with Flate.
    plant_tagged_photo(document, page)
    image_xref = page.get_images()[0][0]
    document.update_stream(image_xref, zlib.compress(planted_jpeg_bytes(exif=planted_exif())), compress=False)
    document.xref_set_key(image_xref, "Filter", "[/FlateDecode /DCTDecode]")


def plant_page_xmp(document, page):
    xmp_xref = document.get_new_xref()
    document.update_object(xmp_xref, "<< /Type /Metadata /Subtype /XML >>")
    document.update_stream(xmp_xref, PLANTED_XMP)
    document.xref_set_key(page.xref, "Metadata", f"{xmp_xref} 0 R")


def plant_unused_xmp(document, page):
    # An object no other one points to any more, as an editor that dropped the XMP from the catalog leaves it.
    xmp_xref = document.get_new_xref()
    document.update_object(xmp_xref, "<< /Type /Metadata /Subtype /XML >>")
    document.update_stream(xmp_xref, PLANTED_XMP)


def plant_private_data(document, page):
    document.xref_set_key(page.xref, "PieceInfo", "<< /Illustrator << /Private (Planted Person) >> >>")


def plant_thumbnail(document, page):
    page.insert_image(pymupdf.Rect(72, 100, 200, 196), stream=planted_jpeg_bytes())
    document.xref_set_key(page.xref, "Thumb", f"{page.get_images()[0][0]} 0 R")


def plant_attachment(document, page):
    document.embfile_add("notes.txt", b"Planted Person's notes")


def plant_sticky_note(document, page):
    # A reviewer's comment, which names its author; saved with object streams, as Acrobat saves.
    note = page.add_text_annot((100, 100), "Looks good")
    note.set_info(title="Planted Person", subject="Review")
    note.update()


def plant_form_field(document, page):
    field = pymupdf.Widget()
    field.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
    field.field_name = "name"
    field.field_value = "Planted Person"
    field.rect = pymupdf.Rect(100, 100, 300, 120)
    page.add_widget(field)


def plant_hidden_layer(document, page):
    # Text on a layer that is off: no viewer shows it, and no text extraction reads it.
    layer = document.add_ocg("notes", on=False)
    page.insert_text((72, 120), "Planted Person", fontsize=12, oc=layer)


def plant_jpeg_2000(document, page):
    buffer = io.BytesIO()
    planted_image().save(buffer, "JPEG2000")
    page.insert_image(pymupdf.Rect(72, 100, 200, 196), stream=buffer.getvalue())


@pytest.mark.parametrize(
    ("plant", "expected"),
    [
        (plant_tagged_photo, ["EXIF in an embedded JPEG", "a GPS IFD in its EXIF in an embedded JPEG"]),
        (plant_flate_wrapped_tagged_photo, ["EXIF in an embedded JPEG", "a GPS IFD in its EXIF in an embedded JPEG"]),
        (plant_page_xmp, ["XMP outside the catalog's"]),
        (plant_unused_xmp, ["XMP outside the catalog's"]),
        (plant_private_data, ["an application's private data (PieceInfo)"]),
        (plant_thumbnail, ["a page thumbnail"]),
        (plant_attachment, ["an attached file"]),
        (plant_jpeg_2000, ["a JPEG 2000 image, which this check cannot read"]),
        (
            plant_sticky_note,
            ["an annotation other than a link (a comment, a mark-up, a stamp), which names its author"],
        ),
        (plant_form_field, ["a form (AcroForm), whose fields hold values", "a form field, which holds a value"]),
        (plant_hidden_layer, ["optional content (layers), which can hide text from the text checks"]),
    ],
    ids=lambda value: value.__name__.removeprefix("plant_") if callable(value) else None,
)
def test_a_pdf_with_metadata_in_its_objects_fails(tmp_path, plant, expected):
    assert planted_pdf_problems(tmp_path, plant) == expected


def test_a_pdf_with_a_link_passes(tmp_path):
    def plant_link(document, page):
        link = {"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(72, 60, 200, 80), "uri": "https://example.com"}
        page.insert_link(link)

    assert planted_pdf_problems(tmp_path, plant_link) == []


def test_a_pdf_with_a_clean_photo_passes(tmp_path):
    def plant_clean_photo(document, page):
        page.insert_image(pymupdf.Rect(72, 100, 200, 196), stream=planted_jpeg_bytes())

    assert planted_pdf_problems(tmp_path, plant_clean_photo) == []


def test_a_pdf_saved_incrementally_fails_since_its_earlier_revision_keeps_what_was_replaced(tmp_path):
    planted = tmp_path / "planted.pdf"
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "cv", fontsize=12)
    document.set_metadata({"author": "Planted Person"})
    document.save(planted)
    document.close()
    with pymupdf.open(planted) as document:
        document.set_metadata({"author": SITE_AUTHOR})
        document.save(planted, incremental=True, encryption=pymupdf.PDF_ENCRYPT_KEEP)
    assert b"Planted Person" in planted.read_bytes()
    assert metadata_problems(planted) == [
        "earlier revisions (an incremental save), which keep what a later one replaced"
    ]


def icon_png(size: int, pnginfo: PngImagePlugin.PngInfo | None = None) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGBA", (size, size)).save(buffer, "PNG", pnginfo=pnginfo)
    return buffer.getvalue()


def icon_bytes(
    images: list[bytes], sizes: list[int] | None = None, count: int | None = None, gap: bytes = b""
) -> bytes:
    """An icon as scripts/build-favicon-ico.mjs writes one: a 6-byte header, a 16-byte directory entry per image, then
    the images one after the other. `sizes` gives each entry's size field (the image's own length by default), `count`
    the header's count of images (the number of images by default), and `gap` bytes between the directory and the
    first image, which no entry lists."""
    sizes = sizes or [len(image) for image in images]
    header = b"\x00\x00\x01\x00" + struct.pack("<H", len(images) if count is None else count)
    offset = 6 + 16 * len(images) + len(gap)
    entries = b""
    for image, size in zip(images, sizes, strict=True):
        entries += bytes([16, 16, 0, 0]) + struct.pack("<HHII", 1, 32, size, offset)
        offset += len(image)
    return header + entries + gap + b"".join(images)


def test_an_icon_checks_the_png_images_inside_it(tmp_path):
    text = PngImagePlugin.PngInfo()
    text.add_text("Comment", "Planted Person")
    icon = write(tmp_path / "favicon.ico", icon_bytes([icon_png(16, text)]))
    assert metadata_problems(icon) == ["a tEXt text chunk (Comment)"]
    assert metadata_problems(write(tmp_path / "clean.ico", icon_bytes([icon_png(16), icon_png(32)]))) == []


def test_an_icon_with_no_images_or_bytes_outside_its_images_fails_without_quoting_them(tmp_path):
    """The images an icon's directory lists are all a browser reads: an icon with none, an image the directory says
    runs past the end of the file, or bytes between or after the images (text or a tagged photo appended) passed."""
    clean = icon_bytes([icon_png(16), icon_png(32)])
    first, second = icon_png(16), icon_png(32)
    planted = {
        "empty": (b"\x00\x00\x01\x00\x00\x00", ["an icon with no images"]),
        "text appended": (clean + PLANTED_TEXT, ["data outside the header, the directory, and the images"]),
        "tagged JPEG appended": (
            clean + planted_jpeg_bytes(exif=planted_exif()),
            ["data outside the header, the directory, and the images"],
        ),
        "text between the directory and the images": (
            icon_bytes([first, second], gap=PLANTED_TEXT),
            ["data outside the header, the directory, and the images"],
        ),
        "an image past the end": (
            icon_bytes([first], sizes=[len(first) + 64]),
            ["an image that runs past the end of the file"],
        ),
        # A header that counts five images, and the first entry of the directory, cut off there.
        "a directory past the end": (
            icon_bytes([first], count=5)[: 6 + 16],
            ["a directory that runs past the end of the file"],
        ),
    }
    for name, (data, expected) in planted.items():
        problems = metadata_problems(write(tmp_path / f"{name}.ico", data))
        assert problems == expected, name
        assert_problems_quote_nothing(problems)


def test_a_file_is_read_as_what_its_bytes_are_whatever_its_name(tmp_path):
    named_as_png = tmp_path / "renamed.png"
    named_as_png.write_bytes(planted_jpeg_bytes(exif=planted_exif()))
    assert metadata_problems(named_as_png) == ["EXIF", "a GPS IFD in its EXIF"]
    # A PDF saved with every stream in ASCII reads as UTF-8 text with no NUL byte, and is a PDF all the same.
    document = pymupdf.open()
    document.new_page()
    document.set_metadata({"author": "Planted Person"})
    text_pdf = tmp_path / "notes.txt"
    document.save(text_pdf, ascii=True)
    document.close()
    assert decoded_text(text_pdf.read_bytes()) is not None
    assert metadata_problems(text_pdf) == [f"an author other than {SITE_AUTHOR}"]


def test_a_kind_of_media_the_check_cannot_read_fails(tmp_path):
    gif = tmp_path / "planted.jpg"
    planted_image().save(gif, "GIF")
    assert metadata_problems(gif) == ["a GIF file, which this check cannot read"]


def test_any_other_binary_file_fails_but_a_text_file_passes(tmp_path):
    # An Office document is a ZIP archive whose docProps/core.xml names its author.
    document = tmp_path / "cv.docx"
    with zipfile.ZipFile(document, "w") as archive:
        archive.writestr("docProps/core.xml", "<dc:creator>Planted Person</dc:creator>")
    assert metadata_problems(document) == ["a binary file of a kind this check cannot read"]
    text = tmp_path / "notes.md"
    text.write_text("Notes in Markdown, 中文筆記 too.\n", encoding="utf-8")
    assert metadata_problems(text) == []


# Text after a file's end, or in a box or chunk this check does not know, as an editor or a hand might add it: the
# check must fail on it, and print none of it, since CI logs are public.
PLANTED_TEXT = b"Artist: Planted Person, GPS +25.0330+121.5654"


def iso_box(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), kind) + payload


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", len(payload), kind) + payload + struct.pack(">I", zlib.crc32(kind + payload))


def with_child_box(data: bytes, parent: bytes, child: bytes) -> bytes:
    """The ISO base media file `data` with `child` appended inside its top-level `parent` box."""
    position = 0
    while position < len(data):
        size, kind = struct.unpack(">I4s", data[position : position + 8])
        if kind == parent:
            grown = struct.pack(">I4s", size + len(child), kind) + data[position + 8 : position + size] + child
            return data[:position] + grown + data[position + size :]
        position += size
    raise AssertionError(f"no {parent!r} box")


def clean_video(tmp_path) -> bytes:
    source = tmp_path / "source.mp4"
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-f", "lavfi",
        "-i", "testsrc=size=160x120:rate=10:duration=1", "-pix_fmt", "yuv420p", str(source),
    ]  # fmt: skip
    subprocess.run(command, check=True, capture_output=True)
    return transcode_video(source, tmp_path / "clean.mp4").read_bytes()


def clean_avif() -> bytes:
    buffer = io.BytesIO()
    planted_image().save(buffer, "AVIF")
    return buffer.getvalue()


def assert_problems_quote_nothing(problems: list[str]) -> None:
    shown = " ".join(problems)
    assert not any(word in shown for word in ("Arti", "Planted", "GPS", "Zorb", "JF")), problems


@pytest.mark.parametrize("make", [clean_video, lambda tmp_path: clean_avif()], ids=["mp4", "avif"])
@pytest.mark.parametrize(
    ("plant", "expected"),
    [
        # A phone's motion photo, or a hand-joined file: a second, tagged JPEG after the last box.
        (lambda data: data + planted_jpeg_bytes(exif=planted_exif()), ["data after the last whole box"]),
        # Text in a top-level box of a type no reader skips on purpose.
        (lambda data: data + iso_box(b"Zorb", PLANTED_TEXT), ["a top-level box this check does not know"]),
        # A few bytes that make no whole box.
        (lambda data: data + b"GPS!", ["data after the last whole box"]),
    ],
    ids=["tagged JPEG appended", "unknown top-level box", "stray bytes"],
)
def test_a_video_or_avif_with_data_outside_the_boxes_it_knows_fails(tmp_path, make, plant, expected):
    clean = make(tmp_path)
    assert metadata_problems(write(tmp_path / "clean", clean)) == []
    problems = metadata_problems(write(tmp_path / "planted", plant(clean)))
    assert problems == expected
    assert_problems_quote_nothing(problems)


def test_a_video_with_a_box_it_does_not_know_inside_its_movie_or_its_user_data_fails(tmp_path):
    clean = clean_video(tmp_path)
    in_movie = with_child_box(clean, b"moov", iso_box(b"Zorb", PLANTED_TEXT))
    assert metadata_problems(write(tmp_path / "movie.mp4", in_movie)) == ["a box this check does not know"]
    user_data = iso_box(b"udta", iso_box(b"Zorb", PLANTED_TEXT) + iso_box(b"\xa9ART", PLANTED_TEXT))
    in_user_data = with_child_box(clean, b"moov", user_data)
    assert metadata_problems(write(tmp_path / "user-data.mp4", in_user_data)) == [
        "a user data box this check does not know",
        "a \xa9ART user data box",
    ]


def test_an_avif_with_a_box_it_does_not_know_in_its_metadata_fails(tmp_path):
    # An `xml ` box in `meta` holds XML, XMP among it.
    planted = with_child_box(clean_avif(), b"meta", iso_box(b"xml ", b"\x00\x00\x00\x00" + PLANTED_TEXT))
    assert metadata_problems(write(tmp_path / "planted.avif", planted)) == [
        "a box this check does not know in its metadata"
    ]


@pytest.mark.parametrize("image_format", ["PNG", "WEBP"])
@pytest.mark.parametrize(
    "trailer", [PLANTED_TEXT, planted_jpeg_bytes(exif=planted_exif())], ids=["text", "tagged JPEG"]
)
def test_a_png_or_webp_with_data_after_its_end_fails_without_quoting_it(tmp_path, image_format, trailer):
    buffer = io.BytesIO()
    planted_image().save(buffer, image_format)
    problems = metadata_problems(write(tmp_path / f"planted.{image_format.lower()}", buffer.getvalue() + trailer))
    assert problems == ["data after the end of the image"]
    assert_problems_quote_nothing(problems)


def test_a_png_chunk_is_named_only_when_the_check_knows_its_type(tmp_path):
    buffer = io.BytesIO()
    planted_image().save(buffer, "PNG")
    clean = buffer.getvalue()
    end = clean.rindex(b"IEND") - 4
    for kind, expected in [(b"oFFs", "a oFFs chunk"), (b"zoRb", "a chunk this check does not know")]:
        planted = clean[:end] + png_chunk(kind, PLANTED_TEXT) + clean[end:]
        assert metadata_problems(write(tmp_path / "planted.png", planted)) == [expected]
    # The image data cut short, two bytes before its chunk's end; and the end of the image cut in half.
    assert metadata_problems(write(tmp_path / "cut.png", clean[: end - 2])) == [
        "a chunk that runs past the end of the file"
    ]
    assert metadata_problems(write(tmp_path / "half-end.png", clean[: end + 6])) == ["data after the last whole chunk"]
    assert metadata_problems(write(tmp_path / "no-end.png", clean[:end])) == ["no end of the image (IEND)"]


def write(path, data: bytes):
    path.write_bytes(data)
    return path


def test_a_video_or_avif_with_a_free_box_that_holds_something_fails(tmp_path):
    """An empty free box (ffmpeg writes one) holds nothing; an editor may move old tags into one instead."""
    filled = iso_box(b"free", "Artist: Planted Person".encode("utf-16-le"))
    clean = clean_video(tmp_path)
    assert metadata_problems(write(tmp_path / "top.mp4", clean + filled)) == ["a free or skip box with content"]
    in_movie = with_child_box(clean, b"moov", iso_box(b"skip", PLANTED_TEXT))
    assert metadata_problems(write(tmp_path / "movie.mp4", in_movie)) == ["a free or skip box with content"]
    assert metadata_problems(write(tmp_path / "planted.avif", clean_avif() + filled)) == [
        "a free or skip box with content"
    ]
    assert metadata_problems(write(tmp_path / "empty.mp4", clean + iso_box(b"free", b""))) == []


def mp4_tool_tag(value: bytes) -> bytes:
    """User data with an MP4's encoding tool tag (`udta/meta/ilst/\\xa9too`), as ffmpeg writes it: a `data` box of
    UTF-8 text (type 1), with no locale."""
    data = iso_box(b"data", struct.pack(">II", 1, 0) + value)
    return iso_box(b"udta", iso_box(b"meta", b"\x00\x00\x00\x00" + iso_box(b"ilst", iso_box(b"\xa9too", data))))


def quicktime_tool_tag(value: bytes) -> bytes:
    """User data with a QuickTime file's encoding tool box (`udta/\\xa9swr`), as ffmpeg writes it: the text's length
    and a language code, then the text."""
    return iso_box(b"udta", iso_box(b"\xa9swr", struct.pack(">HH", len(value), 0x55C4) + value))


@pytest.mark.parametrize(
    ("tag", "shown"), [(mp4_tool_tag, "a \xa9too tag"), (quicktime_tool_tag, "a \xa9swr user data box")], ids=["mp4", "mov"]
)
def test_a_video_whose_encoding_tool_tag_is_not_ffmpegs_own_name_fails_without_quoting_it(tmp_path, tag, shown):
    """The tag passed whatever it held, as a tool that writes its own name, or a path or a person's name after it,
    would fill it in; it passes only as ffmpeg's libavformat writes itself."""
    clean = clean_video(tmp_path)
    assert metadata_problems(write(tmp_path / "ffmpeg.mp4", with_child_box(clean, b"moov", tag(b"Lavf61.7.100")))) == []
    for value in (PLANTED_TEXT, b"Lavf61.7.100 " + PLANTED_TEXT, b"Lavf61.7", b""):
        planted = with_child_box(clean, b"moov", tag(value))
        problems = metadata_problems(write(tmp_path / "planted.mp4", planted))
        assert problems == [f"{shown} that names no encoder this check knows"], value
        assert_problems_quote_nothing(problems)


def test_a_video_with_a_track_that_is_neither_video_nor_sound_fails(tmp_path):
    """Timed metadata rides in a track of its own: a drone writes its GPS as a subtitle track, a GoPro as a GPMF data
    track. A sound track passes."""
    subtitles = tmp_path / "flight.srt"
    subtitles.write_text("1\n00:00:00,000 --> 00:00:01,000\nGPS 25.0330 121.5654, Planted Person\n\n", "utf-8")
    ffmpeg = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error"]
    video = ["-f", "lavfi", "-i", "testsrc=size=160x120:rate=10:duration=1"]
    with_subtitles = tmp_path / "subtitled.mp4"
    command = [*ffmpeg, *video, "-i", str(subtitles), "-pix_fmt", "yuv420p", "-c:s", "mov_text", str(with_subtitles)]
    subprocess.run(command, check=True, capture_output=True)
    assert metadata_problems(with_subtitles) == ["a track that is neither video nor sound"]
    with_sound = tmp_path / "sound.mp4"
    sound = ["-f", "lavfi", "-i", "sine=duration=1"]
    subprocess.run([*ffmpeg, *video, *sound, "-pix_fmt", "yuv420p", "-shortest", str(with_sound)], check=True)
    assert metadata_problems(with_sound) == []


def data_uri(mime_type: str, data: bytes) -> str:
    return f"data:{mime_type};base64,{base64.b64encode(data).decode()}"


def test_a_text_file_with_xmp_or_a_tagged_data_uri_fails_anywhere_in_the_repo(tmp_path):
    """An SVG can hold an XMP packet (as Illustrator saves one), and a Markdown, HTML, or CSS file can hold a whole
    photo as a data URI, base64 or percent-encoded, its EXIF included. Planted in a real git repo: an SVG under docs/,
    a project's Markdown under src/content/, and stylesheets."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg"><metadata>{PLANTED_XMP.decode()}</metadata></svg>\n'
    tagged_photo = data_uri("image/jpeg", planted_jpeg_bytes(exif=planted_exif()))
    planted = {
        "docs/diagram.svg": svg,
        "src/content/projects/notes.md": f'A photo: <img src="{tagged_photo}" alt="">\n',
        "src/styles/svg.css": f".logo {{ background: url({data_uri('image/svg+xml', svg.encode())}); }}\n",
        "src/styles/clean.css": f".photo {{ background: url({data_uri('image/jpeg', planted_jpeg_bytes())}); }}\n",
        # Percent-encoded, as a stylesheet often writes an SVG.
        "src/styles/encoded.css": f".logo {{ background: url(data:image/svg+xml,{urllib.parse.quote(svg)}); }}\n",
    }
    for path, content in planted.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(content, encoding="utf-8")
    assert published_metadata_problems(tmp_path) == [
        "docs/diagram.svg: XMP",
        "src/content/projects/notes.md: EXIF in an embedded data URI",
        "src/content/projects/notes.md: a GPS IFD in its EXIF in an embedded data URI",
        "src/styles/encoded.css: XMP in an embedded data URI",
        "src/styles/svg.css: XMP in an embedded data URI",
    ]


def test_a_data_uri_of_media_the_check_cannot_read_fails_but_one_of_no_media_passes(tmp_path):
    gif = io.BytesIO()
    planted_image().save(gif, "GIF")
    text = tmp_path / "page.html"
    text.write_text(f'<img src="{data_uri("image/gif", gif.getvalue())}">\n', encoding="utf-8")
    assert metadata_problems(text) == ["a GIF file in an embedded data URI, which this check cannot read"]
    # Random base64, as a test case holds to stand for one: no image a viewer would show.
    text.write_text("url(data:image/png;base64,AbC9Xy8w+qz/AAAA==)\n", encoding="utf-8")
    assert metadata_problems(text) == []
