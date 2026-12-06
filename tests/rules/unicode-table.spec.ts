import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { foldText } from '../fold-text';
import { UNICODE_VERSION } from '../unicode-table';

// The fold reads the table that the Python copy of the rules writes (tests/unicode-table.json), not Node's own Unicode
// data; tools/tests/test_privacy.py checks that the table is what Python writes, and this checks that the TypeScript
// copy reads every code point of it as listed, so the two copies fold every text alike.

test('the TypeScript fold reads each code point as the Python-written table lists it', ({}, testInfo) => {
  const table: { unicode: string; folds: Record<string, string[]> } = JSON.parse(
    readFileSync(join(dirname(testInfo.config.configFile!), 'tests', 'unicode-table.json'), 'utf8'),
  );
  expect(UNICODE_VERSION).toBe(table.unicode);
  const expected = new Map<number, string>();
  for (const [replacement, ranges] of Object.entries(table.folds)) {
    for (const range of ranges) {
      const [first, last] = /^U\+([0-9A-F]{4,6})(?:\.\.U\+([0-9A-F]{4,6}))?$/.exec(range)!.slice(1);
      for (let codePoint = parseInt(first, 16); codePoint <= parseInt(last ?? first, 16); codePoint += 1) {
        expected.set(codePoint, replacement);
      }
    }
  }
  // NFKC folds over a thousand characters to ASCII; far fewer means the table or its reader broke.
  expect(expected.size).toBeGreaterThan(1000);
  const mismatches: string[] = [];
  for (let codePoint = 0x80; codePoint <= 0x10ffff; codePoint += 1) {
    // A lone surrogate is no character.
    if (codePoint >= 0xd800 && codePoint <= 0xdfff) continue;
    const character = String.fromCodePoint(codePoint);
    const folded = foldText(character).folded;
    if (folded !== (expected.get(codePoint) ?? character)) mismatches.push(`U+${codePoint.toString(16).toUpperCase()}`);
  }
  expect(mismatches).toEqual([]);
});
