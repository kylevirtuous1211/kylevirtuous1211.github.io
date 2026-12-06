// How the privacy rules read a text (the private words in tests/private-words.ts, the phone numbers in
// tests/phones.ts), as tools/sitetools/privacy.py (fold_text) reads it. A zh-TW input method in its fullwidth mode
// types fullwidth letters, digits, parentheses, and plus signs, and the ideographic space, and an editor's
// autocorrect turns a "-" into an en dash: each character whose NFKC form is one ASCII character becomes that
// character, and each whose NFKC form is a dash becomes "-". So a word or a number typed either way is found as it is
// typed in ASCII. Each character whose NFKC form is another one, a CJK unified ideograph (a Kangxi radical, a
// compatibility ideograph), becomes that ideograph, so a Chinese word written with one is found too. A copy from Word
// or a PDF brings along invisible format characters (a soft hyphen, a zero-width space), which split a word or a
// number without showing: each is dropped. Which characters those are comes from the table that the Python copy writes
// (tests/unicode-table.ts), not from Node's own Unicode data.

import { FOLDS } from './unicode-table';

// The text as the rules read it, and for each of its UTF-16 code units, and one past its end, where in the text it
// came from: a character outside the BMP that folds to ASCII (a mathematical bold letter) is two code units in the
// text and one here, and a dropped character is none.
export function foldText(text: string): { folded: string; origins: number[] } {
  let folded = '';
  const origins: number[] = [];
  let index = 0;
  for (const character of text) {
    const codePoint = character.codePointAt(0)!;
    const replacement = codePoint < 0x80 ? character : (FOLDS.get(codePoint) ?? character);
    folded += replacement;
    for (let unit = 0; unit < replacement.length; unit += 1) origins.push(index);
    index += character.length;
  }
  origins.push(index);
  return { folded, origins };
}

// The span in the text of the folded text's non-empty span [start, end): from its first code unit's origin to just
// after the character its last one came from, so a dropped character inside it is inside, and one before or after it
// is not. As tools/sitetools/privacy.py (FoldedText.source_span) maps one.
export function sourceSpan(text: string, origins: number[], start: number, end: number): [number, number] {
  const lastOrigin = origins[end - 1];
  return [origins[start], lastOrigin + String.fromCodePoint(text.codePointAt(lastOrigin)!).length];
}
