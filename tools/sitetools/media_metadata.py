"""What a published image, video, or PDF carries besides its pixels, frames, or pages.

    uv run --directory tools python -m sitetools.media_metadata <file>...

A camera, a phone, or an editor writes metadata into a file that can identify a person or a place: EXIF (the
camera, its owner as Artist, the time, and a GPS IFD with where the photo was taken), XMP (the same, plus editing
history and creator), IPTC, text chunks (Author, Comment), a video's tags (title, artist, a GPS location), and a PDF's
Info dictionary and XMP (author, a company, the file's path on a disk), along with the photos in it, which keep their
own EXIF. `metadata_problems` reads each file's own structure (JPEG segments, PNG chunks, WebP chunks, AVIF and MP4
boxes, each with what follows the image or its last box, and a PDF's Info dictionary, XMP, embedded JPEGs, and other
objects), fails on a chunk or a box it does not know, and names
everything in it beyond what the encoder writes about itself: ffmpeg's `Lavc...` comment in a JPEG and its `Lavf...`
encoding tool tag in an MP4, each only as ffmpeg writes it, a PNG's `Software` text, and a PDF's Creator and Producer when they name a program it
knows (PDF_TOOLS), with the site's own name as the PDF's author.

It knows a file by its first bytes (`media_kind`), never by its name, so a JPEG saved as `.jfif` (as Chrome and Edge
on Windows name one) is read as a JPEG. A kind of media it cannot read (GIF, HEIC, TIFF, a sound) is a problem, and
so is any other binary file (an Office document keeps its author too), so a new kind of file gets a check before it
ships. A text file is read for an XMP packet (an SVG can hold one) and for the images, videos, and PDFs it holds as
data URIs, base64 or percent-encoded, each read as the file it is; the tree guard reads the rest of it.

Each problem names the kind of metadata, never its value: the values are what must not be published, and CI logs are
public. For the same reason it names a chunk's, a box's, a tag's, or an item's type only from a list of types it
knows: the bytes where a type should be may be the start of appended text.
"""

from __future__ import annotations

import re
import struct
import sys
import zlib
from pathlib import Path

import pymupdf
from PIL import Image

from sitetools.privacy import data_uris, private_words
from sitetools.tree_guard import decoded_text, text_problems

# The name the site publishes under: the only author a published PDF may name.
SITE_AUTHOR = "Kyle Chen"
# The comment ffmpeg's JPEG encoder writes about itself (a video poster): its libavcodec version.
ENCODER_JPEG_COMMENT = re.compile(rb"Lavc\d+\.\d+\.\d+\x00?")
# The PNG text keyword that names what wrote the file, and the values of it that name an encoder and nothing about who
# or where: matplotlib's (which the repro scripts turn off; no published PNG holds any text). Any other
# value fails, compressed (zTXt, iTXt) or not, since a screenshot or an editing tool may write a path or a user name
# there (a screenshot tool's name, then the home folder it saved to).
ENCODER_PNG_KEYWORD = "Software"
PNG_ENCODERS = re.compile(r"Matplotlib version\d+(?:\.\d+)*[^,\s]*, https://matplotlib\.org/")
# PNG chunks that only say how to draw the pixels (color, gamma, transparency, physical size) or when the file was
# last written.
PNG_RENDERING_CHUNKS = frozenset(
    {"IHDR", "PLTE", "IDAT", "IEND", "tRNS", "gAMA", "cHRM", "sRGB", "iCCP", "sBIT", "bKGD", "pHYs", "hIST", "sPLT",
     "cICP", "mDCV", "cLLI", "tIME"}
)  # fmt: skip
# The standard keywords of a PNG text chunk, which a problem may name; any other keyword is named "custom".
PNG_STANDARD_KEYWORDS = frozenset(
    {"Title", "Author", "Description", "Copyright", "Creation Time", "Software", "Disclaimer", "Warning", "Source",
     "Comment"}
)  # fmt: skip
PNG_XMP_KEYWORD = "XML:com.adobe.xmp"
PNG_EXIF_KEYWORDS = frozenset({"Raw profile type exif", "Raw profile type APP1"})
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# A problem names a chunk, box, tag, or item type only from a list of ones it knows: the four bytes where a type
# should be can be anything, such as the start of text appended to the file ("Arti" from "Artist: ..."), and CI logs
# are public. Any other type is one "this check does not know".
# PNG chunks that writers add for their own purposes: an animation (APNG), a page offset, a physical scale, a stereo
# layout, a signature, Apple's and other editors' private chunks, and GIF leftovers.
PNG_NAMED_CHUNKS = frozenset(
    {"acTL", "fcTL", "fdAT", "oFFs", "pCAL", "sCAL", "sTER", "dSIG", "iDOT", "caNv", "vpAg", "orNT", "gIFg", "gIFx",
     "gIFt"}
)  # fmt: skip
# WebP chunks that hold the image, its alpha, its animation, or its color profile.
WEBP_IMAGE_CHUNKS = frozenset({"VP8 ", "VP8L", "VP8X", "ALPH", "ANIM", "ANMF", "ICCP"})
# AVIF items that are pictures (a coded image, a grid or overlay of them, a tone map), not metadata.
AVIF_IMAGE_ITEMS = frozenset({b"av01", b"grid", b"iovl", b"tmap"})
# Other HEIF item types a problem may name: an HEVC, JPEG, JPEG 2000, or uncompressed picture, a mask, and a URI.
AVIF_NAMED_ITEMS = frozenset({b"hvc1", b"jpeg", b"j2k1", b"unci", b"mski", b"uri "})
# The boxes an AVIF file may hold at its top level (`moov` holds an image sequence's tracks), and in its `meta` box.
AVIF_TOP_LEVEL_BOXES = frozenset({b"ftyp", b"meta", b"mdat", b"free", b"skip", b"moov"})
AVIF_META_BOXES = frozenset({b"hdlr", b"pitm", b"iloc", b"iinf", b"iprp", b"iref", b"idat", b"dinf", b"grpl"})
# The EXIF tag that points at the GPS IFD.
GPS_IFD_TAG = 0x8825
# The boxes each MP4 or QuickTime box this check walks into may hold (ISO/IEC 14496-12, and QuickTime's `wide` and
# `gmhd`), beside `meta` and `uuid`, which fail wherever they are, and what a `udta` box holds, which is read on its
# own; `b""` is the file's top level. A box no list holds is one this check does not know, since any box can carry
# text.
MP4_CHILDREN = {
    b"": frozenset({b"ftyp", b"moov", b"mdat", b"free", b"skip", b"wide"}),
    b"moov": frozenset({b"mvhd", b"trak", b"udta", b"iods", b"free", b"skip"}),
    b"trak": frozenset({b"tkhd", b"edts", b"mdia", b"tref", b"udta", b"free", b"skip"}),
    b"mdia": frozenset({b"mdhd", b"hdlr", b"minf", b"elng", b"free", b"skip"}),
    b"minf": frozenset({b"vmhd", b"smhd", b"nmhd", b"gmhd", b"hmhd", b"hdlr", b"dinf", b"stbl", b"free", b"skip"}),
    b"stbl": frozenset(
        {b"stsd", b"stts", b"ctts", b"cslg", b"stss", b"stsh", b"stsc", b"stsz", b"stz2", b"stco", b"co64", b"sdtp",
         b"sbgp", b"sgpd", b"subs", b"saiz", b"saio", b"padb"}
    ),  # fmt: skip
    b"edts": frozenset({b"elst"}),
    b"dinf": frozenset({b"dref"}),
}
# Boxes that hold nothing, to leave room: ffmpeg writes an empty `free` box. One with content holds bytes no player
# reads, such as tags an editor moved there instead of deleting them.
FILLER_BOXES = frozenset({b"free", b"skip"})
FILLED_FILLER_BOX = "a free or skip box with content"
# The tracks a published video may hold: video and sound.
MEDIA_TRACK_HANDLERS = frozenset({b"vide", b"soun"})
# The tags a video may carry: the encoding tool, as an MP4 (`\xa9too` in `udta/meta/ilst`, a `data` box of text) and a
# QuickTime file (`\xa9swr` in `udta`, the text after its length and language) name it. Its value must be ffmpeg's own
# name for itself, its libavformat version (LIBAVFORMAT_IDENT, `Lavf61.7.100`), and nothing more: another tool may
# write its own name there, or a path or a person's name after it.
MP4_ENCODER_TAGS = frozenset({b"\xa9too", b"\xa9swr"})
ENCODER_TOOL = re.compile(rb"Lavf\d+\.\d+\.\d+")
# An iTunes-style tag's `data` box: its type (1 for UTF-8 text) and its locale, before the value.
MP4_DATA_HEADER_SIZE = 8
# The iTunes, QuickTime, and 3GPP tags and user data boxes a problem may name: a title, an artist, an album, a date, a
# comment, a genre, a writer, the encoder, a location (`\xa9xyz`, `loci`), a camera's make and model, a description,
# a copyright, cover art, keywords, and the like.
MP4_NAMED_TAGS = frozenset(
    {b"\xa9nam", b"\xa9ART", b"\xa9alb", b"\xa9day", b"\xa9cmt", b"\xa9gen", b"\xa9wrt", b"\xa9too", b"\xa9swr",
     b"\xa9xyz", b"\xa9mak", b"\xa9mod", b"\xa9des", b"\xa9inf", b"\xa9fmt", b"\xa9src", b"\xa9enc", b"\xa9cpy",
     b"\xa9dir", b"\xa9prd", b"\xa9grp", b"\xa9lyr", b"aART", b"desc", b"cprt", b"covr", b"keyw", b"catg", b"titl",
     b"auth", b"dscp", b"perf", b"gnre", b"rtng", b"clsf", b"kywd", b"loci", b"albm", b"yrrc", b"name", b"hnti",
     b"Xtra"}
)  # fmt: skip
# The Info dictionary's standard keys; Office and other tools add their own (Company, SourceModified, ...).
PDF_STANDARD_INFO_KEYS = frozenset(
    {"Title", "Author", "Subject", "Keywords", "Creator", "Producer", "CreationDate", "ModDate", "Trapped"}
)
# The programs a published PDF may name as its Creator (what made the document) and its Producer (what wrote the PDF):
# the ones that made the published PDFs (Canva and iLovePDF the CV, LaTeX and xdvipdfmx the factsheet). A program may
# write more than its own name there (a print driver the document's path, a script the computer's name), so any other
# value fails until someone has looked at it and added its program here.
PDF_TOOLS = re.compile(r"Canva|iLovePDF|LaTeX with hyperref|xdvipdfmx \(\d+(?:\.\d+)*\)")
# The `ftyp` brands of an AVIF image, and of the other HEIF images (HEIC, as an iPhone saves a photo).
AVIF_BRANDS = frozenset({b"avif", b"avis"})
HEIF_BRANDS = frozenset({b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"mif2", b"msf1"})
# The first bytes of the other images, videos, and sounds a camera, a phone, or an editor saves, which no reader here
# reads: `media_kind` names them, so each fails as a kind this check cannot read rather than pass as an unknown file.
OTHER_MEDIA_SIGNATURES = (
    ((b"GIF87a", b"GIF89a"), "GIF"),
    ((b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"), "TIFF (or a camera's raw)"),
    ((b"\x00\x00\x00\x0cjP  \r\n\x87\n", b"\xff\x4f\xff\x51"), "JPEG 2000"),
    ((b"\x00\x00\x00\x0cJXL \r\n\x87\n", b"\xff\x0a"), "JPEG XL"),
    ((b"8BPS",), "Photoshop"),
    ((b"\x00\x00\x02\x00",), "cursor"),
    ((b"\x1a\x45\xdf\xa3",), "Matroska or WebM"),
    ((b"OggS",), "Ogg"),
    ((b"fLaC",), "FLAC"),
    ((b"ID3",), "MPEG audio"),
)
JPEG_EXIF_HEADER = b"Exif\x00\x00"
# A PDF annotation's subtypes but a link and a form field (ISO 32000-2, 12.5.6): each can name its author (`/T`, a
# sticky note's or a highlight's), and hold a subject and text that is no page text, in objects a page may not even
# show; a published PDF holds links only.
PDF_ANNOTATION_SUBTYPES = frozenset(
    {"Text", "FreeText", "Line", "Square", "Circle", "Polygon", "PolyLine", "Highlight", "Underline", "Squiggly",
     "StrikeOut", "Stamp", "Caret", "Ink", "Popup", "FileAttachment", "Sound", "Movie", "Screen", "PrinterMark",
     "TrapNet", "Watermark", "3D", "Redact", "Projection", "RichMedia"}
)  # fmt: skip
# A PDF name in a filter entry (`/DCTDecode`, or `[/FlateDecode /DCTDecode]`), without its slash.
PDF_NAME = re.compile(r"/([^\s/\[\]<>()]+)")
# What starts every XMP packet: its wrapper, or its root element when a writer leaves the wrapper out. Each is joined
# from parts here, so this file, which the check reads as text too, holds none of them.
XMP_MARKERS = tuple(b"<" + name for name in (b"?xpacket begin", b"x:xmpmeta", b"x:xapmeta"))
XMP_TEXT_MARKERS = tuple(marker.decode("ascii") for marker in XMP_MARKERS)
# What may follow a JPEG's end of image without holding anything: padding with zero or 0xFF fill bytes.
JPEG_FILL_BYTES = b"\x00\xff"
# An icon's header (reserved, type, count of images) and each entry of its directory (size, colors, planes, bits per
# pixel, the image's length and offset).
ICO_HEADER_SIZE = 6
ICO_ENTRY_SIZE = 16


def _exif_problems(exif_data: bytes) -> list[str]:
    """EXIF, and a GPS IFD when it holds one."""
    exif = Image.Exif()
    exif.load(exif_data)
    return ["EXIF", "a GPS IFD in its EXIF"] if GPS_IFD_TAG in exif else ["EXIF"]


def _jpeg_segments(data: bytes):
    """(marker, payload) for every marker segment, the ones between and after the scans of a progressive JPEG
    included, and last the end of the image (EOI, 0xD9) with every byte after it as its payload."""
    position = 2
    while position + 4 <= len(data):
        if data[position] != 0xFF:
            # Entropy-coded scan data: the next marker is an 0xFF that is neither stuffing (0xFF00) nor a restart.
            position = data.find(b"\xff", position + 1)
            if position == -1:
                return
            continue
        marker = data[position + 1]
        if marker == 0xFF or marker == 0x00 or 0xD0 <= marker <= 0xD7 or marker == 0x01:
            position += 2 if marker != 0xFF else 1
            continue
        if marker == 0xD9:
            yield marker, data[position + 2 :]
            return
        (length,) = struct.unpack(">H", data[position + 2 : position + 4])
        yield marker, data[position + 4 : position + 2 + length]
        position += 2 + length


def jpeg_problems(data: bytes) -> list[str]:
    if not data.startswith(b"\xff\xd8"):
        return ["not a JPEG"]
    problems = []
    for marker, payload in _jpeg_segments(data):
        if marker == 0xE0 and payload.startswith(b"JFIF\x00"):
            # A JFIF header may carry a thumbnail, which can show the picture before it was cropped.
            if len(payload) >= 14 and payload[12] * payload[13]:
                problems.append("a JFIF thumbnail")
        elif marker == 0xE0 and payload.startswith(b"JFXX\x00"):
            problems.append("a JFXX thumbnail")
        elif marker == 0xE1 and payload.startswith(JPEG_EXIF_HEADER):
            problems += _exif_problems(payload)
        elif marker == 0xE1 and payload.startswith((b"http://ns.adobe.com/xap/1.0/\x00", b"http://ns.adobe.com/xmp/")):
            problems.append("XMP")
        elif marker == 0xE2 and payload.startswith(b"ICC_PROFILE\x00"):
            continue
        elif marker == 0xE2 and payload.startswith(b"MPF\x00"):
            problems.append("multi-picture data (MPF)")
        elif marker == 0xED:
            problems.append("IPTC or Photoshop data (APP13)")
        elif marker == 0xEE and payload.startswith(b"Adobe"):
            continue
        elif 0xE0 <= marker <= 0xEF:
            problems.append(f"an APP{marker - 0xE0} segment")
        elif marker == 0xFE and not ENCODER_JPEG_COMMENT.fullmatch(payload):
            problems.append("a comment")
        elif marker == 0xD9 and payload.strip(JPEG_FILL_BYTES):
            # A viewer stops at the end of the image and shows nothing after it, but the bytes are published all the
            # same: a second JPEG with its own EXIF, or a phone's motion photo.
            problems.append("data after the end of the image")
    return problems


def _png_chunks(data: bytes):
    """(type, payload) for every whole chunk up to the end of the image (IEND), then (None, problem) when the rest of
    the file is not empty: a chunk that runs past its end, data after the end of the image (a second file appended,
    as a phone's motion photo is), or no end at all."""
    position = len(PNG_SIGNATURE)
    while position + 12 <= len(data):
        length, kind = struct.unpack(">I4s", data[position : position + 8])
        end = position + 12 + length
        if end > len(data):
            yield None, "a chunk that runs past the end of the file"
            return
        yield kind.decode("latin-1"), data[position + 8 : position + 8 + length]
        position = end
        if kind == b"IEND":
            if position < len(data):
                yield None, "data after the end of the image"
            return
    yield None, "data after the last whole chunk" if position < len(data) else "no end of the image (IEND)"


def _png_text(kind: str, payload: bytes) -> tuple[str, str | None]:
    """A PNG text chunk's keyword, and its text, decompressed (zTXt, and an iTXt whose flag says so); None for a text
    that does not decompress or decode."""
    keyword, _, rest = payload.partition(b"\x00")
    try:
        if kind == "tEXt":
            text = rest.decode("latin-1")
        elif kind == "zTXt":
            text = zlib.decompress(rest[1:]).decode("latin-1")
        else:
            # iTXt: a compression flag and method, a language tag, a translated keyword, then the UTF-8 text.
            _language, _, rest_after_language = rest[2:].partition(b"\x00")
            _translated, _, encoded = rest_after_language.partition(b"\x00")
            text = (zlib.decompress(encoded) if rest[0] else encoded).decode("utf-8")
    except (zlib.error, UnicodeDecodeError, IndexError):
        text = None
    return keyword.decode("latin-1"), text


def png_problems(data: bytes) -> list[str]:
    if not data.startswith(PNG_SIGNATURE):
        return ["not a PNG"]
    problems = []
    for kind, payload in _png_chunks(data):
        if kind is None:
            problems.append(payload)
            continue
        if kind in PNG_RENDERING_CHUNKS:
            continue
        if kind == "eXIf":
            problems += _exif_problems(payload)
        elif kind in {"tEXt", "zTXt", "iTXt"}:
            keyword, value = _png_text(kind, payload)
            if keyword == PNG_XMP_KEYWORD:
                problems.append("XMP")
            elif keyword in PNG_EXIF_KEYWORDS:
                problems.append("EXIF")
            elif keyword == ENCODER_PNG_KEYWORD and value is None:
                problems.append(f"a {kind} text chunk ({keyword}) that this check cannot read")
            elif keyword == ENCODER_PNG_KEYWORD and not PNG_ENCODERS.fullmatch(value):
                problems.append(f"a {kind} text chunk ({keyword}) that names no encoder this check knows")
            elif keyword != ENCODER_PNG_KEYWORD:
                shown = keyword if keyword in PNG_STANDARD_KEYWORDS else "custom"
                problems.append(f"a {kind} text chunk ({shown})")
        elif kind in PNG_NAMED_CHUNKS:
            problems.append(f"a {kind} chunk")
        else:
            problems.append("a chunk this check does not know")
    return problems


def webp_problems(data: bytes) -> list[str]:
    if not (data.startswith(b"RIFF") and data[8:12] == b"WEBP"):
        return ["not a WebP"]
    # The RIFF header gives the file's size: a viewer reads no further, but bytes after it are published all the same.
    riff_end = 8 + struct.unpack("<I", data[4:8])[0]
    end = min(riff_end, len(data))
    problems = []
    position = 12
    while position < end:
        if position + 8 > end:
            problems.append("data after the last whole chunk")
            break
        kind = data[position : position + 4].decode("latin-1")
        (length,) = struct.unpack("<I", data[position + 4 : position + 8])
        if position + 8 + length > end:
            problems.append("a chunk that runs past the end of the file")
            break
        payload = data[position + 8 : position + 8 + length]
        if kind == "EXIF":
            problems += _exif_problems(payload)
        elif kind == "XMP ":
            problems.append("XMP")
        elif kind not in WEBP_IMAGE_CHUNKS:
            problems.append("a chunk this check does not know")
        # Chunks are padded to an even length.
        position += 8 + length + (length % 2)
    if len(data) > riff_end:
        problems.append("data after the end of the image")
    return problems


def _boxes(data: bytes, start: int, end: int):
    """(type, payload start, payload end) for every whole ISO base media box from `start` to `end`, then
    (None, position, end) when bytes are left that make no whole box: a box that runs past `end`, or a second file
    appended (a JPEG's first bytes read as a size far past the end)."""
    position = start
    while position < end:
        if position + 8 > end:
            yield None, position, end
            return
        size, kind = struct.unpack(">I4s", data[position : position + 8])
        header = 8
        if size == 1 and position + 16 <= end:
            (size,) = struct.unpack(">Q", data[position + 8 : position + 16])
            header = 16
        elif size == 0:
            size = end - position
        if size < header or position + size > end:
            yield None, position, end
            return
        yield kind, position + header, position + size
        position += size


# What a problem says for bytes that make no whole box.
NO_WHOLE_BOX = "data after the last whole box"


def _named(kind: bytes, known: frozenset[bytes], what: str) -> str:
    """`a <kind> <what>` for a kind on the `known` list, else `a <what> this check does not know` (see
    PNG_NAMED_CHUNKS on why)."""
    if kind in known:
        return f"a {kind.decode('latin-1')} {what}"
    return f"a {what} this check does not know"


def _c_string(data: bytes, start: int, end: int) -> tuple[str, int]:
    """The NUL-terminated string at `start` (it ends at `end` at the latest), and where the next field starts."""
    terminator = data.find(b"\x00", start, end)
    terminator = end if terminator == -1 else terminator
    return data[start:terminator].decode("utf-8", errors="replace"), terminator + 1


def _avif_item_problems(data: bytes, start: int, end: int) -> list[str]:
    """What the items an `iinf` box lists hold besides pictures (ISO/IEC 14496-12, ItemInfoEntry version 2 or 3)."""
    version = data[start]
    position = start + 4 + (2 if version == 0 else 4)
    problems = []
    for kind, entry_start, entry_end in _boxes(data, position, end):
        if kind is None:
            problems.append(NO_WHOLE_BOX)
            continue
        if kind != b"infe" or entry_end - entry_start < 12 or data[entry_start] < 2:
            problems.append("an item this check cannot read")
            continue
        type_offset = entry_start + 4 + (2 if data[entry_start] == 2 else 4) + 2
        item_type = data[type_offset : type_offset + 4]
        _name, content_type_offset = _c_string(data, type_offset + 4, entry_end)
        if item_type == b"Exif":
            problems.append("EXIF")
        elif item_type == b"mime":
            content_type, _next = _c_string(data, content_type_offset, entry_end)
            problems.append("XMP" if content_type == "application/rdf+xml" else "a MIME item")
        elif item_type not in AVIF_IMAGE_ITEMS:
            problems.append(_named(item_type, AVIF_NAMED_ITEMS, "item"))
    return problems


def avif_problems(data: bytes) -> list[str]:
    if data[4:8] != b"ftyp":
        return ["not an AVIF"]
    problems = []
    for kind, start, end in _boxes(data, 0, len(data)):
        if kind is None:
            problems.append(NO_WHOLE_BOX)
        elif kind == b"uuid":
            problems.append("a uuid box")
        elif kind == b"moov":
            # An image sequence's tracks, read as a video's are.
            problems += _mp4_box_problems(data, start, end, b"moov")
        elif kind not in AVIF_TOP_LEVEL_BOXES:
            problems.append("a top-level box this check does not know")
        elif kind in FILLER_BOXES and end > start:
            problems.append(FILLED_FILLER_BOX)
        elif kind == b"meta":
            problems += _avif_meta_problems(data, start + 4, end)
    return problems


def _avif_meta_problems(data: bytes, start: int, end: int) -> list[str]:
    """What an AVIF's `meta` box holds besides its pictures' descriptions: its items' metadata (`iinf`), XMP or vendor
    data in a `uuid` box, and any box this check does not know (an `xml ` box holds XML, XMP among it)."""
    problems = []
    for child, child_start, child_end in _boxes(data, start, end):
        if child is None:
            problems.append(NO_WHOLE_BOX)
        elif child == b"iinf":
            problems += _avif_item_problems(data, child_start, child_end)
        elif child == b"uuid":
            problems.append("a uuid box")
        elif child not in AVIF_META_BOXES:
            problems.append("a box this check does not know in its metadata")
    return problems


def _is_encoder_tool_tag(data: bytes, start: int, end: int) -> bool:
    """Whether an iTunes-style encoding tool tag from `start` to `end` holds `data` boxes only, at least one, each of
    them ENCODER_TOOL and nothing more."""
    values = list(_boxes(data, start, end))
    return bool(values) and all(
        kind == b"data"
        and value_end - value_start >= MP4_DATA_HEADER_SIZE
        and ENCODER_TOOL.fullmatch(data, value_start + MP4_DATA_HEADER_SIZE, value_end) is not None
        for kind, value_start, value_end in values
    )


def _is_quicktime_encoder_tool(data: bytes, start: int, end: int) -> bool:
    """Whether a QuickTime encoding tool box from `start` to `end` holds one or more texts (each after its length and
    its language), each of them ENCODER_TOOL and nothing more, and nothing after the last."""
    position = start
    while position + 4 <= end:
        (length,) = struct.unpack(">H", data[position : position + 2])
        text_end = position + 4 + length
        if text_end > end or ENCODER_TOOL.fullmatch(data, position + 4, text_end) is None:
            return False
        position = text_end
    return position == end and end > start


def _mp4_tag_problems(data: bytes, start: int, end: int) -> list[str]:
    """What a `meta` box under `udta` holds besides the encoding tool tag."""
    problems = []
    for kind, child_start, child_end in _boxes(data, start + 4, end):
        if kind is None:
            problems.append(NO_WHOLE_BOX)
        elif kind == b"ilst":
            for tag, tag_start, tag_end in _boxes(data, child_start, child_end):
                if tag is None:
                    problems.append(NO_WHOLE_BOX)
                elif tag not in MP4_ENCODER_TAGS:
                    problems.append(_named(tag, MP4_NAMED_TAGS, "tag"))
                elif not _is_encoder_tool_tag(data, tag_start, tag_end):
                    problems.append(f"{_named(tag, MP4_NAMED_TAGS, 'tag')} that names no encoder this check knows")
        elif kind == b"keys":
            problems.append("QuickTime metadata keys")
        elif kind != b"hdlr":
            problems.append("a box this check does not know in its tags")
    return problems


def _mp4_box_problems(data: bytes, start: int, end: int, parent: bytes) -> list[str]:
    """What the boxes from `start` to `end`, which `parent` holds (`b""` for the file), hold besides frames and how to
    play them, walking into each box that holds others (MP4_CHILDREN, `udta`)."""
    problems = []
    for kind, child_start, child_end in _boxes(data, start, end):
        if kind is None:
            problems.append(NO_WHOLE_BOX)
        elif parent == b"udta" and kind == b"meta":
            problems += _mp4_tag_problems(data, child_start, child_end)
        elif parent == b"udta" and kind in MP4_ENCODER_TAGS:
            if not _is_quicktime_encoder_tool(data, child_start, child_end):
                shown = _named(kind, MP4_NAMED_TAGS, "user data box")
                problems.append(f"{shown} that names no encoder this check knows")
        elif parent == b"udta":
            # A user data box: a title, an artist, a GPS location (`\xa9xyz`), a camera's own data.
            problems.append(_named(kind, MP4_NAMED_TAGS, "user data box"))
        elif kind in {b"meta", b"uuid"}:
            # QuickTime metadata (`meta` with `keys`), or XMP and vendor data in a `uuid` box.
            problems.append(f"a {kind.decode('latin-1')} box")
        elif kind not in MP4_CHILDREN[parent]:
            problems.append(f"a {'' if parent else 'top-level '}box this check does not know")
        elif kind in FILLER_BOXES and child_end > child_start:
            problems.append(FILLED_FILLER_BOX)
        elif kind == b"trak" and _track_handler(data, child_start, child_end) not in MEDIA_TRACK_HANDLERS:
            # Timed metadata in a track of its own: a camera's GPS (GoPro's GPMF, a drone's subtitle track), an
            # iPhone's `mebx` track, subtitles, or chapter text.
            problems.append("a track that is neither video nor sound")
        elif kind == b"udta" or kind in MP4_CHILDREN:
            problems += _mp4_box_problems(data, child_start, child_end, kind)
    return problems


def _track_handler(data: bytes, start: int, end: int) -> bytes | None:
    """What kind of media a `trak` box holds: its `mdia/hdlr` box's handler type (`vide`, `soun`, `meta`, `text`, ...),
    after a full box header and a 4-byte field (QuickTime's component type); None when it has none."""
    for kind, media_start, media_end in _boxes(data, start, end):
        if kind != b"mdia":
            continue
        for child, child_start, child_end in _boxes(data, media_start, media_end):
            if child == b"hdlr" and child_end - child_start >= 12:
                return data[child_start + 8 : child_start + 12]
    return None


def mp4_problems(data: bytes) -> list[str]:
    if data[4:8] != b"ftyp":
        return ["not an MP4"]
    return _mp4_box_problems(data, 0, len(data), b"")


def ico_problems(data: bytes) -> list[str]:
    """What the PNG images in an icon hold (a BMP image in one has no metadata), and every byte that is neither its
    header, its directory, nor an image the directory lists, which no browser reads but which is published all the
    same (text or a second file appended): an icon with no images, a directory or an image that runs past the end of
    the file, and data outside them."""
    if data[:4] != b"\x00\x00\x01\x00" or len(data) < ICO_HEADER_SIZE:
        return ["not an icon"]
    (count,) = struct.unpack("<H", data[4:6])
    if count == 0:
        return ["an icon with no images"]
    directory_end = ICO_HEADER_SIZE + ICO_ENTRY_SIZE * count
    if directory_end > len(data):
        return ["a directory that runs past the end of the file"]
    problems = []
    # The header and the directory, then each image, as (start, end).
    listed = [(0, directory_end)]
    for entry in range(ICO_HEADER_SIZE, directory_end, ICO_ENTRY_SIZE):
        size, offset = struct.unpack("<II", data[entry + 8 : entry + 16])
        listed.append((offset, min(offset + size, len(data))))
        if offset + size > len(data):
            problems.append("an image that runs past the end of the file")
            continue
        image = data[offset : offset + size]
        if image.startswith(PNG_SIGNATURE):
            problems += png_problems(image)
    position = 0
    for start, end in sorted(listed):
        if start > position:
            break
        position = max(position, end)
    if position < len(data):
        problems.append("data outside the header, the directory, and the images")
    return list(dict.fromkeys(problems))


def _pdf_image_problems(document: pymupdf.Document, xref: int) -> list[str]:
    """What an image object holds besides its pixels: a JPEG (DCTDecode) keeps the segments it was made with, its
    EXIF and GPS IFD included, as Word and other editors pass a photo's file through unchanged."""
    filters = PDF_NAME.findall(document.xref_get_key(xref, "Filter")[1])
    if "JPXDecode" in filters:
        return ["a JPEG 2000 image, which this check cannot read"]
    if "DCTDecode" not in filters:
        # Pixels, compressed or not, with nothing about the photo they came from.
        return []
    data = document.xref_stream_raw(xref)
    for name in filters[: filters.index("DCTDecode")]:
        if name != "FlateDecode":
            return [f"a JPEG wrapped in {name}, which this check cannot read"]
        data = zlib.decompressobj().decompress(data)
    return [f"{problem} in an embedded JPEG" for problem in jpeg_problems(data)]


def _pdf_object_problems(document: pymupdf.Document) -> list[str]:
    """What the objects of a PDF hold besides its pages and its Info dictionary: whatever an embedded image holds,
    XMP in any stream but the catalog's (on a page, on an image, or in an object nothing uses any more), EXIF in any
    other stream (an inline image), an application's private data (PieceInfo), a page thumbnail (a picture of the page
    as it was when it was made, before a redaction say), an attached file, an annotation other than a link, a form,
    and optional content (layers)."""
    catalog = document.pdf_catalog()
    metadata_kind, metadata_reference = document.xref_get_key(catalog, "Metadata")
    catalog_xmp = int(metadata_reference.split()[0]) if metadata_kind == "xref" else None
    catalog_keys = document.xref_get_keys(catalog)
    problems = []
    if "AcroForm" in catalog_keys:
        problems.append("a form (AcroForm), whose fields hold values")
    if "OCProperties" in catalog_keys:
        # A layer can be off, and PyMuPDF's text extraction, which the PDF text checks read, skips what it holds.
        problems.append("optional content (layers), which can hide text from the text checks")
    for xref in range(1, document.xref_length()):
        keys = document.xref_get_keys(xref)
        subtype_kind, subtype = document.xref_get_key(xref, "Subtype")
        if subtype_kind == "name" and subtype[1:] == "Widget":
            problems.append("a form field, which holds a value")
        elif subtype_kind == "name" and subtype[1:] in PDF_ANNOTATION_SUBTYPES:
            problems.append("an annotation other than a link (a comment, a mark-up, a stamp), which names its author")
        if "PieceInfo" in keys:
            problems.append("an application's private data (PieceInfo)")
        if "Thumb" in keys:
            problems.append("a page thumbnail")
        if "EF" in keys or document.xref_get_key(xref, "Type") == ("name", "/EmbeddedFile"):
            problems.append("an attached file")
        if not document.xref_is_stream(xref) or xref == catalog_xmp:
            continue
        if document.xref_get_key(xref, "Subtype") == ("name", "/Image"):
            problems += _pdf_image_problems(document, xref)
            continue
        stream = document.xref_stream(xref)
        if any(marker in stream for marker in XMP_MARKERS):
            problems.append("XMP outside the catalog's")
        if JPEG_EXIF_HEADER in stream:
            problems.append("EXIF in a stream")
    return problems


def pdf_problems(data: bytes) -> list[str]:
    """An author other than SITE_AUTHOR, a creator or producer other than PDF_TOOLS, keywords, XMP, an Info key no
    standard defines, a home folder path, a phone, an address, or a private word ($SITE_PRIVATE_WORDS) in any Info
    value (the tree guard's rules), earlier revisions, and what `_pdf_object_problems` finds; each kind once.

    The title and the subject are the document's own words about itself, which a viewer shows as it shows the pages
    (a browser's tab shows the title), so they are read as page text is: here for the tree guard's rules, by
    test_published_pdfs.py with the page text, and in the copy review. Here too, since a PDF a text file holds as a
    data URI is read only here."""
    with pymupdf.open(stream=data, filetype="pdf") as document:
        metadata = document.metadata
        xmp = document.get_xml_metadata()
        info_kind, info_reference = document.xref_get_key(-1, "Info")
        info_keys = document.xref_get_keys(int(info_reference.split()[0])) if info_kind == "xref" else ()
        # An incremental save appends its changes and keeps every earlier object as it was: an author or XMP that a
        # later revision replaced is still in the file.
        revisions = document.version_count
        object_problems = _pdf_object_problems(document)
    problems = [f"an Info key {key} that no standard defines" for key in info_keys if key not in PDF_STANDARD_INFO_KEYS]
    if revisions > 1:
        problems.append("earlier revisions (an incremental save), which keep what a later one replaced")
    if metadata.get("author") not in ("", SITE_AUTHOR):
        problems.append(f"an author other than {SITE_AUTHOR}")
    problems += [
        f"a {key} other than the known PDF tools"
        for key in ("creator", "producer")
        if metadata.get(key) and not PDF_TOOLS.fullmatch(metadata[key])
    ]
    if metadata.get("keywords"):
        problems.append("keywords")
    if xmp.strip():
        problems.append("XMP")
    words = private_words()
    for key in ("title", "author", "subject", "keywords", "creator", "producer"):
        problems += [f"{what} in its {key}" for _, what in text_problems(metadata.get(key) or "", words)]
    return list(dict.fromkeys(problems + object_problems))


READERS = {
    "JPEG": jpeg_problems,
    "PNG": png_problems,
    "WebP": webp_problems,
    "AVIF": avif_problems,
    "MP4": mp4_problems,
    "icon": ico_problems,
    "PDF": pdf_problems,
}


def _iso_media_kind(data: bytes) -> str:
    """What a file in the ISO base media format (an `ftyp` box first) is, by the brands that box lists: AVIF, another
    HEIF image (an iPhone's HEIC), or a video (MP4, QuickTime, 3GP), whose boxes `mp4_problems` reads."""
    size = int.from_bytes(data[:4], "big")
    brands = {data[8:12]} | {data[offset : offset + 4] for offset in range(16, min(size, len(data)), 4)}
    if brands & AVIF_BRANDS:
        return "AVIF"
    if brands & HEIF_BRANDS:
        return "HEIF"
    return "MP4"


def media_kind(data: bytes) -> str | None:
    """What kind of image, video, sound, or document `data` is, by its first bytes, never by the file's name: a JPEG
    saved as `.jfif`, or a photo renamed `.png`, is read as what it is. None for anything else."""
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data.startswith(PNG_SIGNATURE):
        return "PNG"
    if data[4:8] == b"ftyp":
        return _iso_media_kind(data)
    if data.startswith(b"RIFF"):
        return {b"WEBP": "WebP", b"AVI ": "AVI", b"WAVE": "WAV"}.get(data[8:12], "RIFF")
    # A PDF reader looks for its header within the first kilobyte.
    if b"%PDF-" in data[:1024]:
        return "PDF"
    if data.startswith(b"\x00\x00\x01\x00"):
        return "icon"
    for signatures, kind in OTHER_MEDIA_SIGNATURES:
        if data.startswith(signatures):
            return kind
    if data.startswith(b"BM") and data[6:10] == b"\x00\x00\x00\x00":
        return "BMP"
    if len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0:
        return "MPEG audio"
    return None


def is_text(data: bytes) -> bool:
    """Whether the file is text, which the tree guard reads in full, and no media: no NUL byte, UTF-8, no media
    kind (a PDF written in ASCII alone is still a PDF)."""
    return media_kind(data) is None and decoded_text(data) is not None


def text_metadata_problems(text: str, embedded: bool = False) -> list[str]:
    """The metadata a text file holds: an XMP packet (an SVG's, or one pasted into any text), and whatever each image,
    video, sound, or PDF it holds as a data URI, base64 or percent-encoded (sitetools.privacy.data_uris), carries,
    read as that file would be (an SVG in a data URI is read as text once more, but no deeper). A data URI whose bytes
    are no media at all holds nothing a viewer shows."""
    problems = ["XMP"] if any(marker in text for marker in XMP_TEXT_MARKERS) else []
    for uri in data_uris(text):
        data = uri.data
        if data is None:
            problems.append("an embedded data URI that does not decode")
            continue
        kind = media_kind(data)
        if kind in READERS:
            found = READERS[kind](data)
        elif kind is not None:
            problems.append(f"a {kind} file in an embedded data URI, which this check cannot read")
            continue
        elif not embedded and (inner := decoded_text(data)) is not None:
            found = text_metadata_problems(inner, embedded=True)
        else:
            found = []
        problems += [f"{problem} in an embedded data URI" for problem in found]
    return list(dict.fromkeys(problems))


def metadata_problems(path: Path) -> list[str]:
    """Every kind of metadata the file carries beyond what its encoder writes about itself, read by the kind its bytes
    show (`media_kind`); none for a clean file. A text file is read for XMP and data URIs (`text_metadata_problems`).
    A media kind this check cannot read fails, and so does any other binary file: an Office document or an archive
    keeps its author too."""
    data = path.read_bytes()
    kind = media_kind(data)
    if kind in READERS:
        return READERS[kind](data)
    if kind is not None:
        return [f"a {kind} file, which this check cannot read"]
    text = decoded_text(data)
    if text is not None:
        return text_metadata_problems(text)
    return ["a binary file of a kind this check cannot read"]


def main(argv: list[str] | None = None) -> int:
    paths = [Path(argument) for argument in (sys.argv[1:] if argv is None else argv)]
    # An MP4 tag starts with "\xa9"; a console that cannot show a character gets an escape, not a crash.
    sys.stdout.reconfigure(errors="backslashreplace")
    failed = False
    for path in paths:
        problems = metadata_problems(path)
        failed = failed or bool(problems)
        if problems:
            print(f"{path}: {', '.join(problems)}")
        elif is_text(path.read_bytes()):
            print(f"{path}: text, which the tree guard reads")
        else:
            print(f"{path}: no metadata beyond the encoder")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
