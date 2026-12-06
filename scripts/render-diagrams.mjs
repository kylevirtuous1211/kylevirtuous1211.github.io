// Rebuild the numbered-column diagrams: each module in tools/sitetools/diagrams writes its SVG, Chromium draws the
// PNG the site shows, and a record of both files' hashes and the pictures they use goes to
// tools/sitetools/diagrams/rendered/, where the tools tests check them on every machine, browser or not.
// A module writes every figure it draws at once (wafer writes its page figure and its card), so naming one of them
// rebuilds or checks them all.
//   pnpm diagrams [name ...]          rebuild the named diagrams (all of them by default)
//   pnpm diagrams --check [name ...]  rebuild, fail if a committed SVG or PNG differs, and put the committed SVGs back
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { DIAGRAM_DIR, RECORD_DIR, REPO_ROOT, pictures, renderSvg, scaleFor, sha256, svgSize } from './diagram-render.mjs';

const { chromium } = createRequire(import.meta.url)('@playwright/test');

const args = process.argv.slice(2);
const check = args.includes('--check');
const wanted = args.filter(arg => arg !== '--check');

const python = moduleArgs =>
  execFileSync('uv', ['run', '--directory', 'tools', 'python', '-m', ...moduleArgs], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
  });

const diagrams = python(['sitetools.diagrams.schematic', '--list'])
  .trim()
  .split('\n')
  .map(row => row.trim().split(' '))
  .map(([module, stem]) => ({ module, stem }));
const unknown = wanted.filter(name => !diagrams.some(({ module, stem }) => name === module || name === stem));
if (unknown.length) {
  console.error(`no numbered-column diagram named ${unknown.join(', ')}; known: ${diagrams.map(({ stem }) => stem).join(', ')}`);
  process.exit(2);
}
const chosenModules = new Set(
  diagrams.filter(({ module, stem }) => !wanted.length || wanted.includes(module) || wanted.includes(stem)).map(({ module }) => module),
);

const browser = await chromium.launch();
const problems = [];
// Each of the running module's figures as committed (null where there is none yet), read before the module overwrites
// them, so a check compares against the committed files and puts them back however it ends.
const committed = new Map();

async function rebuild(stem) {
  const svgPath = path.join(DIAGRAM_DIR, `${stem}.svg`);
  const pngPath = path.join(DIAGRAM_DIR, `${stem}.png`);
  const scale = scaleFor(svgSize(svgPath).width);
  const context = await browser.newContext({ deviceScaleFactor: scale });
  const { png, width, height, complaints } = await renderSvg(await context.newPage(), svgPath);
  await context.close();
  problems.push(...complaints.map(complaint => `${stem}: ${complaint}`));
  if (complaints.length) return;
  const freshSvg = fs.readFileSync(svgPath);
  if (check) {
    if (!committed.get(stem) || sha256(freshSvg) !== sha256(committed.get(stem))) {
      problems.push(`${stem}: the module draws a different SVG`);
    }
    if (!fs.existsSync(pngPath) || sha256(png) !== sha256(fs.readFileSync(pngPath))) {
      problems.push(`${stem}: the committed PNG is not what the SVG renders to`);
    }
    console.log(`${stem}: checked`);
    return;
  }
  fs.writeFileSync(pngPath, png);
  const record = {
    svg: sha256(freshSvg),
    png: sha256(png),
    width,
    height,
    scale,
    pictures: Object.fromEntries(pictures(svgPath).map(picture => [picture, sha256(fs.readFileSync(path.join(REPO_ROOT, picture)))])),
  };
  fs.mkdirSync(RECORD_DIR, { recursive: true });
  fs.writeFileSync(path.join(RECORD_DIR, `${stem}.json`), JSON.stringify(record, null, 2) + '\n');
  console.log(`${stem}: ${width}x${height} px, PNG at ${scale.toFixed(3)}x`);
}

try {
  for (const module of chosenModules) {
    const stems = diagrams.filter(entry => entry.module === module).map(({ stem }) => stem);
    committed.clear();
    for (const stem of stems) {
      const svgPath = path.join(DIAGRAM_DIR, `${stem}.svg`);
      committed.set(stem, fs.existsSync(svgPath) ? fs.readFileSync(svgPath) : null);
    }
    try {
      python([`sitetools.diagrams.${module}`]);
      for (const stem of stems) await rebuild(stem);
    } finally {
      if (check) {
        for (const [stem, svg] of committed) {
          const svgPath = path.join(DIAGRAM_DIR, `${stem}.svg`);
          if (svg) fs.writeFileSync(svgPath, svg);
          else fs.rmSync(svgPath, { force: true });
        }
      }
    }
  }
} finally {
  await browser.close();
}
if (problems.length) {
  console.error('problems:\n  ' + problems.join('\n  '));
  process.exit(1);
}
