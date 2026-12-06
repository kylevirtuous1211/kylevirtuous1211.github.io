// What the Unicode data decides for the privacy rules (the fold in tests/fold-text.ts, and what a listed word may not
// hold, start, or end with in tests/private-words.ts), read from tests/unicode-table.json, which tools/sitetools/privacy.py writes from
// Python's Unicode data. Node has its own, often a newer version than Python's, so asking Node (String.normalize, or
// a \p{...} class) would read some texts differently from the Python guards; reading one table keeps the two copies
// of the rules the same, and tools/tests/test_privacy.py fails when the table is not what Python writes.

import table from './unicode-table.json' with { type: 'json' };

// "U+FF10" or "U+FF10..U+FF19", inclusive, as the table writes code points.
function codePoints(ranges: string[]): number[] {
  return ranges.flatMap(range => {
    const [first, last = first] = range.split('..').map(codePoint => Number.parseInt(codePoint.slice(2), 16));
    return Array.from({ length: last - first + 1 }, (_unused, offset) => first + offset);
  });
}

// The Unicode version the table was written from.
export const UNICODE_VERSION: string = table.unicode;

// Each code point the fold replaces, and what it reads it as.
export const FOLDS: ReadonlyMap<number, string> = new Map(
  Object.entries(table.folds as Record<string, string[]>).flatMap(([replacement, ranges]) =>
    codePoints(ranges).map(codePoint => [codePoint, replacement] as const),
  ),
);

// The code points a listed word may not hold (a line break, a tab, a semicolon, an invisible character, a space other
// than the plain one).
export const MISFORMATTED_CODE_POINTS: ReadonlySet<number> = new Set(codePoints(table.misformatted));

// The code points a listed word may not start or end with (a quote or a bracket, in any width).
export const QUOTE_AND_BRACKET_CODE_POINTS: ReadonlySet<number> = new Set(codePoints(table.quotes_and_brackets));

// The code points a listed word may not start or end with either (a full stop, in any width).
export const FULL_STOP_CODE_POINTS: ReadonlySet<number> = new Set(codePoints(table.full_stops));

// The code points stripped from both ends of a listed word (every space and line break).
export const SPACE_CODE_POINTS: ReadonlySet<number> = new Set(codePoints(table.spaces));
