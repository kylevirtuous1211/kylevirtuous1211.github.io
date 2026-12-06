// A role starts with its title, the phrase up to its first comma, semicolon, or full stop ("Software and AI engineering
// intern;"), which the title block keeps on one line (ProjectLayout.astro). One rule for it, used by the schema
// (src/content.config.ts), the layout, and the site guard (tests/e2e/site-guards.spec.ts), so they cannot disagree on
// where a title ends or how long it may be.
//
// A length cannot promise a width. DALABx's title, the longest on the site at 34 characters before its semicolon, is
// 258px wide on a 320px phone's 280px line (264px with the site guard's wider glyphs), but 34 characters with more
// capitals and wide letters reach 292px and wrap. So the schema stops at build time, with a message that names the
// rule, a title that no phone fits, and the site guard, which lays out every real title at every viewport, is what
// keeps each one on one line.
export const ROLE_TITLE_MAX_LENGTH = 34;

// The title, its comma, semicolon, or full stop included; a role that does not start with one does not match.
export const ROLE_LEAD = new RegExp(`^.{1,${ROLE_TITLE_MAX_LENGTH}}?[,;.](?=\\s|$)`, 'u');
