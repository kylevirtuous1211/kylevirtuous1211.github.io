"""What the site's privacy guards share: the one public address, and how they find the private words.

The private words (names and other words that must never be published, such as a client's name) are never written
in this repo, which is public, nor described in it beyond the rules below. They come from
$SITE_PRIVATE_WORDS, comma-separated, which CI sets from a repository secret of the same name; CI also sets
$SITE_REQUIRE_PRIVATE_WORDS, so a missing secret fails there instead of skipping. A comma as a zh-TW input method
types it (the fullwidth comma, or the enumeration comma) separates words too (see WORD_SEPARATORS). A word holding a
line break, a tab, or a semicolon fails every guard, since it means the list was not comma-separated (see
MISFORMATTED_WORD), and the guards print how many words they search for, so a wrong count shows in the log. No guard
prints a word: CI logs are public, and GitHub masks only the whole secret, not each word in it.

A word matches case-insensitively, and however a zh-TW input method types it: the words and every text are read with
each fullwidth letter or digit (any character whose NFKC form is one ASCII character) as that character, each dash
as "-", and each Kangxi radical or compatibility ideograph as the CJK unified ideograph NFKC makes it (see
`fold_text`), so a list typed in fullwidth letters, or a file that spells a word in them, is still searched and found.
A text is read without its invisible format characters (a soft hyphen, a zero-width space), which a copy
from Word or a PDF brings along inside a word, and with each escape read as its character (see ESCAPE), so a word in a
link copied from a browser's address bar, in a JSON file that `json.dumps` wrote, or in an HTML character reference
is found too. A long word (MIN_LONG_WORD_BYTES or more in UTF-8, as folded) matches
anywhere, so a handle built on it (`<word>2025`) or a CamelCase name that holds it is found too. A word that holds a
space matches with a line break, a hyphen, an underscore, or nothing there too (WORD_GAP). A short word
matches only where it is not part of a longer run of ASCII letters and digits, so a two-letter word is found in
`xx_notes`, `/xx/`, `xx筆記`, or a regex's `\\bxx\\b`, but not inside `description`. A binary file is searched only for
a long word, and only in each encoding (UTF-8, UTF-16LE) that writes it in MIN_BINARY_WORD_BYTES or more.
tests/private-words.ts applies the same rule in the Playwright guards, and tools/tests/test_privacy.py and
tests/rules/private-words.spec.ts run both against the same cases (tests/private-word-cases.json).
"""

from __future__ import annotations

import argparse
import base64
import bisect
import dataclasses
import functools
import json
import os
import re
import sys
import unicodedata
import urllib.parse
from collections.abc import Iterable
from pathlib import Path

# The one address the site publishes.
PUBLIC_EMAIL = "kylechen.ankai@gmail.com"
PRIVATE_WORDS_ENV = "SITE_PRIVATE_WORDS"
REQUIRE_PRIVATE_WORDS_ENV = "SITE_REQUIRE_PRIVATE_WORDS"
# What separates the words: every character whose NFKC form is the comma or the enumeration comma (U+3001). A zh-TW
# input method types a comma as the fullwidth comma (U+FF0C), and lists names with the enumeration comma; to the
# person typing either it is a comma, so failing on it would only make them retype the list, and reading it as part
# of a word would merge two words into one that matches nothing. The small (U+FE50, U+FE51), halfwidth (U+FF64), and
# vertical (U+FE10, U+FE11) forms count too. A space or a slash does not separate words, by choice: a name has a space
# in it ("first last"), so a list written "a b c" or "a/b" is one word, which no error can tell from a name; the count
# every guard prints is what shows it.
WORD_SEPARATORS = ",\u3001\ufe10\ufe11\ufe50\ufe51\uff0c\uff64"
WORD_SEPARATOR = re.compile(f"[{WORD_SEPARATORS}]")
# Each word is stripped of every space and line break at its ends (what `str.isspace` reads as one), so a value that
# ends in a line break (as `echo` writes one) still parses, and so does a list typed in a zh-TW input method's
# fullwidth mode, which types the ideographic space (U+3000) after its fullwidth comma: to the person typing, it is
# the space after a comma, so failing on it would only make them retype the list.
# A word holding a line break, a tab, or a semicolon means the words were not separated by commas: the list became one
# long word that matches nothing, and every guard would pass without a sign. Unlike the commas above, no input method
# types one when the person means a comma: the list follows another format (one word per line, or `;` between words),
# so the guards fail loudly and the person fixes the list, rather than guess at it. A semicolon is every character
# whose NFKC form is `;`: the fullwidth U+FF1B, the small U+FE54, the vertical U+FE14, and the Greek question mark
# U+037E, which looks like one. An invisible character (a byte order mark, a zero-width space) or a space other than
# the plain one does the same to the word it is in. Unicode categories: control, format, and the line, paragraph, and
# space separators (the plain space is allowed).
SEMICOLONS = ";\u037e\ufe14\ufe54\uff1b"
MISFORMATTED_CATEGORIES = frozenset({"Cc", "Cf", "Zl", "Zp", "Zs"})
MISFORMATTED_WORD = (
    "a line break, a tab, a semicolon, or another invisible character or space; separate the words with commas only"
)
# A word that starts or ends with a quote or a bracket means the list was written in another format: CSV with quoted
# fields ('"a", "b"'), a JSON array ('["a","b"]'), a Python list ("['a', 'b']"), or names in zh-TW corner brackets
# ("「a」、b"). Commas still split it into the right number of words, so the printed count looks right, but each word
# keeps its quotes and matches nothing. So the guards fail on it, as on a semicolon. A quote or a bracket is every
# character of Unicode's open, close, initial-quote, and final-quote punctuation (brackets, parentheses, curly and
# corner quotes, guillemets, in every width), and every one whose NFKC form is the straight double or single quote or
# the backtick. Inside a word one is fine ("o'brien").
QUOTE_AND_BRACKET_CATEGORIES = frozenset({"Ps", "Pe", "Pi", "Pf"})
QUOTED_WORD = "starts or ends with a quote or a bracket; list the bare words, separated by commas only"
# A word that starts or ends with a full stop means the list was written as a sentence ("a、b、c。" as a zh-TW
# sentence ends, or "a, b." in English): commas split it into the right number of words, so the printed count looks
# right, but the word keeps its full stop and matches only where a text has one after it. So the guards fail on it,
# as on a quote, and the person drops it. A full stop is every character whose NFKC form is "." or the ideographic
# full stop (U+3002): the fullwidth U+FF0E, the small U+FE52, the one dot leader U+2024, the halfwidth U+FF61, and
# the vertical U+FE12. Inside a word one is fine ("v1.2").
FULL_STOPS = frozenset({".", "\N{IDEOGRAPHIC FULL STOP}"})
FULL_STOP_WORD = "starts or ends with a full stop; list the bare words, separated by commas only"
# A word shorter than this in UTF-8 bytes turns up by chance: a two-letter word is inside ordinary words in most of
# this repo's text files, and in random bytes hundreds of times in its images. So a short word matches only where it
# stands alone, and binary files are not searched for it. Bytes, not characters: a two-character Chinese word is six
# bytes in UTF-8. No private word this long turned up by chance as a substring in any published file's text, in
# dist/, or in the PDFs' text.
MIN_LONG_WORD_BYTES = 4
# Random bytes spell short runs by chance, and compressed images and videos are random bytes. The published binary
# files (29 MB in 169 files, tracked and built) spell 14% of all four-letter strings and 0.23% of five-letter ones,
# case ignored, but 0.005% of six-letter ones; read as UTF-16LE they spell no four-letter string at all (its eight
# bytes are half zeros), yet 2.6% of two-character Chinese words (four arbitrary bytes). So a binary file is searched
# for a long word only in each encoding that writes it in this many bytes or more: a four- or five-letter word only as
# UTF-16LE (how Windows writes a photo's EXIF title and comment), a two-character Chinese word only as UTF-8.
MIN_BINARY_WORD_BYTES = 6
# A lockfile's integrity hash (`sha512-<base64>`) and a base64 data: URI are random text too: `+` and `/` cut them
# into short runs, any of which can spell a short word. Each is blanked out before a text is searched (the payload of a
# data URI is read on its own first; see `data_uris`).
INTEGRITY_HASH = re.compile(r"\bsha(?:1|256|384|512)-[A-Za-z0-9+/]+=*", re.IGNORECASE)
# A data URI (RFC 2397): `data:`, an optional media type and parameters (`;charset=utf-8`, or a bare `;utf8` as
# stylesheets write it), then `;base64,` and base64, or `,` and the payload as URL text, percent escapes and all. A
# stylesheet, a page, or an SVG can hold a whole file this way. Letters are listed in both cases rather than matched
# case-insensitively, and `data` must not end a longer word, so tests/private-words.ts finds exactly the same.
DATA_URI_HEADER = (
    r"(?<![A-Za-z0-9_])[Dd][Aa][Tt][Aa]:(?:[A-Za-z0-9_.+-]+/[A-Za-z0-9_.+-]+)?"
    r"(?:;(?![Bb][Aa][Ss][Ee]64,)[A-Za-z0-9_.+-]+(?:=[A-Za-z0-9_.+-]+)?)*"
)
# A percent-encoded payload runs up to what ends the URI where it is written. Right after a double or a single quote
# (a CSS `url("...")`, a quoted HTML attribute, a JavaScript string) it runs to the matching quote, since spaces,
# the other quote, and parentheses are allowed inside, and SVG encoders keep them: Bootstrap's and the CSS SVG
# encoders' form keeps spaces and `'`, Vite's writes `%20` but keeps `'`, and encodeURIComponent keeps `'`, `(`, and
# `)`. Right after an unquoted CSS `url(` it runs to the `)`. Anywhere else it runs up to a space, a quote, a
# parenthesis, an angle bracket, or a backslash. Each also ends at a backslash, which escapes the quote that ends a
# JSON string (`\"`). A payload with a line break in it, as an HTML attribute may hold, is read on across it.
PERCENT_PAYLOADS = ("double_quoted", "single_quoted", "in_url", "percent")
DATA_URI = re.compile(
    rf"(?<=\"){DATA_URI_HEADER},(?P<double_quoted>[^\"\\]*)"
    rf"|(?<='){DATA_URI_HEADER},(?P<single_quoted>[^'\\]*)"
    rf"|(?<=[Uu][Rr][Ll]\(){DATA_URI_HEADER},(?P<in_url>[^)\\]*)"
    rf"|{DATA_URI_HEADER}(?:;[Bb][Aa][Ss][Ee]64,(?P<base64>[A-Za-z0-9+/]*=*)"
    r"|,(?P<percent>[^\t\n\x0b\x0c\r \"'`()<>\\]*))"
)
# The build's content hashes are random text as well. Astro names each file it writes `_astro/<name>.<hash>.<ext>`
# (`<hash>_<hash>` for a resized image), in base64url, so `-` and `_` cut a hash into short runs too
# (`renders.C-Ul-xVu_13jBds.webp`), and every rebuild that changes a file rolls new ones. Only the hash is blanked:
# `<name>` is the source file's own name, which is searched like any text.
BUILD_FILE_HASH = re.compile(
    r"(?P<prefix>_astro/[^\s\"'`()<>,?#/\\]*?\.)(?P<hash>[A-Za-z0-9_-]{8,})(?=\.[A-Za-z0-9]+(?![A-Za-z0-9_.-]))"
)
# Where a short word may start and end: not inside a longer run of ASCII letters and digits. A letter right after
# a backslash belongs to an escape (`\n`, `\t`, or a regex's `\b`), so a word may start just after one.
WORD_START = r"(?:(?<![A-Za-z0-9])|(?<=\\[A-Za-z]))"
WORD_END = r"(?![A-Za-z0-9])"
# A word of two or more words, as a name is ("first last"), is written in a file in more ways than with its one
# space: a YAML folded scalar or a wrapped paragraph breaks the line there, a wrapped comment starts the next line
# with its leader (`#`, `//`, ` * ` in a block comment, `<!--`), a file name or an identifier joins the words with a
# hyphen or an underscore, a form encodes the space as a plus, and CamelCase or a handle joins them with nothing. So
# each run of spaces in a listed word matches any of these. Whitespace is what `str.isspace` reads as a space (Python's
# `\s`), as the Unicode table's `spaces` lists it for tests/private-words.ts.
WORD_GAP = r"(?:\s*(?:\r\n|\r|\n)\s*(?:#|//|\*|<!--)\s*|\s+|[-_+]|)"
WORD_SPACES = re.compile(" +")
# A text may write a character as an escape, and the word rule reads each escape as its character: a URL's percent
# escapes of its UTF-8 bytes (`%E6%B0%B4`, as Chrome's address bar copies a link with Chinese text in it, or `%2D` for
# a hyphen), a JSON or JavaScript string's `\u` and four hex digits (as `json.dumps` writes every non-ASCII
# character, a pair of them for one outside the BMP), and an HTML numeric character reference (`&#27700;`, `&#x6c34;`).
# An escape of a line break stays as written, so a text keeps its lines, and so does one that decodes to nothing valid
# (a byte that is not UTF-8, a lone surrogate, a number that is no code point).
ESCAPE = re.compile(
    r"(?P<percent>(?:%[0-9A-Fa-f]{2})+)"
    r"|(?P<pair>\\u[dD][89abAB][0-9A-Fa-f]{2}\\u[dD][c-fC-F][0-9A-Fa-f]{2})"
    r"|(?P<unit>\\u[0-9A-Fa-f]{4})"
    r"|(?P<reference>&#(?:[0-9]{1,7}|[xX][0-9A-Fa-f]{1,6});)"
)
LINE_BREAKS = frozenset({"\n", "\r"})
# A UTF-8 sequence's length by its first byte; a byte not listed here starts none.
UTF8_SEQUENCE_LENGTHS = {
    **dict.fromkeys(range(0x00, 0x80), 1),
    **dict.fromkeys(range(0xC2, 0xE0), 2),
    **dict.fromkeys(range(0xE0, 0xF0), 3),
    **dict.fromkeys(range(0xF0, 0xF5), 4),
}
# The dashes people and editors write besides "-": the hyphen, the non-breaking hyphen, the figure dash, the en dash,
# the em dash, the horizontal bar (U+2010 to U+2015), and the minus sign (U+2212). An editor's autocorrect turns a
# typed "-" into one, between a phone number's digit groups or in a hyphenated name.
DASHES = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"
# Characters that look like a Chinese character but are another code point, which NFKC makes the CJK unified
# ideograph they stand for: the Kangxi radicals (U+2F00 to U+2FD5) and the CJK radicals that have a decomposition, the
# CJK compatibility ideographs (U+F900 to U+FAFF, U+2F800 to U+2FA1F), which converters from older national
# encodings write for some characters, and the circled, squared, and annotation ideographs. A word or a name typed or
# converted with one renders as the word, so the fold reads each as that ideograph.
UNIFIED_IDEOGRAPH_NAME = "CJK UNIFIED IDEOGRAPH-"
# What the Unicode data decides for both copies of the rules (the fold, and the characters a word may not hold),
# written from Python's Unicode data for tests/fold-text.ts and tests/private-words.ts to read. Node has its own
# Unicode data, often a newer version than Python's (Node 24 has 17.0, Python 3.12 has 15.0, and NFKC folds 37 more
# characters to ASCII in 17.0), so a TypeScript copy that asked Node would read some texts differently.
# tools/tests/test_privacy.py fails when this file is not what `unicode_table_json` writes, as after a Python upgrade.
UNICODE_TABLE = Path(__file__).resolve().parents[2] / "tests" / "unicode-table.json"
WRITE_UNICODE_TABLE = "uv run --directory tools python -m sitetools.privacy --write-unicode-table"


def _is_unified_ideograph(character: str) -> bool:
    """Whether `character` is a CJK unified ideograph, which Python's Unicode data names `CJK UNIFIED IDEOGRAPH-<code
    point>`, in every block of them."""
    return unicodedata.name(character, "").startswith(UNIFIED_IDEOGRAPH_NAME)


def _folded_character(character: str) -> str | None:
    """What `fold_text` reads `character` as ("" when it drops it), or None when it reads it as itself."""
    if unicodedata.category(character) == "Cf":
        return ""
    folded = unicodedata.normalize("NFKC", character)
    if len(folded) != 1:
        return None
    if folded in DASHES:
        return "-"
    if folded.isascii() or (folded != character and _is_unified_ideograph(folded)):
        return folded
    return None


@functools.cache
def _text_folds() -> tuple[dict[str, str], re.Pattern[str]]:
    """What `fold_text` replaces, and a pattern that finds it. Every code point is read once, on first use."""
    folds = {}
    for code_point in range(0x80, sys.maxunicode + 1):
        replacement = _folded_character(chr(code_point))
        if replacement is not None:
            folds[chr(code_point)] = replacement
    return folds, re.compile("[" + "".join(re.escape(character) for character in folds) + "]")


@dataclasses.dataclass(frozen=True)
class FoldedText:
    """A text as `fold_text` reads it, and where in the original text each of its characters came from."""

    text: str
    # For each character the fold dropped, in order, the offset in `text` (the folded one) where it would have been.
    drops: tuple[int, ...] = ()

    def source_offset(self, offset: int) -> int:
        """Where in the original text the folded text's character at `offset` came from."""
        return offset + bisect.bisect_right(self.drops, offset)

    def source_span(self, start: int, end: int) -> tuple[int, int]:
        """The span in the original text of the folded text's non-empty span `[start, end)`: from its first
        character's origin to just after its last one's, so a dropped character inside it is inside, and one before
        or after it is not."""
        return self.source_offset(start), self.source_offset(end - 1) + 1


def folded_text(text: str) -> FoldedText:
    """`text` as the privacy rules read it (the private words here, the phone numbers in sitetools.assets), with
    where each character came from, so a span found in it can be shown, masked, or redacted in `text`.

    A zh-TW input method in its fullwidth mode types fullwidth letters, digits, parentheses, and plus signs, and the
    ideographic space, and an editor's autocorrect turns a "-" into an en dash: each character whose NFKC form is one
    ASCII character becomes that character, and each whose NFKC form is one of DASHES becomes "-". So a word or a
    number typed either way is found as it is typed in ASCII. Each character whose NFKC form is another one, a CJK
    unified ideograph, becomes that ideograph (UNIFIED_IDEOGRAPH_NAME: a Kangxi radical, a compatibility ideograph),
    so a Chinese word written with one is found too. A copy from Word or a PDF brings along invisible format
    characters (Unicode category Cf: a soft hyphen, a zero-width space, a byte order mark), which split a word or a
    number without showing: each is dropped. tests/fold-text.ts folds a text the same way, from the table this module
    writes (UNICODE_TABLE)."""
    if text.isascii():
        return FoldedText(text)
    folds, foldable = _text_folds()
    drops: list[int] = []

    def replace(match: re.Match[str]) -> str:
        replacement = folds[match[0]]
        if not replacement:
            drops.append(match.start() - len(drops))
        return replacement

    return FoldedText(foldable.sub(replace, text), tuple(drops))


def fold_text(text: str) -> str:
    """`text` as the privacy rules read it (see `folded_text`)."""
    return folded_text(text).text


@dataclasses.dataclass(frozen=True)
class DecodedText:
    """A text as `decoded_text` reads it, and where in the original text each of its characters came from."""

    text: str
    # For each character an escape wrote, in order: its offset in `text`, how long its escape is in the original text,
    # and how many more characters the original text holds than `text` up to the end of that escape.
    escape_offsets: tuple[int, ...] = ()
    escape_lengths: tuple[int, ...] = ()
    extra_lengths: tuple[int, ...] = ()

    def source_offset(self, offset: int) -> int:
        """Where in the original text the character at `offset` starts."""
        escapes_before = bisect.bisect_left(self.escape_offsets, offset)
        return offset + (self.extra_lengths[escapes_before - 1] if escapes_before else 0)

    def source_span(self, start: int, end: int) -> tuple[int, int]:
        """The span in the original text of the non-empty span `[start, end)`, every escape in it whole."""
        last = end - 1
        escape = bisect.bisect_left(self.escape_offsets, last)
        is_escape = escape < len(self.escape_offsets) and self.escape_offsets[escape] == last
        return self.source_offset(start), self.source_offset(last) + (self.escape_lengths[escape] if is_escape else 1)


def _decoded_percent_escapes(escapes: str) -> list[tuple[str, int]]:
    """(character, length in `escapes`) for a run of percent escapes, read as UTF-8: each sequence of valid UTF-8 is
    its character, and each escape of any other byte stays as written, one character for one."""
    data = bytes.fromhex(escapes.replace("%", ""))
    pieces: list[tuple[str, int]] = []
    index = 0
    while index < len(data):
        length = UTF8_SEQUENCE_LENGTHS.get(data[index], 0)
        try:
            character = data[index : index + length].decode("utf-8") if length else ""
        except UnicodeDecodeError:
            character = ""
        if len(character) == 1 and character not in LINE_BREAKS:
            pieces.append((character, 3 * length))
            index += length
            continue
        pieces += [(written, 1) for written in escapes[3 * index : 3 * index + 3]]
        index += 1
    return pieces


def _decoded_escape(escape: re.Match[str]) -> list[tuple[str, int]]:
    """(character, length in the escape) for an ESCAPE match: its character, or each of its characters as written."""
    if escape["percent"]:
        return _decoded_percent_escapes(escape[0])
    if escape["pair"]:
        high, low = int(escape[0][2:6], 16), int(escape[0][8:12], 16)
        code_point = 0x10000 + ((high - 0xD800) << 10) + (low - 0xDC00)
    elif escape["unit"]:
        code_point = int(escape[0][2:], 16)
    else:
        number = escape[0][2:-1]
        code_point = int(number[1:], 16) if number[0] in "xX" else int(number)
    is_character = 0 < code_point <= sys.maxunicode and not 0xD800 <= code_point <= 0xDFFF
    if is_character and chr(code_point) not in LINE_BREAKS:
        return [(chr(code_point), len(escape[0]))]
    return [(written, 1) for written in escape[0]]


def decoded_text(text: str) -> DecodedText:
    """`text` with each escape (ESCAPE) read as its character, and where each character came from."""
    if "%" not in text and "\\u" not in text and "&#" not in text:
        return DecodedText(text)
    parts: list[str] = []
    offsets: list[int] = []
    lengths: list[int] = []
    extras: list[int] = []
    position = decoded_length = extra = 0
    for escape in ESCAPE.finditer(text):
        parts.append(text[position : escape.start()])
        decoded_length += escape.start() - position
        for character, length in _decoded_escape(escape):
            if length > 1:
                extra += length - 1
                offsets.append(decoded_length)
                lengths.append(length)
                extras.append(extra)
            parts.append(character)
            decoded_length += 1
        position = escape.end()
    parts.append(text[position:])
    return DecodedText("".join(parts), tuple(offsets), tuple(lengths), tuple(extras))


def _is_misformatted(character: str) -> bool:
    """Whether a word may not hold `character` (see MISFORMATTED_WORD)."""
    if character == " ":
        return False
    return character in SEMICOLONS or unicodedata.category(character) in MISFORMATTED_CATEGORIES


def _is_quote_or_bracket(character: str) -> bool:
    """Whether a word may not start or end with `character` (see QUOTED_WORD)."""
    if unicodedata.category(character) in QUOTE_AND_BRACKET_CATEGORIES:
        return True
    return unicodedata.normalize("NFKC", character) in ('"', "'", "`")


def _is_full_stop(character: str) -> bool:
    """Whether a word may not start or end with `character` (see FULL_STOP_WORD)."""
    return unicodedata.normalize("NFKC", character) in FULL_STOPS


def parse_private_words(value: str) -> list[str]:
    """The words in a $SITE_PRIVATE_WORDS value: separated by commas (WORD_SEPARATORS), without the spaces and line
    breaks around each (any that `str.isspace` reads as one, the ideographic space included), and without empty
    entries, each as `fold_text` reads it (a word typed in a zh-TW input method's fullwidth letters is the word in
    ASCII letters). Raise ValueError, naming the word by its place, never by its spelling, when a word holds what
    MISFORMATTED_WORD describes, before it is folded (the ideographic and the no-break space fold to a plain one), or
    when it starts or ends with a quote or a bracket (QUOTED_WORD) or a full stop (FULL_STOP_WORD)."""
    words = [word.strip() for word in WORD_SEPARATOR.split(value)]
    words = [word for word in words if word]
    for index, word in enumerate(words):
        if any(_is_misformatted(character) for character in word):
            raise ValueError(f"${PRIVATE_WORDS_ENV}: {word_label(index, words)} holds {MISFORMATTED_WORD}")
        if _is_quote_or_bracket(word[0]) or _is_quote_or_bracket(word[-1]):
            raise ValueError(f"${PRIVATE_WORDS_ENV}: {word_label(index, words)} {QUOTED_WORD}")
        if _is_full_stop(word[0]) or _is_full_stop(word[-1]):
            raise ValueError(f"${PRIVATE_WORDS_ENV}: {word_label(index, words)} {FULL_STOP_WORD}")
    return [fold_text(word) for word in words]


def private_words() -> list[str]:
    """The words in $SITE_PRIVATE_WORDS (see `parse_private_words`)."""
    return parse_private_words(os.environ.get(PRIVATE_WORDS_ENV, ""))


def private_words_required() -> bool:
    """Whether a missing $SITE_PRIVATE_WORDS is an error (CI) rather than a reason to skip (a local run)."""
    return bool(os.environ.get(REQUIRE_PRIVATE_WORDS_ENV))


def word_label(index: int, words: list[str]) -> str:
    """How a guard names the word at `index`: by its place in the list, never by its spelling."""
    return f"private word {index + 1} of {len(words)}"


# A guard's output lands in public CI logs, which outlive a fix to the file, so it never prints a whole phone
# number or address either; the file and line are enough to find it.
def masked_phone(phone: str) -> str:
    """A phone number by its last two digits, in ASCII (a fullwidth digit is a digit too, as `fold_text` reads it)."""
    digits = [character for character in fold_text(phone) if character in "0123456789"]
    return "ending in " + "".join(digits[-2:])


def masked_address(address: str) -> str:
    """An address by its top-level domain: the rest can name a person, or a private domain such as a client's."""
    return "***@***." + address.rpartition(".")[2]


def is_long_word(word: str) -> bool:
    """Whether `word` matches anywhere, and may be searched for in binary files (see MIN_LONG_WORD_BYTES)."""
    return len(word.encode("utf-8")) >= MIN_LONG_WORD_BYTES


def private_word_pattern(word: str) -> re.Pattern[str]:
    """`word`, case-insensitively, each run of spaces in it as WORD_GAP: anywhere if it is long, else where it is not
    part of a longer run of ASCII letters and digits."""
    spelled = WORD_GAP.join(re.escape(part) for part in WORD_SPACES.split(word))
    if is_long_word(word):
        return re.compile(spelled, re.IGNORECASE)
    return re.compile(WORD_START + spelled + WORD_END, re.IGNORECASE)


def blank_random_text(text: str) -> str:
    """`text` with every integrity hash, base64 data: URI, and build file hash (INTEGRITY_HASH, DATA_URI,
    BUILD_FILE_HASH) blanked to spaces of the same length, so every offset still points into `text`."""
    text = INTEGRITY_HASH.sub(lambda match: " " * len(match[0]), text)
    text = DATA_URI.sub(lambda match: match[0] if match["base64"] is None else " " * len(match[0]), text)
    return BUILD_FILE_HASH.sub(lambda match: match["prefix"] + " " * len(match["hash"]), text)


@dataclasses.dataclass(frozen=True)
class DataUri:
    """A data URI in a text, and its payload decoded: None when it does not decode."""

    start: int
    end: int
    data: bytes | None


def _decoded_data_uri_payload(match: re.Match[str]) -> bytes | None:
    """A DATA_URI match's payload as bytes: base64 decoded (a writer may leave its padding out, so the padding is
    ignored and put back), or each percent escape as its byte and the rest as UTF-8, as a URL is read."""
    if match["base64"] is None:
        return urllib.parse.unquote_to_bytes(next(match[name] for name in PERCENT_PAYLOADS if match[name] is not None))
    digits = match["base64"].rstrip("=")
    if len(digits) % 4 == 1:
        return None
    return base64.b64decode(digits + "=" * (-len(digits) % 4))


def data_uris(text: str) -> list[DataUri]:
    """Every data URI in `text` (DATA_URI), its payload decoded, for the guards to read what it holds: a base64 payload
    is blanked as random text before the private words are searched, and a percent-encoded one hides what it holds
    from patterns that read the text as written. tests/private-words.ts (dataUris) decodes them the same way."""
    return [DataUri(match.start(), match.end(), _decoded_data_uri_payload(match)) for match in DATA_URI.finditer(text)]


@dataclasses.dataclass(frozen=True)
class SearchableText:
    """A text as the word rule searches it: its escapes decoded (`decoded_text`), folded (`folded_text`), and its
    random text blanked (`blank_random_text`), with where each character came from in the text."""

    decoded: DecodedText
    folded: FoldedText
    text: str

    def source_offset(self, offset: int) -> int:
        return self.decoded.source_offset(self.folded.source_offset(offset))

    def source_span(self, start: int, end: int) -> tuple[int, int]:
        return self.decoded.source_span(*self.folded.source_span(start, end))


def _searchable(text: str) -> SearchableText:
    """`text` as the word rule searches it (see `SearchableText`)."""
    decoded = decoded_text(text)
    folded = folded_text(decoded.text)
    return SearchableText(decoded, folded, blank_random_text(folded.text))


def private_word_offsets(text: str, words: list[str]) -> list[tuple[int, str]]:
    """(offset, label) for every place in `text` that holds one of `words`, in the order of `words`."""
    searchable = _searchable(text)
    return [
        (searchable.source_offset(match.start()), word_label(index, words))
        for index, word in enumerate(words)
        for match in private_word_pattern(word).finditer(searchable.text)
    ]


def private_words_in(text: str, words: list[str]) -> list[str]:
    """The label of each word in `words` that `text` holds (see `word_label`)."""
    return list(dict.fromkeys(label for _, label in private_word_offsets(text, words)))


def masked_private_words(text: str, words: list[str]) -> str:
    """`text` with every place that holds one of `words` starred out as `***`, so that a guard can print a file name
    or a location that holds one. Only where the rule finds a word: a short word inside a longer run, or in a build
    file hash, is no word, and starring it there would point at it."""
    searchable = _searchable(text)
    spans = sorted(
        searchable.source_span(*match.span())
        for word in words
        for match in private_word_pattern(word).finditer(searchable.text)
    )
    shown = []
    position = 0
    for start, end in spans:
        if start < position:
            # It overlaps the word starred out before it (one word inside another): star out the rest of it too.
            position = max(position, end)
            continue
        shown += [text[position:start], "***"]
        position = end
    return "".join(shown) + text[position:]


def private_word_byte_pattern(word: str) -> re.Pattern[str] | None:
    """`word` as a binary file would hold it, in each encoding that writes it in MIN_BINARY_WORD_BYTES or more: UTF-8,
    or UTF-16LE (how Windows writes a photo's EXIF title and comment), each read as Latin-1 so that one character
    stands for one byte. None for a short word, or for a word that no encoding writes in that many bytes."""
    if not is_long_word(word):
        return None
    forms = [form for form in (word.encode("utf-8"), word.encode("utf-16-le")) if len(form) >= MIN_BINARY_WORD_BYTES]
    if not forms:
        return None
    return re.compile("|".join(re.escape(form.decode("latin-1")) for form in forms), re.IGNORECASE)


def private_words_in_bytes(data: bytes, words: list[str]) -> list[str]:
    """The label of each word that a binary file's bytes hold (see `private_word_byte_pattern`)."""
    as_latin1 = data.decode("latin-1")
    labels = []
    for index, word in enumerate(words):
        pattern = private_word_byte_pattern(word)
        if pattern and pattern.search(as_latin1):
            labels.append(word_label(index, words))
    return labels


def _code_point_ranges(code_points: Iterable[int]) -> list[str]:
    """Sorted code points as the table writes them: `U+FF10`, or `U+FF10..U+FF19` for a run of consecutive ones."""
    ranges: list[list[int]] = []
    for code_point in sorted(code_points):
        if ranges and code_point == ranges[-1][1] + 1:
            ranges[-1][1] = code_point
            continue
        ranges.append([code_point, code_point])
    return [f"U+{first:04X}" if first == last else f"U+{first:04X}..U+{last:04X}" for first, last in ranges]


def unicode_table() -> dict:
    """What UNICODE_TABLE holds: the Unicode version, each replacement `fold_text` makes with the code points it makes
    it for, the characters a listed word may not hold (`_is_misformatted`), those it may not start or end with
    (`_is_quote_or_bracket`, `_is_full_stop`), and those stripped from its ends (`str.isspace`)."""
    folds, _ = _text_folds()
    code_points_by_replacement: dict[str, list[int]] = {}
    for character, replacement in folds.items():
        code_points_by_replacement.setdefault(replacement, []).append(ord(character))
    misformatted = (code_point for code_point in range(sys.maxunicode + 1) if _is_misformatted(chr(code_point)))
    quotes_and_brackets = (
        code_point for code_point in range(sys.maxunicode + 1) if _is_quote_or_bracket(chr(code_point))
    )
    full_stops = (code_point for code_point in range(sys.maxunicode + 1) if _is_full_stop(chr(code_point)))
    spaces = (code_point for code_point in range(sys.maxunicode + 1) if chr(code_point).isspace())
    return {
        "about": (
            "What the Unicode data decides for the privacy rules, written from Python's by `"
            + WRITE_UNICODE_TABLE
            + "` (tools/sitetools/privacy.py) and never by hand, so tests/fold-text.ts and tests/private-words.ts read"
            " a text and a word list exactly as the Python copy does, whatever Unicode version Node has. `folds` maps"
            " each replacement to the code points the fold reads as it; `misformatted` lists what a listed word may"
            " not hold, `quotes_and_brackets` and `full_stops` what it may not start or end with, and `spaces` what"
            " is stripped from its ends. Ranges are inclusive."
        ),
        "unicode": unicodedata.unidata_version,
        "folds": {
            replacement: _code_point_ranges(code_points)
            for replacement, code_points in sorted(code_points_by_replacement.items())
        },
        "misformatted": _code_point_ranges(misformatted),
        "quotes_and_brackets": _code_point_ranges(quotes_and_brackets),
        "full_stops": _code_point_ranges(full_stops),
        "spaces": _code_point_ranges(spaces),
    }


def unicode_table_json() -> str:
    """UNICODE_TABLE's text: one line for each list, so a change shows as a line in a diff."""
    table = unicode_table()
    folds = ",\n".join(
        f"    {json.dumps(replacement)}: {json.dumps(ranges)}" for replacement, ranges in table["folds"].items()
    )
    return (
        "{\n"
        f'  "about": {json.dumps(table["about"])},\n'
        f'  "unicode": {json.dumps(table["unicode"])},\n'
        f'  "folds": {{\n{folds}\n  }},\n'
        f'  "misformatted": {json.dumps(table["misformatted"])},\n'
        f'  "quotes_and_brackets": {json.dumps(table["quotes_and_brackets"])},\n'
        f'  "full_stops": {json.dumps(table["full_stops"])},\n'
        f'  "spaces": {json.dumps(table["spaces"])}\n'
        "}\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the Unicode table that the TypeScript copy of the rules reads.")
    parser.add_argument("--write-unicode-table", action="store_true", help=f"write {UNICODE_TABLE.name}")
    arguments = parser.parse_args(argv)
    if not arguments.write_unicode_table:
        parser.print_usage()
        return 2
    UNICODE_TABLE.write_text(unicode_table_json(), encoding="utf-8", newline="\n")
    print(f"wrote {UNICODE_TABLE} (Unicode {unicodedata.unidata_version})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
