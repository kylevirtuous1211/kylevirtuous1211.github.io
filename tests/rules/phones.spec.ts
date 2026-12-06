import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { maskedPhone, phoneSpans } from '../phones';

// The dist guard's copy of the phone rule (tests/phones.ts), run against the cases that tools/tests/test_assets.py
// runs against the Python guards' copy (sitetools.assets.phone_spans), so the two cannot drift apart.

interface PhoneCase {
  why: string;
  // The text, joined from parts so that the file holds no phone number itself.
  text: string[];
  // Each phone the rule finds, in order, joined from parts.
  phones: string[][];
}

test('the TypeScript phone rule finds each shared case exactly where the Python rule does', ({}, testInfo) => {
  const { cases }: { cases: PhoneCase[] } = JSON.parse(
    readFileSync(join(dirname(testInfo.config.configFile!), 'tests', 'phone-cases.json'), 'utf8'),
  );
  // An empty file would pass trivially.
  expect(cases.length).toBeGreaterThan(20);
  const mismatches: string[] = [];
  for (const phoneCase of cases) {
    const text = phoneCase.text.join('');
    const found = phoneSpans(text).map(([start, end]) => text.slice(start, end));
    const expected = phoneCase.phones.map(parts => parts.join(''));
    if (JSON.stringify(found) !== JSON.stringify(expected)) mismatches.push(`${phoneCase.why}: ${JSON.stringify(found)}`);
  }
  expect(mismatches).toEqual([]);
});

test('a phone number is masked down to its last two digits, in ASCII', () => {
  // Joined from parts, like the cases.
  expect(maskedPhone('（＋８８６）' + '　９１２－３４５－６７８')).toBe('ending in 78');
});
