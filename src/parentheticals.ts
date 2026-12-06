// A short parenthetical, two or three words and at most 24 characters between its parentheses ("(Gaussian, pixel)",
// "(dx, dy, dθ)", "(26 boxes)"), held on one line by no-break spaces, since it reads as one unit: NCHC's hard part read
// "depth-sorted (Gaussian, / pixel) pairs" at 360px, Eurobot's caption "(dx, / dy, dθ)" at 330px, DALABx's tile notes
// "images (26 / boxes)" at 360px, and Meichu's link "GeoLife dataset (Microsoft / Research)" at 340px. A longer one
// may break inside, so the held words always fit a phone's line. Only a parenthetical that starts a word: a call in
// code ("require(obj, act)") is not one. Every page's prose, link label, and caption go through it
// (src/components/Text.astro), and the site guards sweep every page for one across two lines.
const MAX_PARENTHETICAL_LENGTH = 24;

export const keepShortParentheticalsWhole = (text: string) =>
  text.replace(/(?<=^|\s)\(([^()\s]+(?:\s+[^()\s]+){1,2})\)/gu, (parenthetical, inside: string) =>
    inside.length <= MAX_PARENTHETICAL_LENGTH ? parenthetical.replace(/\s+/gu, '\u00a0') : parenthetical,
  );
