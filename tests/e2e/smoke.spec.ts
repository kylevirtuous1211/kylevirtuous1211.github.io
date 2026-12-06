import { test, expect } from '@playwright/test';

test('homepage uses the Avocado & Walnut palette and fonts', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveTitle(/Kyle/);
  const body = page.locator('body');
  await expect(body).toHaveCSS('background-color', 'rgb(243, 233, 210)');
  await expect(body).toHaveCSS('color', 'rgb(59, 42, 30)');
  await expect(body).toHaveCSS('font-family', /DM Sans/);

  // The font-family string alone passes even when the webfont files never load, and
  // document.fonts.check() is also true for a family with no @font-face at all.
  // So load each face explicitly and require a loaded face whose weight range covers
  // the requested weight (font matching would otherwise fall back to a nearby weight).
  const requiredFonts = [
    { family: 'DM Sans', weight: 400 },
    { family: 'DM Sans', weight: 600 },
    { family: 'Fraunces Variable', weight: 900 },
  ];
  // Retried as a whole: a one-shot check fails the test on any transient font request hiccup.
  await expect(async () => {
    const loadedFonts = await page.evaluate(async fonts => {
      const results: string[] = [];
      for (const { family, weight } of fonts) {
        const faces = await document.fonts.load(`${weight} 16px "${family}"`, 'Kyle');
        const hasExactFace = faces.some(face => {
          const [minWeight, maxWeight = minWeight] = face.weight.split(' ').map(Number);
          return face.status === 'loaded' && minWeight <= weight && weight <= maxWeight;
        });
        if (hasExactFace) results.push(`${family} ${weight}`);
      }
      return results;
    }, requiredFonts);
    expect(loadedFonts).toEqual(requiredFonts.map(({ family, weight }) => `${family} ${weight}`));
  }).toPass();
});

test('favicons are served and use the site palette, not the Astro template logo', async ({ page, request }) => {
  await page.goto('/');
  const iconHrefs = await page
    .locator('link[rel="icon"]')
    .evaluateAll(links => links.map(link => link.getAttribute('href')));
  expect(iconHrefs).toEqual(['/favicon.svg', '/favicon.ico']);

  const svgResponse = await request.get('/favicon.svg');
  expect(svgResponse.ok()).toBe(true);
  const svgMarkup = await svgResponse.text();
  expect(svgMarkup).toContain('#E0A526');
  expect(svgMarkup).toContain('#3B2A1E');

  const icoResponse = await request.get('/favicon.ico');
  expect(icoResponse.ok()).toBe(true);
  const icoBytes = await icoResponse.body();
  // ICONDIR header: reserved 0, type 1 (icon), then the image count.
  expect([icoBytes.readUInt16LE(0), icoBytes.readUInt16LE(2), icoBytes.readUInt16LE(4)]).toEqual([0, 1, 3]);
});
