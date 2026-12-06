import { test, expect } from '@playwright/test';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import {
  TEXT_EXTENSIONS,
  addressesInBytes,
  addressesInText,
  addressesOtherThanThePublicOne,
  fileSources,
  filesWithExtensions,
  findMatches,
  listSiteFiles,
  phoneProblems,
  privateWordProblems,
  shown,
  textSources,
  type SiteFile,
} from '../dist-checks';
import { PRIVATE_WORDS_ENV, privateWords, privateWordsRequired } from '../private-words';

// Guards over the built site in dist/, which Playwright's webServer builds before any test runs.
// Each reads the files with Node fs, so it checks exactly what GitHub Pages would serve; the image width guard
// also has the browser decode each image file it lists. How a guard reads the files and what it prints is in
// tests/dist-checks.ts, which tests/rules/dist-checks.spec.ts runs over planted files: dist/ holds nothing to find.

const SITE_ORIGIN = 'https://kylevirtuous1211.github.io/';
const MAX_VIDEO_BYTES = 10 * 1024 * 1024;
const MAX_IMAGE_WIDTH = 1600;

let distFiles: SiteFile[] = [];
let root = '';
let publicRoot = '';
// What every location, path, and URL a guard prints is masked with (shown). A word list that does not parse fails
// here, before anything is printed, naming the word by its place.
let words: string[] = [];

test.beforeAll(({}, testInfo) => {
  root = join(dirname(testInfo.config.configFile!), 'dist');
  publicRoot = join(dirname(testInfo.config.configFile!), 'public');
  expect(existsSync(join(root, 'index.html')), 'dist/ is not built').toBe(true);
  distFiles = listSiteFiles(root);
  words = privateWords();
});

function htmlFiles(): SiteFile[] {
  const pages = filesWithExtensions(distFiles, ['.html']);
  // The homepage, six project pages, and the 404; fewer means the build or the listing broke.
  expect(pages.length).toBeGreaterThanOrEqual(8);
  return pages;
}

function textFiles(): SiteFile[] {
  const otherExtensions = TEXT_EXTENSIONS.filter(extension => extension !== '.html');
  return [...htmlFiles(), ...filesWithExtensions(distFiles, otherExtensions)];
}

test('no em dash in any page', () => {
  // The character is written as an escape: it may not appear anywhere in the repo either.
  // Astro keeps HTML entities as written, and a browser shows each of these as an em dash.
  expect(findMatches(textSources(htmlFiles()), /\u2014|&mdash;|&#0*8212;|&#x0*2014;/i, words)).toEqual([]);
});

test('no phone number in any page or text asset', () => {
  expect(phoneProblems(textFiles(), words)).toEqual([]);
});

test('no tel: link in any page or text asset', () => {
  // A tel: link dials a number however its digits are written, so no phone pattern is needed to flag it.
  expect(findMatches(textSources(textFiles()), /\bhref\s*=\s*["']?\s*tel:/i, words)).toEqual([]);
});

test('every email address in a page or text asset is the public one', () => {
  const addresses = addressesInText(textFiles());
  // The footer on every page links the public address; none at all means the pattern broke.
  expect(addresses.length).toBeGreaterThanOrEqual(8);
  expect(addressesOtherThanThePublicOne(addresses, words)).toEqual([]);
});

test('every address in any file, binary files included, is the public one', () => {
  // Read as latin1 so images and PDFs are searched byte for byte: their metadata and bookmarks are stored
  // uncompressed. Text inside a PDF's pages is compressed, so tools/tests/test_published_pdfs.py reads that.
  const addresses = addressesInBytes(distFiles, textFiles());
  // The CV and every page hold the public address; none at all means the pattern broke.
  expect(addresses.length).toBeGreaterThanOrEqual(8);
  expect(addressesOtherThanThePublicOne(addresses, words)).toEqual([]);
});

test('every PDF in dist is a byte-for-byte copy of the one in public/, whose text the tools tests check', () => {
  // No byte search here can read a PDF's page text, so tools/tests/test_published_pdfs.py extracts the text
  // of every PDF the repo holds and checks it for phone numbers, addresses, and private words. A PDF from anywhere
  // else would skip that check. A PDF is told by its bytes, whatever its name ("scan.PDF"), as the tools tests tell
  // one (media_kind in tools/sitetools/media_metadata.py): a PDF reader looks for its header in the first kilobyte.
  const pdfs = distFiles.filter(file => readFileSync(file.absolutePath, 'latin1').slice(0, 1024).includes('%PDF-'));
  // The CV and the TwinWorld factsheet; none at all means the listing broke.
  expect(pdfs.length).toBeGreaterThanOrEqual(2);
  const notCopies = pdfs
    .filter(pdf => {
      const source = join(publicRoot, pdf.path);
      return !existsSync(source) || readFileSync(source, 'latin1') !== readFileSync(pdf.absolutePath, 'latin1');
    })
    .map(pdf => shown(pdf.path, words));
  expect(notCopies).toEqual([]);
});

// A photo that must never be published is found by its file name, which is one of the private words: naming it here
// would tell anyone reading this public repo that it exists.
test('no private word in any file name or file, binary files included', () => {
  test.skip(
    words.length === 0 && !privateWordsRequired(),
    `set ${PRIVATE_WORDS_ENV} (comma-separated) to search dist/ for the private words`,
  );
  expect(words.length, `${PRIVATE_WORDS_ENV} is empty; CI sets it from the repository secret of that name`).toBeGreaterThan(
    0,
  );
  // A count, never a word: a list that is not comma-separated shows in the log as fewer words than the secret holds.
  console.log(`dist guard, private words: searching for ${words.length}`);
  expect(privateWordProblems(distFiles, textFiles(), words)).toEqual([]);
});

test('no placeholder copy (TODO, TBD, lorem) in any page', () => {
  expect(findMatches(textSources(htmlFiles()), /\bTODO\b|\bTBD\b|lorem/i, words)).toEqual([]);
});

test('every video is at most 10 MB', () => {
  const videos = filesWithExtensions(distFiles, ['.mp4']);
  // Meichu and Eurobot ship demo videos; none at all means the listing broke.
  expect(videos.length).toBeGreaterThan(0);
  const oversized = videos
    .map(video => ({ path: video.path, bytes: statSync(video.absolutePath).size }))
    .filter(video => video.bytes > MAX_VIDEO_BYTES)
    .map(video => `${shown(video.path, words)}: ${(video.bytes / 1024 / 1024).toFixed(1)} MB`);
  expect(oversized).toEqual([]);
});

test('every raster image in dist is at most 1600px wide', async ({ page }) => {
  // Every file, not only the srcset candidate a page loads at some viewport: the other candidates, the
  // full-size images the figure lightbox links to, video posters, and og:images too.
  const images = filesWithExtensions(distFiles, ['.avif', '.gif', '.jpeg', '.jpg', '.png', '.webp']);
  // Every page has photos or figures; none at all means the listing broke.
  expect(images.length).toBeGreaterThan(0);
  await page.goto('/');
  // The browser decodes each file as a visitor's would, so every format the site serves is covered.
  const widths = await page.evaluate(
    paths =>
      Promise.all(
        paths.map(async path => {
          const image = new Image();
          image.src = encodeURI(`/${path}`);
          try {
            await image.decode();
          } catch {
            return { path, width: 0 };
          }
          return { path, width: image.naturalWidth };
        }),
      ),
    images.map(image => image.path),
  );
  const undecoded = widths.filter(image => image.width === 0).map(image => shown(image.path, words));
  expect(undecoded, 'images that did not decode').toEqual([]);
  const oversized = widths.filter(image => image.width > MAX_IMAGE_WIDTH);
  expect(oversized.map(image => `${shown(image.path, words)}: ${image.width}px`)).toEqual([]);
});

test('every og:image is an absolute site URL whose file is in dist', () => {
  const ogImagePattern = /<meta property="og:image" content="([^"]*)"/g;
  const problems: string[] = [];
  let ogImageCount = 0;
  for (const page of htmlFiles()) {
    for (const [, url] of readFileSync(page.absolutePath, 'utf8').matchAll(ogImagePattern)) {
      ogImageCount += 1;
      if (!url.startsWith(SITE_ORIGIN)) {
        problems.push(`${shown(page.path, words)}: ${shown(url, words)} is not under ${SITE_ORIGIN}`);
        continue;
      }
      const servedPath = decodeURIComponent(url.slice(SITE_ORIGIN.length).split(/[?#]/)[0]);
      if (!existsSync(join(root, servedPath))) {
        problems.push(`${shown(page.path, words)}: ${shown(url, words)} has no file in dist/`);
      }
    }
  }
  // Every project page passes its thumbnail as the og:image.
  expect(ogImageCount).toBeGreaterThanOrEqual(6);
  expect(problems).toEqual([]);
});

test('every preloaded font is a file in dist that a stylesheet asks for', () => {
  const preloadPattern = /<link rel="preload" href="([^"]*)" as="font"/g;
  const stylesheets = filesWithExtensions(distFiles, ['.css'])
    .map(file => readFileSync(file.absolutePath, 'utf8'))
    .join('\n');
  const problems: string[] = [];
  let preloadCount = 0;
  for (const page of htmlFiles()) {
    for (const [, href] of readFileSync(page.absolutePath, 'utf8').matchAll(preloadPattern)) {
      preloadCount += 1;
      if (!existsSync(join(root, href))) {
        problems.push(`${shown(page.path, words)}: ${shown(href, words)} has no file in dist/`);
      }
      // A preload no @font-face uses is a wasted download, and Chrome warns about it in the console.
      if (!stylesheets.includes(`url(${href})`)) {
        problems.push(`${shown(page.path, words)}: no stylesheet uses ${shown(href, words)}`);
      }
    }
  }
  // Fraunces, DM Sans 400, and DM Sans 600 on every page.
  expect(preloadCount).toBeGreaterThanOrEqual(3 * 8);
  expect(problems).toEqual([]);
});

test('no flag emoji in any page', () => {
  // Flags are pairs of regional indicator letters; Windows has no flag glyphs and shows the bare letters
  // (the Japanese flag reads "JP"), and Kyle may screen-share from Windows.
  expect(findMatches(fileSources(htmlFiles(), 'utf8'), /[\u{1F1E6}-\u{1F1FF}]{2}/u, words)).toEqual([]);
});
