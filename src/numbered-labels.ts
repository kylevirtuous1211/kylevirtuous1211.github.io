// A numbered label joined to its number by a no-break space, so no line ends in the label with its number on the next:
// an abbreviation ("Eq. 7", "Fig. 2"; at 390px NCHC's hard part read "which views Eq. / 7 counts"), a label word
// ("level 9", "step 8", "epoch 23", "ROS 2"; NCHC's demo caption read "level / 9" at 350px and Eurobot's hard part
// "ROS / 2" at 320px), a number's unit ("10 cm", "5 pt", "640 px", "16 dB"; TwinWorld read "10 / cm" at 380px), and a
// name's version ("ScanNet v2"; NCHC's hard part read "on ScanNet / v2" at 370px).
export const keepNumberedLabelsWhole = (text: string) =>
  text
    .replace(/(?<=^|\s)([A-Z][a-z]{0,3}s?\.)\s+(?=\d)/gu, '$1\u00a0')
    .replace(/(?<=^|\s)(levels?|steps?|epochs?|ROS)\s+(?=\d)/gu, '$1\u00a0')
    .replace(/(\d)\s+(?=(?:cm|mm|px|pt|dB)(?!\p{L}))/gu, '$1\u00a0')
    .replace(/(?<=[\p{L}\p{N}])\s+(?=v\d[\d.]*(?![\p{L}\p{N}]))/gu, '\u00a0');
