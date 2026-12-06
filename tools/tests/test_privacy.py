"""The private-word rule that every privacy guard shares (sitetools.privacy), with made-up stand-ins for the words:
the private ones are never written in this repo.

The cases live in tests/private-word-cases.json, which tests/rules/private-words.spec.ts runs against the Playwright
guards' copy of the rule (tests/private-words.ts), so the two languages cannot drift apart.
"""

import json
import sys
import unicodedata
from pathlib import Path

import pytest

from sitetools.privacy import (
    FULL_STOP_WORD,
    FULL_STOPS,
    MIN_BINARY_WORD_BYTES,
    MIN_LONG_WORD_BYTES,
    MISFORMATTED_WORD,
    PRIVATE_WORDS_ENV,
    QUOTED_WORD,
    SEMICOLONS,
    UNICODE_TABLE,
    WORD_SEPARATORS,
    WRITE_UNICODE_TABLE,
    data_uris,
    decoded_text,
    fold_text,
    masked_private_words,
    parse_private_words,
    private_word_offsets,
    private_words_in,
    private_words_in_bytes,
    unicode_table_json,
)

CASES = json.loads((Path(__file__).resolve().parents[2] / "tests" / "private-word-cases.json").read_text("utf-8"))
WORDS = CASES["words"]
ENCODINGS = {"latin1": "latin-1", "utf8": "utf-8", "utf16le": "utf-16-le"}


def labels(word_numbers: list[int]) -> list[str]:
    return [f"private word {number} of {len(WORDS)}" for number in word_numbers]


@pytest.mark.parametrize("case", CASES["text"], ids=lambda case: case["why"])
def test_a_text_holds_the_private_words_its_case_lists(case):
    assert private_words_in(case["text"], WORDS) == labels(case["found"])


@pytest.mark.parametrize("case", CASES["bytes"], ids=lambda case: case["why"])
def test_a_binary_file_holds_the_private_words_its_case_lists(case):
    data = b"".join(text.encode(ENCODINGS[encoding]) for encoding, text in case["parts"])
    assert private_words_in_bytes(data, WORDS) == labels(case["found"])


@pytest.mark.parametrize("case", CASES["masked"], ids=lambda case: case["why"])
def test_a_guard_prints_a_name_with_every_private_word_starred_out(case):
    assert masked_private_words(case["text"], WORDS) == case["masked"]


@pytest.mark.parametrize("case", CASES["lists"], ids=lambda case: case["why"])
def test_a_word_list_gives_its_words_or_fails_naming_the_word_by_its_place(case):
    if "words" in case:
        assert parse_private_words(case["value"]) == case["words"]
        return
    with pytest.raises(ValueError) as raised:
        parse_private_words(case["value"])
    problem = f"holds {MISFORMATTED_WORD}"
    if case.get("quoted"):
        problem = QUOTED_WORD
    if case.get("full_stop"):
        problem = FULL_STOP_WORD
    assert str(raised.value) == f"${PRIVATE_WORDS_ENV}: {case['error']} {problem}"


@pytest.mark.parametrize("case", CASES["data_uris"], ids=lambda case: case["why"])
def test_a_data_uri_payload_decodes_as_its_case_lists(case):
    payloads = [None if uri.data is None else uri.data.decode("latin-1") for uri in data_uris(case["text"])]
    assert payloads == case["payloads"]


def test_a_word_in_escapes_is_found_at_its_first_escape_and_no_escape_adds_a_line():
    """The tree guard prints the line of each word it finds, so an offset points at the escape that starts it in the
    text; and the dist guard counts the lines of the text it searches, so an escaped line break stays as written."""
    first_line = "a%0Ab&#10;c"
    text = f"{first_line}\nx %E6%B0%B4%E6%9E%9C y"
    assert private_word_offsets(text, WORDS) == [(len(f"{first_line}\nx "), labels([4])[0])]
    assert decoded_text(text).text == f"{first_line}\nx 水果 y"


def characters_whose_nfkc_form_is(*forms: str) -> set[str]:
    characters = (chr(code_point) for code_point in range(sys.maxunicode + 1))
    return {character for character in characters if unicodedata.normalize("NFKC", character) in forms}


def test_a_comma_is_every_character_whose_nfkc_form_is_a_comma_or_the_enumeration_comma():
    assert set(WORD_SEPARATORS) == characters_whose_nfkc_form_is(",", "\u3001")


def test_a_semicolon_is_every_character_whose_nfkc_form_is_one():
    assert set(SEMICOLONS) == characters_whose_nfkc_form_is(";")


def test_a_full_stop_is_every_character_whose_nfkc_form_is_one_or_the_ideographic_one():
    assert FULL_STOPS == {".", "\N{IDEOGRAPHIC FULL STOP}"}
    assert len(characters_whose_nfkc_form_is(*FULL_STOPS)) == 7


def test_the_fold_reads_every_kangxi_radical_and_compatibility_ideograph_as_its_unified_ideograph():
    """They look like the Chinese character NFKC makes them, so a word written with one must be found. The blocks are
    listed here by their code points, apart from how the fold tells a unified ideograph (by its name)."""
    kangxi_radicals = range(0x2F00, 0x2FD6)
    compatibility_ideographs = [*range(0xF900, 0xFB00), *range(0x2F800, 0x2FA20)]
    changed_by_nfkc = [
        code_point
        for code_point in [*kangxi_radicals, *compatibility_ideographs]
        if unicodedata.normalize("NFKC", chr(code_point)) != chr(code_point)
    ]
    # All 214 radicals, and the compatibility ideographs that are not unified ideographs themselves (U+FA0E and the
    # like, which NFKC keeps).
    assert len(changed_by_nfkc) > 214 + 900
    wrong = [
        f"U+{code_point:04X}"
        for code_point in changed_by_nfkc
        if fold_text(chr(code_point)) != unicodedata.normalize("NFKC", chr(code_point))
    ]
    assert wrong == []


def test_the_list_cases_hold_every_comma_semicolon_and_full_stop():
    """So the TypeScript copy of the rule, which runs the same cases, cannot leave one out."""
    values = "".join(case["value"] for case in CASES["lists"])
    assert [character for character in WORD_SEPARATORS + SEMICOLONS if character not in values] == []
    erroring_values = "".join(case["value"] for case in CASES["lists"] if "error" in case)
    assert [character for character in SEMICOLONS if character not in erroring_values] == []
    full_stop_values = "".join(case["value"] for case in CASES["lists"] if case.get("full_stop"))
    full_stops = characters_whose_nfkc_form_is(*FULL_STOPS)
    assert sorted(character for character in full_stops if character not in full_stop_values) == []


def test_the_cases_hold_short_and_long_words_counted_in_utf8_bytes():
    byte_lengths = [len(word.encode("utf-8")) for word in WORDS]
    # One word on each side of the cutoff, so the text cases pin it.
    assert MIN_LONG_WORD_BYTES - 1 in byte_lengths and MIN_LONG_WORD_BYTES in byte_lengths
    # A word short in characters but long in bytes, as a two-character Chinese word is.
    assert any(len(word) < MIN_LONG_WORD_BYTES <= len(word.encode("utf-8")) for word in WORDS)


def test_the_cases_hold_long_words_that_binary_files_hold_in_one_encoding_only():
    # A word that only UTF-16LE writes in MIN_BINARY_WORD_BYTES or more (a four-character word), and one that only
    # UTF-8 does (a two-character Chinese word), so the byte cases pin the cutoff in each encoding.
    sizes = [(len(word.encode("utf-8")), len(word.encode("utf-16-le"))) for word in WORDS]
    long_sizes = [(utf8, utf16) for utf8, utf16 in sizes if utf8 >= MIN_LONG_WORD_BYTES]
    assert any(utf8 < MIN_BINARY_WORD_BYTES <= utf16 for utf8, utf16 in long_sizes)
    assert any(utf16 < MIN_BINARY_WORD_BYTES <= utf8 for utf8, utf16 in long_sizes)


def test_the_unicode_table_the_typescript_rules_read_is_what_python_writes():
    """The TypeScript copy reads the fold and the word list's format rules from this table, not from Node's own Unicode
    data (Node 24 has Unicode 17.0, Python 3.12 has 15.0), so the two copies read every text alike. After a Python
    upgrade, or any change to the rules, write the table again; the diff shows what changed."""
    assert UNICODE_TABLE.read_text("utf-8") == unicode_table_json(), f"run `{WRITE_UNICODE_TABLE}`"
