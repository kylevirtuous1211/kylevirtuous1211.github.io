// Draw a numbered-column diagram's SVG (tools/sitetools/diagrams) in Chromium, with the site's DM Sans, as the PNG
// the site shows. Shared by `pnpm diagrams` (scripts/render-diagrams.mjs) and the build test that renders every
// committed diagram (tests/build/diagram-render.spec.ts).
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const DIAGRAM_DIR = path.join(REPO_ROOT, 'src', 'assets', 'diagrams');
export const RECORD_DIR = path.join(REPO_ROOT, 'tools', 'sitetools', 'diagrams', 'rendered');
// Up to twice the drawn size, so the figure stays sharp on a 2x screen and in the lightbox, but never wider than the
// 1600px the site ships an image at: an 870px figure renders at 1600px, about 1.84x.
const MAX_SCALE = 2;
const MAX_PNG_WIDTH = 1600;
export const scaleFor = width => Math.min(MAX_SCALE, MAX_PNG_WIDTH / width);

/** The figure's drawn size in CSS px, from its viewBox. */
export function svgSize(svgPath) {
  const [, width, height] = fs.readFileSync(svgPath, 'utf8').match(/viewBox="0 0 ([0-9.]+) ([0-9.]+)"/);
  return { width: Number(width), height: Number(height) };
}

const FONT_DIR = path.join(REPO_ROOT, 'node_modules', '@fontsource', 'dm-sans', 'files');
const MIME = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp' };
const IMAGE_HREF = /(<image\b[^>]*?\bhref=")([^"]+)(")/g;
// The characters DM Sans's Latin files cover, the only files the render loads: Chrome draws any other character in a
// fallback font, with no warning.
const LATIN_RANGES = fs
  .readFileSync(path.join(FONT_DIR, '..', '400.css'), 'utf8')
  .split('@font-face')
  .find(face => face.includes('files/dm-sans-latin-400-normal.woff2'))
  .match(/unicode-range:([^;]+);/)[1]
  .split(',')
  .map(range => range.trim().replace(/^U\+/, '').split('-').map(hex => parseInt(hex, 16)))
  .map(([start, end = start]) => [start, end]);

export const sha256 = buffer => createHash('sha256').update(buffer).digest('hex');

/** The pictures an SVG draws, as repo-relative paths with forward slashes. */
export function pictures(svgPath) {
  const svg = fs.readFileSync(svgPath, 'utf8');
  return [...svg.matchAll(IMAGE_HREF)].map(([, , href]) =>
    path.relative(REPO_ROOT, path.resolve(path.dirname(svgPath), href)).split(path.sep).join('/'),
  );
}

/**
 * Render `svgPath` in a page of a browser context made with deviceScaleFactor `scaleFor` its width. Its pictures are inlined for
 * the render only, so the committed SVG stays small and points at the reviewed asset files. Returns the PNG, the
 * drawn size in CSS px, and every problem seen: a missing picture, a console warning or error, or text in a font
 * other than DM Sans (Chrome falls back silently when a font lacks a character).
 */
export async function renderSvg(page, svgPath) {
  const complaints = [];
  let svg = fs.readFileSync(svgPath, 'utf8');
  svg = svg.replace(IMAGE_HREF, (whole, before, href, after) => {
    const file = path.resolve(path.dirname(svgPath), href);
    if (!fs.existsSync(file)) {
      complaints.push(`missing picture ${href}`);
      return whole;
    }
    const type = MIME[path.extname(file).toLowerCase()] ?? 'application/octet-stream';
    return `${before}data:${type};base64,${fs.readFileSync(file).toString('base64')}${after}`;
  });
  const faces = [400, 500, 700]
    .flatMap(weight =>
      ['normal', 'italic'].map(style => {
        const url = pathToFileURL(path.join(FONT_DIR, `dm-sans-latin-${weight}-${style}.woff2`)).href;
        return `@font-face{font-family:'DM Sans';font-weight:${weight};font-style:${style};src:url('${url}') format('woff2');}`;
      }),
    )
    .join('\n');
  const wrapper = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'diagram-')), 'render.html');
  fs.writeFileSync(
    wrapper,
    `<!doctype html><html><head><meta charset="utf-8"><style>${faces}\nhtml,body{margin:0}svg{display:block}</style></head><body>${svg}</body></html>`,
  );
  page.on('console', message => {
    if (['warning', 'error'].includes(message.type())) complaints.push(message.text());
  });
  page.on('pageerror', error => complaints.push(String(error)));
  try {
    await page.setViewportSize({ width: 1000, height: 1000 });
    await page.goto(pathToFileURL(wrapper).href);
    await page.evaluate(() => document.fonts.ready);
    const stray = await page.evaluate(latinRanges => {
      const families = new Set(
        [...document.querySelectorAll('svg text, svg tspan')].map(node =>
          getComputedStyle(node).fontFamily.split(',')[0].replace(/["']/g, '').trim(),
        ),
      );
      const bad = [...families].filter(family => family !== 'DM Sans');
      if (!document.fonts.check('16px "DM Sans"')) bad.push('DM Sans (did not load)');
      const text = [...document.querySelectorAll('svg text')].map(node => node.textContent).join('');
      const outside = [...new Set(text)].filter(character => {
        const point = character.codePointAt(0);
        return !latinRanges.some(([start, end]) => point >= start && point <= end);
      });
      if (outside.length) bad.push(`characters outside DM Sans's Latin files: ${outside.join(' ')}`);
      return bad;
    }, LATIN_RANGES);
    if (stray.length) complaints.push('text in a font other than DM Sans: ' + stray.join(', '));
    const svgElement = page.locator('svg').first();
    const box = await svgElement.boundingBox();
    const png = await svgElement.screenshot();
    return { png, width: Math.round(box.width), height: Math.round(box.height), complaints };
  } finally {
    fs.rmSync(path.dirname(wrapper), { recursive: true, force: true });
  }
}
