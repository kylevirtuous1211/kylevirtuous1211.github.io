// The phone rule that every privacy guard shares. tools/sitetools/assets.py (phone_spans) applies it in the Python
// guards, which also redact the CV with it; this copy applies it in the dist guard. tools/tests/test_assets.py and
// tests/rules/phones.spec.ts run both against the same cases (tests/phone-cases.json), so the two cannot drift apart;
// the Python copy says why each part is there.
//
// The patterns are ASCII but for DIGIT_RUN's middle dots (no `u` flag: `\d` is 0 to 9, and `\w` and `\b` know only
// ASCII letters, digits, and the underscore), and they read the text as foldText (tests/fold-text.ts) folds it, so a number typed with a zh-TW input
// method's fullwidth digits, or with an en dash between its groups, is found, and so is one right after Chinese text or
// one with an invisible soft hyphen or zero-width space between its digits.

import { foldText, sourceSpan } from './fold-text';

// An international number: a "+" country code (optionally in parentheses), then digit groups split by spaces, tabs,
// or dashes, never right after a digit or another "+" ("C++17 2019 2020" is no phone), but maybe right after a
// letter, as where two spans of a PDF's text abut ("Mobile+886...").
const PHONE_PATTERN = /(?<![0-9+])\(?\+\d{1,3}\)?[ \t-]?\d{1,4}(?:[ \t-]?\d{2,4}){2,3}(?!\d)/g;
// A Taiwan mobile number written locally, but not the decimals of a number such as a color channel.
const LOCAL_PHONE_PATTERN = /(?<!\d\.)\b09\d{2}[ \t-]?\d{3}[ \t-]?\d{3}\b/g;
// A real number, country code included, has at least this many digits; shorter matches are scores or counts.
const MIN_PHONE_DIGITS = 8;
// A run of digits with the separators people type between them, at most three between two digits, never the tail of
// a longer number, but maybe starting right after letters and running straight into them, as where two spans of a
// PDF's text abut; an underscore separates. The separators are spaces, tabs, dots, dashes, slashes, parentheses, a
// "+", and the middle dots and the bullet people put between groups as they would a dot (U+00B7, U+2022, U+2027,
// U+30FB, U+FF65), which no NFKC form makes ASCII.
const DIGIT_RUN = /(?<![0-9+])[+(]{0,2}\d(?:[ \t.\-/()+·•‧・･]{0,3}\d)*/g;
// A hash (a UUID too) is random hex digits, whose digits spell a mobile number by chance. Its digits and letters a-f
// change places again and again, where a number that runs into a word changes once, so every run of hex digits,
// single dashes between them included, in which they change at least twice is blanked before the numbers are read,
// however short.
const HEX_HASH =
  /(?<![0-9A-Fa-f])(?<![0-9A-Fa-f]-)(?:[0-9A-Fa-f]|-(?=[0-9A-Fa-f]))*?(?:[0-9](?:-?[A-Fa-f])+-?[0-9]|[A-Fa-f](?:-?[0-9])+-?[A-Fa-f])(?:[0-9A-Fa-f]|-(?=[0-9A-Fa-f]))*/g;
// But a number glued between two words that end and start with the letters a-f changes twice as well, as where two
// spans of a PDF's text abut on both sides ("Phone09xxxxxxxxEmail"). A hash is set apart from words and written in one
// case, so such a run is words, and stays, when a letter outside a-f runs straight into its end, or into its start as
// the end of a word of two letters or more (a lone letter there marks a hash, as git describe's "-g<hash>" and a hex
// literal's "0x" do), or when it mixes small letters and capitals.
const WORD_BEFORE_HEX_RUN = /^[A-Za-z][G-Zg-z]$/;
const WORD_AFTER_HEX_RUN = /^[G-Zg-z]$/;

// A run of hex digits that HEX_HASH found, blanked to spaces, or as it is when it is part of words.
function blankHash(run: string, offset: number, text: string): string {
  const inWords =
    WORD_BEFORE_HEX_RUN.test(text.slice(Math.max(offset - 2, 0), offset)) ||
    WORD_AFTER_HEX_RUN.test(text.charAt(offset + run.length)) ||
    (/[a-f]/.test(run) && /[A-F]/.test(run));
  return inWords ? run : ' '.repeat(run.length);
}

// A URL's percent escape of a space or an ASCII punctuation mark ("%3A" for ":") is read as two spaces and that
// character, and a run of two or more escapes of bytes over 0x7F (a non-ASCII character) as spaces, one character for
// one.
const PUNCTUATION_ESCAPE = /%(2[0-9A-Fa-f]|3[A-Fa-f]|40|5[B-Fb-f]|60|7[B-Eb-e])/g;
const PUNCTUATION_ESCAPE_HERE = new RegExp(PUNCTUATION_ESCAPE.source, 'y');
const NON_ASCII_ESCAPES = /(?:%[89A-Fa-f][0-9A-Fa-f]){2,}/g;
// A Taiwan mobile number by its digits alone: 09 and eight more, or 886 and 9 and eight more, with or without the
// trunk zero after the country code. Checked on every stretch of up to MAX_PHONE_GROUPS groups of a digit run.
const TAIWAN_MOBILE_DIGITS = /^(?:8860?|0)9\d{8}$/;
const MIN_MOBILE_DIGITS = 10;
const MAX_MOBILE_DIGITS = 13;
const MAX_PHONE_GROUPS = 10;
// A group that is one decimal number is never part of a phone number, whatever its digits.
const DECIMAL_NUMBER = /^\(?\d+\.\d+\)?$/;

// A folded text as the phone patterns read it: its percent escapes decoded and its hashes blanked, one character for
// one.
function phoneSearchable(folded: string): string {
  return folded
    .replace(PUNCTUATION_ESCAPE, (_escape, code: string) => `  ${String.fromCharCode(Number.parseInt(code, 16))}`)
    .replace(NON_ASCII_ESCAPES, escapes => ' '.repeat(escapes.length))
    .replace(HEX_HASH, blankHash);
}

// Every stretch of a digit run that is a Taiwan mobile number, in what phoneSearchable makes of a folded text.
function taiwanMobileSpans(searchable: string): [number, number][] {
  const spans: [number, number][] = [];
  for (const run of searchable.matchAll(DIGIT_RUN)) {
    // Most runs are a number or two: too short to hold the ten digits of the shortest mobile number.
    if (run[0].length < MIN_MOBILE_DIGITS) continue;
    const groups = [...run[0].matchAll(/\S+/g)];
    groups.forEach((firstGroup, first) => {
      let digits = '';
      for (const group of groups.slice(first, first + MAX_PHONE_GROUPS)) {
        if (DECIMAL_NUMBER.test(group[0])) break;
        digits += group[0].replace(/[^0-9]/g, '');
        if (digits.length > MAX_MOBILE_DIGITS) break;
        if (TAIWAN_MOBILE_DIGITS.test(digits)) {
          spans.push([run.index + firstGroup.index, run.index + group.index + group[0].length]);
        }
      }
    });
  }
  return spans;
}

// Merged [start, end) spans, in the text, of every phone number: PHONE_PATTERN and LOCAL_PHONE_PATTERN matches with
// at least MIN_PHONE_DIGITS digits, and any Taiwan mobile number however its digits are grouped, in the folded text
// with its percent escapes decoded and its hashes blanked; a span that starts with a decoded escape starts at its "%".
export function phoneSpans(text: string): [number, number][] {
  const { folded, origins } = foldText(text);
  const searchable = phoneSearchable(folded);
  const spans: [number, number][] = [];
  for (const pattern of [PHONE_PATTERN, LOCAL_PHONE_PATTERN]) {
    for (const match of searchable.matchAll(pattern)) {
      if (match[0].replace(/[^0-9]/g, '').length >= MIN_PHONE_DIGITS) spans.push([match.index, match.index + match[0].length]);
    }
  }
  spans.push(...taiwanMobileSpans(searchable));
  // A number that starts with a decoded escape ("%2B886...") starts at its "%".
  for (const span of spans) {
    PUNCTUATION_ESCAPE_HERE.lastIndex = span[0] - 2;
    if (span[0] >= 2 && PUNCTUATION_ESCAPE_HERE.test(folded)) span[0] -= 2;
  }
  spans.sort(([firstStart, firstEnd], [secondStart, secondEnd]) => firstStart - secondStart || firstEnd - secondEnd);
  const merged: [number, number][] = [];
  for (const [start, end] of spans) {
    const last = merged.at(-1);
    if (last && start < last[1]) {
      last[1] = Math.max(last[1], end);
      continue;
    }
    merged.push([start, end]);
  }
  return merged.map(([start, end]) => sourceSpan(text, origins, start, end));
}

// A phone number as a guard prints it, by its last two digits (a fullwidth digit is a digit too, as foldText reads
// it): CI logs are public. As tools/sitetools/privacy.py masks one.
export function maskedPhone(phone: string): string {
  return `ending in ${foldText(phone).folded.replace(/[^0-9]/g, '').slice(-2)}`;
}
