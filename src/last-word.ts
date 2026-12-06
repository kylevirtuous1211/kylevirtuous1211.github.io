// A block's last word held to the word before it by a no-break space, so the block never ends in one word on a line of
// its own: the problem statement, each hard part's body, each Results tile's note, every caption, and the homepage's
// intro and fun fact.
//
// `text-wrap: pretty` keeps most blocks from it, but Chrome takes a last word that fills a third of its line for no
// orphan, so Eurobot's beacon caption read "Team pipeline; I helped calibrate the / homography." at 330 and 340px,
// NCHC's cascade tile note "... the two ends of the seven readouts / measured" from 750 to 770px, and the hard parts
// "implementation on the same / predictions." (DALABx), "one would keep them / comparable." (Meichu), and "to iterate
// on than / fine-tuning." (Butterfly) on phones from 320 to 360px. Until P8f's review fixes a hard part's body held
// only a last word of six letters or digits at most, taking a longer one to fill most of its line; it does not, at
// 320px. No float sits beside these blocks, so the no-break space holds at every width, and two words fit any line from
// 320px.
export const keepLastWordWithPrevious = (text: string) => text.replace(/\s+(\S+)\s*$/u, '\u00a0$1');
