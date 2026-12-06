import { test, expect } from '@playwright/test';

test('scroll story sections appear in the fixed order', async ({ page }) => {
  await page.goto('/projects/twinworld/');
  const headings = await page.locator('main h2').allInnerTexts();
  expect(headings.slice(0, 6)).toEqual([
    '🤔 The problem',
    '🗺️ Architecture',
    '🎬 Demo',
    '🧠 Hard parts & decisions',
    '📊 Results',
    '🔗 Links',
  ]);
  const sectionIds = await page.locator('main section').evaluateAll(sections => sections.map(section => section.id));
  expect(sectionIds).toEqual(['problem', 'architecture', 'demo', 'hard-parts', 'results', 'links']);
});

test('figures that share a row sit side by side on a laptop and stack on a phone', async ({ page }) => {
  const expectedAlts = [
    /^Camera Onboard flowchart/,
    /^Camera Docking/,
    /^Central Beacon flowchart/,
    /^The table seen from the Central Beacon camera/,
  ];
  for (const { width, sideBySide } of [
    { width: 1280, sideBySide: true },
    { width: 390, sideBySide: false },
  ]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto('/projects/eurobot/');
    const boxes = await page
      .locator('#architecture figure.figure img')
      .evaluateAll(images =>
        images.map(image => ({ alt: image.getAttribute('alt') ?? '', ...image.getBoundingClientRect().toJSON() })),
      );
    expect(boxes.map(box => box.alt).every((alt, index) => expectedAlts[index]?.test(alt))).toBe(true);
    expect(boxes).toHaveLength(expectedAlts.length);
    const [onboardFlow, docking, beaconFlow, solvePnP] = boxes;
    if (sideBySide) {
      expect(docking.top).toBeCloseTo(onboardFlow.top, 0);
      expect(docking.left).toBeGreaterThan(onboardFlow.right);
      expect(solvePnP.top).toBeCloseTo(beaconFlow.top, 0);
      expect(solvePnP.left).toBeGreaterThan(beaconFlow.right);
      expect(beaconFlow.top).toBeGreaterThan(onboardFlow.bottom);
    } else {
      const tops = boxes.map(box => box.top);
      tops.slice(1).forEach((top, index) => expect(top, `${width}px: figure ${index + 1}`).toBeGreaterThan(boxes[index].bottom));
    }
  }
});

test('title block shows the title, badge, period, and role', async ({ page }) => {
  await page.goto('/projects/twinworld/');
  await expect(page).toHaveTitle(/TwinWorld/);
  await expect(page.locator('h1')).toContainText('TwinWorld');
  await expect(page.locator('.fact-result')).toContainText('🏅 ECCV 2026 Challenge · 4th of 21, solo');
  await expect(page.locator('.project-facts')).toContainText('Summer 2026');
  await expect(page.locator('.project-facts')).toContainText('Solo entry');
  // The way back to the list: the site nav's Projects link above the title (the title block has no back link
  // of its own, to stay short on a laptop) and the link at the bottom of the page.
  await expect(page.locator('.site-nav').getByRole('link', { name: 'Projects', exact: true })).toHaveAttribute(
    'href',
    '/#projects',
  );
  await expect(page.locator('.footer-nav a')).toHaveAttribute('href', '/#projects');
});

test('a long "Lead: subtitle" title breaks at its colon on a laptop or desktop, never inside the lead', async ({ page }) => {
  test.skip(
    page.viewportSize()!.width < 768,
    'On a phone a lead may wrap inside itself; the site guards check the break at the colon at every width.',
  );
  // Butterfly's balanced title once broke inside the event's name: "2025 AAAI NSF HDR / Hackathon: Hybrid Butterflies".
  for (const slug of ['nchc-3dgs', 'meichu', 'butterfly']) {
    await page.goto(`/projects/${slug}/`);
    const { leadText, leadLineTops, subtitleLineTops } = await page.locator('.project-header h1').evaluate(h1 => {
      const lineHeight = parseFloat(getComputedStyle(h1).lineHeight);
      // The top of every line that a part's text sits on, from the boxes of its glyphs.
      const lineTops = (part: Element) => {
        const tops: number[] = [];
        const walker = document.createTreeWalker(part, NodeFilter.SHOW_TEXT);
        while (walker.nextNode()) {
          const range = document.createRange();
          range.selectNodeContents(walker.currentNode);
          for (const rect of range.getClientRects()) {
            if (rect.width > 0 && !tops.some(top => Math.abs(top - rect.top) < lineHeight / 2)) tops.push(rect.top);
          }
        }
        return tops.sort((first, second) => first - second);
      };
      const [lead, subtitle] = [h1.querySelector('.title-lead')!, h1.querySelector('.title-subtitle')!];
      return { leadText: lead.textContent!.trim(), leadLineTops: lineTops(lead), subtitleLineTops: lineTops(subtitle) };
    });
    expect(leadText, slug).toMatch(/:$/);
    expect(leadLineTops, `${slug}: "${leadText}" wraps`).toHaveLength(1);
    expect(subtitleLineTops[0], `${slug}: the subtitle starts on the lead's line`).toBeGreaterThan(leadLineTops[0]);
  }
});

test('deep link works with and without trailing slash', async ({ page }) => {
  for (const path of ['/projects/twinworld', '/projects/twinworld/']) {
    expect((await page.goto(path))!.status()).toBeLessThan(400);
    await expect(page.locator('h1')).toContainText('TwinWorld');
  }
});

test('unknown slug shows the friendly 404', async ({ page }) => {
  const response = await page.goto('/projects/not-a-project/');
  expect(response!.status()).toBe(404);
  await expect(page.getByRole('link', { name: /all projects|home/i })).toBeVisible();
  await expect(page.getByRole('link', { name: /TwinWorld/ })).toHaveAttribute('href', '/projects/twinworld/');
});

test('the first figure loads eagerly and later images lazily', async ({ page }) => {
  await page.goto('/projects/twinworld/');
  const loadingModes = await page
    .locator('main figure img')
    .evaluateAll(images => images.map(image => image.getAttribute('loading')));
  expect(loadingModes[0]).toBe('eager');
  expect(loadingModes.length).toBeGreaterThan(1);
  expect(loadingModes.slice(1).every(mode => mode === 'lazy')).toBe(true);
});

test('every image is served as WebP or AVIF and fully loads', async ({ page }) => {
  await page.goto('/projects/twinworld/');
  const images = page.locator('main img');
  // Figure, two demos, and three result images.
  await expect(images).toHaveCount(6);
  for (const image of await images.all()) {
    await image.scrollIntoViewIfNeeded();
    await expect(image).toHaveJSProperty('complete', true);
    expect(await image.evaluate(element => (element as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
    expect(await image.getAttribute('src')).toMatch(/\.(webp|avif)$/);
  }
});

test('lightbox opens, Escape closes, focus returns', async ({ page }) => {
  await page.goto('/projects/twinworld/');
  const link = page.locator('.figure-link').first();
  await link.click();
  await expect(page.locator('dialog[open] img')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.locator('dialog[open]')).toHaveCount(0);
  await expect(link).toBeFocused();
});

test('lightbox closes on a click outside the image and on its close button', async ({ page }) => {
  await page.goto('/projects/twinworld/');
  const link = page.locator('.figure-link').first();

  await link.click();
  await expect(page.locator('dialog[open] img')).toBeVisible();
  await page.mouse.click(5, 5);
  await expect(page.locator('dialog[open]')).toHaveCount(0);
  await expect(link).toBeFocused();

  await link.click();
  await page.locator('dialog[open]').getByRole('button', { name: /close/i }).click();
  await expect(page.locator('dialog[open]')).toHaveCount(0);
  await expect(link).toBeFocused();
});

// On a phone a figure opens in the lightbox's detail view: fitted to a 390px screen, a diagram (NCHC's refinement
// figure, since dropped) showed about 322px wide, hardly larger than on the page, and its labels stayed a few pixels
// tall. It now shows wider than the screen, at most at its natural size, in a view that scrolls and pinch-zooms, with
// the close button in reach. NCHC's pipeline figure is the diagram these two tests open.
test('on a phone, a figure opens wider than the screen, in a view that scrolls', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile', 'The detail view is for phones: the mobile project, 390x844.');
  await page.goto('/projects/nchc-3dgs/');
  const link = page.locator('#architecture .figure-link').first();
  await expect(link.locator('img')).toHaveAttribute('alt', /EG-PairGS pipeline/);
  await link.scrollIntoViewIfNeeded();
  await link.click();
  const dialog = page.locator('dialog.lightbox[open]');
  const image = dialog.locator('img');
  await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
  const viewportWidth = page.viewportSize()!.width;
  const { imageWidth, naturalWidth } = await image.evaluate(element => ({
    imageWidth: element.getBoundingClientRect().width,
    naturalWidth: (element as HTMLImageElement).naturalWidth,
  }));
  expect(imageWidth).toBeGreaterThan(viewportWidth * 2);
  expect(imageWidth).toBeLessThanOrEqual(naturalWidth);
  // The view scrolls, from the image's left edge, and lets the browser pinch-zoom it.
  expect(await dialog.evaluate(element => element.scrollLeft)).toBe(0);
  expect(await dialog.evaluate(element => element.scrollWidth - element.clientWidth)).toBeGreaterThan(viewportWidth);
  expect(await dialog.evaluate(element => getComputedStyle(element).touchAction)).toMatch(/^(manipulation|.*pinch-zoom.*)$/);
  await page.mouse.move(viewportWidth / 2, 400);
  await page.mouse.wheel(300, 0);
  await expect.poll(() => dialog.evaluate(element => element.scrollLeft)).toBeGreaterThan(0);
  // Scrolled, the close button is still on the screen, and it still closes the view.
  const closeButton = dialog.getByRole('button', { name: /close/i });
  await expect(closeButton).toBeInViewport({ ratio: 1 });
  await closeButton.click();
  await expect(page.locator('dialog[open]')).toHaveCount(0);
  await expect(link).toBeFocused();
});

test('on a laptop or desktop, a figure still opens fitted to the screen', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name === 'mobile', 'A phone has the detail view (the test above).');
  await page.goto('/projects/nchc-3dgs/');
  const link = page.locator('#architecture .figure-link').first();
  await link.scrollIntoViewIfNeeded();
  await link.click();
  const dialog = page.locator('dialog.lightbox[open]');
  const image = dialog.locator('img');
  await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
  const viewport = page.viewportSize()!;
  const imageBox = (await image.boundingBox())!;
  expect(imageBox.x).toBeGreaterThanOrEqual(0);
  expect(imageBox.y).toBeGreaterThanOrEqual(0);
  expect(imageBox.x + imageBox.width).toBeLessThanOrEqual(viewport.width);
  expect(imageBox.y + imageBox.height).toBeLessThanOrEqual(viewport.height);
  expect(await dialog.evaluate(element => getComputedStyle(element).overflow)).toBe('visible');
});

test('on a phone, a collage photo still opens fitted to the screen', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile', 'The detail view, which a photo does not take, is for phones.');
  await page.goto('/projects/eurobot/');
  const tile = page.locator('#demo .photo-collage .tile').first();
  await tile.scrollIntoViewIfNeeded();
  await tile.click();
  const image = page.locator('dialog.lightbox[open] img');
  await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
  const viewport = page.viewportSize()!;
  const imageBox = (await image.boundingBox())!;
  expect(imageBox.x).toBeGreaterThanOrEqual(0);
  expect(imageBox.x + imageBox.width).toBeLessThanOrEqual(viewport.width);
  expect(imageBox.y + imageBox.height).toBeLessThanOrEqual(viewport.height);
});

// A gallery photo is a Figure too, and P8c's detail view once took it along: on a 390px phone Eurobot's selfie showed
// 896px wide with the other team's member off the screen, and the team photo was cut mid-group.
test('on a phone, every gallery photo still opens fitted to the screen', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile', 'The detail view, which a photo does not take, is for phones.');
  await page.goto('/projects/eurobot/');
  const links = page.locator('#demo .gallery .figure-link');
  await expect(links).toHaveCount(3);
  const viewport = page.viewportSize()!;
  for (const link of await links.all()) {
    await link.scrollIntoViewIfNeeded();
    await link.click();
    const dialog = page.locator('dialog.lightbox[open]');
    const image = dialog.locator('img');
    await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
    const imageBox = (await image.boundingBox())!;
    const alt = await image.getAttribute('alt');
    expect(imageBox.x, alt!).toBeGreaterThanOrEqual(0);
    expect(imageBox.x + imageBox.width, alt!).toBeLessThanOrEqual(viewport.width);
    expect(imageBox.y + imageBox.height, alt!).toBeLessThanOrEqual(viewport.height);
    await page.keyboard.press('Escape');
    await expect(page.locator('dialog[open]')).toHaveCount(0);
  }
});

test('a collage tile opens its own photo in the lightbox', async ({ page }) => {
  await page.goto('/projects/eurobot/');
  const tile = page.locator('#demo .photo-collage .tile').first();
  await tile.scrollIntoViewIfNeeded();
  await tile.click();
  // The page stays put: the lightbox shows the tile's full-size copy instead of navigating to it.
  await expect(page).toHaveURL(/\/projects\/eurobot\/$/);
  const lightboxImage = page.locator('dialog.lightbox[open] img');
  await expect(lightboxImage).toBeVisible();
  // Both resolved to absolute URLs: the script copies the link's resolved href into the image.
  expect(await lightboxImage.evaluate(element => (element as HTMLImageElement).src)).toBe(
    await tile.evaluate(element => (element as HTMLAnchorElement).href),
  );
  await expect(lightboxImage).toHaveAttribute('alt', (await tile.locator('img').getAttribute('alt'))!);
  await expect.poll(() => lightboxImage.evaluate(element => (element as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
  await page.keyboard.press('Escape');
  await expect(page.locator('dialog[open]')).toHaveCount(0);
  await expect(tile).toBeFocused();
});

test.describe('on a tall, wide screen', () => {
  test.use({ viewport: { width: 1920, height: 1400 } });

  test('a narrow figure never grows past its source, and its link hugs the image', async ({ page }) => {
    await page.goto('/projects/meichu/');
    const links = page.locator('main .figure-link');
    expect(await links.count()).toBeGreaterThan(1);
    for (const link of await links.all()) {
      await link.scrollIntoViewIfNeeded();
      const image = link.locator('img');
      await expect(image).toHaveJSProperty('complete', true);
      const [linkBox, imageBox] = [await link.boundingBox(), await image.boundingBox()];
      // The source width is the largest srcset candidate: Figure never offers a copy wider than the source.
      const sourceWidth = await image.evaluate(element =>
        Math.max(...(element as HTMLImageElement).srcset.split(',').map(entry => parseInt(entry.trim().split(/\s+/)[1]))),
      );
      expect(imageBox!.width).toBeLessThanOrEqual(sourceWidth + 0.5);
      // The clickable area and focus ring match the image instead of spanning empty column space.
      expect(Math.abs(linkBox!.width - imageBox!.width)).toBeLessThanOrEqual(1);
      expect(Math.abs(linkBox!.x - imageBox!.x)).toBeLessThanOrEqual(1);
    }
  });
});

test('links section points at the repo and a factsheet that is served', async ({ page, request }) => {
  await page.goto('/projects/twinworld/');
  const links = page.locator('#links a');
  await expect(links.filter({ hasText: 'GitHub' })).toHaveAttribute(
    'href',
    'https://github.com/kylevirtuous1211/ECCV-TwinWorld-challenge',
  );
  const factsheetHref = await links.filter({ hasText: 'Factsheet' }).getAttribute('href');
  const factsheet = await request.get(factsheetHref!);
  expect(factsheet.ok()).toBe(true);
  expect(factsheet.headers()['content-type']).toContain('application/pdf');
});

test.describe('without JavaScript', () => {
  test.use({ javaScriptEnabled: false });

  test('every figure is a plain link to a full-size WebP or AVIF image', async ({ page, request }) => {
    await page.goto('/projects/twinworld/');
    const hrefs = await page.locator('.figure-link').evaluateAll(links => links.map(link => link.getAttribute('href')));
    expect(hrefs.length).toBeGreaterThan(0);
    for (const href of hrefs) {
      expect(href).toMatch(/\.(webp|avif)$/);
      expect((await request.get(href!)).headers()['content-type']).toMatch(/^image\/(webp|avif)$/);
    }
  });

  test('every gallery photo is a plain link to a full-size WebP image', async ({ page, request }) => {
    await page.goto('/projects/eurobot/');
    const hrefs = await page
      .locator('.gallery .figure-link')
      .evaluateAll(links => links.map(link => link.getAttribute('href')));
    expect(hrefs).toHaveLength(3);
    for (const href of hrefs) {
      expect(href).toMatch(/\.webp$/);
      expect((await request.get(href!)).headers()['content-type']).toBe('image/webp');
    }
  });

  test('every collage tile is a plain link to a full-size WebP image', async ({ page, request }) => {
    await page.goto('/projects/eurobot/');
    const hrefs = await page
      .locator('.photo-collage .tile')
      .evaluateAll(links => links.map(link => link.getAttribute('href')));
    expect(hrefs).toHaveLength(4);
    for (const href of hrefs) {
      expect(href).toMatch(/\.webp$/);
      expect((await request.get(href!)).headers()['content-type']).toBe('image/webp');
    }
  });
});

test('the 404 project list lines up every title, whatever its emoji', async ({ page }) => {
  await page.goto('/projects/not-a-project/');
  const titleLefts = await page
    .locator('.project-list strong')
    .evaluateAll(titles => titles.map(title => Math.round(title.getBoundingClientRect().left)));
  expect(titleLefts.length).toBeGreaterThan(1);
  expect(new Set(titleLefts).size, `title left edges: ${titleLefts.join(', ')}`).toBe(1);
});
