import { test, expect } from '@playwright/test';
import { readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { PRIVATE_WORDS_ENV, privateWords, privateWordsIn, privateWordsRequired } from '../private-words';

// Content rules that copy edits could quietly break: honest numbers, approved wording, credits, and what a
// page must never show.

test('butterfly notebook numbers are always labeled local validation', async ({ page }) => {
  await page.goto('/projects/butterfly/');
  for (const value of ['0.998', '0.957', '0.975']) {
    // `.stat` covers the Results tiles (a dt/dd group), where the numbers are most likely to appear.
    const holders = page.locator(`:is(p, li, td, tr, figcaption, .stat):has-text("${value}")`);
    expect(await holders.count()).toBeGreaterThan(0);
    for (const holder of await holders.all()) await expect(holder).toContainText(/local validation/i);
  }
  await expect(page.locator('main')).toContainText('Overall 2nd');
});

test("butterfly results lead with Overall 2nd and say it spans three challenges, with this one's 5th", async ({ page }) => {
  await page.goto('/projects/butterfly/');
  const firstResult = page.locator('#results .stat').first();
  await expect(firstResult).toContainText('Overall 2nd');
  await expect(firstResult).toContainText('across the three challenges of the AAAI 2025 NSF HDR Hackathon');
  await expect(firstResult).toContainText("5th on this hybrid butterfly challenge's final leaderboard");
  await expect(page.locator('main a[href="https://www.codabench.org/competitions/3764/"]').first()).toBeVisible();
});

test('butterfly copy claims no train/serve skew while the submitted model.py is unknown', async ({ page }) => {
  // The repo has two submission model.py files, one with a white-background step and one without, and nothing
  // records which went to Codabench. Lift this only once Kyle confirms which one it was.
  await page.goto('/projects/butterfly/');
  expect(await page.locator('main').innerText()).not.toMatch(/skew/i);
});

test("fias scores carry their qualifier and the augmented score never shows", async ({ page }) => {
  // The report's 99.53% was measured on a different test split than 96.49%, so the two cannot sit side by side.
  await page.goto('/projects/fias/');
  const main = page.locator('main');
  for (const value of ['96.49%', '81.87%', '24 to 38%']) {
    const tile = page.locator('.stat').filter({ hasText: value });
    await expect(tile, value).toHaveCount(1);
    await expect(tile, value).toContainText('own dataset, per-clip split, small test set');
  }
  expect(await main.innerText()).not.toMatch(/99\.53/);
});

test('meichu never states a competition percentile', async ({ page }) => {
  await page.goto('/projects/meichu/');
  const text = await page.locator('main').innerText();
  expect(text).toMatch(/percentile threshold/i);
  expect(text.replace(/default 99\.9th percentile/g, '')).not.toMatch(/\b(99\.9|90|50)(th)? percentile/);
});

test('role lines match what Kyle approved', async ({ page }) => {
  await page.goto('/projects/butterfly/');
  await expect(page.locator('.project-facts')).toContainText('Main developer, with 2 teammates assisting.');
  await page.goto('/projects/meichu/');
  await expect(page.locator('.project-facts')).toContainText(
    'Main designer of the algorithm; teammates designed a watch for people with dementia in CAD and made the slides.',
  );
  await page.goto('/projects/remain/');
  await expect(page.locator('.project-facts')).toContainText(
    'Lead researcher. I designed the method and the evaluation, ran every experiment myself, and wrote the paper.',
  );
});

test('the meichu replay video is a silent loop with a served poster', async ({ page, request }) => {
  await page.goto('/projects/meichu/');
  const video = page.locator('#demo video').first();
  await expect(video).toHaveAttribute('preload', 'metadata');
  await expect(video).toHaveJSProperty('muted', true);
  await expect(video).toHaveJSProperty('loop', true);
  const poster = await video.getAttribute('poster');
  expect(poster).toMatch(/\.(webp|avif)$/);
  expect((await request.get(poster!)).headers()['content-type']).toMatch(/^image\/(webp|avif)$/);
  const source = await video.getAttribute('src');
  const response = await request.get(source!);
  expect(response.headers()['content-type']).toBe('video/mp4');
  expect((await response.body()).byteLength).toBeLessThanOrEqual(10 * 1024 * 1024);
});

test('nchc leads with EG-PairGS, names no co-author, and shows no code', async ({ page }) => {
  await page.goto('/projects/nchc-3dgs/');
  await expect(page.locator('#architecture figure').first().locator('img')).toHaveAttribute('alt', /EG-PairGS/);
  // The other person on the project is Kyle's mentor, not a co-author, and the private repo's history shows the
  // implementation as Kyle's alone.
  await expect(page.locator('main')).not.toContainText(/co.?author/i);
  await expect(page.locator('.project-facts')).toContainText('Researcher. I implemented EG-PairGS.');
  await expect(page.locator('main :is(pre, code)')).toHaveCount(0);
});

// Kyle's request of 2026-11-23: the NCHC page opens on the garden demo video, before the problem and the architecture.
test('nchc opens on the garden demo video: under the title block, before the problem, started by hand', async ({
  page,
  request,
}) => {
  await page.goto('/projects/nchc-3dgs/');
  const teaser = page.locator('main > .teaser');
  await expect(teaser).toHaveCount(1);
  // Between the title block and the first section.
  expect(
    await teaser.evaluate(element => [element.previousElementSibling?.className, element.nextElementSibling?.id]),
  ).toEqual(['project-header', 'problem']);
  const video = teaser.locator('video');
  await expect(video).toHaveAttribute('src', '/media/nchc-3dgs/garden-demo.mp4');
  await expect(video).toHaveAttribute('preload', 'metadata');
  await expect(video).toHaveAttribute('controls', '');
  // A narrated walk-through, so it neither plays on its own nor loops.
  await expect(video).toHaveJSProperty('autoplay', false);
  await expect(video).toHaveJSProperty('loop', false);
  const poster = await video.getAttribute('poster');
  expect(poster).toMatch(/\.(webp|avif)$/);
  expect((await request.get(poster!)).headers()['content-type']).toMatch(/^image\/(webp|avif)$/);
  const response = await request.get('/media/nchc-3dgs/garden-demo.mp4');
  expect(response.headers()['content-type']).toBe('video/mp4');
  expect((await response.body()).byteLength).toBeLessThanOrEqual(10 * 1024 * 1024);
  await expect(teaser.locator('figcaption')).toContainText('public Mip-NeRF 360 garden scene');
  // Only NCHC has one.
  for (const slug of ['remain', 'twinworld', 'eurobot', 'dalabx', 'meichu', 'butterfly', 'fias']) {
    await page.goto(`/projects/${slug}/`);
    await expect(page.locator('.teaser'), slug).toHaveCount(0);
  }
});

// Every decimal number the NCHC page states, in its text and its alt text.
const NCHC_DECIMALS = ['12.7', '2.5', '47.6', '5.2', '58.1', '60.4', '60.8'];

test('nchc results lead with the rebuild of PairGS, without and with two fixes, and state no other score', async ({
  page,
}) => {
  // Kyle's decisions of 2026-11-18 and 2026-11-19: the page leads with the reproduction, the rebuild without and
  // with the evidence gate and the query floor, read the same way and set beside PairGS's 60.4, and gives the
  // part-level cascade's effect across readouts, since its sign changes with the readout. Each tile is a label, a
  // value, and one short note that a screen share can read; the readouts, the pixel coverage, the bootstrap interval,
  // and the per-level counts are Kyle's talking points.
  await page.goto('/projects/nchc-3dgs/');
  const firstResult = page.locator('#results .stat').first();
  // Not "as written": the rebuild's own later notes call its reading of Eq. 7 "our original reading".
  await expect(firstResult.locator('dt')).toHaveText('My rebuild of PairGS → with my 2 fixes');
  await expect(firstResult.locator('.stat-value')).toHaveText('47.6 → 60.8');
  await expect(firstResult.locator('.stat-note')).toContainText('at top-3');
  await expect(firstResult.locator('.stat-note')).toContainText('60.4');
  // The hard part gives the rebuild's 47.6 at the tile's readout.
  await expect(page.locator('#hard-parts')).toContainText('lifted my rebuild from 47.6 to 58.1 at top-3 on LERF-OVS');
  for (const note of await page.locator('#results .stat-note').allInnerTexts()) {
    expect(note.length, note).toBeLessThanOrEqual(60);
  }
  // A new decimal number on the page fails here until it is added above on purpose, so a score that only one readout
  // gives cannot come back unnoticed.
  const decimals = await page.locator('main').evaluate((main: HTMLElement) => {
    const alts = [...main.querySelectorAll('[alt]')].map(element => element.getAttribute('alt'));
    return [main.innerText, ...alts].join('\n').match(/\d+\.\d+/g) ?? [];
  });
  expect([...new Set(decimals)].sort()).toEqual(NCHC_DECIMALS);
});

test('eurobot page leads with Kyle\'s own subsystems', async ({ page }) => {
  await page.goto('/projects/eurobot/');
  await expect(page.locator('figure').first().locator('img')).toHaveAttribute('alt', /onboard/i);
  await expect(page.locator('main')).toContainText('4-person camera team');
});

test('eurobot role line and the beacon caption match what Kyle approved', async ({ page }) => {
  await page.goto('/projects/eurobot/');
  await expect(page.locator('.project-facts')).toContainText(
    'Vision developer, 4-person camera team. I built Camera Onboard, SolvePnP, and docking, and helped calibrate the Central Beacon homography.',
  );
  await expect(page.locator('#architecture figcaption')).toContainText([
    'Team pipeline; I helped calibrate the homography.',
  ]);
});

test('eurobot shows the robot photo collage, one tall and one wide tile', async ({ page }) => {
  await page.goto('/projects/eurobot/');
  const collage = page.locator('#demo .photo-collage');
  await expect(collage.locator('img')).toHaveCount(4);
  await expect(collage.locator('.tile.tall')).toHaveCount(1);
  await expect(collage.locator('.tile.wide')).toHaveCount(1);
  for (const image of await collage.locator('img').all()) {
    await image.scrollIntoViewIfNeeded();
    await expect(image).toHaveAttribute('alt', /\S/);
    await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
    // Every tile is filled: object-fit cover, no letterboxing, no zero-height cell.
    expect(await image.evaluate(element => getComputedStyle(element).objectFit)).toBe('cover');
    expect((await image.boundingBox())!.height).toBeGreaterThan(100);
  }
});

test('the eurobot demo opens with the final, a match clip that plays only when asked', async ({ page, request }) => {
  await page.goto('/projects/eurobot/');
  const video = page.locator('#demo video').first();
  await expect(video).toHaveAttribute('src', '/media/eurobot/final.mp4');
  await expect(video).toHaveAttribute('preload', 'metadata');
  await expect(video).toHaveJSProperty('autoplay', false);
  await expect(video).toHaveJSProperty('loop', false);
  await expect(video).toHaveJSProperty('controls', true);
  const response = await request.get('/media/eurobot/final.mp4');
  expect(response.headers()['content-type']).toBe('video/mp4');
  expect((await response.body()).byteLength).toBeLessThanOrEqual(10 * 1024 * 1024);
  await expect(page.locator('#demo .video-demo').first().locator('figcaption')).toContainText(
    "Planète Sciences' live stream",
  );
});

// How many words each caption has on its last line, read from the top of each word's box in every text node.
const lastLineWordCounts = (captions: Element[]) =>
  captions.map(caption => {
    const tops: number[] = [];
    const walker = document.createTreeWalker(caption, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      for (const word of (node.textContent ?? '').matchAll(/\S+/g)) {
        const range = document.createRange();
        range.setStart(node, word.index!);
        range.setEnd(node, word.index! + word[0].length);
        tops.push(range.getBoundingClientRect().top);
      }
    }
    const lastTop = Math.max(...tops);
    return tops.filter(top => Math.abs(top - lastTop) < 4).length;
  });

test('the eurobot competition photos show whole, a pair at one height over a full row, at any width', async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'The test sweeps its own viewport sizes, so one project covers it.');
  await page.goto('/projects/eurobot/');
  const gallery = page.locator('#demo .gallery');
  await expect(gallery.locator('h3')).toHaveText('📸 At the competition');
  const figures = gallery.locator('figure');
  await expect(figures).toHaveCount(3);
  for (const image of await figures.locator('img').all()) {
    await image.scrollIntoViewIfNeeded();
    await expect(image).toHaveAttribute('alt', /\S/);
    await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
    // Whole, never cropped by its box: a frame that crops could cut a face at its edge.
    expect(await image.evaluate(element => getComputedStyle(element).objectFit)).toBe('fill');
  }
  const viewports = [
    ...Array.from({ length: (1440 - 320) / 10 + 1 }, (_, index) => ({ width: 320 + 10 * index, height: 900 })),
    // Windows short enough for the screen's height to cap the photos: the interview laptop's 1280x600 (where the group
    // photo was once capped alone, 23px in from the pair above it), a short 1366px laptop window, and phones held
    // sideways, the pair side by side at 844px and stacked at 667px.
    { width: 1280, height: 600 },
    { width: 1366, height: 650 },
    { width: 844, height: 390 },
    { width: 667, height: 375 },
  ];
  for (const { width, height } of viewports) {
    const at = `${width}x${height}`;
    await page.setViewportSize({ width, height });
    const measured = await gallery.evaluate(element => {
      const box = (selector: string) => [...element.querySelectorAll(selector)].map(item => item.getBoundingClientRect());
      const images = box('img');
      return {
        column: element.parentElement!.getBoundingClientRect().toJSON(),
        images: images.map(image => image.toJSON()),
        captions: box('figcaption').map(caption => caption.toJSON()),
        renderedRatios: images.map(image => image.width / image.height),
        sourceRatios: [...element.querySelectorAll('img')].map(
          image => Number(image.getAttribute('width')) / Number(image.getAttribute('height')),
        ),
      };
    });
    const [first, second, third] = measured.images;
    const [firstCaption, secondCaption, thirdCaption] = measured.captions;
    const sideBySide = width >= 768;
    if (sideBySide) {
      expect(Math.abs(first.top - second.top), `pair side by side at ${at}`).toBeLessThanOrEqual(1);
      expect(Math.abs(first.height - second.height), `pair at one height at ${at}`).toBeLessThanOrEqual(1.5);
      expect(Math.abs(firstCaption.top - secondCaption.top), `pair captions on one line at ${at}`).toBeLessThanOrEqual(1);
    } else {
      expect(second.top, `stacked at ${at}`).toBeGreaterThan(firstCaption.bottom);
    }
    // The last photo has a row of its own.
    expect(third.top, `last photo on its own row at ${at}`).toBeGreaterThan(Math.max(firstCaption.bottom, secondCaption.bottom));
    expect(thirdCaption.top).toBeGreaterThan(third.bottom);
    // Every row has the same left and right edges, centered in the column, and every caption starts under its photo,
    // so each row's first caption starts on the rows' shared left edge.
    const rows = sideBySide ? [[first, second], [third]] : [[first], [second], [third]];
    const edges = rows.map(row => ({ left: row[0].left, right: row[row.length - 1].right }));
    for (const [index, row] of edges.entries()) {
      expect(Math.abs(row.left - edges[0].left), `row ${index + 1}'s left edge at ${at}`).toBeLessThanOrEqual(1);
      expect(Math.abs(row.right - edges[0].right), `row ${index + 1}'s right edge at ${at}`).toBeLessThanOrEqual(1);
    }
    measured.captions.forEach((caption, index) =>
      expect(Math.abs(caption.left - measured.images[index].left), `caption ${index + 1}'s start at ${at}`).toBeLessThanOrEqual(1),
    );
    const inset = { left: edges[0].left - measured.column.left, right: measured.column.right - edges[0].right };
    expect(Math.abs(inset.left - inset.right), `rows centered in the column at ${at}`).toBeLessThanOrEqual(1);
    // The rows are as wide as the column, unless that would make a photo taller than 75vh, as a figure is never: then
    // they are only as much narrower as keeps the tallest photo at 75vh.
    const tallest = Math.max(...measured.images.map(image => image.height));
    expect(tallest, `no photo taller than 75vh at ${at}`).toBeLessThanOrEqual(0.75 * height + 1);
    if (inset.left > 1) expect(tallest, `rows narrower than the column at ${at}`).toBeGreaterThanOrEqual(0.75 * height - 1);
    // Every photo keeps its own shape.
    measured.renderedRatios.forEach((ratio, index) =>
      expect(ratio, `photo ${index + 1} shape at ${at}`).toBeCloseTo(measured.sourceRatios[index], 1),
    );
    const lastLines = await gallery.locator('figcaption').evaluateAll(lastLineWordCounts);
    expect(Math.min(...lastLines), `a caption ends in one word on a line of its own at ${at}`).toBeGreaterThan(1);
    const clipCaption = await page.locator('#demo .video-demo figcaption').evaluateAll(lastLineWordCounts);
    expect(clipCaption[0], `the clip's caption ends in one word on a line of its own at ${at}`).toBeGreaterThan(1);
  }
});

test('a demo video is never stretched past its own width', async ({ page }) => {
  // Demo.astro caps each clip's figure at its source's width (--source-width, the poster's, which is a frame of the
  // clip), so a low-resolution clip, such as a GIF turned MP4, never fills the column as a blurry box. Every real clip
  // is checked against its own frames first.
  for (const slug of ['meichu', 'eurobot']) {
    await page.goto(`/projects/${slug}/`);
    const video = page.locator('#demo video').first();
    await video.scrollIntoViewIfNeeded();
    await expect.poll(() => video.evaluate(element => (element as HTMLVideoElement).videoWidth)).toBeGreaterThan(0);
    const { shown, native, sourceWidth } = await video.evaluate(element => ({
      shown: element.getBoundingClientRect().width,
      native: (element as HTMLVideoElement).videoWidth,
      sourceWidth: (element.closest('.video-demo') as HTMLElement).style.getPropertyValue('--source-width').trim(),
    }));
    expect(sourceWidth, `${slug}: the cap is the clip's own width`).toBe(`${native}px`);
    expect(shown, `${slug}: shown wider than its frames`).toBeLessThanOrEqual(native + 0.5);
  }
  // No clip on the site is narrower than its column today, so the cap never binds on a real one. The Meichu replay's
  // figure is given a 384px source's cap, as Demo.astro would write it for such a clip: on a laptop or desktop, where
  // the column is wider than that, the clip must shrink to 384px.
  await page.goto('/projects/meichu/');
  const figure = page.locator('#demo .video-demo').first();
  await figure.scrollIntoViewIfNeeded();
  const narrowSourceWidth = 384;
  const { shown, column } = await figure.evaluate((element, width) => {
    (element as HTMLElement).style.setProperty('--source-width', `${width}px`);
    return {
      shown: element.querySelector('video')!.getBoundingClientRect().width,
      column: element.parentElement!.getBoundingClientRect().width,
    };
  }, narrowSourceWidth);
  expect(shown).toBeCloseTo(Math.min(narrowSourceWidth, column), 0);
});

test('dalabx page carries the disclaimer and the honest limits', async ({ page }) => {
  await page.goto('/projects/dalabx/');
  const main = page.locator('main');
  await expect(main).toContainText('it is not company code');
  await expect(main).toContainText('0.590');
  await expect(main).toContainText(/27 (test )?images/);
  await expect(page.locator('pre.terminal')).toHaveCount(2);
  // The wafer figure is traced from the internship reports only (no wafer code is published); the
  // backend figure is traced from the public demo's code.
  const tags = page.locator('#architecture .provenance-tag');
  await expect(tags).toHaveText(['redrawn from reports', 'redrawn from code']);
  // The backend demo lives in the Markdown body; the frontmatter disclaimer shares its wording, so pin
  // the body itself: the "More" section, its own disclaimer, and a line found nowhere else.
  const more = page.locator('section#more');
  await expect(more).toHaveCount(1);
  await expect(more).toContainText('it is not company code and holds no company data');
  await expect(more).toContainText('One way in.');
  // Kyle's internship in order (Kyle, 2026-11-20): the backend in the first half, the wafer defects in the second.
  await expect(page.locator('.project-facts')).toContainText('I worked on the backend, then built the defect detector.');
  await expect(more).toContainText('In the first half of my internship, I worked on the backend');
  await expect(more).toContainText('In the second half, I moved to the wafer defect research above.');
});

test('dalabx terminal demos are the captured CI runs, ending in their real totals', async ({ page }) => {
  await page.goto('/projects/dalabx/');
  const terminals = page.locator('pre.terminal');
  await expect(terminals.nth(0)).toContainText('80 passed, 9 deselected');
  await expect(terminals.nth(1)).toContainText('tests/e2e/test_through_nginx.py::test_rbac_enforced_through_nginx PASSED');
  await expect(terminals.nth(1)).toContainText('9 passed, 80 deselected');
  await expect(
    page.locator('main a[href="https://github.com/kylevirtuous1211/probe-card-diagnostics-demo"]').first(),
  ).toBeVisible();
});

// Every page of the built site, as a visitor's path: `index.html` files by their folder, and the 404 page by a
// mistyped project slug, which is how a visitor reaches it. Playwright's webServer builds dist/ before any test runs.
function builtPagePaths(configFile: string): string[] {
  const distRoot = join(dirname(configFile), 'dist');
  return readdirSync(distRoot, { recursive: true })
    .map(file => file.replace(/\\/g, '/'))
    .filter(file => file.endsWith('.html'))
    .map(file => {
      if (file === '404.html') return '/projects/not-a-project/';
      return `/${file.replace(/(^|\/)index\.html$/, '$1')}`;
    })
    .sort();
}

test('no page names a private word in the text a visitor reads', async ({ page }, testInfo) => {
  // The DALABx page is where the client would slip in, but every page is read. The dist guards search the built
  // files byte for byte; this reads the rendered text, where a word split across tags comes back together.
  const words = privateWords();
  test.skip(
    words.length === 0 && !privateWordsRequired(),
    `set ${PRIVATE_WORDS_ENV} (comma-separated) to search every page's text for the private words`,
  );
  expect(words.length, `${PRIVATE_WORDS_ENV} is empty; CI sets it from the repository secret of that name`).toBeGreaterThan(
    0,
  );
  // A count, never a word: a list that is not comma-separated shows in the log as fewer words than the secret holds.
  console.log(`page text rule (${testInfo.project.name}), private words: searching for ${words.length}`);
  const pages = builtPagePaths(testInfo.config.configFile!);
  // The homepage, six project pages, and the 404; fewer means the build or the listing broke.
  expect(pages.length).toBeGreaterThanOrEqual(8);
  expect(pages).toContain('/projects/dalabx/');
  // Each word by its place in the list, never by its spelling: CI logs are public.
  const problems: string[] = [];
  for (const path of pages) {
    await page.goto(path);
    const text = `${await page.title()}\n${await page.locator('body').innerText()}`;
    for (const label of privateWordsIn(text, words)) problems.push(`${path}: ${label}`);
  }
  expect(problems).toEqual([]);
});

test('no page shows a middle dot, which Kyle asked the site never to use', async ({ page }, testInfo) => {
  const problems: string[] = [];
  for (const path of builtPagePaths(testInfo.config.configFile!)) {
    await page.goto(path);
    const text = `${await page.title()}\n${await page.locator('body').innerText()}`;
    const lines = text.split('\n').filter(line => line.includes('·'));
    if (lines.length > 0) problems.push(`${path}: ${lines.join(' / ')}`);
  }
  expect(problems).toEqual([]);
});

test('remain shows its accuracy chart under the numbers it backs up, and has no Demo section', async ({ page }) => {
  await page.goto('/projects/remain/');
  await expect(page.locator('#demo')).toHaveCount(0);
  await expect(page.getByRole('heading', { name: /demo/i })).toHaveCount(0);
  const chart = page.locator('#results .result-images img');
  await expect(chart).toHaveCount(1);
  await expect(chart).toHaveAttribute('alt', /^Scatter plot of accuracy outside the context window/);
  const tilesBottom = await page.locator('#results .stats').evaluate(tiles => tiles.getBoundingClientRect().bottom);
  const chartTop = await chart.evaluate(image => image.getBoundingClientRect().top);
  expect(chartTop).toBeGreaterThan(tilesBottom);
});
