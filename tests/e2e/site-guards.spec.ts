import { test, expect, type Locator, type Page } from '@playwright/test';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { RECORD_DIR } from '../../scripts/diagram-render.mjs';
import { ROLE_LEAD } from '../../src/role-lead';
import { PAGE_NAMES } from '../../src/page-names';

// Site-wide guards: every page, at every viewport project (desktop 1440x900, laptop 1280x600, mobile 390x844,
// and the two projects that run only this file, small-phone 320x568 and tablet 768x1024). The link crawl and the
// first screen check run in the laptop project alone: links do not depend on the viewport, and the first screen
// is the 1280x600 browser window Kyle shares from a laptop.

const ALL_PAGES = [
  '/',
  '/projects/remain/',
  '/projects/twinworld/',
  '/projects/eurobot/',
  '/projects/dalabx/',
  '/projects/nchc-3dgs/',
  '/projects/meichu/',
  '/projects/butterfly/',
  '/projects/fias/',
];

const PROJECT_SLUGS = ALL_PAGES.filter(path => path.startsWith('/projects/')).map(path => path.split('/')[2]);

// Where a mistyped slug lands: the 404 page, which needs the same layout care as any other.
const NOT_FOUND_PATH = '/projects/not-a-project/';
const PAGES_AND_404 = [...ALL_PAGES, NOT_FOUND_PATH];

// Playwright's scrollIntoViewIfNeeded waits for an element to stop moving, which a photo in the home page's sliding
// reel never does.
const scrollTo = (element: Locator) => element.evaluate(node => node.scrollIntoView({ block: 'center' }));

// Opens a page; the 404 must answer 404, so the guards are known to check the 404 page itself.
async function openPage(page: Page, path: string) {
  const response = await page.goto(path);
  if (path === NOT_FOUND_PATH) expect(response?.status()).toBe(404);
}

for (const path of PAGES_AND_404) {
  test(`${path}: no broken images, no horizontal scroll, images at most 1600px`, async ({ page }) => {
    await openPage(page, path);
    const images = await page.locator('img').all();
    // An empty page would pass trivially; every page but the 404 has a photo, a thumbnail, or a figure.
    if (path !== NOT_FOUND_PATH) expect(images.length).toBeGreaterThan(0);
    for (const image of images) {
      // Scrolled one by one: a single jump to the bottom skips lazy images in the middle of a long page.
      await scrollTo(image);
      await expect
        .poll(() => image.evaluate(element => (element as HTMLImageElement).complete))
        .toBe(true);
      const naturalWidth = await image.evaluate(element => (element as HTMLImageElement).naturalWidth);
      const source = await image.evaluate(element => (element as HTMLImageElement).currentSrc);
      expect(naturalWidth, `${source} did not load`).toBeGreaterThan(0);
      expect(naturalWidth, `${source} is wider than 1600px`).toBeLessThanOrEqual(1600);
    }
    const { scrollWidth, clientWidth } = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
    }));
    expect(scrollWidth, 'the page scrolls sideways').toBeLessThanOrEqual(clientWidth);
  });
}

// An image that has no box until it arrives moves everything below it when it does: on a slow connection a figure's
// caption sat where the figure would be, then jumped down by the figure's height (up to 500px). So every image is held
// back while its box is measured, then let through and measured again once it has loaded.
for (const path of PAGES_AND_404) {
  test(`${path}: every image keeps its box while it loads`, async ({ page }) => {
    let releaseImages = () => {};
    const imagesHeld = new Promise<void>(resolve => (releaseImages = resolve));
    await page.route(/\.(avif|webp|png|jpe?g|gif|svg)$/, async route => {
      await imagesHeld;
      await route.continue();
    });
    // Not `load`, which waits for the images held back.
    const response = await page.goto(path, { waitUntil: 'domcontentloaded' });
    if (path === NOT_FOUND_PATH) expect(response?.status()).toBe(404);
    // The page's layout, not the unstyled one: DOMContentLoaded need not wait for the stylesheets.
    await page.waitForFunction(() =>
      [...document.querySelectorAll<HTMLLinkElement>('link[rel="stylesheet"]')].every(link => link.sheet),
    );
    const imageBoxes = () =>
      page.locator('img').evaluateAll(images =>
        images.map(image => {
          const box = image.getBoundingClientRect();
          return { source: image.getAttribute('src'), width: box.width, height: box.height };
        }),
      );
    const boxesBeforeLoad = await imageBoxes();
    const arrivedEarly = await page.locator('img').evaluateAll(images =>
      images.filter(image => (image as HTMLImageElement).naturalWidth > 0).map(image => image.getAttribute('src')),
    );
    expect(arrivedEarly, 'images that arrived while every image was held back').toEqual([]);

    releaseImages();
    for (const image of await page.locator('img').all()) {
      await scrollTo(image);
      await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).complete)).toBe(true);
    }
    const boxesAfterLoad = await imageBoxes();
    expect(boxesAfterLoad.map(box => box.source)).toEqual(boxesBeforeLoad.map(box => box.source));
    const moved = boxesAfterLoad.flatMap((after, index) => {
      const before = boxesBeforeLoad[index];
      const changed = Math.abs(after.width - before.width) > 1 || Math.abs(after.height - before.height) > 1;
      const size = (box: typeof after) => `${box.width.toFixed(1)}x${box.height.toFixed(1)}`;
      return changed ? [`${after.source}: ${size(before)} before it loaded, ${size(after)} after`] : [];
    });
    expect(moved).toEqual([]);
  });
}

test('every internal link resolves, and every in-page anchor it names exists', async ({ page, request }, testInfo) => {
  test.skip(testInfo.project.name !== 'laptop', 'Links are the same at every viewport, so one project covers them.');
  const hrefs = new Set<string>();
  for (const path of PAGES_AND_404) {
    await openPage(page, path);
    const pageHrefs = await page
      .locator('a[href^="/"]:not([href^="//"])')
      .evaluateAll(links => links.map(link => link.getAttribute('href')!));
    for (const href of pageHrefs) hrefs.add(href);
  }
  // Every page links home and to the projects; a broken selector would find nothing.
  expect(hrefs.size).toBeGreaterThan(ALL_PAGES.length);

  const failures: string[] = [];
  for (const href of [...hrefs].sort()) {
    const [pathname, fragment] = href.split('#');
    const response = await request.get(pathname);
    if (response.status() >= 400) {
      failures.push(`${href}: HTTP ${response.status()}`);
      continue;
    }
    if (!fragment) continue;
    if (!(await response.text()).includes(`id="${fragment}"`)) failures.push(`${href}: no element with id "${fragment}"`);
  }
  expect(failures).toEqual([]);
});

// Every visible text on the open page scored against WCAG AA contrast; one line per problem.
async function contrastProblems(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    // Every computed color as sRGB bytes, drawn on a 1x1 canvas and read back. Chrome gives a computed color
    // as rgb() only when it was written in an sRGB syntax: color-mix() computes to color(srgb ...) with
    // channels from 0 to 1, and oklch() stays oklch(), so reading the numbers out of the string misreads both.
    const canvas = document.createElement('canvas');
    canvas.width = 1;
    canvas.height = 1;
    const context = canvas.getContext('2d', { willReadFrequently: true })!;
    const srgbBytes = (color: string) => {
      // The canvas ignores a color it cannot read and keeps its previous fill. Two different fills before it
      // tell that apart from a color that equals one of them, so the guard fails instead of scoring a stale fill.
      context.fillStyle = '#010203';
      context.fillStyle = color;
      const fillAfterFirstTry = context.fillStyle;
      context.fillStyle = '#040506';
      context.fillStyle = color;
      if (fillAfterFirstTry === '#010203' && context.fillStyle === '#040506') {
        throw new Error(`The contrast guard cannot read the color "${color}"`);
      }
      context.clearRect(0, 0, 1, 1);
      context.fillRect(0, 0, 1, 1);
      const [red, green, blue, alphaByte] = context.getImageData(0, 0, 1, 1).data;
      return { red, green, blue, alpha: alphaByte / 255 };
    };
    // What the text sits on: the backgrounds from the nearest opaque one (or the white canvas, when no ancestor has
    // one) up to the text's own element, each drawn over the ones behind it, as the browser composites them.
    const compositedBackground = (backgroundsFromTheBack: string[]) => {
      context.clearRect(0, 0, 1, 1);
      for (const color of ['rgb(255, 255, 255)', ...backgroundsFromTheBack]) {
        context.fillStyle = color;
        context.fillRect(0, 0, 1, 1);
      }
      const [red, green, blue] = context.getImageData(0, 0, 1, 1).data;
      return { red, green, blue };
    };
    const luminance = ({ red, green, blue }: { red: number; green: number; blue: number }) => {
      const [linearRed, linearGreen, linearBlue] = [red, green, blue].map(channel => {
        const value = channel / 255;
        return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * linearRed + 0.7152 * linearGreen + 0.0722 * linearBlue;
    };
    const problems: string[] = [];
    const checkedElements = new Set<Element>();
    // Every text node, scored in its own element's color: a span styled apart inside a link or a caption
    // counts on its own.
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const text = walker.currentNode.textContent!.trim();
      const element = walker.currentNode.parentElement!;
      if (!text || checkedElements.has(element)) continue;
      checkedElements.add(element);
      if (element.getClientRects().length === 0) continue;
      // Emoji hidden from assistive tech (the badges, the title's) are decoration, which WCAG exempts, and their
      // glyphs bring their own colors. Hidden text with a letter or a digit is scored like any other, as Lighthouse
      // scores it: the 404's outlined numerals, once honey on cream at 1.81:1, cost that page 5 points of
      // Accessibility.
      if (element.closest('[aria-hidden="true"]') && !/[\p{L}\p{N}]/u.test(text)) continue;
      const label = `${element.tagName.toLowerCase()}.${element.className} "${text.slice(0, 30)}"`;
      const style = getComputedStyle(element);
      const foreground = srgbBytes(style.color);
      // A see-through text color or a faded ancestor blends the text toward whatever is behind it, which
      // the ratio below cannot see.
      if (foreground.alpha < 1) problems.push(`${label}: text color alpha ${foreground.alpha.toFixed(2)}`);
      // A translucent background (a pill, a tinted card) is not skipped for the next opaque one behind it: it is
      // composited over it, so dark text on a dark translucent pill fails although the page behind is light.
      const backgrounds: string[] = [];
      let reachedAnOpaqueBackground = false;
      let opacity = 1;
      for (let ancestor: Element | null = element; ancestor; ancestor = ancestor.parentElement) {
        const ancestorStyle = getComputedStyle(ancestor);
        opacity *= Number(ancestorStyle.opacity);
        if (reachedAnOpaqueBackground) continue;
        const { alpha } = srgbBytes(ancestorStyle.backgroundColor);
        if (alpha > 0) backgrounds.push(ancestorStyle.backgroundColor);
        reachedAnOpaqueBackground = alpha === 1;
      }
      if (opacity < 1) problems.push(`${label}: opacity ${opacity.toFixed(2)}`);
      const background = compositedBackground(backgrounds.reverse());
      const [lighter, darker] = [luminance(foreground), luminance(background)].sort((first, second) => second - first);
      const ratio = (lighter + 0.05) / (darker + 0.05);
      // WCAG's large text (24px, or 18.66px bold) needs 3:1; everything else 4.5:1.
      const fontSize = parseFloat(style.fontSize);
      const isLargeText = fontSize >= 24 || (fontSize >= 18.66 && Number(style.fontWeight) >= 700);
      const minimumRatio = isLargeText ? 3 : 4.5;
      if (ratio < minimumRatio) problems.push(`${label}: ${ratio.toFixed(2)}:1, needs ${minimumRatio}:1`);
    }
    // Every page has text; none at all means the walk broke.
    if (checkedElements.size === 0) problems.push('no text found');
    return problems;
  });
}

for (const path of PAGES_AND_404) {
  test(`${path}: every text meets WCAG AA contrast`, async ({ page }) => {
    await openPage(page, path);
    expect(await contrastProblems(page)).toEqual([]);
  });
}

test('the contrast guard reads color-mix() and oklch() text colors, and fails on them at low contrast', async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'laptop', 'Reading a color does not depend on the viewport, so one project covers it.');
  await openPage(page, NOT_FOUND_PATH);
  // Two pale colors, each under 2:1 on the page background, and a dark one that passes. The guard once read
  // the computed color(srgb 0.74 0.69 0.61) of the first as near-black bytes, and passed it.
  await page.locator('main').evaluate(main =>
    main.insertAdjacentHTML(
      'beforeend',
      `<p><a href="/" style="color: color-mix(in srgb, var(--bg) 70%, var(--ink))">planted color-mix link</a></p>
       <p style="color: oklch(0.86 0.03 80)">planted oklch text</p>
       <p style="color: color-mix(in srgb, var(--ink) 90%, var(--bg))">planted dark color-mix text</p>`,
    ),
  );
  // The plants reach the guard in the syntaxes it once misread, not as rgb().
  const computedColors = await page
    .locator('main p:has-text("planted")')
    .evaluateAll(paragraphs => paragraphs.map(paragraph => getComputedStyle(paragraph.querySelector('a') ?? paragraph).color));
  expect(computedColors).toEqual([
    expect.stringMatching(/^color\(srgb /),
    expect.stringMatching(/^oklch\(/),
    expect.stringMatching(/^color\(srgb /),
  ]);
  const plantedProblems = (await contrastProblems(page)).filter(problem => problem.includes('"planted'));
  expect(plantedProblems).toEqual([
    expect.stringMatching(/"planted color-mix link": 1\.\d+:1, needs 4\.5:1$/),
    expect.stringMatching(/"planted oklch text": 1\.\d+:1, needs 4\.5:1$/),
  ]);
});

test('the contrast guard composites a translucent background over what is behind it', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'laptop', 'Compositing does not depend on the viewport, so one project covers it.');
  await openPage(page, NOT_FOUND_PATH);
  // Ink on a mostly-ink pill fails, ink on a faint honey pill passes, and ink on a light pill stacked on another
  // light pill fails: each pill alone would pass (about 5.7:1), but together they darken the page as much as one at
  // 58%. The guard once skipped every translucent background and scored all three against the light page, so it
  // passed them all.
  await page.locator('main').evaluate(main =>
    main.insertAdjacentHTML(
      'beforeend',
      `<p><span style="background: rgb(59 42 30 / 0.85); color: var(--ink)">planted dark pill</span></p>
       <p><span style="background: rgb(224 165 38 / 0.3); color: var(--ink)">planted honey pill</span></p>
       <p style="background: rgb(59 42 30 / 0.35)"><span style="background: rgb(59 42 30 / 0.35); color: var(--ink)"
         >planted stacked pill</span></p>`,
    ),
  );
  const plantedProblems = (await contrastProblems(page)).filter(problem => problem.includes('"planted'));
  expect(plantedProblems).toEqual([
    expect.stringMatching(/"planted dark pill": 1\.\d+:1, needs 4\.5:1$/),
    expect.stringMatching(/"planted stacked pill": [1-3]\.\d+:1, needs 4\.5:1$/),
  ]);
});

// Each line of the title block's fact strip as rendered, read from the boxes of its characters; the role ends it. The
// separators kept for screen readers are not on screen.
async function roleLines(page: Page): Promise<string[]> {
  return page.locator('.project-facts').evaluate(meta => {
    const lineHeight = parseFloat(getComputedStyle(meta).lineHeight);
    const lines: { middle: number; text: string }[] = [];
    const range = document.createRange();
    const walker = document.createTreeWalker(meta, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (node.parentElement!.closest('.sr-sep')) continue;
      for (let index = 0; index < node.textContent!.length; index += 1) {
        range.setStart(node, index);
        range.setEnd(node, index + 1);
        // A hidden character has no box.
        const box = range.getClientRects()[0];
        if (!box) continue;
        const middle = box.top + box.height / 2;
        const line = lines.find(candidate => Math.abs(candidate.middle - middle) < lineHeight / 2);
        if (line) line.text += node.textContent![index];
        else lines.push({ middle, text: node.textContent![index] });
      }
    }
    return lines.sort((first, second) => first.middle - second.middle).map(line => line.text.trim());
  });
}

// CI's Linux Chromium lays text out with another font rasterizer, so a line can come out a few pixels longer or
// shorter than here and wrap differently. The layout guards also run with every glyph about 2% wider and 2% narrower
// (0.01em of letter-spacing; the site sets none), so a line that only just fits fails here instead of first on CI.
const LETTER_SPACINGS = ['normal', '0.01em', '-0.01em'];

// The widths the sweeps below step through: every 10px from 320 to 1440, and 768, the tablet breakpoint (48rem),
// which the 10px steps skip.
const SWEEP_WIDTHS = [...Array.from({ length: (1440 - 320) / 10 + 1 }, (_, index) => 320 + index * 10), 768].sort(
  (first, second) => first - second,
);

async function setLetterSpacing(page: Page, letterSpacing: string) {
  await page.evaluate(spacing => {
    const probe = document.getElementById('letter-spacing-probe') ?? document.head.appendChild(document.createElement('style'));
    probe.id = 'letter-spacing-probe';
    probe.textContent = spacing === 'normal' ? '' : `* { letter-spacing: ${spacing} !important; }`;
  }, letterSpacing);
}

for (const slug of PROJECT_SLUGS) {
  test(`${slug}: each fact in the strip starts at the left edge or one gap after the fact before it, with its rule in the gap`, async ({
    page,
  }, testInfo) => {
    // A fact after the first pulls its rule and gap back with a negative margin, so at the start of a line its text sits
    // on the strip's left edge and its rule falls outside, where the strip clips it. A fact that lost its margin would
    // start a line indented, with its rule showing; one that lost its padding would sit flush against the fact before
    // it, its rule over its first letter. Beside the fact before it, the rule stands in the gap between the two.
    test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
    test.slow();
    await page.goto(`/projects/${slug}/`);
    expect(await page.locator('.project-facts > .fact').count(), 'the result, the period, and the role').toBe(3);
    for (const letterSpacing of LETTER_SPACINGS) {
      await setLetterSpacing(page, letterSpacing);
      for (const width of SWEEP_WIDTHS) {
        await page.setViewportSize({ width, height: 900 });
        const misplaced = await page.locator('.project-facts').evaluate(strip => {
          const probe = strip.appendChild(document.createElement('span'));
          probe.style.cssText = 'position: absolute; width: var(--fact-gap);';
          const gap = probe.getBoundingClientRect().width;
          probe.remove();
          const lineHeight = parseFloat(getComputedStyle(strip).lineHeight);
          const stripLeft = strip.getBoundingClientRect().left;
          const clipped = getComputedStyle(strip).clipPath !== 'none';
          // The boxes of the fact's visible text, in reading order: the separator kept for screen readers has none.
          const textBoxes = (element: Element) => {
            const boxes: DOMRect[] = [];
            const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
            for (let node = walker.nextNode(); node; node = walker.nextNode()) {
              if (node.parentElement!.closest('.sr-sep')) continue;
              const range = document.createRange();
              range.selectNodeContents(node);
              boxes.push(...[...range.getClientRects()].filter(box => box.width > 0));
            }
            return boxes;
          };
          const facts = [...strip.querySelectorAll(':scope > .fact')];
          return facts.slice(1).flatMap((fact, index) => {
            const label = fact.className.replace('fact ', '');
            const first = textBoxes(fact)[0];
            const previous = textBoxes(facts[index]).at(-1);
            if (!first || !previous) return [`${label}: no visible text`];
            const sameLine = Math.abs(first.top + first.height / 2 - (previous.top + previous.height / 2)) < lineHeight / 2;
            const offset = sameLine ? first.left - previous.right - gap : first.left - stripLeft;
            if (Math.abs(offset) > 1) return [`${label} ${sameLine ? 'beside' : 'below'} by ${offset.toFixed(1)}px`];
            const rule = getComputedStyle(fact, '::before');
            if (rule.content === 'none' || rule.display === 'none') return [`${label}: no rule`];
            const ruleLeft = fact.getBoundingClientRect().left + parseFloat(rule.left);
            const ruleRight = ruleLeft + parseFloat(rule.borderLeftWidth);
            if (!sameLine) return ruleRight <= stripLeft && clipped ? [] : [`${label}: rule shows at the start of a line`];
            // Clear of both facts by a quarter of the gap at least, so it reads as a separator and touches neither.
            const clearance = gap / 4;
            return ruleLeft >= previous.right + clearance && ruleRight <= first.left - clearance
              ? []
              : [`${label}: rule from ${(ruleLeft - previous.right).toFixed(1)}px after the fact before it to ${(first.left - ruleRight).toFixed(1)}px before its own text`];
          });
        });
        expect(misplaced, `letter-spacing ${letterSpacing} at ${width}px`).toEqual([]);
      }
    }
  });
}

for (const slug of PROJECT_SLUGS) {
  test(`${slug}: the role's title never breaks across lines`, async ({ page }) => {
    // DALABx's balanced meta line once broke inside its title, "Software / and AI engineering intern", at 1280 and
    // 1440 wide, and Eurobot's and Meichu's at 768. A line breaks before the period, or after the title.
    await page.goto(`/projects/${slug}/`);
    const oneSpaced = (text: string) => text.replace(/\s+/g, ' ').trim();
    const title = oneSpaced(await page.locator('.role-lead').innerText());
    // The title is the role's lead as the schema reads it (ROLE_LEAD): up to and with the role's first comma,
    // semicolon, or full stop, and at most as long as the schema allows, so a selector that broke cannot pass.
    expect(title.match(ROLE_LEAD)?.[0]).toBe(title);
    for (const letterSpacing of LETTER_SPACINGS) {
      await setLetterSpacing(page, letterSpacing);
      const lines = (await roleLines(page)).map(oneSpaced);
      expect(
        lines.some(line => line.includes(title)),
        `letter-spacing ${letterSpacing}: "${title}" in ${JSON.stringify(lines)}`,
      ).toBe(true);
    }
  });
}

for (const slug of PROJECT_SLUGS) {
  test(`${slug}: below a laptop's width, the role breaks between its phrases where each fits a line`, async ({
    page,
  }) => {
    // TwinWorld's and NCHC's balanced role lines once broke inside the sentence after the title ("Solo entry. I built
    // the" / "whole pipeline, ..."), though it fits a line. A phrase is the role's title or a part of the rest up to a
    // full stop or a semicolon (ProjectLayout.astro); one wider than the line may break inside. From 60rem the role is
    // balanced inline text instead, so it stays within two lines on the first screen.
    test.skip(page.viewportSize()!.width >= 960, "A laptop's role is balanced inline text (see ProjectLayout.astro).");
    await page.goto(`/projects/${slug}/`);
    for (const letterSpacing of LETTER_SPACINGS) {
      await setLetterSpacing(page, letterSpacing);
      const brokenPhrases = await page.locator('.project-facts').evaluate(meta => {
        const lineHeight = parseFloat(getComputedStyle(meta).lineHeight);
        // The role's line: on a phone the strip's; wider, the lines beside the sun, as wide as the page title's.
        const probe = meta.appendChild(document.createElement('div'));
        probe.style.cssText = 'height: 0; width: var(--beside-sun);';
        const lineWidth = matchMedia('(max-width: 40rem)').matches ? meta.clientWidth : probe.getBoundingClientRect().width;
        probe.remove();
        const lineCount = (element: Element) => {
          const range = document.createRange();
          range.selectNodeContents(element);
          const lineMiddles: number[] = [];
          for (const box of range.getClientRects()) {
            if (box.width === 0) continue;
            const middle = box.top + box.height / 2;
            if (!lineMiddles.some(other => Math.abs(other - middle) < lineHeight / 2)) lineMiddles.push(middle);
          }
          return lineMiddles.length;
        };
        // A role box that wraps takes the whole line, so a box made narrower by mistake cannot break its phrases.
        const narrowBoxes = [...meta.querySelectorAll<HTMLElement>('.fact-role, .role-detail')].flatMap(box => {
          if (lineCount(box) < 2) return [];
          const boxStyle = getComputedStyle(box);
          const contentWidth = box.clientWidth - parseFloat(boxStyle.paddingLeft) - parseFloat(boxStyle.paddingRight);
          return contentWidth >= lineWidth - 1 ? [] : [`${box.className} ${Math.round(contentWidth)}px wide on a ${Math.round(lineWidth)}px line`];
        });
        const phrases = [...meta.querySelectorAll<HTMLElement>('.role-lead, .role-phrase')];
        return narrowBoxes.concat(phrases.flatMap(phrase => {
          const lines = lineCount(phrase);
          if (lines < 2) return [];
          // How wide the phrase is on one line: a copy of it that may not wrap, beside it so it keeps its weight.
          const copy = phrase.cloneNode(true) as HTMLElement;
          copy.style.cssText = 'position: absolute; visibility: hidden; display: inline; white-space: nowrap;';
          phrase.parentElement!.append(copy);
          const width = copy.getBoundingClientRect().width;
          copy.remove();
          if (width > lineWidth) return [];
          return [`"${phrase.textContent!.trim()}" (${Math.round(width)}px) on ${lines} lines ${Math.round(lineWidth)}px wide`];
        }));
      });
      expect(brokenPhrases, `letter-spacing ${letterSpacing}`).toEqual([]);
    }
  });
}

// The role never ends in one word on a line of its own: Eurobot's ended "calibrate the Central Beacon / homography." on
// a 320px phone, which the block's `text-wrap: pretty` leaves as it is. Nor does a line start with the word that ends a
// phrase: Eurobot's read "4-person camera / team. I built" and NCHC's "with a co-author at / NCHC. I implemented" at
// 320px, and NCHC's did again from 641 to 656px, between the phone layout and the tablet's one box per phrase, while
// this sweep stopped at 640px. The project layout keeps each phrase's last two words together at every width.
for (const slug of PROJECT_SLUGS) {
  test(`${slug}: the role never ends in one word alone, nor starts a line with a phrase's last word`, async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
    // It lays the page out 342 times (three letter spacings at every sweep width): 15 to 19s beside the full suite, and
    // once 31s, past the default timeout.
    test.slow();
    await page.goto(`/projects/${slug}/`);
    // A one-word title ("Researcher.") is a whole phrase, so a line may start with it.
    const title = (await page.locator('.role-lead').innerText()).trim();
    for (const letterSpacing of LETTER_SPACINGS) {
      await setLetterSpacing(page, letterSpacing);
      for (const width of SWEEP_WIDTHS) {
        await page.setViewportSize({ width, height: 900 });
        const lines = await roleLines(page);
        expect(lines.at(-1), `letter-spacing ${letterSpacing} at ${width}px: ${JSON.stringify(lines.slice(-2))}`).toMatch(
          /\S\s+\S/,
        );
        expect(
          // A phrase's last word alone on a line, the rest of the role in its own box below ("4-person camera" / "team." /
          // "I built ..."), as well as at the start of a line that goes on.
          lines.filter(line => /^\S+[.;](\s|$)/u.test(line) && line !== title && !line.startsWith(`${title} `)),
          `letter-spacing ${letterSpacing} at ${width}px: lines that start with a phrase's last word`,
        ).toEqual([]);
      }
    }
  });
}

for (const slug of PROJECT_SLUGS) {
  test(`${slug}: sections in order, and the teaser, or the problem plus a real strip of the figure, on the first screen`, async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'laptop', 'The first screen is the 1280x600 browser window Kyle shares.');
    expect(page.viewportSize()).toEqual({ width: 1280, height: 600 });
    const viewportHeight = page.viewportSize()!.height;
    await page.goto(`/projects/${slug}/`);
    const sectionIds = await page.locator('main section').evaluateAll(sections => sections.map(section => section.id));
    // Only DALABx has a Markdown body, which follows Links as "More" (its backend demo). REMAIN has nothing to demo:
    // its one chart backs up its numbers, under Results. FIAS has no demo until its clip is cleared for the site.
    const sectionOrder = ['problem', 'architecture', 'demo', 'hard-parts', 'results', 'links'].filter(
      section => !(['remain', 'fias'].includes(slug) && section === 'demo'),
    );
    expect(sectionIds).toEqual(slug === 'dalabx' ? [...sectionOrder, 'more'] : sectionOrder);
    // One more line moves the figure down by 23 to 37px, so the first screen must hold with every glyph a little wider
    // and narrower too (LETTER_SPACINGS), as on CI's Linux fonts.
    // A page with a teaser (NCHC, Kyle's request of 2026-11-23) opens on its demo video instead: the whole clip,
    // controls included, shows on the first screen, so Kyle can start it without scrolling.
    const teaser = page.locator('.teaser video');
    if ((await teaser.count()) > 0) {
      for (const letterSpacing of LETTER_SPACINGS) {
        await setLetterSpacing(page, letterSpacing);
        await expect(teaser, `letter-spacing ${letterSpacing}`).toBeInViewport({ ratio: 1 });
      }
      return;
    }
    for (const letterSpacing of LETTER_SPACINGS) {
      await setLetterSpacing(page, letterSpacing);
      await expect(page.locator('#problem'), `letter-spacing ${letterSpacing}`).toBeInViewport({ ratio: 1 });
      // A sliver of the figure is not enough to talk over: its top rows must show above the fold. The
      // architecture figure itself, so a figure added above it cannot stand in for it.
      const minimumVisibleFigureHeight = 120;
      const figureTop = await page
        .locator('#architecture figure img')
        .first()
        .evaluate(image => image.getBoundingClientRect().top);
      expect(viewportHeight - figureTop, `letter-spacing ${letterSpacing}: figure top at ${figureTop}px`).toBeGreaterThanOrEqual(
        minimumVisibleFigureHeight,
      );
    }
  });
}

for (const slug of PROJECT_SLUGS) {
  test(`${slug}: every figure's and clip's caption starts under it and is no wider than it`, async ({ page }) => {
    // A figure or a clip narrower than the column (capped at 75vh tall, or a small source) is centered; at 1280x600
    // the captions of Eurobot's group photo and architecture figures and of Meichu's replay once started at the
    // column's left edge, 23 to 32px left of their images.
    await page.goto(`/projects/${slug}/`);
    const figures = page.locator('main :is(figure.figure, figure.video-demo)');
    expect(await figures.count()).toBeGreaterThan(0);
    const misaligned = await figures.evaluateAll(elements =>
      elements.flatMap(figure => {
        const media = figure.querySelector<HTMLImageElement | HTMLVideoElement>('img, video')!;
        const mediaBox = media.getBoundingClientRect();
        const captionBox = figure.querySelector('figcaption')!.getBoundingClientRect();
        if (Math.abs(captionBox.left - mediaBox.left) <= 1 && captionBox.width <= mediaBox.width + 1) return [];
        const span = (box: DOMRect) => `${Math.round(box.left)} to ${Math.round(box.right)}`;
        const name = media instanceof HTMLImageElement ? media.alt.slice(0, 40) : media.getAttribute('src');
        return [`"${name}...": ${media.localName} ${span(mediaBox)}, caption ${span(captionBox)}`];
      }),
    );
    expect(misaligned).toEqual([]);
  });
}

// The numbered-column figures (tools/sitetools/diagrams) are drawn 870px wide with no text under 12px, and each has a
// render record. A page figure's record says it is 870px wide; a card thumbnail's says 480px.
const PAGE_FIGURE_STEMS = readdirSync(RECORD_DIR)
  .filter(name => name.endsWith('.json'))
  .filter(name => JSON.parse(readFileSync(join(RECORD_DIR, name), 'utf8')).width === 870)
  .map(name => name.slice(0, -'.json'.length));

test('on a laptop every numbered-column figure shows at least 860px wide, so its smallest text stays near 12px', async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'laptop', 'The column is the same width at every viewport from 60rem.');
  const shown = new Map<string, number>();
  for (const slug of PROJECT_SLUGS) {
    await page.goto(`/projects/${slug}/`);
    const images = await page.locator('#architecture figure img').evaluateAll(elements =>
      elements.map(image => ({
        // The src attribute, not currentSrc, which stays empty until a lazy image starts loading.
        file: image.getAttribute('src')!.split('/').pop()!,
        width: image.getBoundingClientRect().width,
      })),
    );
    for (const { file, width } of images) {
      const stem = PAGE_FIGURE_STEMS.find(name => file.startsWith(`${name}.`));
      if (stem) shown.set(stem, width);
    }
  }
  expect([...shown.keys()].sort()).toEqual([...PAGE_FIGURE_STEMS].sort());
  expect([...shown].filter(([, width]) => width < 860)).toEqual([]);
});

const terminalProblems = (blocks: Element[]) =>
  blocks.flatMap(block => {
    const name = `"${block.getAttribute('aria-label')!.slice(0, 40)}..."`;
    if (!block.hasAttribute('data-wrap')) {
      const whiteSpace = getComputedStyle(block).whiteSpace;
      return whiteSpace === 'pre' ? [] : [`${name}: white-space ${whiteSpace}, not pre`];
    }
    if (block.scrollWidth <= block.clientWidth + 1) return [];
    return [`${name}: marked to wrap, but ${block.scrollWidth}px of text in a ${block.clientWidth}px box`];
  });

const terminalLook = (block: Element) => {
  const style = getComputedStyle(block);
  return {
    font: style.font,
    color: style.color,
    background: style.backgroundColor,
    padding: style.padding,
    maxHeight: style.maxHeight,
    overflowY: style.overflowY,
    whiteSpace: style.whiteSpace,
    overflowWrap: style.overflowWrap,
    scrollsSideways: block.scrollWidth > block.clientWidth + 1,
  };
};

for (const slug of PROJECT_SLUGS) {
  test(`${slug}: a terminal block marked to wrap never scrolls sideways, and every other one keeps its lines whole`, async ({
    page,
  }) => {
    await page.goto(`/projects/${slug}/`);
    expect(await page.locator('main pre.terminal').evaluateAll(terminalProblems)).toEqual([]);
  });
}

test('a terminal block marked to wrap fits its box, in the same font, colors, padding, and height cap', async ({ page }) => {
  // Marked by hand on DALABx's CI log, whose longest line runs past any column, so the wrap is tested where it is needed.
  await page.goto('/projects/dalabx/');
  const block = page.locator('main pre.terminal').first();
  const before = await block.evaluate(terminalLook);
  expect(before.scrollsSideways, 'the log is wide enough to need wrapping').toBe(true);
  await block.evaluate(element => element.setAttribute('data-wrap', ''));
  expect(await block.evaluate(terminalLook)).toEqual({
    ...before,
    whiteSpace: 'pre-wrap',
    overflowWrap: 'anywhere',
    scrollsSideways: false,
  });
  expect(await page.locator('main pre.terminal').evaluateAll(terminalProblems)).toEqual([]);
});

for (const slug of PROJECT_SLUGS) {
  test(`${slug}: no caption line ends in a one-letter word, at any width`, async ({ page }, testInfo) => {
    // The rainbow clip's caption once broke after a lone "a" ("striking a / pose") at 1280x600 and on phones; the title
    // block joins a one-letter word to the next one (ProjectLayout.astro), and so does every caption.
    test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
    await page.goto(`/projects/${slug}/`);
    const captions = page.locator('main figcaption');
    expect(await captions.count()).toBeGreaterThan(0);
    for (let width = 320; width <= 1440; width += 20) {
      await page.setViewportSize({ width, height: 900 });
      const lineEnds = await captions.evaluateAll(elements =>
        elements.flatMap(caption => {
          const words: { text: string; top: number }[] = [];
          const walker = document.createTreeWalker(caption, NodeFilter.SHOW_TEXT);
          for (let node = walker.nextNode(); node; node = walker.nextNode()) {
            for (const word of (node.textContent ?? '').matchAll(/\S+/g)) {
              const range = document.createRange();
              range.setStart(node, word.index!);
              range.setEnd(node, word.index! + word[0].length);
              words.push({ text: word[0], top: range.getBoundingClientRect().top });
            }
          }
          return words.flatMap((word, index) => {
            const next = words[index + 1];
            const endsLine = next !== undefined && next.top - word.top > 4;
            return endsLine && /^[\p{L}\p{N}]$/u.test(word.text) ? [`"${word.text} / ${next.text}" in "${caption.textContent!.trim().slice(0, 50)}"`] : [];
          });
        }),
      );
      expect(lineEnds, `at ${width}px`).toEqual([]);
    }
  });
}

// No hyphenated word breaks across lines, on any page at any width: a line that ends in "whole-" or "LERF-" reads like
// a typo, or splits a name. NCHC's demo caption once broke "whole- / object" from 960 to 1440px, TwinWorld's hard parts
// "29- / variant", DALABx's "X- / AnyLabeling", Meichu's caption "training- / window", and Butterfly's "1536- / number",
// each over a wide band of widths. Nor does a numbered label leave its number on the next line: NCHC's hard part read
// "which views Eq. / 7 counts" at 390px, nor a label word ("level / 9" at 350px, "step / 8", "ROS / 2" at 320px), nor a
// number its unit ("10 / cm" on TwinWorld, "5 / pt" and "640 / px" on DALABx). Nor does a number range: P8c's demo
// caption read "levels 0 to / 9" at 320px. Nor a before-and-after pair: an NCHC tile note read "60.8 / → 62.1" at
// 430 and 768px. Nor a score set against another: the same note, reworded, read "62.1 / against 60.8" at 330px. Nor a
// score and the readout it was read at: the demo caption ended "62.1 / at top-3." on a laptop, and the tile note "(at /
// top-3:" at 390px. Nor a metric and its readout: P8g's first tile note read "LERF-OVS mean mIoU / at top-3; PairGS
// reports 60.4" from 950 to 1440px, as if PairGS's 60.4 were read at top-3. Nor a tile note's short closing clause
// (src/closing-clause.ts): with its readout held, the same note read "... at top-3; PairGS / reports 60.4", and
// DALABx's "(26 boxes); about / ±5 pt per metric" from 940 to 1440px. Nor a name and its version: "ScanNet / v2" at
// 370px. Nor a dimension pair: Eurobot's problem read "around a 3 m by / 2 m table" at every width from 940 to 1440px
// and at 320px. Nor a short parenthetical, which reads as one unit: NCHC's "(Gaussian, / pixel)" at 360px, Eurobot's
// "(dx, / dy, dθ)" at 330px, and DALABx's "(26 / boxes)" at 360px. Nor a count out of a total ("8 of / 10"), nor a name
// that reads as one: Eurobot's "Central / Beacon" and "Camera / Onboard" broke in its role, a tile note, and three
// captions (src/page-names.ts). The walk takes every text node in the page, so tile notes and captions are swept with
// the prose. The Text component keeps them all whole (src/components/Text.astro), and the Results tiles keep a note's
// closing clause whole (src/layouts/ProjectLayout.astro); hand-written HTML and Markdown wrap their hyphenated words in
// a no-break span.
for (const path of PAGES_AND_404) {
  test(`${path}: no hyphenated word, numbered label, number range, count, dimension, readout, version, short parenthetical, name, or note's closing clause breaks across lines, at any width`, async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
    await openPage(page, path);
    for (const width of SWEEP_WIDTHS) {
      await page.setViewportSize({ width, height: 900 });
      const { brokenWords, wordsChecked } = await page.evaluate(names => {
        const brokenWords: string[] = [];
        let wordsChecked = 0;
        // The page's text in runs, one per block, each run its text nodes joined: a phrase may cross an inline
        // element's edge (the Text component holds "top-3" in a no-break span of its own, so "62.1 at " and "top-3" are
        // two nodes), but never a block's.
        const runs: { text: string; nodes: { node: Text; start: number }[]; block: Element | null }[] = [];
        let runBlock: Element | null = null;
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode() as Text | null; node; node = walker.nextNode() as Text | null) {
          let block = node.parentElement;
          while (block && ['inline', 'contents'].includes(getComputedStyle(block).display)) block = block.parentElement;
          if (runs.length === 0 || block !== runBlock) runs.push({ text: '', nodes: [], block });
          runBlock = block;
          const run = runs.at(-1)!;
          run.nodes.push({ node, start: run.text.length });
          run.text += node.data;
        }
        // A position in a run as a node and an offset in it: a phrase starts in the node that holds its first
        // character, and ends in the node that holds its last.
        type Run = (typeof runs)[number];
        const startOf = (run: Run, position: number) => {
          const holder = run.nodes.findLast(({ start }) => start <= position)!;
          return [holder.node, position - holder.start] as const;
        };
        const endOf = (run: Run, position: number) => {
          const holder = run.nodes.findLast(({ start }) => start < position)!;
          return [holder.node, position - holder.start] as const;
        };
        for (const run of runs) {
          const { text } = run;
          // A hyphenated word ("LERF-OVS"), a label's abbreviation or a label word with its number ("Eq. 7", "level 9",
          // "ROS 2"), a number with its unit ("10 cm"), a number range ("0.45 to 0.67"), a before-and-after pair
          // ("60.8 → 62.1"), a score set against another ("62.1 against 60.8"), a dimension pair ("3 m by 2 m", "640 x
          // 480"), a readout with the score or the metric before it ("62.1 at top-3", "mIoU at top-3", or "at top-3"
          // alone), a name with its version ("ScanNet v2"), a short parenthetical: two or three words and at most 24
          // characters between the parentheses, that starts a word ("(Gaussian, pixel)", not the code "require(obj,
          // act)"), a count out of a total ("8 of 10"), a name that reads as one ("Central Beacon"), or a tile note's
          // closing clause, after its last semicolon, of at most 24 characters ("PairGS reports 60.4").
          for (const word of [
            ...text.matchAll(/\S+-\S+/g),
            ...text.matchAll(/(?<=^|\s)[A-Z][a-z]{0,3}s?\.\s+\d\S*/gu),
            ...text.matchAll(/(?<=^|\s)(?:levels?|steps?|epochs?|ROS)\s+\d[\d.,]*/gu),
            ...text.matchAll(/\d[\d.,]*\s+(?:cm|mm|px|pt|dB)(?!\p{L})/gu),
            ...text.matchAll(/\d[\d.,]*%?\s+to\s+\d\S*/gu),
            ...text.matchAll(/\d[\d.,]*%?\s+\u2192\s+\d[\d.,]*/gu),
            ...text.matchAll(/\d[\d.,]*%?\s+against\s+\d[\d.,]*/gu),
            ...text.matchAll(/\d[\d.,]*%?\s+of\s+\d[\d.,]*/gu),
            ...text.matchAll(/\d[\d.,]*(?:\s+(?:m|cm|mm|km|px))?\s+(?:by|x|\u00d7)\s+\d[\d.,]*(?:\s+(?:m|cm|mm|km|px)(?![\p{L}\p{N}]))?/gu),
            ...text.matchAll(/(?:(?:\d[\d.,]*%?|(?<![\p{L}\p{N}])m?IoU)\s+)?(?<![\p{L}\p{N}])at\s+top-\d+/gu),
            ...text.matchAll(/(?<=^|\s)\S*[\p{L}\p{N}]\s+v\d[\d.]*(?![\p{L}\p{N}])/gu),
            ...[...text.matchAll(/(?<=^|\s)\(([^()\s]+(?:\s+[^()\s]+){1,2})\)/gu)].filter(match => match[1].length <= 24),
            ...names.flatMap(name => [...text.matchAll(new RegExp(name.split(' ').join('\\s+'), 'gu'))]),
            ...(run.block?.matches('.stat-note')
              ? [...text.matchAll(/(?<=;\s+)[^;]*[^;\s]$/gu)].filter(match => match[0].length <= 24)
              : []),
          ]) {
            const range = document.createRange();
            range.setStart(...startOf(run, word.index!));
            range.setEnd(...endOf(run, word.index! + word[0].length));
            // The top of every line the word's glyphs sit on; a hidden word has none.
            const lineTops: number[] = [];
            for (const rect of range.getClientRects()) {
              if (rect.width > 0 && !lineTops.some(top => Math.abs(top - rect.top) < 4)) lineTops.push(rect.top);
            }
            if (lineTops.length === 0) continue;
            wordsChecked += 1;
            if (lineTops.length > 1) brokenWords.push(word[0]);
          }
        }
        return { brokenWords, wordsChecked };
      }, PAGE_NAMES);
      // Every page but the 404 names a hyphenated word somewhere, so a walk that found none there broke.
      if (path !== NOT_FOUND_PATH) expect(wordsChecked, `${path} at ${width}px: words checked`).toBeGreaterThan(0);
      expect(brokenWords, `${path} at ${width}px: words broken across lines`).toEqual([]);
    }
  });
}

// No paragraph, hard part's title, tile's label or note, or caption ends in one short word on a line of its own, at any
// width: P8b's hard parts did at some 25 widths ("adds nothing to / it." at 390px), and P8c's hard part titles and a
// tile label still did ("Click the splat you / meant" from 320 to 340px, "WBF ensemble, strategy / A" at 500px). Nor
// does the problem, a hard part's body, a tile's note, or a caption end in one long word, since each holds its last word
// to the one before it (src/last-word.ts): Eurobot's beacon caption ended "calibrate the / homography." at 330 and
// 340px, NCHC's cascade note "readouts / measured" from 750 to 770px, and Meichu's second hard part "keep them /
// comparable." from 320 to 350px. A balanced title or label may leave a long last word on its line ("Choosing the /
// backbone" at 320px), as it fills most of it. A caption's last line that holds only a readout ("62.1 / at top-3.") is
// the line-break sweep's to catch, since a score never leaves its readout.
const ORPHAN_MAX_LENGTH = 6;
const HOLDS_LAST_WORD = '#problem p, .hard-parts p, .stat-note, main figcaption, #about .intro, #about .fun-fact';

const orphanedLastWords = (blocks: Locator) =>
  blocks.evaluateAll(
    (elements, { maxLength, holdsLastWord }) =>
      elements.flatMap(element => {
        const words: { text: string; top: number }[] = [];
        const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          for (const word of (node.textContent ?? '').matchAll(/\S+/g)) {
            const range = document.createRange();
            range.setStart(node, word.index!);
            range.setEnd(node, word.index! + word[0].length);
            const box = [...range.getClientRects()].filter(rect => rect.width > 0).at(-1);
            if (box) words.push({ text: word[0], top: box.top });
          }
        }
        if (words.length < 2) return [];
        const last = words.at(-1)!;
        const lastLine = words.filter(word => Math.abs(word.top - last.top) < 4);
        const letters = [...last.text.matchAll(/[\p{L}\p{N}]/gu)].length;
        if (lastLine.length > 1 || (letters > maxLength && !element.matches(holdsLastWord))) return [];
        return [`${element.localName}: "${words.at(-2)!.text} / ${last.text}"`];
      }),
    { maxLength: ORPHAN_MAX_LENGTH, holdsLastWord: HOLDS_LAST_WORD },
  );

test("homepage: the tagline, the two intro lines, and the fun fact never end in a word alone, at any width", async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
  await page.goto('/');
  const blocks = page.locator('.tagline, #about .intro, #about .fun-fact');
  expect(await blocks.count()).toBe(4);
  for (const width of SWEEP_WIDTHS) {
    await page.setViewportSize({ width, height: 900 });
    expect(await orphanedLastWords(blocks), `homepage at ${width}px`).toEqual([]);
  }
});

for (const slug of PROJECT_SLUGS) {
  test(`${slug}: no paragraph, hard part's title, tile, or caption ends in a short word alone, nor prose in any word alone, at any width`, async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
    await page.goto(`/projects/${slug}/`);
    const blocks = page.locator('#problem p, .hard-parts h3, .hard-parts p, .stat dt, .stat-note, main figcaption');
    expect(await blocks.count()).toBeGreaterThan(5);
    for (const width of SWEEP_WIDTHS) {
      await page.setViewportSize({ width, height: 900 });
      const orphans = await orphanedLastWords(blocks);
      expect(orphans, `${slug} at ${width}px`).toEqual([]);
    }
  });
}

// On a phone a hard part's body runs the card's full width under the number and the title (P8c): indented under the
// title it lost 42px of a 236px line on a 320px phone. Every title is then the same distance above its body, one line or
// two: P8c's minimum height on the title left a one-line title twice the gap of a two-line one (16px against 7 at 390px).
// And the body clears the number's circle.
for (const slug of PROJECT_SLUGS) {
  test(`${slug}: on a phone, every hard part's body runs the card's width, as far below its title as the others`, async ({
    page,
  }) => {
    test.skip(page.viewportSize()!.width >= 480, 'Below 30rem; on a wider screen the body is indented under its title.');
    await page.goto(`/projects/${slug}/`);
    const parts = await page.locator('.hard-parts li').evaluateAll(items =>
      items.map(item => {
        const textBoxes = (element: Element) => {
          const range = document.createRange();
          range.selectNodeContents(element);
          return [...range.getClientRects()].filter(rect => rect.width > 0);
        };
        // The item spans the card's content box, the number's circle at its left edge.
        const itemBox = item.getBoundingClientRect();
        const circle = getComputedStyle(item, '::before');
        const body = item.querySelector('p')!;
        return {
          title: item.querySelector('h3')!.textContent!.trim(),
          bodyIndent: body.getBoundingClientRect().left - itemBox.left,
          bodyWidth: body.getBoundingClientRect().width,
          contentWidth: itemBox.width,
          gap: Math.min(...textBoxes(body).map(box => box.top)) - Math.max(...textBoxes(item.querySelector('h3')!).map(box => box.bottom)),
          bodyBelowCircle:
            Math.min(...textBoxes(body).map(box => box.top)) - (itemBox.top + parseFloat(circle.top) + parseFloat(circle.height)),
        };
      }),
    );
    expect(parts.length).toBeGreaterThanOrEqual(3);
    for (const part of parts) {
      expect(Math.abs(part.bodyIndent), `"${part.title}": body indent`).toBeLessThanOrEqual(1);
      expect(part.bodyWidth, `"${part.title}": body width`).toBeGreaterThanOrEqual(part.contentWidth - 1);
      expect(part.bodyBelowCircle, `"${part.title}": body top below the number's circle`).toBeGreaterThanOrEqual(0);
    }
    const gaps = parts.map(part => part.gap);
    expect(Math.max(...gaps) - Math.min(...gaps), `gaps under the titles: ${gaps.map(gap => gap.toFixed(1)).join(', ')}`).toBeLessThanOrEqual(1);
  });
}

// The Results tiles never leave one alone on a last row: on phones, an auto-fit grid once wrapped three tiles as two
// and one, the third beside empty space. Three tiles go three across or one; four go four, two by two, or one; two go
// two or one. Each tile holds its text too, its value on one line ("24.0 → 43.6" once broke after the arrow). Every
// width from 320 to 1440px and 768, not only the screenshots' five: a grid that let three tiles go two across passed
// at those five and left a tile alone from 500 to 710px. And the tiles in a row line up: their labels, values, and notes
// each start level, whatever a label's line count; DALABx's "WBF ensemble, strategy A" took two lines at 500 and 940px
// and set its F1 22px below the values beside it.
for (const slug of PROJECT_SLUGS) {
  test(`${slug}: the Results tiles fill every row, line up, and each holds its text`, async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
    await page.goto(`/projects/${slug}/`);
    const tiles = page.locator('#results .stat');
    expect(await tiles.count()).toBeGreaterThan(1);
    for (const width of SWEEP_WIDTHS) {
      await page.setViewportSize({ width, height: 900 });
      const { rowSizes, unlevel, overflowing, wrappedValues } = await tiles.evaluateAll(elements => {
        const tops: number[] = [];
        const rowSizes: number[] = [];
        const rows: Element[][] = [];
        for (const element of elements) {
          const top = element.getBoundingClientRect().top;
          const row = tops.findIndex(rowTop => Math.abs(rowTop - top) < 2);
          if (row === -1) {
            tops.push(top);
            rowSizes.push(1);
            rows.push([element]);
          } else {
            rowSizes[row] += 1;
            rows[row].push(element);
          }
        }
        // In each row of two or more tiles, the top of each tile's label, value, and note, which must agree within 1px.
        const unlevel = rows.flatMap(row =>
          ['dt', '.stat-value', '.stat-note'].flatMap(selector => {
            const partTops = row.flatMap(tile => {
              const part = tile.querySelector(selector);
              return part ? [part.getBoundingClientRect().top] : [];
            });
            if (partTops.length < 2 || Math.max(...partTops) - Math.min(...partTops) <= 1) return [];
            return [`${selector} tops ${partTops.map(Math.round).join(', ')} in the row of "${row[0].querySelector('dt')!.textContent}"`];
          }),
        );
        const overflowing = elements
          .filter(element => element.scrollWidth > element.clientWidth + 1)
          .map(element => element.querySelector('dt')!.textContent);
        const wrappedValues = elements
          .map(element => element.querySelector('.stat-value')!)
          .filter(value => {
            const range = document.createRange();
            range.selectNodeContents(value);
            return new Set([...range.getClientRects()].map(rect => Math.round(rect.top))).size > 1;
          })
          .map(value => value.textContent);
        return { rowSizes, unlevel, overflowing, wrappedValues };
      });
      expect(rowSizes.at(-1), `${slug} at ${width}px: rows of ${rowSizes.join(', ')} tiles`).toBe(rowSizes[0]);
      expect(unlevel, `${slug} at ${width}px: tiles in a row that do not line up`).toEqual([]);
      expect(overflowing, `${slug} at ${width}px: tiles whose text overflows`).toEqual([]);
      expect(wrappedValues, `${slug} at ${width}px: values on two lines`).toEqual([]);
    }
  });
}

// A phone's title never ends in a short word alone on its line: NCHC's once read "Splatting: Find / Objects by / Name"
// at 390px, since Chrome's `text-wrap: pretty` leaves a title of five lines as it is. A long last word ("Butterflies")
// may take its line alone; it fills most of it.
const SHORT_WORD_LENGTH = 4;

for (const slug of PROJECT_SLUGS) {
  test(`${slug}: on a phone, the title never ends in a short word alone`, async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
    await page.goto(`/projects/${slug}/`);
    const title = page.locator('.project-header h1');
    for (let width = 320; width <= 770; width += 10) {
      await page.setViewportSize({ width, height: 900 });
      const lastLine = await title.evaluate(heading => {
        const words: { text: string; top: number }[] = [];
        const walker = document.createTreeWalker(heading, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          for (const word of (node.textContent ?? '').matchAll(/\S+/g)) {
            const range = document.createRange();
            range.setStart(node, word.index!);
            range.setEnd(node, word.index! + word[0].length);
            words.push({ text: word[0], top: range.getBoundingClientRect().top });
          }
        }
        const lastTop = words.at(-1)!.top;
        return words.filter(word => Math.abs(word.top - lastTop) < 4).map(word => word.text);
      });
      const loneShortWord = lastLine.length === 1 && [...lastLine[0]].length <= SHORT_WORD_LENGTH;
      expect(loneShortWord, `${slug} at ${width}px: the title's last line is "${lastLine.join(' ')}"`).toBe(false);
    }
  });
}

// A title reads in whole phrases on a phone too. Beside a sun 4.5rem wide, P8b's colon break stacked phone titles into
// a word a line: Meichu read "Meichu / Hackathon / 2025: / Dementia / Trajectory / Anomalies" from 320 to 410px,
// Butterfly "2025 / AAAI / NSF HDR / Hackathon: / Hybrid / Butterflies" at 320px, and Eurobot "Robot / Vision" at 320px.
// So no line may hold a lone short word that fits on the line before it or after it, within the same part of the title
// and the width that line has (beside the sun, or the full width below it), unless moving it there leaves another short
// word alone; and at 320px a title takes at most four lines. The emoji counts with the word after it: counted as a word
// of its own, it hid DALABx's "🏭 Wafer / Defects at DALABx" from 645 to 655px. Nor does a name in the title break
// across lines: Butterfly's read "2025 AAAI NSF / HDR Hackathon:" from 340 to 480px, and "2025 AAAI NSF HDR / Hackathon:"
// from 440 to 640px. The names are this test's own, not the heading's list (src/title-names.ts): read from that list, a
// name dropped from it dropped out of the sweep too, and with "NSF HDR" in place of "NSF HDR Hackathon" the sweep
// passed the broken heading, since "Hackathon:" is too long for a lone short word.
const LONE_WORD_MAX_LENGTH = 6;
const MAX_TITLE_LINES_AT_320 = 4;
const TITLE_NAMES_KEPT_WHOLE: Record<string, string[]> = {
  twinworld: ['TwinWorld Challenge'],
  'nchc-3dgs': ['Gaussian Splatting'],
  butterfly: ['NSF HDR Hackathon'],
};

for (const slug of PROJECT_SLUGS) {
  test(`${slug}: a title never leaves a short word alone on a line where it fits beside its neighbors`, async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
    await page.goto(`/projects/${slug}/`);
    const title = page.locator('.project-header h1');
    const names = TITLE_NAMES_KEPT_WHOLE[slug] ?? [];
    // Each name is in the title, so a renamed title cannot pass by leaving its name behind.
    const titleText = (await title.evaluate(heading => heading.textContent!)).replace(/\s+/g, ' ');
    for (const name of names) expect(titleText).toContain(name);
    for (const width of SWEEP_WIDTHS) {
      await page.setViewportSize({ width, height: 900 });
      const { lines, loneWords, brokenNames } = await title.evaluate((heading, { maxLength, names }) => {
        type Line = { words: string[]; top: number; bottom: number; part: Element | null };
        const lines: Line[] = [];
        // Every word with the top of its line, in order, for the names below.
        const words: { text: string; top: number }[] = [];
        let emoji = '';
        const walker = document.createTreeWalker(heading, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          if (node.parentElement!.closest('.title-emoji')) {
            emoji = (node.textContent ?? '').trim();
            continue;
          }
          const part = node.parentElement!.closest('.title-lead, .title-subtitle');
          for (const word of (node.textContent ?? '').matchAll(/\S+/g)) {
            const range = document.createRange();
            range.setStart(node, word.index!);
            range.setEnd(node, word.index! + word[0].length);
            const box = range.getBoundingClientRect();
            words.push({ text: word[0], top: box.top });
            const text = emoji ? `${emoji} ${word[0]}` : word[0];
            emoji = '';
            const line = lines.at(-1);
            if (line && Math.abs(line.top - box.top) < 4) {
              line.words.push(text);
              if (line.part !== part) line.part = null;
            } else lines.push({ words: [text], top: box.top, bottom: box.bottom, part });
          }
        }
        const brokenNames = names.filter(name => {
          const nameWords = name.split(' ');
          return words.some(
            (_, start) =>
              nameWords.every((nameWord, offset) => words[start + offset]?.text.replace(/\p{P}+$/u, '') === nameWord) &&
              nameWords.some((_, offset) => Math.abs(words[start + offset].top - words[start].top) >= 4),
          );
        });
        // The width a line has: the heading's content box, less the floated sun where the line runs beside it.
        const headingBox = heading.getBoundingClientRect();
        const headingStyle = getComputedStyle(heading);
        const contentLeft = headingBox.left + parseFloat(headingStyle.paddingLeft);
        const contentRight = headingBox.right - parseFloat(headingStyle.paddingRight);
        const sun = heading.parentElement!.querySelector('.decor')!;
        const sunBox = sun.getBoundingClientRect();
        const sunStyle = getComputedStyle(sun);
        const sunTop = sunBox.top - parseFloat(sunStyle.marginTop);
        const sunBottom = sunBox.bottom + parseFloat(sunStyle.marginBottom);
        const sunLeft = sunBox.left - parseFloat(sunStyle.marginLeft);
        const widthAt = (line: Line) =>
          (line.bottom > sunTop && line.top < sunBottom ? Math.min(contentRight, sunLeft) : contentRight) - contentLeft;
        // How wide a run of words is on one line, in the part's own font.
        const widthOf = (part: Element, text: string) => {
          const probe = document.createElement('span');
          probe.style.cssText = 'position: absolute; visibility: hidden; white-space: nowrap;';
          probe.textContent = text;
          part.append(probe);
          const probeWidth = probe.getBoundingClientRect().width;
          probe.remove();
          return probeWidth;
        };
        const isShort = (word: string) => [...word.matchAll(/[\p{L}\p{N}]/gu)].length <= maxLength;
        const loneWords = lines.flatMap((line, index) => {
          const [word] = line.words;
          if (line.words.length !== 1 || !isShort(word) || !line.part) return [];
          // A better break: the word joins the line before it or after it, or the next word over joins the word on its
          // line ("Meichu Hackathon / 2025:" could read "Meichu / Hackathon 2025:"), unless that leaves a short word alone
          // where it came from ("Meichu / Hackathon 2025:" stays, since "Meichu Hackathon / 2025:" is no better).
          const before = lines[index - 1]?.part === line.part ? lines[index - 1] : undefined;
          const after = lines[index + 1]?.part === line.part ? lines[index + 1] : undefined;
          const fits = (text: string, where: Line) => widthOf(line.part!, text) <= widthAt(where);
          const leavesAShortWordAlone = (words: string[]) => words.length === 1 && isShort(words[0]);
          const betterBreak =
            (before && fits(`${before.words.join(' ')} ${word}`, before)) ||
            (after && fits(`${word} ${after.words.join(' ')}`, line)) ||
            (before &&
              before.words.length > 1 &&
              !leavesAShortWordAlone(before.words.slice(0, -1)) &&
              fits(`${before.words.at(-1)} ${word}`, line)) ||
            (after &&
              after.words.length > 1 &&
              !leavesAShortWordAlone(after.words.slice(1)) &&
              fits(`${word} ${after.words[0]}`, line));
          return betterBreak ? [word] : [];
        });
        return { lines: lines.map(line => line.words.join(' ')), loneWords, brokenNames };
      }, { maxLength: LONE_WORD_MAX_LENGTH, names });
      expect(loneWords, `${slug} at ${width}px: ${lines.join(' / ')}`).toEqual([]);
      expect(brokenNames, `${slug} at ${width}px: ${lines.join(' / ')}`).toEqual([]);
      if (width === 320) {
        expect(lines.length, `${slug} at 320px: ${lines.join(' / ')}`).toBeLessThanOrEqual(MAX_TITLE_LINES_AT_320);
      }
    }
  });
}

// A "Lead: subtitle" title that takes more than one line ends a line at its colon, at every width: below 48rem NCHC's
// once read "Splatting: Find / Objects / by Name" at 370px, Meichu's "2025: Dementia / Trajectory / Anomalies" at 390px,
// Eurobot's "2026: Robot / Vision" at 320px, and Butterfly's "Hackathon: Hybrid / Butterflies" at 560px, each splitting
// its subtitle. A title on one line ("Eurobot 2026: Robot Vision" on a laptop) needs no break.
for (const slug of PROJECT_SLUGS) {
  test(`${slug}: a "Lead: subtitle" title on two or more lines ends a line at its colon`, async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
    await page.goto(`/projects/${slug}/`);
    const title = page.locator('.project-header h1');
    test.skip(!(await title.innerText()).includes(': '), 'The title has no colon.');
    for (const width of SWEEP_WIDTHS) {
      await page.setViewportSize({ width, height: 900 });
      const lines = await title.evaluate(heading => {
        const words: { text: string; top: number }[] = [];
        const walker = document.createTreeWalker(heading, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          for (const word of (node.textContent ?? '').matchAll(/\S+/g)) {
            const range = document.createRange();
            range.setStart(node, word.index!);
            range.setEnd(node, word.index! + word[0].length);
            words.push({ text: word[0], top: range.getBoundingClientRect().top });
          }
        }
        const lines: { text: string; top: number }[] = [];
        for (const word of words) {
          const line = lines.at(-1);
          if (line && Math.abs(line.top - word.top) < 4) line.text += ` ${word.text}`;
          else lines.push({ ...word });
        }
        return lines.map(line => line.text);
      });
      const colonInsideALine = lines.length > 1 && lines.some(line => /:\s/.test(line));
      expect(colonInsideALine, `${slug} at ${width}px: ${lines.join(' / ')}`).toBe(false);
    }
  });
}
