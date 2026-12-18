"""Asset pipeline: fetch sources, import images, transcode videos, render PDF pages, redact the CV, copy documents."""

from __future__ import annotations

import base64
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path

import imageio_ffmpeg
import pymupdf
from PIL import Image, ImageDraw, ImageFilter, ImageMode, ImageOps, UnidentifiedImageError

from sitetools.privacy import fold_text, folded_text

# Every pattern below is ASCII but for MIDDLE_DOTS: it runs on the text as `fold_text` folds it, with `re.ASCII`, so
# `\d` is 0 to 9, and `\w` and `\b` know only ASCII letters, digits, and the underscore, so a number right after
# Chinese text ("手機09...") is found.
# An international number: a "+" country code (optionally in parentheses), then digit groups
# that may be split by spaces, tabs, or dashes, e.g. "+886 09xxxxxxxx", "+886 9xx xxx xxx",
# "(+886) 9xx-xxx-xxx", "+1 4xx xxx xxxx". Separators never include a newline, so a match cannot
# run on into the next line, and the "+" must not follow a digit or another "+", so "C++17 2019 2020" is not a
# phone. It may follow a letter, as a number does where two spans of a PDF's text abut ("Mobile+886...").
PHONE_PATTERN = r"(?<![0-9+])\(?\+\d{1,3}\)?[ \t-]?\d{1,4}(?:[ \t-]?\d{2,4}){2,3}(?!\d)"
# A Taiwan mobile number written locally, e.g. "09xxxxxxxx", "09xx-xxx-xxx", "09xx xxx xxx". Not the decimals of a
# number such as a color channel written to ten places ("0.0941176471").
LOCAL_PHONE_PATTERN = r"(?<!\d\.)\b09\d{2}[ \t-]?\d{3}[ \t-]?\d{3}\b"
# A real number, country code included, has at least this many digits; shorter matches are scores or counts.
MIN_PHONE_DIGITS = 8
# Optional extra guard: the real number's digits, read from the environment and never committed.
# When set, the redacted output must not contain this digit sequence in any text, however it is written.
KNOWN_PHONE_DIGITS_ENV = "SITETOOLS_PHONE_DIGITS"
KNOWN_PHONE_SUFFIX_LENGTH = 9
PHONE_PATTERNS = (re.compile(PHONE_PATTERN, re.ASCII), re.compile(LOCAL_PHONE_PATTERN, re.ASCII))
# The middle dots and the bullet that people put between a number's groups as they would a dot: the middle dot
# (U+00B7), the hyphenation point (U+2027), the katakana middle dot (U+30FB, which a zh-TW input method types for a
# middle dot) and its halfwidth form (U+FF65), and the bullet (U+2022). NFKC makes none of them ASCII, so the fold
# keeps each as it is.
MIDDLE_DOTS = "·•‧・･"
# A run of digits with the separators people type between them (spaces, tabs, dots and MIDDLE_DOTS, dashes, slashes,
# parentheses, a leading "+"), at most three between two digits, never a newline. It does not start right after a
# digit or a "+", so it is never the tail of a longer number. It may start right after letters and run straight into
# them, as a number does where two spans of a PDF's text abut ("Mobile09xxxxxxxx", "Phone: 09xxxxxxxxEmail: ..."). An
# underscore separates, as in a file name ("cv_09xxxxxxxx.pdf").
DIGIT_RUN = re.compile(rf"(?<![0-9+])[+(]{{0,2}}\d(?:[ \t.\-/()+{MIDDLE_DOTS}]{{0,3}}\d)*", re.ASCII)
# A hash (a lockfile's sha256, a commit id, a content hash, a UUID) is random hex digits, whose digits spell a mobile
# number by chance ("sha256:09xxxxxxxxd7...", "a09xxxxxxxxb", "c09x-xxxx-xxxf" in a UUID). In random hex, digits and
# the letters a-f change places again and again; where a number runs into a word or a word into a number they change
# once ("09xxxxxxxxFeedback", "Cafe09xxxxxxxx"). So every run of hex digits, single dashes between them included, in
# which they change at least twice (a digit, letters, a digit, or a letter, digits, a letter) is blanked before the
# numbers are read, however short. A run of 16 random hex digits changes fewer than twice about once in a thousand,
# and a longer one almost never; a dashed number has no letters ("09xx-xxx-xxx").
HEX = "[0-9A-Fa-f]"
HEX_OR_INNER_DASH = rf"(?:{HEX}|-(?={HEX}))"
HEX_HASH = re.compile(
    rf"(?<!{HEX})(?<!{HEX}-){HEX_OR_INNER_DASH}*?"
    rf"(?:[0-9](?:-?[A-Fa-f])+-?[0-9]|[A-Fa-f](?:-?[0-9])+-?[A-Fa-f]){HEX_OR_INNER_DASH}*",
    re.ASCII,
)
# But a number glued between two words that end and start with the letters a-f changes twice as well, as where two
# spans of a PDF's text abut on both sides ("Phone09xxxxxxxxEmail", "Mobile09xxxxxxxxFax"). A hash is set apart from
# words by punctuation or a space, and is written in one case, so such a run is words, and stays, when a letter outside
# a-f runs straight into its end ("m" in "Email"), or into its start as the end of a word of two letters or more ("n" in
# "Phone"; a lone letter there marks a hash, as git describe's "-g<hash>" and a hex literal's "0x" do), or when it
# mixes small letters and capitals ("Cafe09xxxxxxxxBead"). Random hex or base64 next to such a letter is base64 or a
# word, whose digits are too sparse to spell ten in a row by chance.
WORD_BEFORE_HEX_RUN = re.compile(r"[A-Za-z][G-Zg-z]", re.ASCII)
WORD_AFTER_HEX_RUN = re.compile(r"[G-Zg-z]", re.ASCII)
# A URL writes a space or a punctuation mark as a percent escape ("%20", "%3A" for ":", "%2B" for "+"), and a non-ASCII
# character as a run of them ("%E6%89%8B"), so "tel%3A09xxxxxxxx" is "tel:09xxxxxxxx". Each escape of a space or an
# ASCII punctuation mark is read as two spaces and that character, and each run of two or more escapes of bytes over
# 0x7F as spaces, one character for one, so every offset still points into the text. Not a lone escape of such a
# byte, nor one of a digit or a letter, which no URL writes: "100%886..." is a percentage.
PUNCTUATION_ESCAPE = re.compile(r"%(2[0-9A-Fa-f]|3[A-Fa-f]|40|5[B-Fb-f]|60|7[B-Eb-e])", re.ASCII)
NON_ASCII_ESCAPES = re.compile(r"(?:%[89A-Fa-f][0-9A-Fa-f]){2,}", re.ASCII)
# A Taiwan mobile number by its digits alone, the separators dropped: 09 and eight more, or 886 and 9 and eight more,
# with or without the trunk zero after the country code. Checked on every stretch of up to MAX_PHONE_GROUPS
# whitespace-separated groups of a digit run, so a number next to a year on the same line is found too. This finds
# the groupings PHONE_PATTERNS miss, such as "09xx.xxx.xxx", "(09xx) xxx-xxx", "09xx/xxx/xxx", "+886 (0)9xx xxx xxx",
# "+886.9xx.xxx.xxx", and "8869xxxxxxxx".
TAIWAN_MOBILE_DIGITS = re.compile(r"(?:8860?|0)9\d{8}", re.ASCII)
MIN_MOBILE_DIGITS, MAX_MOBILE_DIGITS = 10, 13
# A number typed one digit at a time ("0 9 x x x x x x x x") has ten groups.
MAX_PHONE_GROUPS = 10
# A group that is one decimal number ("0.9xxxxxxxx", a drawing coordinate or a color channel) is never part of a
# phone number, whatever its digits.
DECIMAL_NUMBER = re.compile(r"\(?\d+\.\d+\)?", re.ASCII)
# Metadata the CV import always empties: Canva writes the IDs of the designs a PDF was made from into Keywords, and
# an ID can lead to the design itself, which still holds what the redaction removes; it writes the exporting account's
# name into Author, which the published-media check refuses unless it is the site's author.
CV_DROPPED_METADATA = frozenset({"keywords", "author"})
# The color of the box drawn over each area the [[cv]] import's `redact` option deletes: black, which a reader knows as
# a redaction, so a blanked field is not mistaken for an empty one.
REDACTION_FILL = (0, 0, 0)

GITHUB_SPEC = re.compile(r"^gh:(?P<owner>[^/]+)/(?P<repo>[^@]+)@(?P<ref>[^:]+):(?P<path>.+)$")
COMMIT_SHA = re.compile(r"[0-9a-f]{40}", re.IGNORECASE)

# ffmpeg copies a source's container metadata (title, comment, artist) and chapter titles into its output by
# default, as UTF-8 text that the privacy guards search in a binary file only for longer words. A video or poster
# carries none of the source's, only the tags the muxer writes itself (the encoder's name and version).
DROP_SOURCE_METADATA = ("-map_metadata", "-1", "-map_chapters", "-1")

CRF_START = 23
CRF_STEP = 4
CRF_RETRIES = 3

# The flips an [[image]] entry can ask for: a phone's front camera saves a selfie mirrored, so its text reads backwards.
IMAGE_FLIPS = {"horizontal": Image.Transpose.FLIP_LEFT_RIGHT}
# A blur box's Gaussian radius, as a share of the box's longer side. Drawn around a stranger's face, a box is about the
# face's height, so the radius is a quarter of it: more than the size of the eyes, nose, and mouth, which leaves no
# feature to read, only a soft patch of the face's colors.
BLUR_RADIUS_SHARE = 0.25
# The ring along a blur box's edge, as a share of the box's shorter side, where the blur fades in evenly, from 1/ring of
# it on the box's outermost pixels to all of it, so the patch has no hard edge. Inside the ring the box is blurred in full; outside the box, nothing.
BLUR_FEATHER_SHARE = 0.2
# An image with an alpha band is blurred with its colors premultiplied by their alpha, so the color a transparent pixel
# happens to hold (often black) never bleeds into the pixels that show.
PREMULTIPLIED_MODES = {"RGBA": "RGBa", "LA": "La"}

JPEG_QUALITY = 88
# The quality MuPDF's Pixmap.save writes a JPEG at, which a blurred PDF page keeps.
PDF_PAGE_JPEG_QUALITY = 95
CONTACT_SHEET_TILE_WIDTH = 320
# ffmpeg's GIF demuxer defaults (min_delay, default_delay), in milliseconds.
GIF_MIN_DELAY_MS = 20
GIF_DEFAULT_DELAY_MS = 100


def _ensure_parent(dest: Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest


def fetch_source(spec: str, cache_dir: Path) -> Path:
    """Return a local path for `spec`: a local path, or `gh:<owner>/<repo>@<ref>:<path>` fetched via `gh api`.

    A full commit SHA never changes, so its file is fetched once and cached. Any other ref (a branch
    or tag) can move, so it is refetched every time; the cached file is rewritten only when the
    content changed, which keeps its mtime stable and avoids rebuilding outputs that are up to date.
    """
    match = GITHUB_SPEC.match(spec)
    if not match:
        local = Path(spec)
        if not local.exists():
            raise FileNotFoundError(f"source not found: {spec}")
        return local

    owner, repo, ref, repo_path = match["owner"], match["repo"], match["ref"], match["path"]
    cached = Path(cache_dir) / owner / repo / ref / repo_path
    is_immutable_ref = bool(COMMIT_SHA.fullmatch(ref))
    if is_immutable_ref and cached.exists():
        return cached
    _ensure_parent(cached)
    result = subprocess.run(
        [
            "gh",
            "api",
            "-H",
            "Accept: application/vnd.github.raw",
            f"repos/{owner}/{repo}/contents/{repo_path}?ref={ref}",
        ],
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"gh api failed for {spec}: {result.stderr.decode(errors='replace').strip()}")
    content = result.stdout
    if content.startswith(b"{") and b'"encoding"' in content[:4096]:
        # Some gh versions ignore the raw media type and return the JSON envelope.
        content = base64.b64decode(json.loads(content)["content"])
    if cached.exists() and cached.read_bytes() == content:
        return cached
    cached.write_bytes(content)
    return cached


def _check_box(name: str, box: Sequence[int], size: tuple[int, int], src: Path, of: str = "image") -> None:
    """Refuse a crop or blur box that is not four whole numbers, has no width or height, or reaches past the image (or
    the video frame) of `size`, (width, height)."""
    if len(box) != 4 or not all(type(value) is int for value in box):
        raise ValueError(f"{name} {box} is not four whole numbers [left, top, right, bottom]")
    left, top, right, bottom = box
    if not (left < right and top < bottom):
        raise ValueError(f"{name} {box} is empty: left must be less than right, and top less than bottom")
    width, height = size
    if not (0 <= left and right <= width and 0 <= top and bottom <= height):
        raise ValueError(f"{name} {box} is not inside the {width}x{height} {of} {src}")


def _mirror_padded(image: Image.Image, margin: int) -> tuple[Image.Image, int, int]:
    """`image` inside a frame of its own mirror images, `margin` pixels wide (at most the image's own width and height),
    and the frame's left and top widths."""
    width, height = image.size
    pad_x, pad_y = min(margin, width), min(margin, height)
    padded = Image.new(image.mode, (width + 2 * pad_x, height + 2 * pad_y))
    for column in (-1, 0, 1):
        for row in (-1, 0, 1):
            tile = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if column else image
            tile = tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM) if row else tile
            padded.paste(tile, (pad_x + column * width, pad_y + row * height))
    return padded, pad_x, pad_y


def _feather_mask(width: int, height: int, feather: int) -> Image.Image:
    """A mask for a box: 255 inside, but for a ring `feather` pixels wide (at most half the box's shorter side) along its
    edge, where it falls evenly, step by step, to 255/`feather` on the box's outermost pixels."""
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    steps = max(1, feather)
    for step in range(steps):
        draw.rectangle((step, step, width - 1 - step, height - 1 - step), fill=round(255 * (step + 1) / steps))
    return mask


def _blurrable(image: Image.Image, src: Path) -> Image.Image:
    """`image` in a mode the blur can average, which Pillow does only in bands of 8 bits. A palette image's pixels are
    indexes into its palette, so it becomes RGB, or RGBA if any of it is transparent; a 1-bit image becomes grayscale.
    Both keep every pixel's color. An image of more bits a channel is refused: making it 8-bit is its owner's choice."""
    if image.mode == "1":
        return image.convert("L")
    if image.mode in ("P", "PA"):
        return image.convert("RGBA" if image.has_transparency_data else "RGB")
    if ImageMode.getmode(image.mode).typestr != "|u1":
        raise ValueError(f"a blur box needs an image of 8 bits a channel, and {src} is a {image.mode} image")
    return image


def _blur_box(image: Image.Image, box: tuple[int, int, int, int]) -> None:
    """Blur `box` of `image` in place (BLUR_RADIUS_SHARE), faded in along its edge (BLUR_FEATHER_SHARE), and nothing
    outside it."""
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    radius = BLUR_RADIUS_SHARE * max(width, height)
    # The box is blurred from three radii of its surroundings, where a Gaussian's weight ends, so its edges average the
    # pixels around them, not copies of the edge pixels (how a blur pads the image it is given). Where the image ends
    # first, a mirror image of it stands in, which a blur averages as it would the image itself; then only the box is
    # pasted back.
    margin = math.ceil(3 * radius)
    around = (
        max(0, left - margin),
        max(0, top - margin),
        min(image.width, right + margin),
        min(image.height, bottom + margin),
    )
    surroundings = image.crop(around)
    premultiplied_mode = PREMULTIPLIED_MODES.get(image.mode)
    if premultiplied_mode is not None:
        # All of it, not only what is blurred: the fade below mixes the blurred box with the original, and mixing straight
        # colors would darken the ring all the same.
        surroundings = surroundings.convert(premultiplied_mode)
    padded, pad_x, pad_y = _mirror_padded(surroundings, margin)
    blurred = padded.filter(ImageFilter.GaussianBlur(radius))
    box_left, box_top = left - around[0] + pad_x, top - around[1] + pad_y
    in_surroundings = (left - around[0], top - around[1], right - around[0], bottom - around[1])
    feather = round(BLUR_FEATHER_SHARE * min(width, height))
    faded = Image.composite(
        blurred.crop((box_left, box_top, box_left + width, box_top + height)),
        surroundings.crop(in_surroundings),
        _feather_mask(width, height, feather),
    )
    image.paste(faded.convert(image.mode) if premultiplied_mode is not None else faded, (left, top))


def import_image(
    src: Path,
    dest: Path,
    max_width: int = 1600,
    crop: tuple[int, int, int, int] | None = None,
    flip: str | None = None,
    blur: Sequence[tuple[int, int, int, int]] = (),
) -> Path:
    """Copy an image keeping its format, with all metadata stripped. In this order, it is turned upright (EXIF
    rotation), flipped if `flip` names one of IMAGE_FLIPS, blurred in each `blur` box (a stranger's face, say), cropped
    to `crop`, and downsized to `max_width` only if wider. `crop` and the `blur` boxes are (left, top, right, bottom) in
    source pixels of the upright image after the flip: measured on the picture as the page shows it, at full size. A
    palette or 1-bit image with blur boxes is blurred as RGB(A) or grayscale (`_blurrable`) and saved so, but for a
    GIF, whose saver makes a palette again."""
    if flip is not None and flip not in IMAGE_FLIPS:
        raise ValueError(f"flip {flip!r} is not one of {sorted(IMAGE_FLIPS)}")
    dest = _ensure_parent(dest)
    with Image.open(src) as original:
        image_format = original.format
        if image_format == "MPO":
            # A multi-picture JPEG (common from phones and cameras): its first frame is the photo,
            # the others are depth maps or previews. Pillow opens it at that first frame.
            image_format = "JPEG"
        elif getattr(original, "n_frames", 1) > 1:
            raise ValueError(f"{src} is animated; import it as a video instead")
        image = ImageOps.exif_transpose(original)
        if flip is not None:
            image = image.transpose(IMAGE_FLIPS[flip])
        for box in blur:
            _check_box("blur box", box, image.size, src)
        if crop is not None:
            _check_box("crop", crop, image.size, src)
        if blur:
            image = _blurrable(image, src)
        for box in blur:
            _blur_box(image, box)
        if crop is not None:
            image = image.crop(crop)
        if image.width > max_width:
            height = round(image.height * max_width / image.width)
            image = image.resize((max_width, height), Image.Resampling.LANCZOS)

        # Rebuild from raw pixels so no EXIF, GPS, XMP, or text chunks can carry over.
        clean = Image.frombytes(image.mode, image.size, image.tobytes())
        if image.mode == "P":
            clean.putpalette(image.getpalette())
            if "transparency" in image.info:
                clean.info["transparency"] = image.info["transparency"]

        save_options: dict = {}
        if image_format == "JPEG":
            save_options = {"quality": JPEG_QUALITY, "optimize": True, "progressive": True}
        if image_format == "PNG":
            save_options = {"optimize": True}
        icc_profile = image.info.get("icc_profile")
        if icc_profile:
            save_options["icc_profile"] = icc_profile
        clean.save(dest, format=image_format, **save_options)
    return dest


def _run_ffmpeg(arguments: list[str]) -> None:
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", *arguments]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr.strip()}")


def _video_frame_size(src: Path) -> tuple[int, int]:
    """The width and height of `src`'s frames as a player shows them, after any rotation the file asks for."""
    with tempfile.TemporaryDirectory() as folder:
        frame = Path(folder) / "frame.png"
        _run_ffmpeg(["-i", str(src), "-frames:v", "1", str(frame)])
        with Image.open(frame) as image:
            return image.size


def transcode_video(
    src: Path,
    dest: Path,
    start_s: float = 0,
    duration_s: float | None = None,
    max_width: int = 1280,
    max_mb: float = 10.0,
    boomerang: bool = False,
    crop: Sequence[int] | None = None,
) -> Path:
    """Transcode to silent H.264 MP4 no wider than `max_width`, raising CRF until it fits in `max_mb`, without the
    source's metadata or chapters (DROP_SOURCE_METADATA). A `boomerang` clip plays forward, then back, so a page that
    loops it never jumps from its last frame to its first. `crop` keeps only (left, top, right, bottom) of each frame,
    in the source's pixels as a player shows them, before the width cap: a screen recording of a web player keeps the
    player and leaves out the page around it."""
    dest = _ensure_parent(dest)
    max_bytes = max_mb * 1024 * 1024
    trim = ["-ss", str(start_s)] if start_s else []
    if duration_s is not None:
        trim += ["-t", str(duration_s)]
    crop_filter = ""
    if crop is not None:
        _check_box("crop", crop, _video_frame_size(src), src, of="video frame")
        left, top, right, bottom = crop
        crop_filter = f"crop={right - left}:{bottom - top}:{left}:{top},"
    # libx264 with yuv420p needs even dimensions: round the width down to even; -2 keeps the height even.
    video_filter = crop_filter + f"scale='trunc(min({max_width},iw)/2)*2':-2"
    if boomerang:
        # The reversed copy leaves out the forward run's last frame, where it turns, and its first, which the loop
        # shows next, so no frame shows twice in a row. `reverse` holds every frame in memory: for short clips only.
        video_filter += (
            ",split[forward][backward];"
            "[backward]trim=start_frame=1,reverse,trim=start_frame=1,setpts=PTS-STARTPTS[reversed];"
            "[forward]setpts=PTS-STARTPTS[forward_from_zero];"
            "[forward_from_zero][reversed]concat=n=2:v=1:a=0"
        )

    for attempt in range(CRF_RETRIES + 1):
        crf = CRF_START + CRF_STEP * attempt
        _run_ffmpeg(
            [
                *trim,
                "-i",
                str(src),
                "-vf",
                video_filter,
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                str(crf),
                "-movflags",
                "+faststart",
                "-an",
                *DROP_SOURCE_METADATA,
                str(dest),
            ]
        )
        if dest.stat().st_size <= max_bytes:
            return dest

    size_mb = dest.stat().st_size / 1024 / 1024
    dest.unlink()
    raise ValueError(f"{src} is {size_mb:.2f} MB at crf {crf}, over the {max_mb} MB limit")


def video_poster(src: Path, dest: Path, at_s: float = 0.5) -> Path:
    """Write one JPEG frame from `src` at `at_s` seconds, without the source's metadata."""
    dest = _ensure_parent(dest)
    _run_ffmpeg(["-ss", str(at_s), "-i", str(src), "-frames:v", "1", "-q:v", "3", *DROP_SOURCE_METADATA, str(dest)])
    if not dest.exists():
        raise RuntimeError(f"no frame at {at_s}s in {src}")
    return dest


def render_pdf_page(
    src: Path,
    page_index: int,
    dest: Path,
    dpi: int = 200,
    clip: tuple[float, float, float, float] | None = None,
    blur: Sequence[tuple[int, int, int, int]] = (),
) -> Path:
    """Render one PDF page (optionally a clip rectangle in PDF points) to an image, blurred in each `blur` box as
    import_image blurs one. A box is (left, top, right, bottom) in pixels of the rendered image, measured on the output
    itself. Without boxes, MuPDF writes the file; with them, Pillow does, at the quality MuPDF writes a JPEG."""
    dest = _ensure_parent(dest)
    with pymupdf.open(src) as document:
        pixmap = document[page_index].get_pixmap(dpi=dpi, clip=pymupdf.Rect(clip) if clip else None)
    if not blur:
        pixmap.save(dest)
        return dest
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    for box in blur:
        _check_box("blur box", box, image.size, src, of="rendered page")
    for box in blur:
        _blur_box(image, box)
    image.save(dest, quality=PDF_PAGE_JPEG_QUALITY)
    return dest


def _blank_hash(run: re.Match[str]) -> str:
    """A run of hex digits that HEX_HASH found, blanked to spaces, or as it is when it is part of words (see
    WORD_BEFORE_HEX_RUN)."""
    text, start, end = run.string, run.start(), run.end()
    in_words = (
        bool(WORD_BEFORE_HEX_RUN.fullmatch(text, max(start - 2, 0), start))
        or bool(WORD_AFTER_HEX_RUN.match(text, end))
        or (re.search("[a-f]", run[0]) is not None and re.search("[A-F]", run[0]) is not None)
    )
    return run[0] if in_words else " " * len(run[0])


def _phone_searchable(folded: str) -> str:
    """A folded text as the phone patterns read it: its percent escapes decoded (PUNCTUATION_ESCAPE, NON_ASCII_ESCAPES)
    and its hashes blanked (HEX_HASH), one character for one."""
    searchable = PUNCTUATION_ESCAPE.sub(lambda escape: "  " + chr(int(escape[1], 16)), folded)
    searchable = NON_ASCII_ESCAPES.sub(lambda escapes: " " * len(escapes[0]), searchable)
    return HEX_HASH.sub(_blank_hash, searchable)


def _taiwan_mobile_spans(searchable: str) -> list[tuple[int, int]]:
    """(start, end) of every stretch of a digit run (DIGIT_RUN) that is a Taiwan mobile number (TAIWAN_MOBILE_DIGITS):
    up to MAX_PHONE_GROUPS whole whitespace-separated groups, none of them a decimal number. `searchable` is what
    `_phone_searchable` makes of a folded text."""
    spans = []
    for run in DIGIT_RUN.finditer(searchable):
        # Most runs are a number or two: too short to hold the ten digits of the shortest mobile number.
        if len(run[0]) < MIN_MOBILE_DIGITS:
            continue
        groups = list(re.finditer(r"\S+", run[0]))
        for first, first_group in enumerate(groups):
            digits = ""
            for group in groups[first : first + MAX_PHONE_GROUPS]:
                if DECIMAL_NUMBER.fullmatch(group[0]):
                    break
                digits += re.sub(r"[^0-9]", "", group[0])
                if len(digits) > MAX_MOBILE_DIGITS:
                    break
                if TAIWAN_MOBILE_DIGITS.fullmatch(digits):
                    spans.append((run.start() + first_group.start(), run.start() + group.end()))
    return spans


def phone_spans(text: str) -> list[tuple[int, int]]:
    """Return merged (start, end) spans of every phone match (PHONE_PATTERNS, with at least MIN_PHONE_DIGITS digits,
    and any Taiwan mobile number however its digits are grouped), so overlapping patterns count once. The patterns
    read the text as `folded_text` folds it, so fullwidth digits and dashes count and invisible format characters do
    not split a number, with its percent escapes decoded and its hashes blanked (`_phone_searchable`); each span
    points into `text`, from the start of a percent escape it starts with. tests/phones.ts applies the same rule in
    the dist guard, and both run tests/phone-cases.json."""
    folded = folded_text(text)
    searchable = _phone_searchable(folded.text)
    found = [
        match.span()
        for pattern in PHONE_PATTERNS
        for match in pattern.finditer(searchable)
        if sum(character in "0123456789" for character in match[0]) >= MIN_PHONE_DIGITS
    ] + _taiwan_mobile_spans(searchable)
    # A number that starts with a decoded escape ("%2B886...") starts at its "%".
    spans = sorted(
        (start - 2 if start >= 2 and PUNCTUATION_ESCAPE.match(folded.text, start - 2) else start, end)
        for start, end in found
    )
    merged: list[tuple[int, int]] = []
    for start, end in spans:
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
            continue
        merged.append((start, end))
    return [folded.source_span(start, end) for start, end in merged]


def _contains_phone(text: str | None) -> bool:
    return bool(text) and bool(phone_spans(text))


def _known_phone_suffix() -> str | None:
    """The last digits of the number in $SITETOOLS_PHONE_DIGITS, so "+886 9..." and "09..." both match."""
    digits = re.sub(r"[^0-9]", "", fold_text(os.environ.get(KNOWN_PHONE_DIGITS_ENV, "")))
    if not digits:
        return None
    if len(digits) < KNOWN_PHONE_SUFFIX_LENGTH:
        raise ValueError(f"${KNOWN_PHONE_DIGITS_ENV} must hold at least {KNOWN_PHONE_SUFFIX_LENGTH} digits")
    return digits[-KNOWN_PHONE_SUFFIX_LENGTH:]


def _contains_known_phone(text: str) -> bool:
    """True if any line of `text`, folded (see `fold_text`) and with every non-digit removed, still holds the
    known number."""
    suffix = _known_phone_suffix()
    if suffix is None:
        return False
    return any(suffix in re.sub(r"[^0-9]", "", fold_text(line)) for line in text.splitlines())


def _strip_phones(text: str) -> str:
    for start, end in reversed(phone_spans(text)):
        text = text[:start] + text[end:]
    return text.strip(" |")


def _scrub_outline(document: pymupdf.Document) -> None:
    """Remove phone numbers from bookmark titles; drop childless bookmarks that held only a phone."""
    toc = document.get_toc(simple=False)
    if not any(_contains_phone(entry[1]) for entry in toc):
        return
    scrubbed = []
    for index, (level, title, page_number, *rest) in enumerate(toc):
        if not _contains_phone(title):
            scrubbed.append([level, title, page_number, *rest])
            continue
        has_children = index + 1 < len(toc) and toc[index + 1][0] > level
        remaining = _strip_phones(title)
        if not remaining and not has_children:
            continue
        scrubbed.append([level, remaining or "Contact", page_number, *rest])
    document.set_toc(scrubbed)


_STRUCTURE_TEXT_KEYS = ("T", "E", "Alt", "ActualText")


def _scrub_structure_text(document: pymupdf.Document) -> None:
    """Remove phone numbers from the text a tagged PDF keeps for screen readers outside its pages (see
    _STRUCTURE_TEXT_KEYS)."""
    for xref in range(1, document.xref_length()):
        for key in _STRUCTURE_TEXT_KEYS:
            kind, value = document.xref_get_key(xref, key)
            if kind != "string" or not _contains_phone(value):
                continue
            document.xref_set_key(xref, key, pymupdf.get_pdf_str(_strip_phones(value)))


def _scrub_annotations(page: pymupdf.Page) -> None:
    for link in page.get_links():
        uri = link.get("uri") or ""
        if uri.lower().startswith("tel:") or _contains_phone(uri):
            page.delete_link(link)
    phone_annotations = [
        annotation
        for annotation in page.annots()
        if any(_contains_phone(value) for value in annotation.info.values() if isinstance(value, str))
    ]
    for annotation in phone_annotations:
        page.delete_annot(annotation)


_HEX_STRING = re.compile(r"<([0-9A-Fa-f\s]+)>")
_FONT_FILE_REFERENCE = re.compile(r"/FontFile[23]?\s+(\d+)\s+0\s+R")
_TEL_URI = re.compile(r"/URI\s*\(\s*tel:", re.IGNORECASE)


def _decode_hex_string(hex_digits: str) -> str:
    """Decode a PDF hex string: UTF-16BE when it has a byte order mark, else PDFDocEncoding (read as latin-1)."""
    digits = re.sub(r"\s", "", hex_digits)
    # The PDF spec treats a missing final digit as 0.
    digits += "0" * (len(digits) % 2)
    raw = bytes.fromhex(digits)
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="ignore")
    return raw.decode("latin-1")


def _binary_stream_xrefs(document: pymupdf.Document) -> set[int]:
    """Image and embedded font streams: binary data whose bytes would only produce false phone matches."""
    binary = set()
    for xref in range(1, document.xref_length()):
        if document.xref_get_key(xref, "Subtype") == ("name", "/Image"):
            binary.add(xref)
        binary.update(int(match[1]) for match in _FONT_FILE_REFERENCE.finditer(document.xref_object(xref)))
    return binary


def _decoded_objects(document: pymupdf.Document) -> str:
    """Every object dictionary and every text-like stream, with hex strings decoded so their digits are searchable.

    This is a best-effort guard on top of the targeted scrubbing, not a proof that the file is clean.
    """
    binary_streams = _binary_stream_xrefs(document)
    parts = []
    for xref in range(1, document.xref_length()):
        source = document.xref_object(xref)
        parts.append(source)
        parts.extend(_decode_hex_string(hex_match[1]) for hex_match in _HEX_STRING.finditer(source))
        if document.xref_is_stream(xref) and xref not in binary_streams:
            parts.append(document.xref_stream(xref).decode("latin-1"))
    return "\n".join(parts)


def _keep_pages(document: pymupdf.Document, pages: list[int]) -> None:
    """Keep only `pages` (0-based, in that order) of `document`. The pages left out, their images and text, and the
    bookmarks and links to them, are gone from the saved file, since saving with `garbage=4` drops every object no
    kept page or the catalog still uses."""
    if not pages or any(not isinstance(page, int) or not 0 <= page < document.page_count for page in pages):
        raise ValueError(f"pages must be page indexes from 0 to {document.page_count - 1}, not {pages!r}")
    if len(set(pages)) != len(pages):
        raise ValueError(f"pages lists a page twice: {pages!r}")
    document.select(pages)


def _check_redact_areas(document: pymupdf.Document, areas: list[list[float]], pages: list[int] | None) -> None:
    """Refuse an area that is not [page, left, top, right, bottom] (a 0-based page of the source, then four numbers in
    PDF points from the page's top left), that is empty or reaches past its page, or that is on a page `pages` leaves
    out, where it would black out nothing that is published."""
    for area in areas:
        if not isinstance(area, list | tuple) or len(area) != 5:
            raise ValueError(f"redact area {area!r} is not [page, left, top, right, bottom]")
        page_index, *box = area
        if type(page_index) is not int or not all(type(value) in (int, float) for value in box):
            raise ValueError(f"redact area {area!r} is not a whole page number and four numbers in PDF points")
        if not 0 <= page_index < document.page_count:
            raise ValueError(f"redact area {area!r} names page {page_index}; the PDF has pages 0 to {document.page_count - 1}")
        if pages is not None and page_index not in pages:
            raise ValueError(f"redact area {area!r} is on page {page_index}, which pages {pages!r} leaves out")
        rect = pymupdf.Rect(box)
        if not (rect.x0 < rect.x1 and rect.y0 < rect.y1):
            raise ValueError(f"redact area {area!r} is empty: left must be less than right, and top less than bottom")
        if not document[page_index].rect.contains(rect):
            raise ValueError(f"redact area {area!r} reaches past its page, {tuple(document[page_index].rect)}")


def _redact_areas(document: pymupdf.Document, areas: list[list[float]]) -> None:
    """Black out each area ([page, left, top, right, bottom]) and delete what is under it: its text, the line art it
    covers, and the pixels of every image it overlaps, which are blanked in the image itself, so the saved file does not
    hold them under the box."""
    for page_index in sorted({area[0] for area in areas}):
        page = document[page_index]
        for area in areas:
            if area[0] == page_index:
                page.add_redact_annot(pymupdf.Rect(area[1:]), fill=REDACTION_FILL)
        page.apply_redactions(
            images=pymupdf.PDF_REDACT_IMAGE_PIXELS,
            graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
            text=pymupdf.PDF_REDACT_TEXT_REMOVE,
        )


def image_pixels_under(page: pymupdf.Page, rect: pymupdf.Rect) -> list[tuple[int, bool]]:
    """For each image placed on `page` that `rect` overlaps: its xref, and whether its own pixels under `rect` are all
    one color, as a redaction leaves them. The pixels are read from the image object, not from a render, where the box
    drawn over them would hide what the file still holds. Pixels within one of the area's edge are not read, since an
    edge can split a pixel."""
    found = []
    for info in page.get_image_info(xrefs=True):
        overlap = pymupdf.Rect(info["bbox"]) & rect
        if overlap.is_empty:
            continue
        xref = info["xref"]
        if xref == 0:
            raise ValueError(f"page {page.number} has an inline image under {tuple(rect)}, which cannot be read back")
        pixmap = pymupdf.Pixmap(page.parent, xref)
        if pixmap.alpha or pixmap.n != 3:
            pixmap = pymupdf.Pixmap(pymupdf.csRGB, pixmap, 0)
        # Into the image's own unit square, then its pixels.
        unit = overlap * ~pymupdf.Matrix(info["transform"])
        left = math.ceil(unit.x0 * pixmap.width) + 1
        right = math.floor(unit.x1 * pixmap.width) - 1
        top = math.ceil(unit.y0 * pixmap.height) + 1
        bottom = math.floor(unit.y1 * pixmap.height) - 1
        if left >= right or top >= bottom:
            raise ValueError(f"the area {tuple(rect)} covers too few pixels of image {xref} on page {page.number} to check")
        pixels = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples).crop((left, top, right, bottom))
        found.append((xref, all(low == high for low, high in pixels.getextrema())))
    return found


def redact_phone(
    src_pdf: Path,
    dest_pdf: Path,
    pages: list[int] | None = None,
    title: str | None = None,
    redact: list[list[float]] | None = None,
    has_phone: bool = True,
) -> int:
    """Remove phone numbers (see phone_spans) from the text, links, metadata, bookmarks, and the text a tagged PDF keeps
    for screen readers; return how many.

    With `redact`, a list of areas [page, left, top, right, bottom] (the page 0-based in the source, the box in PDF
    points from its top left), each area is blacked out first, and its text, the line art it covers, and the pixels of
    the images under it are deleted (`_redact_areas`): personal details in a picture (a date of birth on a scanned
    certificate), which no text check reads. The saved file is re-read and refused if an image under an area still
    holds more than one color there (`image_pixels_under`).
    With `pages` (0-based page indexes), only those pages are kept (`_keep_pages`), so a page left out is never
    published, not even the parts of it that later steps would remove. The metadata in CV_DROPPED_METADATA is emptied too. With `title`, the saved file's
    title (which a browser's tab shows) is `title`, not the source's (Canva writes its design's name there), and the
    file has no XMP packet, which would keep the old title as its dc:title. A source without a phone number is refused, since the number may be in a form
    phone_spans misses, unless `has_phone` is False: a copy made for the site without one. The saved
    file is re-read and refused if any phone pattern, a tel: link, or the digits in $SITETOOLS_PHONE_DIGITS (when set)
    remain.
    """
    count = 0
    areas = list(redact or [])
    with pymupdf.open(src_pdf) as document:
        _check_redact_areas(document, areas, pages)
        _redact_areas(document, areas)
        if pages is not None:
            _keep_pages(document, pages)
        for page in document:
            text = page.get_text()
            for start, end in phone_spans(text):
                number = text[start:end]
                rects = page.search_for(number)
                if not rects:
                    raise ValueError(f"found {number!r} on page {page.number} but could not locate it")
                for rect in rects:
                    page.add_redact_annot(rect, fill=(1, 1, 1))
                count += 1
            _scrub_annotations(page)
            # Keep images (e.g. a headshot) intact; only the text under the phone rects is removed.
            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE)

        if count == 0 and has_phone:
            raise ValueError(f"no phone number found in {src_pdf}")

        clean_metadata = {
            key: ("" if key in CV_DROPPED_METADATA or _contains_phone(value) else value or "")
            for key, value in document.metadata.items()
            if key not in {"format", "encryption"}
        }
        if title is not None:
            clean_metadata["title"] = title
        document.set_metadata(clean_metadata)
        # The XMP packet keeps a title of its own (dc:title), which a viewer may show in place of the Info dictionary's,
        # so with a new title the packet goes too, and no old title survives in it.
        if title is not None or _contains_phone(document.get_xml_metadata()):
            document.del_xml_metadata()

        _scrub_outline(document)
        _scrub_structure_text(document)

        if _contains_phone("".join(page.get_text() for page in document)):
            raise ValueError("phone number still present in the page text after redaction")

        dest_pdf = _ensure_parent(dest_pdf)
        # no_new_id keeps the source file ID, so an unchanged input gives byte-identical output.
        document.save(dest_pdf, garbage=4, deflate=True, clean=True, no_new_id=True)

    with pymupdf.open(dest_pdf) as saved:
        leftover = _decoded_objects(saved)
        saved_text = "\n".join(page.get_text() for page in saved)
        saved_uris = [link.get("uri") or "" for page in saved for link in page.get_links()]
        # An area names a page of the source; with `pages`, that page has moved to its place in `pages`.
        unredacted = [
            area
            for area in areas
            for _xref, blank in image_pixels_under(
                saved[pages.index(area[0]) if pages is not None else area[0]], pymupdf.Rect(area[1:])
            )
            if not blank
        ]
    if unredacted:
        dest_pdf.unlink()
        raise ValueError(f"an image under the redact areas {unredacted!r} still holds its pixels in the saved PDF")
    has_tel_link = bool(_TEL_URI.search(leftover)) or any(uri.lower().startswith("tel:") for uri in saved_uris)
    if _contains_phone(leftover) or has_tel_link:
        dest_pdf.unlink()
        raise ValueError("phone number still present in the saved PDF objects after redaction")
    if _contains_known_phone(saved_text) or _contains_known_phone(leftover):
        dest_pdf.unlink()
        raise ValueError(f"the digits in ${KNOWN_PHONE_DIGITS_ENV} are still present in the saved PDF after redaction")
    return count


def readable_pdf_text(src_pdf: Path) -> tuple[str, list[str]]:
    """Return what a reader or a scraper sees in a PDF, and its link targets.

    Readable text is page text, annotations (their author, subject, and text), link targets, bookmarks, and metadata,
    one per line.
    Raw content streams are left out, unlike in `redact_phone`: a typeset document is full of drawing
    numbers that look like a local phone number, such as a color channel of 24/255 written to ten decimals
    ("0.09" and eight more digits), and its page text is compressed and glyph-encoded there, so a byte
    search would not see it anyway.
    """
    with pymupdf.open(src_pdf) as document:
        readable = [page.get_text() for page in document]
        readable += [
            annotation.info.get(key, "")
            for page in document
            for annotation in page.annots()
            for key in ("title", "subject", "content")
        ]
        readable += [title for _level, title, *_rest in document.get_toc()]
        readable += [value or "" for value in document.metadata.values()]
        readable.append(document.get_xml_metadata())
        uris = [link.get("uri") or "" for page in document for link in page.get_links()]
    return "\n".join(readable + uris), uris


def copy_document(src_pdf: Path, dest_pdf: Path) -> Path:
    """Publish a PDF unchanged (say, a factsheet), refusing one whose readable text holds a phone number.

    Readable text is what `readable_pdf_text` returns.
    A document is never edited: if it holds a phone, fix the source instead.
    """
    text, uris = readable_pdf_text(src_pdf)
    has_tel_link = any(uri.lower().startswith("tel:") for uri in uris)
    if _contains_phone(text) or has_tel_link:
        raise ValueError(f"{src_pdf} holds a phone number; publish a copy without it")
    if _contains_known_phone(text):
        raise ValueError(f"{src_pdf} holds the phone digits in ${KNOWN_PHONE_DIGITS_ENV}")
    dest_pdf = _ensure_parent(dest_pdf)
    shutil.copyfile(src_pdf, dest_pdf)
    return dest_pdf


def _gif_duration_seconds(src: Path) -> float:
    """Sum a GIF's frame delays the way ffmpeg's GIF demuxer plays them: a delay under
    GIF_MIN_DELAY_MS, or none at all, lasts GIF_DEFAULT_DELAY_MS. Anything else is 0."""
    try:
        opened = Image.open(src)
    except UnidentifiedImageError:
        return 0.0
    with opened as image:
        if image.format != "GIF":
            return 0.0
        total_ms = 0
        for frame_index in range(image.n_frames):
            image.seek(frame_index)
            delay_ms = image.info.get("duration") or 0
            total_ms += delay_ms if delay_ms >= GIF_MIN_DELAY_MS else GIF_DEFAULT_DELAY_MS
    return total_ms / 1000


def _duration_seconds(src: Path) -> float:
    reader = imageio_ffmpeg.read_frames(str(src))
    try:
        metadata = next(reader)
    finally:
        reader.close()
    duration = metadata.get("duration") or 0.0
    if not math.isfinite(duration) or duration <= 0:
        # ffmpeg reports no duration for a GIF whose frames carry no delays.
        duration = _gif_duration_seconds(src)
    if duration <= 0:
        raise ValueError(f"cannot read the duration of {src}")
    return duration


def contact_sheet(video_or_gif: Path, dest: Path, frames: int = 12) -> Path:
    """Tile `frames` evenly spaced frames into one JPEG for a human to review."""
    dest = _ensure_parent(dest)
    columns = math.ceil(math.sqrt(frames))
    rows = math.ceil(frames / columns)
    sample_rate = frames / _duration_seconds(video_or_gif)
    _run_ffmpeg(
        [
            "-i",
            str(video_or_gif),
            "-vf",
            f"fps={sample_rate:.6f},scale={CONTACT_SHEET_TILE_WIDTH}:-2,tile={columns}x{rows}",
            "-frames:v",
            "1",
            "-q:v",
            "3",
            str(dest),
        ]
    )
    return dest
