// The private words (names and other words that must never be published, such as a client's name) are never written
// in this repo, which is public, nor described in it beyond the rules below. They come from
// SITE_PRIVATE_WORDS, comma-separated, which CI sets from a repository secret of the same name; CI also sets
// SITE_REQUIRE_PRIVATE_WORDS, so a missing secret fails there instead of skipping. A comma as a zh-TW input method
// types it (the fullwidth comma, or the enumeration comma) separates words too (see WORD_SEPARATOR). A word holding a
// line break, a tab, or a semicolon fails every guard, since it means the list was not comma-separated (see
// MISFORMATTED_WORD), and the guards print how many words they search for, so a wrong count shows in the log. No
// guard prints a word: CI logs are public, and GitHub masks only the whole secret, not each word in it.
//
// A word matches case-insensitively, and however a zh-TW input method types it: the words and every text are read
// with each fullwidth letter or digit as that ASCII character, and each dash as "-" (foldText, tests/fold-text.ts), so
// a list typed in fullwidth letters, or a file that spells a word in them, is still searched and found; a text is read
// without its invisible format characters (a soft hyphen, a zero-width space), which a copy from Word or a PDF brings
// along inside a word, and with each escape read as its character (ESCAPE: a URL's percent escapes, a JSON string's
// escapes, an HTML character reference). A long word (MIN_LONG_WORD_BYTES or more in UTF-8, as folded) matches anywhere, so a handle
// built on it ("<word>2025") or a CamelCase name that holds it is found too; a word that holds a space matches with a
// line break, a hyphen, an underscore, or nothing there too (WORD_GAP). A short word matches only where it is
// not part of a longer run of ASCII letters and digits, so a two-letter word is found in "xx_notes", "/xx/", or
// "xx筆記", but not inside "description"; a letter right after a backslash belongs to an escape ("\n", or a regex's
// "\b"), so a short word may start just after one. A binary file is searched only for a long word, and only
// in each encoding (UTF-8, UTF-16LE) that writes it in MIN_BINARY_WORD_BYTES or more.
// tools/sitetools/privacy.py applies the same rule in the Python guards, and tests/rules/private-words.spec.ts and
// tools/tests/test_privacy.py run both against the same cases (tests/private-word-cases.json).

import { foldText, sourceSpan } from './fold-text';
import {
  FULL_STOP_CODE_POINTS,
  MISFORMATTED_CODE_POINTS,
  QUOTE_AND_BRACKET_CODE_POINTS,
  SPACE_CODE_POINTS,
} from './unicode-table';

export const PRIVATE_WORDS_ENV = 'SITE_PRIVATE_WORDS';
export const REQUIRE_PRIVATE_WORDS_ENV = 'SITE_REQUIRE_PRIVATE_WORDS';
// A word shorter than this in UTF-8 bytes turns up by chance inside ordinary words and in random bytes, so it matches
// only where it stands alone, and binary files are not searched for it. Bytes, not characters: a two-character
// Chinese word is six bytes in UTF-8. See tools/sitetools/privacy.py.
export const MIN_LONG_WORD_BYTES = 4;
// Random bytes, which compressed images and videos are, spell short runs by chance: the published binary files spell
// 14% of all four-letter strings in UTF-8 but 0.005% of six-letter ones, and as UTF-16LE no four-letter string but
// 2.6% of two-character Chinese words. So a binary file is searched for a long word only in each encoding that writes
// it in this many bytes or more. See tools/sitetools/privacy.py.
export const MIN_BINARY_WORD_BYTES = 6;
const WORD_START = String.raw`(?:(?<![A-Za-z0-9])|(?<=\\[A-Za-z]))`;
const WORD_END = '(?![A-Za-z0-9])';
// A word of two or more words, as a name is ("first last"), is written in a file in more ways than with its one
// space: a YAML folded scalar or a wrapped paragraph breaks the line there, a wrapped comment starts the next line with
// its leader ("#", "//", " * " in a block comment, "<!--"), a file name or an identifier joins the words with a hyphen
// or an underscore, a form encodes the space as a plus, and CamelCase or a handle joins them with nothing. So each run
// of spaces in a listed word matches any of these. Whitespace is what Python's str.isspace reads as a space
// (SPACE_CODE_POINTS), as the Python copy's `\s` reads it; JavaScript's own `\s` differs from it. See
// tools/sitetools/privacy.py (WORD_GAP).
const WHITESPACE = `[${[...SPACE_CODE_POINTS].map(codePoint => `\\u${codePoint.toString(16).padStart(4, '0')}`).join('')}]`;
const WORD_GAP = `(?:${WHITESPACE}*(?:\\r\\n|\\r|\\n)${WHITESPACE}*(?:#|//|\\*|<!--)${WHITESPACE}*|${WHITESPACE}+|[-_+]|)`;
const WORD_SPACES = / +/;
// A lockfile's integrity hash (`sha512-<base64>`) and a base64 data: URI are random text: `+` and `/` cut them into
// short runs, any of which can spell a short word. Each is blanked out before a text is searched (the payload of a
// data URI is read on its own first; see dataUris).
const INTEGRITY_HASH = /\bsha(?:1|256|384|512)-[A-Za-z0-9+/]+=*/gi;
// A data URI (RFC 2397): "data:", an optional media type and parameters (";charset=utf-8", or a bare ";utf8" as
// stylesheets write it), then ";base64," and base64, or "," and the payload as URL text, percent escapes and all.
// Letters are listed in both cases rather than matched case-insensitively, as the Python copy lists them.
const DATA_URI_HEADER =
  '(?<![A-Za-z0-9_])[Dd][Aa][Tt][Aa]:(?:[A-Za-z0-9_.+-]+/[A-Za-z0-9_.+-]+)?' +
  '(?:;(?![Bb][Aa][Ss][Ee]64,)[A-Za-z0-9_.+-]+(?:=[A-Za-z0-9_.+-]+)?)*';
// A percent-encoded payload runs up to what ends the URI where it is written: right after a double or a single quote
// (a CSS url("..."), a quoted HTML attribute, a JavaScript string) to the matching quote, since SVG encoders keep
// spaces, the other quote, and parentheses inside one; right after an unquoted CSS "url(" to the ")"; anywhere else up
// to a space, a quote, a parenthesis, an angle bracket, or a backslash. Each also ends at a backslash, which escapes
// the quote that ends a JSON string. See tools/sitetools/privacy.py (DATA_URI).
const PERCENT_PAYLOADS = ['doubleQuoted', 'singleQuoted', 'inUrl', 'percent'] as const;
const DATA_URI = new RegExp(
  `(?<=")${DATA_URI_HEADER},(?<doubleQuoted>[^"\\\\]*)` +
    `|(?<=')${DATA_URI_HEADER},(?<singleQuoted>[^'\\\\]*)` +
    `|(?<=[Uu][Rr][Ll]\\()${DATA_URI_HEADER},(?<inUrl>[^)\\\\]*)` +
    `|${DATA_URI_HEADER}(?:;[Bb][Aa][Ss][Ee]64,(?<base64>[A-Za-z0-9+/]*=*)` +
    '|,(?<percent>[^\\t\\n\\v\\f\\r "\'`()<>\\\\]*))',
  'g',
);
// A DATA_URI match's named groups: the one payload group it matched, the others undefined.
type DataUriGroups = Partial<Record<'base64' | (typeof PERCENT_PAYLOADS)[number], string>>;
// The build's content hashes are random text as well. Astro names each file it writes `_astro/<name>.<hash>.<ext>`
// (`<hash>_<hash>` for a resized image), in base64url, so `-` and `_` cut a hash into short runs too
// (`renders.C-Ul-xVu_13jBds.webp`), and every rebuild that changes a file rolls new ones. Only the hash is blanked:
// `<name>` is the source file's own name, which is searched like any text.
const BUILD_FILE_HASH =
  /(_astro\/[^\s"'`()<>,?#/\\]*?\.)([A-Za-z0-9_-]{8,})(?=\.[A-Za-z0-9]+(?![A-Za-z0-9_.-]))/g;

// What separates the words: every character whose NFKC form is the comma or the enumeration comma (U+3001). A zh-TW
// input method types a comma as the fullwidth comma (U+FF0C), and lists names with the enumeration comma; to the
// person typing either it is a comma, so failing on it would only make them retype the list, and reading it as part of
// a word would merge two words into one that matches nothing. The small (U+FE50, U+FE51), halfwidth (U+FF64), and
// vertical (U+FE10, U+FE11) forms count too. See tools/sitetools/privacy.py.
export const WORD_SEPARATOR = /[,\u3001\ufe10\ufe11\ufe50\ufe51\uff0c\uff64]/u;
// Each word is stripped of every space and line break at its ends (SPACE_CODE_POINTS, what Python's str.isspace reads
// as one), so a value that ends in a line break (as `echo` writes one) still parses, and so does a list typed in a
// zh-TW input method's fullwidth mode, which types the ideographic space (U+3000) after its fullwidth comma.
function withoutSpacesAtTheEnds(word: string): string {
  const characters = [...word];
  const isSpace = (character: string) => SPACE_CODE_POINTS.has(character.codePointAt(0)!);
  let start = 0;
  let end = characters.length;
  while (start < end && isSpace(characters[start])) start += 1;
  while (end > start && isSpace(characters[end - 1])) end -= 1;
  return characters.slice(start, end).join('');
}
// A word holding a line break, a tab, or a semicolon means the words were not separated by commas: the list became one
// long word that matches nothing, and every guard would pass without a sign. Unlike the commas above, no input method
// types one when the person means a comma: the list follows another format (one word per line, or ";" between words),
// so the guards fail loudly and the person fixes the list, rather than guess at it. A semicolon is every character
// whose NFKC form is ";": the fullwidth U+FF1B, the small U+FE54, the vertical U+FE14, and the Greek question mark
// U+037E, which looks like one. An invisible character (a byte order mark, a zero-width space) or a space other than
// the plain one does the same to the word it is in. Unicode categories: control, format, and the line, paragraph, and
// space separators (the plain space is allowed). Which code points those are comes from tests/unicode-table.ts.
function isMisformatted(word: string): boolean {
  return [...word].some(character => MISFORMATTED_CODE_POINTS.has(character.codePointAt(0)!));
}
export const MISFORMATTED_WORD =
  'a line break, a tab, a semicolon, or another invisible character or space; separate the words with commas only';
// A word that starts or ends with a quote or a bracket means the list was written in another format (CSV with quoted
// fields, a JSON array, a Python list, names in zh-TW corner brackets): commas still split it into the right number
// of words, so the printed count looks right, but each word keeps its quotes and matches nothing. Which characters
// those are comes from tests/unicode-table.ts. See tools/sitetools/privacy.py.
export const QUOTED_WORD = 'starts or ends with a quote or a bracket; list the bare words, separated by commas only';
// A word that starts or ends with a full stop means the list was written as a sentence (as a zh-TW sentence ends with
// the ideographic full stop, or "a, b." in English): the word keeps its full stop and matches only where a text has one
// after it. A full stop is every character whose NFKC form is "." or the ideographic full stop (U+3002), from
// tests/unicode-table.ts. See tools/sitetools/privacy.py.
export const FULL_STOP_WORD = 'starts or ends with a full stop; list the bare words, separated by commas only';

// Whether the word starts or ends with one of the code points.
function startsOrEndsWith(word: string, codePoints: ReadonlySet<number>): boolean {
  const characters = [...word];
  return [characters[0], characters.at(-1)!].some(character => codePoints.has(character.codePointAt(0)!));
}

// The words in a SITE_PRIVATE_WORDS value: separated by commas (WORD_SEPARATOR), without the spaces and line breaks
// around each (withoutSpacesAtTheEnds), and without empty entries, each as foldText reads it (a word typed in a zh-TW
// input method's fullwidth letters is the word in ASCII letters). Throws, naming the word by its place, never by its
// spelling, when a word holds what MISFORMATTED_WORD describes, before it is folded (the ideographic and the no-break
// space fold to a plain one), or when it starts or ends with a quote or a bracket (QUOTED_WORD) or a full stop
// (FULL_STOP_WORD).
export function parsePrivateWords(value: string): string[] {
  const words = value.split(WORD_SEPARATOR).map(withoutSpacesAtTheEnds).filter(Boolean);
  words.forEach((word, index) => {
    if (isMisformatted(word)) {
      throw new Error(`$${PRIVATE_WORDS_ENV}: ${wordLabel(index, words)} holds ${MISFORMATTED_WORD}`);
    }
    if (startsOrEndsWith(word, QUOTE_AND_BRACKET_CODE_POINTS)) {
      throw new Error(`$${PRIVATE_WORDS_ENV}: ${wordLabel(index, words)} ${QUOTED_WORD}`);
    }
    if (startsOrEndsWith(word, FULL_STOP_CODE_POINTS)) {
      throw new Error(`$${PRIVATE_WORDS_ENV}: ${wordLabel(index, words)} ${FULL_STOP_WORD}`);
    }
  });
  return words.map(word => foldText(word).folded);
}

export function privateWords(): string[] {
  return parsePrivateWords(process.env[PRIVATE_WORDS_ENV] ?? '');
}

// Whether a missing SITE_PRIVATE_WORDS is an error (CI) rather than a reason to skip (a local run).
export function privateWordsRequired(): boolean {
  return Boolean(process.env[REQUIRE_PRIVATE_WORDS_ENV]);
}

// How a guard names a word: by its place in the list, never by its spelling.
export function wordLabel(index: number, words: string[]): string {
  return `private word ${index + 1} of ${words.length}`;
}

export function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

// The text with every integrity hash, base64 data: URI, and build file hash blanked to spaces of the same length, so
// every offset and line still points into the text.
export function blankRandomText(text: string): string {
  return text
    .replace(INTEGRITY_HASH, match => ' '.repeat(match.length))
    .replace(DATA_URI, (match, ...rest) => {
      // With named groups in the pattern, the last argument is the groups object.
      const groups = rest.at(-1) as DataUriGroups;
      return groups.base64 === undefined ? match : ' '.repeat(match.length);
    })
    .replace(BUILD_FILE_HASH, (_match, prefix: string, hash: string) => prefix + ' '.repeat(hash.length));
}

// A data URI in a text: where it starts and how long it is, and its payload decoded (null when it does not decode).
export interface DataUri {
  index: number;
  length: number;
  bytes: Uint8Array | null;
}

const HEX_DIGIT = /^[0-9A-Fa-f]$/;

// A data URI's payload as bytes: base64 decoded (a writer may leave its padding out, so the padding is ignored and put
// back), or each percent escape as its byte and the rest as UTF-8, as a URL is read (Python's unquote_to_bytes).
function decodedDataUriPayload(base64: string | undefined, percent: string): Uint8Array | null {
  if (base64 === undefined) {
    const utf8 = new TextEncoder().encode(percent);
    const bytes: number[] = [];
    for (let index = 0; index < utf8.length; index += 1) {
      const escape = String.fromCharCode(utf8[index + 1] ?? 0, utf8[index + 2] ?? 0);
      if (utf8[index] === 0x25 && [...escape].every(digit => HEX_DIGIT.test(digit))) {
        bytes.push(Number.parseInt(escape, 16));
        index += 2;
        continue;
      }
      bytes.push(utf8[index]);
    }
    return Uint8Array.from(bytes);
  }
  const digits = base64.replace(/=+$/, '');
  if (digits.length % 4 === 1) return null;
  const binary = atob(digits + '='.repeat((4 - (digits.length % 4)) % 4));
  return Uint8Array.from(binary, character => character.charCodeAt(0));
}

// Every data URI in the text (DATA_URI), its payload decoded, for the guards to read what it holds: a base64 payload
// is blanked as random text before the private words are searched, and a percent-encoded one hides what it holds from
// patterns that read the text as written. As tools/sitetools/privacy.py (data_uris) decodes them.
export function dataUris(text: string): DataUri[] {
  return [...text.matchAll(DATA_URI)].map(match => {
    const groups = match.groups as DataUriGroups;
    const percent = PERCENT_PAYLOADS.map(name => groups[name]).find(payload => payload !== undefined);
    return { index: match.index, length: match[0].length, bytes: decodedDataUriPayload(groups.base64, percent ?? '') };
  });
}

// A word as a file read as latin1 shows it: its UTF-8 bytes, one character per byte.
export function asUtf8Bytes(word: string): string {
  return String.fromCharCode(...new TextEncoder().encode(word));
}

// Whether the word matches anywhere, and may be searched for in binary files (see MIN_LONG_WORD_BYTES).
export function isLongWord(word: string): boolean {
  return asUtf8Bytes(word).length >= MIN_LONG_WORD_BYTES;
}

// The word, case-insensitively, each run of spaces in it as WORD_GAP: anywhere if it is long, else where it is not part
// of a longer run of ASCII letters and digits.
export function privateWordPattern(word: string, flags = 'i'): RegExp {
  const spelled = word.split(WORD_SPACES).map(escapeRegExp).join(WORD_GAP);
  if (isLongWord(word)) return new RegExp(spelled, flags);
  return new RegExp(`${WORD_START}${spelled}${WORD_END}`, flags);
}

// A text may write a character as an escape, and the rule reads each escape as its character: a URL's percent escapes
// of its UTF-8 bytes (as Chrome's address bar copies a link with Chinese text in it), a JSON or JavaScript string's "\u"
// and four hex digits (as json.dumps writes every non-ASCII character, a pair of them for one outside the BMP), and an
// HTML numeric character reference ("&#27700;", "&#x6c34;"). An escape of a line break stays as written, so a text
// keeps its lines, and so does one that decodes to nothing valid. See tools/sitetools/privacy.py (ESCAPE).
const ESCAPE =
  /((?:%[0-9A-Fa-f]{2})+)|(\\u[dD][89abAB][0-9A-Fa-f]{2}\\u[dD][c-fC-F][0-9A-Fa-f]{2})|(\\u[0-9A-Fa-f]{4})|&#(?:[0-9]{1,7}|[xX][0-9A-Fa-f]{1,6});/g;
const LINE_BREAKS = new Set(['\n', '\r']);
// Keeps a byte order mark, as Python's UTF-8 decoder does.
const STRICT_UTF8 = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true });

// A UTF-8 sequence's length by its first byte; 0 for a byte that starts none.
function utf8SequenceLength(byte: number): number {
  if (byte < 0x80) return 1;
  if (byte >= 0xc2 && byte < 0xe0) return 2;
  if (byte >= 0xe0 && byte < 0xf0) return 3;
  if (byte >= 0xf0 && byte < 0xf5) return 4;
  return 0;
}

// [character, its length in the escapes] for a run of percent escapes, read as UTF-8: each sequence of valid UTF-8 is
// its character, and each escape of any other byte stays as written, one character for one.
function decodedPercentEscapes(escapes: string): [string, number][] {
  const bytes = Uint8Array.from(escapes.slice(1).split('%'), hex => Number.parseInt(hex, 16));
  const pieces: [string, number][] = [];
  let index = 0;
  while (index < bytes.length) {
    const length = utf8SequenceLength(bytes[index]);
    let character = '';
    if (length > 0 && index + length <= bytes.length) {
      try {
        character = STRICT_UTF8.decode(bytes.subarray(index, index + length));
      } catch {
        character = '';
      }
    }
    if ([...character].length === 1 && !LINE_BREAKS.has(character)) {
      pieces.push([character, 3 * length]);
      index += length;
      continue;
    }
    for (const written of escapes.slice(3 * index, 3 * index + 3)) pieces.push([written, 1]);
    index += 1;
  }
  return pieces;
}

// [character, its length in the escape] for an ESCAPE match: its character, or each of its characters as written.
function decodedEscape([escape, percent, pair, unit]: RegExpExecArray): [string, number][] {
  if (percent) return decodedPercentEscapes(escape);
  let codePoint: number;
  if (pair) {
    const [high, low] = [escape.slice(2, 6), escape.slice(8, 12)].map(hex => Number.parseInt(hex, 16));
    codePoint = 0x10000 + ((high - 0xd800) << 10) + (low - 0xdc00);
  } else if (unit) {
    codePoint = Number.parseInt(escape.slice(2), 16);
  } else {
    const number = escape.slice(2, -1);
    codePoint = /^[xX]/.test(number) ? Number.parseInt(number.slice(1), 16) : Number.parseInt(number, 10);
  }
  const isCharacter = codePoint > 0 && codePoint <= 0x10ffff && !(codePoint >= 0xd800 && codePoint <= 0xdfff);
  if (isCharacter && !LINE_BREAKS.has(String.fromCodePoint(codePoint))) {
    return [[String.fromCodePoint(codePoint), escape.length]];
  }
  return [...escape].map(written => [written, 1]);
}

// The text with each escape (ESCAPE) read as its character, and the span in the text of a span of the decoded text,
// every escape in it whole.
export function decodeEscapes(text: string): { text: string; spanInText: (start: number, end: number) => [number, number] } {
  if (!text.includes('%') && !text.includes('\\u') && !text.includes('&#')) {
    return { text, spanInText: (start, end) => [start, end] };
  }
  // For each code unit of the decoded text, where the character it belongs to starts and ends in the text.
  const starts: number[] = [];
  const ends: number[] = [];
  const parts: string[] = [];
  let position = 0;
  const copyUpTo = (end: number) => {
    parts.push(text.slice(position, end));
    for (let index = position; index < end; index += 1) {
      starts.push(index);
      ends.push(index + 1);
    }
  };
  for (const escape of text.matchAll(ESCAPE)) {
    copyUpTo(escape.index);
    let offset = escape.index;
    for (const [character, length] of decodedEscape(escape)) {
      parts.push(character);
      for (let unit = 0; unit < character.length; unit += 1) {
        starts.push(offset);
        ends.push(offset + length);
      }
      offset += length;
    }
    position = escape.index + escape[0].length;
  }
  copyUpTo(text.length);
  return { text: parts.join(''), spanInText: (start, end) => [starts[start], ends[end - 1]] };
}

// The text as the rule searches it: its escapes decoded (decodeEscapes), folded (foldText), and its random text
// blanked (blankRandomText), and the span in the text of a span in it.
function readText(text: string): { searchable: string; spanInText: (start: number, end: number) => [number, number] } {
  const decoded = decodeEscapes(text);
  const { folded, origins } = foldText(decoded.text);
  return {
    searchable: blankRandomText(folded),
    spanInText: (start, end) => decoded.spanInText(...sourceSpan(decoded.text, origins, start, end)),
  };
}

// The text as the rule searches it (readText). It keeps every line break and adds none, so a match's line number is
// its line number in the text.
export function searchableText(text: string): string {
  return readText(text).searchable;
}

// The label of each word that the text holds, in the order of the words.
export function privateWordsIn(text: string, words: string[]): string[] {
  const searchable = searchableText(text);
  return words.flatMap((word, index) => (privateWordPattern(word).test(searchable) ? [wordLabel(index, words)] : []));
}

// The text with every place that holds one of the words starred out as "***", so that a guard can print a file name
// or a location that holds one. Only where the rule finds a word: a short word inside a longer run, or in a build
// file hash, is no word, and starring it there would point at it.
export function maskPrivateWords(text: string, words: string[]): string {
  const { searchable, spanInText } = readText(text);
  // Each span in the text itself: an escape is longer in the text than its character, a character outside the BMP that
  // folds to ASCII is shorter in the folded text, and a dropped one is not there at all.
  const spans = words
    .flatMap(word =>
      [...searchable.matchAll(privateWordPattern(word, 'gi'))].map(match =>
        spanInText(match.index, match.index + match[0].length),
      ),
    )
    .sort(([firstStart, firstEnd], [secondStart, secondEnd]) => firstStart - secondStart || firstEnd - secondEnd);
  let shown = '';
  let position = 0;
  for (const [start, end] of spans) {
    if (start < position) {
      // It overlaps the word starred out before it (one word inside another): star out the rest of it too.
      position = Math.max(position, end);
      continue;
    }
    shown += `${text.slice(position, start)}***`;
    position = end;
  }
  return shown + text.slice(position);
}

// A word stored as UTF-16LE, as Windows writes the EXIF comment and title tags of a photo.
export function asUtf16LeBytes(word: string): string {
  let bytes = '';
  for (let index = 0; index < word.length; index += 1) {
    const codeUnit = word.charCodeAt(index);
    bytes += String.fromCharCode(codeUnit & 0xff, codeUnit >> 8);
  }
  return bytes;
}

// The word as a binary file read as latin1 would hold it, in each encoding that writes it in MIN_BINARY_WORD_BYTES or
// more: its UTF-8 bytes, or its UTF-16LE bytes. Null for a short word, or for a word that no encoding writes in that
// many bytes.
export function privateWordBytePattern(word: string, flags = 'i'): RegExp | null {
  if (!isLongWord(word)) return null;
  const forms = [asUtf8Bytes(word), asUtf16LeBytes(word)].filter(form => form.length >= MIN_BINARY_WORD_BYTES);
  if (forms.length === 0) return null;
  return new RegExp(forms.map(escapeRegExp).join('|'), flags);
}

// The label of each word that the bytes (read as latin1) hold, in the order of the words (see privateWordBytePattern).
export function privateWordsInBytes(latin1: string, words: string[]): string[] {
  return words.flatMap((word, index) => (privateWordBytePattern(word)?.test(latin1) ? [wordLabel(index, words)] : []));
}
