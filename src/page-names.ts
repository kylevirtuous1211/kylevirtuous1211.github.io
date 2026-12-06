// Names on a project page that read as one, so no line of its prose, captions, tiles, or role breaks inside one:
// Eurobot's role read "calibrate the Central / Beacon homography." from 320 to 400px and at 700 and 710px, and "I built
// Camera / Onboard, SolvePnP" from 460 to 590px; its tile note "two subsystems, Central / Beacon" at 320px and from 780
// to 830px; and its captions "a Central / Beacon that" from 390 to 440px, "and Camera / Onboard on the robot." from 420
// to 440px and 730 to 800px, and "what the Central / Beacon tracks," at 390 and 400px and from 670 to 720px. The Text
// component and the project layout's role join each name's words with no-break spaces, and the site guards' line-break
// sweep checks every page's text for a name across two lines. A project's title keeps its own names whole
// (src/title-names.ts).
export const PAGE_NAMES = ['Central Beacon', 'Camera Onboard'];

export const keepPageNamesWhole = (text: string) =>
  PAGE_NAMES.reduce((joined, name) => joined.replaceAll(name, name.replaceAll(' ', '\u00a0')), text);
