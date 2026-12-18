import { test, expect, type Page } from '@playwright/test';

test('footer links are exact', async ({ page }) => {
  await page.goto('/');
  const footer = page.locator('footer');
  await expect(page.locator('a[href*="instagram.com"]')).toHaveCount(0);
  await expect(footer.getByRole('link', { name: /linkedin/i })).toHaveAttribute('href', 'https://www.linkedin.com/in/kyle-chen-64aa7b276/');
  await expect(footer.getByRole('link', { name: /email|gmail/i })).toHaveAttribute('href', 'mailto:kylechen.ankai@gmail.com');
  await expect(footer.getByRole('link', { name: /github/i })).toHaveAttribute('href', 'https://github.com/kylevirtuous1211');
  await expect(footer.getByRole('link', { name: /cv|resume/i })).toHaveAttribute('href', '/An_Kai_Chen_Resume.pdf');
});

test('project cards follow the collection order and link to their pages', async ({ page }) => {
  await page.goto('/');
  const hrefs = await page.locator('[data-project-card] a').evaluateAll(links => links.map(link => link.getAttribute('href')));
  const expected = ['/projects/remain/', '/projects/eurobot/', '/projects/twinworld/', '/projects/nchc-3dgs/',
                    '/projects/dalabx/', '/projects/meichu/', '/projects/butterfly/', '/projects/fias/'];
  // An empty grid would match the filtered list trivially; TwinWorld exists, so there is at least one card.
  expect(hrefs.length).toBeGreaterThan(0);
  expect(hrefs).toEqual(expected.filter(href => hrefs.includes(href)));
});

test('each project card shows its thumbnail, title, and badge', async ({ page }) => {
  await page.goto('/');
  const twinWorldCard = page.locator('[data-project-card]').filter({ has: page.locator('a[href="/projects/twinworld/"]') });
  await expect(twinWorldCard).toContainText('3D city from drone photos');
  await expect(twinWorldCard).toContainText('🏅 4th, ECCV 2026 TwinWorld');
  await expect(twinWorldCard.locator('img')).toHaveAttribute('alt', /.+/);
});

test('hero greets and shows the Louvre photo, loaded first', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('h1')).toContainText("I'm Kyle");
  const photo = page.locator('.hero img');
  await expect(photo).toHaveAttribute('alt', "Kyle looking up in front of the Louvre's glass pyramid.");
  // The page's largest image in the first screen, so it is fetched first and never lazily.
  await expect(photo).toHaveAttribute('loading', 'eager');
  await expect(photo).toHaveAttribute('fetchpriority', 'high');
  await expect(photo).toHaveJSProperty('complete', true);
  // Every size the browser may pick is the Louvre photo, and so is the one it picked.
  const sources = await photo.evaluate((image: HTMLImageElement) => [
    image.currentSrc,
    image.src,
    ...image.srcset.split(',').map(candidate => candidate.trim().split(' ')[0]),
  ]);
  expect(sources.length).toBeGreaterThan(2);
  for (const source of sources) expect(source).toMatch(/\/me-louvre-pyramid\.[^/]+$/);
  // The photo is cropped to the arch's 3:4, so `object-fit: cover` cuts none of it at any width. The file the browser
  // picked is read on its own: the element's natural size is in CSS pixels, rounded, once a srcset picks a file.
  const ratio = await photo.evaluate(async (image: HTMLImageElement) => {
    const file = new Image();
    file.src = image.currentSrc;
    await file.decode();
    return file.naturalWidth / file.naturalHeight;
  });
  expect(ratio).toBeCloseTo(3 / 4, 3);
});

test('homepage sections come in their designed order', async ({ page }) => {
  await page.goto('/');
  const headings = await page.locator('main h2').allInnerTexts();
  expect(headings).toEqual([
    '👀 Who is this guy?',
    '🗺️ Projects that I enjoyed doing',
    '📄 Papers',
    '📚 Teaching',
    '🔭 Ongoing projects',
    '🌏 Moments along the way',
  ]);
});

test("who is this guy opens with the facts line, then the intro, both in the user's own words", async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('#about .intro')).toHaveText([
    "I'm a first-year master's student in Information Systems and Applications at NTHU in Taiwan, researching video understanding, scene generation, and predictive coding.",
    /^Currently a TA, researcher, engineer and gym rat\./,
  ]);
});

test('ongoing projects name the research interests and link to their public repos', async ({ page }) => {
  await page.goto('/');
  const section = page.locator('#ongoing');
  await expect(section.locator('.interests')).toHaveText(
    'Research interests: video understanding, predictive coding, scene generation, and robotics.',
  );
  await expect(section.getByRole('link', { name: /SplatServe/ })).toHaveAttribute(
    'href',
    'https://github.com/kylevirtuous1211/SplatServe-Serving-Live-Feed-Forward-3D-Gaussian-Splatting-to-Many-Users-on-One-GPU',
  );
  await expect(section.getByRole('link', { name: /N2 Daily/ })).toHaveAttribute(
    'href',
    'https://github.com/kylevirtuous1211/N2-daily',
  );
});

test('the nav links to the projects and every page section anchor exists', async ({ page }) => {
  await page.goto('/');
  const navHrefs = await page.locator('header nav a').evaluateAll(links => links.map(link => link.getAttribute('href')));
  expect(navHrefs.length).toBeGreaterThan(0);
  for (const href of navHrefs.filter(href => href?.startsWith('/#'))) {
    await expect(page.locator(href!.slice(1))).toHaveCount(1);
  }
});

test('no tagline emoji wraps away from the words before it at any width', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
  await page.goto('/');
  for (let width = 320; width <= 1440; width += 20) {
    await page.setViewportSize({ width, height: 900 });
    const strandedEmoji = await page.locator('.tagline').evaluate(tagline => {
      const stranded: string[] = [];
      for (const emoji of tagline.querySelectorAll('span[aria-hidden="true"]')) {
        // Find the last text character before the emoji, skipping the space between them.
        const walker = document.createTreeWalker(tagline, NodeFilter.SHOW_TEXT);
        let lastText: Text | null = null;
        while (walker.nextNode()) {
          const textNode = walker.currentNode as Text;
          if (emoji.contains(textNode)) break;
          if (emoji.compareDocumentPosition(textNode) & Node.DOCUMENT_POSITION_FOLLOWING) break;
          if (textNode.data.trim()) lastText = textNode;
        }
        if (!lastText) continue;
        const range = document.createRange();
        const lastCharIndex = lastText.data.trimEnd().length - 1;
        range.setStart(lastText, lastCharIndex);
        range.setEnd(lastText, lastCharIndex + 1);
        const wordTop = range.getBoundingClientRect().top;
        const emojiRects = emoji.getClientRects();
        const emojiOnOneLine = emojiRects.length === 1;
        const emojiOnWordLine = Math.abs(emojiRects[0].top - wordTop) < 4;
        if (!emojiOnOneLine || !emojiOnWordLine) stranded.push(emoji.textContent ?? '');
      }
      return stranded;
    });
    expect(strandedEmoji, `stranded emoji at ${width}px`).toEqual([]);
  }
});

test('every project card title takes at most two lines, its badge one, and the badges in a row line up, at any width', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
  // A card's text sits under its thumbnail, so a title on two lines would drop its badge below its neighbors' unless the
  // row's title row grows with it. The narrowest card is at 850px, three to a row.
  await page.goto('/');
  const cards = page.locator('[data-project-card]');
  await expect(cards).toHaveCount(8);
  for (let width = 320; width <= 1440; width += 10) {
    await page.setViewportSize({ width, height: 900 });
    const measured = await cards.evaluateAll(elements =>
      elements.map(element => {
        const title = element.querySelector('.card-title')!;
        const range = document.createRange();
        range.selectNodeContents(title);
        const lineCount = (node: Element) => {
          const partRange = document.createRange();
          partRange.selectNodeContents(node);
          return new Set([...partRange.getClientRects()].map(rect => Math.round(rect.top))).size;
        };
        return {
          badgeLines: lineCount(element.querySelector('.badge')!),
          title: title.textContent,
          row: Math.round(element.getBoundingClientRect().top),
          lines: new Set([...range.getClientRects()].map(rect => Math.round(rect.top))).size,
          badgeTop: element.querySelector('.badge')!.getBoundingClientRect().top,
        };
      }),
    );
    for (const card of measured) {
      expect(card.lines, `"${card.title}" lines at ${width}px`).toBeLessThanOrEqual(2);
      expect(card.badgeLines, `"${card.title}" badge lines at ${width}px`).toBe(1);
    }
    for (const row of new Set(measured.map(card => card.row))) {
      const badgeTops = measured.filter(card => card.row === row).map(card => card.badgeTop);
      expect(Math.max(...badgeTops) - Math.min(...badgeTops), `badges in the row at ${row}px, at ${width}px`).toBeLessThan(1);
    }
  }
});

const REEL_LABEL = 'Photos from events, competitions, and the internship';

test('the photo reel shows each of its ten photos once to a screen reader, with alt text and a caption', async ({ page }) => {
  await page.goto('/');
  const reel = page.getByRole('region', { name: REEL_LABEL });
  const photos = reel.getByRole('img');
  await expect(photos).toHaveCount(10);
  for (const alt of await photos.evaluateAll(images => images.map(image => image.getAttribute('alt')))) {
    expect(alt?.trim().length ?? 0, 'alt text').toBeGreaterThan(20);
  }
  const strips = page.locator('#moments .strip');
  await expect(strips).toHaveCount(2);
  // The second strip only closes the loop: hidden from screen readers and keyboards, its images alt-less.
  const copy = strips.nth(1);
  await expect(copy).toHaveAttribute('aria-hidden', 'true');
  await expect(copy).toHaveAttribute('inert', '');
  expect(await copy.locator('img').evaluateAll(images => images.map(image => image.getAttribute('alt')))).toEqual(Array(10).fill(''));
  const captions = await strips.nth(0).locator('figcaption').allTextContents();
  expect(captions).toHaveLength(10);
  expect(await copy.locator('figcaption').allTextContents()).toEqual(captions);
});

test('the photo reel loops without a seam: the copy starts one gap after the last photo, half the track along', async ({ page }) => {
  await page.goto('/');
  const reel = page.locator('[data-reel]');
  await expect(reel).toHaveAttribute('data-ready', '');
  expect(await reel.locator('.track').evaluate(element => getComputedStyle(element).animationName)).toBe('reel-slide');
  const layout = await reel.evaluate(element => {
    const strips = [...element.querySelectorAll('.strip')];
    const items = (strip: Element) => [...strip.querySelectorAll(':scope > li')].map(item => item.getBoundingClientRect());
    const [first, second] = strips.map(items);
    return {
      track: element.querySelector('.track')!.getBoundingClientRect().width,
      strip: strips[0].getBoundingClientRect().width,
      innerGap: first[1].left - first[0].right,
      junctionGap: second[0].left - first.at(-1)!.right,
      copyStart: second[0].left - first[0].left,
    };
  });
  expect(layout.track).toBeCloseTo(2 * layout.strip, 1);
  expect(layout.junctionGap).toBeCloseTo(layout.innerGap, 1);
  expect(layout.copyStart).toBeCloseTo(layout.track / 2, 1);
});

test('neighboring photos in the reel never lean the same way, where the loop starts over included', async ({ page }) => {
  await page.goto('/');
  const angles = await page.locator('#moments .strip').first().locator('.polaroid').evaluateAll(cards =>
    cards.map(card => {
      const transform = getComputedStyle(card).transform;
      if (transform === 'none') return 0;
      const [a, b] = transform.slice(transform.indexOf('(') + 1, -1).split(',').map(Number);
      return (Math.atan2(b, a) * 180) / Math.PI;
    }),
  );
  const looped = [...angles, angles[0]];
  const sameWay = looped.slice(1).filter((angle, index) => angle * looped[index] > 0);
  expect(sameWay, `tilts ${angles.map(angle => angle.toFixed(1)).join(', ')}`).toEqual([]);
});

test('the photo reel stops on hover and on keyboard focus with a visible ring, but not after a click', async ({ page }) => {
  await page.goto('/');
  const reel = page.locator('[data-reel]');
  const viewport = reel.locator('.viewport');
  const track = reel.locator('.track');
  const playState = () => track.evaluate(element => getComputedStyle(element).animationPlayState);
  await expect(reel).toHaveAttribute('data-ready', '');
  expect(await playState()).toBe('running');

  await viewport.hover();
  expect(await playState()).toBe('paused');
  await page.mouse.move(0, 0);
  expect(await playState()).toBe('running');

  // A click or tap focuses the viewport, which must not leave it stopped once the pointer has gone.
  await viewport.click();
  await page.mouse.move(0, 0);
  expect(await playState()).toBe('running');

  await page.keyboard.press('Tab');
  await page.keyboard.press('Shift+Tab');
  await expect(viewport).toBeFocused();
  expect(await viewport.evaluate(element => element.matches(':focus-visible'))).toBe(true);
  expect(await playState()).toBe('paused');

  // Hovered too, the frames hold still once focus leaves, so the ring is the only difference between the two shots.
  await viewport.hover();
  const box = (await viewport.boundingBox())!;
  const around = { x: box.x - 6, y: box.y - 6, width: box.width + 12, height: box.height + 12 };
  const focused = await page.screenshot({ clip: around });
  await viewport.evaluate(element => (element as HTMLElement).blur());
  const unfocused = await page.screenshot({ clip: around });
  expect(focused.equals(unfocused), 'the focus ring shows').toBe(false);
});

const expectStillReel = async (page: Page) => {
  const reel = page.locator('[data-reel]');
  expect(await reel.locator('.track').evaluate(element => getComputedStyle(element).animationName)).toBe('none');
  await expect(reel.locator('.strip').nth(1)).toBeHidden();
  await expect(reel.locator('.hint')).toBeVisible();
  const viewport = reel.locator('.viewport');
  const scroll = await viewport.evaluate(element => ({
    overflow: getComputedStyle(element).overflowX,
    scrolls: element.scrollWidth > element.clientWidth,
    focusable: element.tabIndex === 0,
  }));
  expect(scroll).toEqual({ overflow: 'auto', scrolls: true, focusable: true });
};

test('with reduced motion the photo reel stands still, one row to scroll by hand, and says so', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await expect(page.locator('[data-reel]')).toHaveAttribute('data-ready', '');
  await expectStillReel(page);
});

test.describe('without JavaScript', () => {
  test.use({ javaScriptEnabled: false });

  test('the photo reel stands still, one row to scroll by hand', async ({ page }) => {
    await page.goto('/');
    await expectStillReel(page);
  });
});

test('every reel photo keeps its shape and fits the screen, its caption under it on at most two lines, at any width', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport widths, so one project covers it.');
  await page.goto('/');
  await page.locator('#moments .track').evaluate(element => {
    (element as HTMLElement).style.animationPlayState = 'paused';
  });
  const cards = page.locator('#moments .strip').first().locator('.polaroid');
  await expect(cards).toHaveCount(10);
  for (let width = 320; width <= 1440; width += 40) {
    await page.setViewportSize({ width, height: 900 });
    const viewportWidth = await page.locator('#moments .viewport').evaluate(element => element.clientWidth);
    const measured = await cards.evaluateAll(elements =>
      elements.map(element => {
        const image = element.querySelector('img')!;
        const caption = element.querySelector('figcaption')!;
        const range = document.createRange();
        range.selectNodeContents(caption);
        const lineTops = [...range.getClientRects()].map(rect => rect.top).sort((first, second) => first - second);
        return {
          caption: caption.textContent,
          lines: lineTops.filter((top, index) => index === 0 || top - lineTops[index - 1] > 4).length,
          shown: image.offsetWidth / image.offsetHeight,
          natural: image.naturalWidth / image.naturalHeight,
          captionWidth: caption.offsetWidth,
          imageWidth: image.offsetWidth,
          cardWidth: (element as HTMLElement).offsetWidth,
        };
      }),
    );
    for (const card of measured) {
      const name = `"${card.caption}" at ${width}px`;
      expect(card.lines, `${name}: caption lines`).toBeLessThanOrEqual(2);
      expect(Math.abs(card.shown / card.natural - 1), `${name}: photo stretched`).toBeLessThan(0.02);
      expect(card.captionWidth, `${name}: caption wider than its photo`).toBeLessThanOrEqual(card.imageWidth + 1);
      expect(card.cardWidth, `${name}: card wider than the reel`).toBeLessThanOrEqual(viewportWidth);
    }
  }
});

// Screens from the narrowest phone to a 2x laptop, each with the pixel density it is sold with, a laptop at 150%
// zoom, and a small window where the project grid already has three columns.
const SCREENS = [
  { width: 320, height: 568, density: 2, isMobile: true },
  { width: 390, height: 844, density: 3, isMobile: true },
  { width: 412, height: 915, density: 2.625, isMobile: true },
  { width: 768, height: 1024, density: 2, isMobile: true },
  { width: 900, height: 700, density: 1, isMobile: false },
  { width: 1280, height: 720, density: 1.5, isMobile: false },
  { width: 1280, height: 800, density: 2, isMobile: false },
  { width: 1440, height: 900, density: 1, isMobile: false },
];

test('reel photos and card thumbnails load the smallest file as sharp as the screen shows them', async ({ browser }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'The test opens its own screens, so one project covers it.');
  for (const screen of SCREENS) {
    const context = await browser.newContext({
      viewport: { width: screen.width, height: screen.height },
      deviceScaleFactor: screen.density,
      isMobile: screen.isMobile,
    });
    const page = await context.newPage();
    await page.goto('/');
    const images = page.locator('#moments .strip:first-child img, [data-project-card] img');
    await expect(images).toHaveCount(18);
    const measured = await images.evaluateAll(async elements => {
      const fileWidth = async (url: string) => {
        const file = new Image();
        file.src = url;
        await file.decode();
        return file.naturalWidth;
      };
      return Promise.all(
        (elements as HTMLImageElement[]).map(async image => {
          image.loading = 'eager';
          await image.decode();
          const candidates = image.srcset
            .split(',')
            .map(candidate => Number.parseInt(candidate.trim().split(' ')[1] ?? '', 10))
            .filter(width => width > 0);
          return {
            name: image.closest('figure, a')?.textContent?.trim().slice(0, 40),
            needed: Number.parseFloat(getComputedStyle(image).width) * devicePixelRatio,
            loaded: await fileWidth(image.currentSrc),
            original: await fileWidth(image.src),
            candidates,
          };
        }),
      );
    });
    for (const image of measured) {
      const name = `"${image.name}" at ${screen.width}px ${screen.density}x`;
      // Half a CSS pixel of slack: sizes gives a reel photo's width in whole pixels.
      const slack = screen.density / 2;
      expect(image.candidates.length, `${name}: one file for every screen`).toBeGreaterThan(1);
      const enough = image.candidates.filter(width => width >= image.needed - slack);
      const best = enough.length > 0 ? Math.min(...enough) : Math.max(...image.candidates);
      expect(image.loaded, `${name}: blurry`).toBeGreaterThanOrEqual(Math.min(image.needed, image.original) - slack);
      expect(image.loaded, `${name}: not the smallest file as sharp as it shows, of ${image.candidates}`).toBe(best);
    }
    await context.close();
  }
});

// Thumbnails that are labeled figures, not photos: a 16:9 crop cuts their labels.
const FIGURE_THUMBNAILS = ['remain', 'twinworld', 'dalabx'];

test('a figure thumbnail shows whole, while a photo thumbnail fills its card', async ({ page }) => {
  await page.goto('/');
  const cardImage = (slug: string) =>
    page.locator('[data-project-card]').filter({ has: page.locator(`a[href="/projects/${slug}/"]`) }).locator('img');
  // TwinWorld's renders (2.16:1) lost their scene labels to the crop, and DALABx's card figure keeps its loop arrow
  // whole only uncropped.
  for (const slug of FIGURE_THUMBNAILS) {
    const figure = cardImage(slug);
    await figure.scrollIntoViewIfNeeded();
    await expect(figure, slug).toHaveCSS('object-fit', 'contain');
  }
  await expect(cardImage('eurobot')).toHaveCSS('object-fit', 'cover');
});

test('a figure thumbnail is drawn as large as its card allows, even where the emoji covers it', async ({ page }) => {
  await page.goto('/');
  const figureCards = page.locator('[data-project-card]').filter({ has: page.locator('.thumb.contain') });
  const hrefs = await figureCards.locator('a').evaluateAll(links => links.map(link => link.getAttribute('href')));
  expect(hrefs).toEqual(expect.arrayContaining(FIGURE_THUMBNAILS.map(slug => `/projects/${slug}/`)));
  for (const card of await figureCards.all()) {
    await card.scrollIntoViewIfNeeded();
    const image = card.locator('img');
    await expect
      .poll(() => image.evaluate((element: HTMLImageElement) => element.complete && element.naturalWidth > 0))
      .toBe(true);
    const { href, widthShare, heightShare } = await card.evaluate(element => {
      const figure = element.querySelector('img')!;
      const thumb = element.querySelector('.thumb')!;
      const style = getComputedStyle(figure);
      // object-fit: contain scales the figure to fit the image's content box, inside any padding.
      const contentWidth = figure.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
      const contentHeight = figure.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom);
      const scale = Math.min(contentWidth / figure.naturalWidth, contentHeight / figure.naturalHeight);
      return {
        href: element.querySelector('a')!.getAttribute('href'),
        widthShare: (figure.naturalWidth * scale) / thumb.clientWidth,
        heightShare: (figure.naturalHeight * scale) / thumb.clientHeight,
      };
    });
    expect(Math.max(widthShare, heightShare), `${href}: the figure is shrunk inside its card`).toBeGreaterThan(0.99);
  }
});
