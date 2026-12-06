import { test, expect } from '@playwright/test';
import { keepNumberRangesWhole } from '../../src/number-ranges';

// The pair rules that the Text component applies to every page's prose (src/number-ranges.ts), on text of their own:
// since P8e's review fixes no page holds a before-and-after pair ("60.8 → 62.1"), and since P8f none holds a score set
// against another ("62.1 against 60.8"), so the site guards' line-break sweep would not fail on a regression in either
// rule until new prose brought one back.
const NO_BREAK_SPACE = String.fromCharCode(0xa0);
const held = (text: string) => text.replaceAll(' ', NO_BREAK_SPACE);

test('a before-and-after pair holds together, and the words around it do not', () => {
  expect(keepNumberRangesWhole('rose from 60.8 → 62.1 at top-3')).toBe(`rose from ${held('60.8 → 62.1')} at top-3`);
  expect(keepNumberRangesWhole('ramen 24.0 → 43.6, egg 0.06 → 0.96')).toBe(
    `ramen ${held('24.0 → 43.6')}, egg ${held('0.06 → 0.96')}`,
  );
  // An arrow between words is no pair of numbers.
  expect(keepNumberRangesWhole('click → selected')).toBe('click → selected');
});

test('a score set against another holds together, and the words around it do not', () => {
  expect(keepNumberRangesWhole('scores 62.1 against 60.8 at top-3')).toBe(`scores ${held('62.1 against 60.8')} at top-3`);
  expect(keepNumberRangesWhole('0.387 against 0.350, 9% against 4%')).toBe(
    `${held('0.387 against 0.350')}, ${held('9% against 4%')}`,
  );
  // "against" with a word on either side is ordinary prose, which may break there.
  expect(keepNumberRangesWhole('per query, against 58.4 without them')).toBe('per query, against 58.4 without them');
  expect(keepNumberRangesWhole('60.8 against the paper')).toBe('60.8 against the paper');
});

test('a number range still holds together beside the pairs', () => {
  expect(keepNumberRangesWhole('levels 0 to 9, from 0.45 to 0.67')).toBe(
    `levels ${held('0 to 9')}, from ${held('0.45 to 0.67')}`,
  );
});

test('a count out of a total holds together, and an "of" between words does not', () => {
  expect(keepNumberRangesWhole('9 of 10 scenes, and 4 of 10 at its fourth')).toBe(
    `${held('9 of 10')} scenes, and ${held('4 of 10')} at its fourth`,
  );
  expect(keepNumberRangesWhole('one of 22 prompt-frames, 3 of them')).toBe('one of 22 prompt-frames, 3 of them');
});
