// A one-letter word ("I", "a", "2") joined to the next one by a no-break space, so no line ends in it: the title
// block's balanced lines would otherwise end in a lone "I" ("camera team. I / built Camera Onboard"), and a caption
// in a lone "a" ("striking a / pose"). Used by the project layout and by every component with a caption.
export const keepOneLetterWordsWithNext = (text: string) => text.replace(/(?<=^|\s)(\S)\s+/gu, '$1\u00a0');
// A text's last word, when it is one letter or digit ("strategy A"), joined to the word before it, so it never takes a
// line alone: DALABx's tile label read "WBF ensemble, strategy / A" at 500 and 940px.
export const keepLastOneLetterWordWithPrevious = (text: string) =>
  text.replace(/\s+([\p{L}\p{N}]\p{P}?)$/u, '\u00a0$1');
