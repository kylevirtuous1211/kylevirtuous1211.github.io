// A Results tile's note that ends in a short clause, after its last semicolon, holds that clause on one line by no-break
// spaces, so a note of two clauses breaks between them, not inside the second: P8g's first NCHC tile note, once its
// readout stayed with its metric (src/readouts.ts), read "LERF-OVS mean mIoU at top-3; PairGS / reports 60.4" from 950
// to 1440px, and a DALABx note "(26 boxes); about / ±5 pt per metric" from 940 to 1440px. At most 24 characters, as a
// short parenthetical (src/parentheticals.ts), so the held words fit a tile's line at every width; a longer clause may
// break inside. Each tile's note goes through it (src/layouts/ProjectLayout.astro), and the site guards sweep every
// note for a closing clause across two lines.
const MAX_CLOSING_CLAUSE_LENGTH = 24;

export const keepShortClosingClauseWhole = (text: string) =>
  text.replace(/(;\s+)([^;]*[^;\s])(\s*)$/u, (note, separator: string, clause: string, trailing: string) =>
    clause.length <= MAX_CLOSING_CLAUSE_LENGTH ? separator + clause.replace(/\s+/gu, '\u00a0') + trailing : note,
  );
