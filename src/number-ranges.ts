// A number range ("0.45 to 0.67", "levels 0 to 9"), a before-and-after pair ("60.8 → 62.1"), a score set against
// another ("62.1 against 60.8"), or a count out of a total ("8 of 10") held together by no-break spaces, so no line
// ends in "0 to" or "60.8" with the rest on the next, nor starts with the arrow: P8c's NCHC demo caption read "levels 0
// to / 9" at 320px, four other pages broke a range of scores the same way, a P8d tile note read "60.8 / → 62.1" at
// 430 and 768px, and P8e's read "62.1 / against 60.8" at 330px; a count reads as one number too. And a dimension pair,
// each number with its unit if it has one ("3 m by 2 m", "640 x 480", "640 × 480"): Eurobot's problem read "around a 3
// m by / 2 m table" at every width from 940 to 1440px.
const DIMENSION_PAIR =
  /\d[\d.,]*(?:\s+(?:m|cm|mm|km|px))?\s+(?:by|x|\u00d7)\s+\d[\d.,]*(?:\s+(?:m|cm|mm|km|px)(?![\p{L}\p{N}]))?/gu;

export const keepNumberRangesWhole = (text: string) =>
  text
    .replace(/(\d[\d.,]*%?)\s+(to|against|of|\u2192)\s+(?=\d)/gu, '$1\u00a0$2\u00a0')
    .replace(DIMENSION_PAIR, pair => pair.replace(/\s+/gu, '\u00a0'));
