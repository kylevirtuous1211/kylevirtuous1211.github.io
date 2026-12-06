// A text in parts, with every hyphenated word ("4-person", "LERF-OVS") at an odd index, for the caller to keep whole
// in a no-break span: a line that ends in "4-" or "LERF-" reads like a typo, and splits a name. A no-break space is
// \s too, so a hyphenated word never takes in the one-letter word joined to it (src/one-letter-words.ts).
export const hyphenatedWordsApart = (text: string) => text.split(/(\S+-\S+)/);
