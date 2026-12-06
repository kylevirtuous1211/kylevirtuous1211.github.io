// Names in a project's title that read as one, so the page's heading never breaks inside one: Butterfly's read
// "2025 AAAI NSF / HDR Hackathon:" at most phone widths, where the badge under it reads "AAAI NSF HDR", and with only
// "NSF HDR" kept whole, "2025 AAAI NSF HDR / Hackathon:" from 440 to 640px, the event's name split; NCHC's read
// "NCHC 3D Gaussian / Splatting:"; and TwinWorld's "ECCV 2026 TwinWorld / Challenge". The project layout joins each
// name's words with no-break spaces in the heading only (not in the page's <title>), and the site guards sweep every
// heading for a name across two lines.
//
// "Meichu Hackathon" stays breakable on purpose, though a phone reads "Meichu / Hackathon 2025:": held whole, it left
// the emoji alone on a 320px phone's first line (five lines, not four) and "2025:" alone on a line of its own from 390
// to 530px, where the held name takes the first line beside the sun and the year no longer fits after it.
export const TITLE_NAMES = ['NSF HDR Hackathon', 'Gaussian Splatting', 'TwinWorld Challenge'];

export const keepTitleNamesWhole = (text: string) =>
  TITLE_NAMES.reduce((joined, name) => joined.replaceAll(name, name.replaceAll(' ', '\u00a0')), text);
