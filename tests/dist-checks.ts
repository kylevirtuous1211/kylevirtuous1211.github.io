// The dist guards' reading and reporting (tests/dist/dist-guards.spec.ts): which files they read and how, where a
// match is, and the message each guard prints for what it finds. Every function takes the files it reads, listed
// from a root directory (listSiteFiles), so tests/rules/dist-checks.spec.ts runs the same code over planted files that
// the dist guards run over dist/, and fails if a message stops masking what it prints or a guard stops reading a file
// whole or what its data URIs hold.

import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { maskedPhone, phoneSpans } from './phones';
import {
  dataUris,
  maskPrivateWords,
  privateWordBytePattern,
  privateWordPattern,
  searchableText,
  wordLabel,
} from './private-words';

export const TEXT_EXTENSIONS = ['.html', '.css', '.js', '.mjs', '.svg', '.xml', '.txt', '.json', '.webmanifest'];
// The one address the site publishes. Private addresses are never named here (this file ships in the
// public repo); the guards allow this address and flag every other.
export const PUBLIC_EMAIL = 'kylechen.ankai@gmail.com';
// Dot-separated labels after the @, so a sentence's final period is not read as part of the domain.
export const EMAIL_PATTERN = /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/;
// The tree guard's BINARY_EMAIL_PATTERN (tools/sitetools/tree_guard.py). In a binary file EMAIL_PATTERN matches
// random bytes, so there an address must look like one people write: two or more ASCII characters before the @,
// ASCII domain labels, and a top-level domain that mail uses.
const MAIL_TOP_LEVEL_DOMAINS = 'com net org edu gov info io ai dev app me co tw cn hk jp kr sg uk de us'.split(' ');
export const BINARY_EMAIL_PATTERN = new RegExp(
  '[A-Za-z0-9][A-Za-z0-9._%+-]*[A-Za-z0-9]@(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\\.)+' +
    `(?:${MAIL_TOP_LEVEL_DOMAINS.join('|')})(?![A-Za-z0-9-])`,
  'i',
);

export interface SiteFile {
  // Forward-slash path relative to the root, as the site serves it.
  path: string;
  absolutePath: string;
}

// Every file under the root, in path order.
export function listSiteFiles(root: string): SiteFile[] {
  return readdirSync(root, { recursive: true })
    .map(relativePath => ({ path: relativePath.replace(/\\/g, '/'), absolutePath: join(root, relativePath) }))
    .filter(file => statSync(file.absolutePath).isFile())
    .sort((first, second) => first.path.localeCompare(second.path));
}

export function filesWithExtensions(files: SiteFile[], extensions: string[]): SiteFile[] {
  return files.filter(file => extensions.some(extension => file.path.endsWith(extension)));
}

// A location ("path:line"), a path, or a URL as a failure prints it, in any guard: with every private word in it
// starred out (maskPrivateWords), since a file's name can hold one, CI logs are public, and GitHub masks only the
// whole secret.
export function shown(location: string, words: string[]): string {
  return maskPrivateWords(location, words);
}

// What a guard reads: a file's content, or what a data URI in a text file holds, and where a match in it is.
export interface Source {
  content: string;
  // The location of a match on this line of the content.
  locationAt: (line: number) => string;
}

// Each file, read whole in the encoding given.
export function fileSources(files: SiteFile[], encoding: 'utf8' | 'latin1'): Source[] {
  return files.map(file => ({
    content: readFileSync(file.absolutePath, encoding),
    locationAt: line => `${file.path}:${line}`,
  }));
}

// The number of the line that `offset` is on.
function lineOf(text: string, offset: number): number {
  return text.slice(0, offset).split('\n').length;
}

const STRICT_UTF8 = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true });

// A payload's text, as the tree guard reads a file (decoded_text in tools/sitetools/tree_guard.py): null when it
// holds a NUL byte or is not UTF-8, which makes it binary.
function payloadText(bytes: Uint8Array): string | null {
  if (bytes.includes(0)) return null;
  try {
    return STRICT_UTF8.decode(bytes);
  } catch {
    return null;
  }
}

// Bytes as a file read as latin1 shows them, one character per byte.
function asLatin1(bytes: Uint8Array): string {
  let text = '';
  for (let start = 0; start < bytes.length; start += 8192) {
    text += String.fromCharCode(...bytes.subarray(start, start + 8192));
  }
  return text;
}

// What the data URIs in the text files hold (dataUris), each at the line of the URI that holds it: a payload that
// decodes as text for the text rules (`kind` "text"), its own data URIs read in turn, and any other, as latin1, for
// the binary rules ("binary"). The text rules read a URI as written, and the private-word rule blanks a base64 one as
// random text, so neither sees what it holds. As the tree guard reads them (tools/sitetools/tree_guard.py).
function dataUriSources(files: SiteFile[], kind: 'text' | 'binary'): Source[] {
  const sources: Source[] = [];
  const read = (text: string, locationOf: (index: number) => string) => {
    for (const uri of dataUris(text)) {
      if (uri.bytes === null) continue;
      const location = locationOf(uri.index);
      const payload = payloadText(uri.bytes);
      if (payload === null) {
        if (kind === 'binary') sources.push({ content: asLatin1(uri.bytes), locationAt: () => location });
        continue;
      }
      if (kind === 'text') sources.push({ content: payload, locationAt: () => location });
      read(payload, () => `${location}, in a data URI`);
    }
  };
  for (const file of files) {
    const text = readFileSync(file.absolutePath, 'utf8');
    read(text, index => `${file.path}:${lineOf(text, index)}, in a data URI`);
  }
  return sources;
}

// The text files read whole, and what their data URIs hold that decodes as text.
export function textSources(textFiles: SiteFile[]): Source[] {
  return [...fileSources(textFiles, 'utf8'), ...dataUriSources(textFiles, 'text')];
}

// The files read as latin1, byte for byte, and what the data URIs in the text files hold that is no text.
export function binarySources(files: SiteFile[], textFiles: SiteFile[]): Source[] {
  return [...fileSources(files, 'latin1'), ...dataUriSources(textFiles, 'binary')];
}

export interface Match {
  // "path:line", or "path:line, in a data URI"
  location: string;
  text: string;
}

// Lists every match in every source, after `prepare` (which must keep every line break), each at the line it starts
// on. Every match, not one per line: Astro writes each page on a single line. The whole source is searched, not line
// by line, so a pattern that spans a line break (a private word of two words wrapped in a comment) is found.
export function matchesIn(
  sources: Source[],
  pattern: RegExp,
  prepare: (content: string) => string = content => content,
): Match[] {
  const globalPattern = new RegExp(pattern.source, pattern.flags.includes('g') ? pattern.flags : `${pattern.flags}g`);
  const matches: Match[] = [];
  for (const source of sources) {
    const content = prepare(source.content);
    // Matches come in order, so each line count goes on from the last one.
    let line = 1;
    let counted = 0;
    for (const match of content.matchAll(globalPattern)) {
      for (let index = counted; index < match.index; index += 1) if (content.charCodeAt(index) === 10) line += 1;
      counted = match.index;
      matches.push({ location: source.locationAt(line), text: match[0] });
    }
  }
  return matches;
}

// The same matches as "path:line: match", which reads well in a failed toEqual([]).
export function findMatches(sources: Source[], pattern: RegExp, words: string[]): string[] {
  return matchesIn(sources, pattern).map(match => `${shown(match.location, words)}: ${match.text}`);
}

// Every phone number in the text files and in what their data URIs hold, by the rule the Python guards and the CV
// redaction use (tests/phones.ts), line by line, as they read a text. A failure message lands in public CI logs, which
// outlive a fix to the file, so a phone number is named by its last two digits (maskedPhone); the location finds it.
export function phoneProblems(textFiles: SiteFile[], words: string[]): string[] {
  const phones: string[] = [];
  for (const source of textSources(textFiles)) {
    source.content.split('\n').forEach((line, index) => {
      for (const [start, end] of phoneSpans(line)) {
        const location = shown(source.locationAt(index + 1), words);
        phones.push(`${location}: phone number ${maskedPhone(line.slice(start, end))}`);
      }
    });
  }
  return phones;
}

// Every address in the text files and in what their data URIs hold (EMAIL_PATTERN), the public one included.
export function addressesInText(textFiles: SiteFile[]): Match[] {
  return matchesIn(textSources(textFiles), EMAIL_PATTERN);
}

// Every address in any file, read byte for byte, and in what the data URIs in the text files hold that is no text
// (BINARY_EMAIL_PATTERN), the public one included.
export function addressesInBytes(files: SiteFile[], textFiles: SiteFile[]): Match[] {
  return matchesIn(binarySources(files, textFiles), BINARY_EMAIL_PATTERN);
}

// Each address but the public one, named by its top-level domain, as tools/sitetools/privacy.py masks one: CI logs are
// public, and the location finds it.
export function addressesOtherThanThePublicOne(matches: Match[], words: string[]): string[] {
  return matches
    .filter(match => match.text.toLowerCase() !== PUBLIC_EMAIL)
    .map(match => `${shown(match.location, words)}: address ***@***.${match.text.split('.').pop()}`);
}

// Every place a private word is found: in a file's name, in a text file or what its data URIs hold, and in the bytes of
// any other file or of a data URI that holds no text. CI logs are public, and GitHub masks only the whole secret, not
// each word in it, so no message may print a word: a problem names the word's place in the list and the file, with
// every word in its path starred out (shown).
export function privateWordProblems(files: SiteFile[], textFiles: SiteFile[], words: string[]): string[] {
  const problems: string[] = [];
  const binaries = files.filter(file => !textFiles.includes(file));
  words.forEach((word, index) => {
    const label = wordLabel(index, words);
    const namePattern = privateWordPattern(word);
    for (const file of files) {
      // A built file's content hash is random and can spell a short word by chance, so it is blanked first, and a
      // name is folded as the text is (searchableText).
      if (namePattern.test(searchableText(file.path))) {
        problems.push(`${label} in the file name ${shown(file.path, words)}`);
      }
    }
    const found = matchesIn(textSources(textFiles), namePattern, searchableText);
    // Read as latin1 so binary files are searched byte for byte: a word can survive in image or video metadata
    // (though not in a PDF's compressed page text, which tools/tests/test_published_pdfs.py reads). Random bytes
    // spell short runs by chance, so a word is searched for only in the encodings that write it in
    // MIN_BINARY_WORD_BYTES or more, and a short word not at all.
    const bytePattern = privateWordBytePattern(word);
    if (bytePattern) found.push(...matchesIn(binarySources(binaries, textFiles), bytePattern));
    for (const match of found) problems.push(`${label} in ${shown(match.location, words)}`);
  });
  return problems;
}
