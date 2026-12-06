import { test, expect } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  TEXT_EXTENSIONS,
  addressesInBytes,
  addressesInText,
  addressesOtherThanThePublicOne,
  filesWithExtensions,
  listSiteFiles,
  phoneProblems,
  privateWordProblems,
} from '../dist-checks';
import { parsePrivateWords } from '../private-words';

// The dist guards (tests/dist/dist-guards.spec.ts) find nothing in dist/, so they cannot show that what they print is
// masked, or that they read what a data URI holds and a file whole. These run the same checks (tests/dist-checks.ts)
// over planted files and pin each message. Every planted value is made up, and the phone number and the address are
// joined from parts, so this file holds neither.

const WORDS = 'glorm vesh, zorblat';
// A Taiwan mobile number with middle dots (U+00B7) between its groups.
const PHONE = ['09', '12', '345', '678'].join('·');
const ADDRESS = ['planted.person', 'example.org'].join('@');
const SVG_NAMESPACE = "xmlns='http://www.w3.org/2000/svg'";

// Writes each file of `files` under the root, its lines joined.
function plantSite(root: string, files: Record<string, string[]>): void {
  mkdirSync(root, { recursive: true });
  for (const [name, lines] of Object.entries(files)) writeFileSync(join(root, name), `${lines.join('\n')}\n`);
}

test('the dist guards read every file whole and what its data URIs hold, and star out the words in what they print', ({}, testInfo) => {
  const root = testInfo.outputPath('site');
  const signedSvg = `<svg><desc>by Zorblat, ${ADDRESS}</desc></svg>`;
  // As encodeURIComponent writes an SVG: single quotes and parentheses kept, so the payload runs on past them to the
  // quote that ends the url().
  const encodedSvg = encodeURIComponent(`<svg ${SVG_NAMESPACE}><desc>Call ${PHONE} or ${ADDRESS} (a)</desc></svg>`);
  // A JPEG whose EXIF holds an address.
  const photo = `\xff\xd8\xff\xe1\x00${ADDRESS}\x00\xff\xd9`;
  plantSite(root, {
    // A private word in a file's name, which every message about the file prints.
    'zorblat-plant.txt': [`Call ${PHONE} today.`],
    'review-plant.css': [
      // A private word of two words, wrapped in a block comment.
      '/* Drawn by Glorm',
      ' * Vesh, for the review. */',
      `.mark { background: url(data:image/svg+xml;base64,${btoa(signedSvg)}); }`,
      `.icon { background: url("data:image/svg+xml,${encodedSvg}"); }`,
      `.photo { background: url(data:image/jpeg;base64,${btoa(photo)}); }`,
    ],
  });
  const files = listSiteFiles(root);
  const textFiles = filesWithExtensions(files, TEXT_EXTENSIONS);
  const words = parsePrivateWords(WORDS);
  expect(textFiles.map(file => file.path)).toEqual(['review-plant.css', 'zorblat-plant.txt']);

  const phones = phoneProblems(textFiles, words);
  const textAddresses = addressesOtherThanThePublicOne(addressesInText(textFiles), words);
  const byteAddresses = addressesOtherThanThePublicOne(addressesInBytes(files, textFiles), words);
  const privateWords = privateWordProblems(files, textFiles, words);
  // The phone number in the encoded SVG is found only in what the data URI holds: in the stylesheet's own text, the
  // phone rule blanks an escape of a character outside ASCII (%C2%B7, the middle dot).
  expect(phones).toEqual([
    '***-plant.txt:1: phone number ending in 78',
    'review-plant.css:4, in a data URI: phone number ending in 78',
  ]);
  expect(textAddresses).toEqual([
    'review-plant.css:3, in a data URI: address ***@***.org',
    'review-plant.css:4, in a data URI: address ***@***.org',
  ]);
  expect(byteAddresses).toEqual(['review-plant.css:5, in a data URI: address ***@***.org']);
  expect(privateWords).toEqual([
    'private word 1 of 2 in review-plant.css:1',
    'private word 2 of 2 in the file name ***-plant.txt',
    'private word 2 of 2 in review-plant.css:3, in a data URI',
  ]);
  // Nothing printed spells a planted word, the address, or the phone number's groups.
  const printed = [...phones, ...textAddresses, ...byteAddresses, ...privateWords].join('\n').toLowerCase();
  for (const planted of ['glorm', 'vesh', 'zorblat', 'planted', 'example', '345', '678']) {
    expect(printed, planted).not.toContain(planted);
  }
});
