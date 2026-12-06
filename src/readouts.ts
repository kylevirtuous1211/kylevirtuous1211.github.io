// A score and the readout it was read at ("62.1 at top-3"), or the metric read there ("mIoU at top-3"), held together
// by no-break spaces, and the readout itself ("at top-3") when neither comes before it, so a line never ends in the
// score, the metric, or "at" with the readout on the next: P8d's NCHC demo caption ended "58.5 against 62.1 / at
// top-3." on every laptop and desktop, a tile note read "(at / top-3:" at 390px, and P8g's first tile note read
// "LERF-OVS mean mIoU / at top-3; PairGS reports 60.4" from 950 to 1440px, as if PairGS's 60.4 were read at top-3.
// Every page's prose and caption go through it (src/components/Text.astro), and the site guards sweep every page for a
// readout across two lines.
export const keepReadoutsWithScores = (text: string) =>
  text
    .replace(/(?<![\p{L}\p{N}])at\s+(?=top-\d)/gu, 'at\u00a0')
    .replace(/(\d[\d.,]*%?|(?<![\p{L}\p{N}])m?IoU)\s+(?=at\u00a0top-\d)/gu, '$1\u00a0');
