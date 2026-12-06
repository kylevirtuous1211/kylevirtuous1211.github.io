import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import {
  FULL_STOP_WORD,
  MIN_BINARY_WORD_BYTES,
  MIN_LONG_WORD_BYTES,
  asUtf16LeBytes,
  asUtf8Bytes,
  MISFORMATTED_WORD,
  PRIVATE_WORDS_ENV,
  QUOTED_WORD,
  dataUris,
  isLongWord,
  maskPrivateWords,
  parsePrivateWords,
  privateWordsIn,
  privateWordsInBytes,
  searchableText,
} from '../private-words';

// The Playwright guards' copy of the private-word rule (tests/private-words.ts), run against the cases that
// tools/tests/test_privacy.py runs against the Python guards' copy, so the two cannot drift apart.

interface TextCase {
  why: string;
  text: string;
  found: number[];
}

interface ByteCase {
  why: string;
  parts: ['latin1' | 'utf8' | 'utf16le', string][];
  found: number[];
}

interface MaskedCase {
  why: string;
  text: string;
  masked: string;
}

// A SITE_PRIVATE_WORDS value, and either the words it holds or the word (by its place) its error names, and whether
// the error is a quote or a bracket, or a full stop, at the word's start or end rather than a character it holds.
interface ListCase {
  why: string;
  value: string;
  words?: string[];
  error?: string;
  quoted?: boolean;
  full_stop?: boolean;
}

// A text, and the payload of each data URI in it, decoded, one character per byte (null for one that does not decode).
interface DataUriCase {
  why: string;
  text: string;
  payloads: (string | null)[];
}

interface Cases {
  words: string[];
  text: TextCase[];
  bytes: ByteCase[];
  masked: MaskedCase[];
  lists: ListCase[];
  data_uris: DataUriCase[];
}

// What a list case's error says is wrong with the word it names.
function listProblem(listCase: ListCase): string {
  if (listCase.quoted) return QUOTED_WORD;
  if (listCase.full_stop) return FULL_STOP_WORD;
  return `holds ${MISFORMATTED_WORD}`;
}

// A part's bytes as a file read as latin1 shows them: one character per byte.
function asLatin1([encoding, text]: ByteCase['parts'][number]): string {
  if (encoding === 'latin1') return text;
  return encoding === 'utf8' ? asUtf8Bytes(text) : asUtf16LeBytes(text);
}

test('the TypeScript rule finds each shared case exactly where the Python rule does', ({}, testInfo) => {
  const cases: Cases = JSON.parse(
    readFileSync(join(dirname(testInfo.config.configFile!), 'tests', 'private-word-cases.json'), 'utf8'),
  );
  const labels = (numbers: number[]) => numbers.map(number => `private word ${number} of ${cases.words.length}`);
  // An empty file would pass trivially.
  expect(cases.text.length).toBeGreaterThan(10);
  expect(cases.bytes.length).toBeGreaterThan(2);
  expect(cases.masked.length).toBeGreaterThan(2);
  expect(cases.lists.length).toBeGreaterThan(2);
  expect(cases.data_uris.length).toBeGreaterThan(2);
  // Short and long words, counted in UTF-8 bytes, one on each side of the cutoff, and one word short in characters
  // but long in bytes, as a two-character Chinese word is.
  const byteLengths = cases.words.map(word => asUtf8Bytes(word).length);
  expect(byteLengths).toContain(MIN_LONG_WORD_BYTES - 1);
  expect(byteLengths).toContain(MIN_LONG_WORD_BYTES);
  expect(cases.words.some(word => word.length < MIN_LONG_WORD_BYTES && isLongWord(word))).toBe(true);
  // Long words that a binary file is searched for in one encoding only: one that only UTF-16LE writes in
  // MIN_BINARY_WORD_BYTES or more (a four-character word), and one that only UTF-8 does (a two-character Chinese
  // word).
  const binarySizes = cases.words
    .filter(isLongWord)
    .map(word => ({ utf8: asUtf8Bytes(word).length, utf16: asUtf16LeBytes(word).length }));
  expect(binarySizes.some(({ utf8, utf16 }) => utf8 < MIN_BINARY_WORD_BYTES && utf16 >= MIN_BINARY_WORD_BYTES)).toBe(
    true,
  );
  expect(binarySizes.some(({ utf8, utf16 }) => utf16 < MIN_BINARY_WORD_BYTES && utf8 >= MIN_BINARY_WORD_BYTES)).toBe(
    true,
  );

  const mismatches: string[] = [];
  for (const textCase of cases.text) {
    const found = privateWordsIn(textCase.text, cases.words);
    if (JSON.stringify(found) !== JSON.stringify(labels(textCase.found))) mismatches.push(`text, ${textCase.why}: ${found}`);
  }
  for (const byteCase of cases.bytes) {
    const found = privateWordsInBytes(byteCase.parts.map(asLatin1).join(''), cases.words);
    if (JSON.stringify(found) !== JSON.stringify(labels(byteCase.found))) mismatches.push(`bytes, ${byteCase.why}: ${found}`);
  }
  for (const maskedCase of cases.masked) {
    const masked = maskPrivateWords(maskedCase.text, cases.words);
    if (masked !== maskedCase.masked) mismatches.push(`masked, ${maskedCase.why}: ${masked}`);
  }
  for (const listCase of cases.lists) {
    let outcome: string;
    try {
      outcome = JSON.stringify(parsePrivateWords(listCase.value));
    } catch (error) {
      outcome = (error as Error).message;
    }
    const expected =
      listCase.words === undefined
        ? `$${PRIVATE_WORDS_ENV}: ${listCase.error} ${listProblem(listCase)}`
        : JSON.stringify(listCase.words);
    if (outcome !== expected) mismatches.push(`list, ${listCase.why}: ${outcome}`);
  }
  for (const uriCase of cases.data_uris) {
    const payloads = dataUris(uriCase.text).map(uri => (uri.bytes === null ? null : String.fromCharCode(...uri.bytes)));
    if (JSON.stringify(payloads) !== JSON.stringify(uriCase.payloads)) {
      mismatches.push(`data URI, ${uriCase.why}: ${JSON.stringify(payloads)}`);
    }
  }
  expect(mismatches).toEqual([]);
});

test('the searched text keeps every line break and adds none, as the dist guard reads a line number from it', () => {
  // An escaped line break stays as written: decoded, it would move every match after it a line down.
  const escapedLineBreaks = ['%0A', '&#10;', `${'\\'}u000a`].join(' ');
  const lines = searchableText(`${escapedLineBreaks}\nx %E6%B0%B4%E6%9E%9C y`).split('\n');
  expect(lines).toEqual([escapedLineBreaks, 'x 水果 y']);
});
