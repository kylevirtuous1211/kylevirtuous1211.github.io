// Renders public/favicon.svg into public/favicon.ico (16, 32 and 48 px PNG entries).
// favicon.svg is the source of truth; rerun `node scripts/build-favicon-ico.mjs` after editing it.
import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from '@playwright/test';

const svgUrl = new URL('../public/favicon.svg', import.meta.url);
const icoUrl = new URL('../public/favicon.ico', import.meta.url);
const sizes = [16, 32, 48];

const svgMarkup = await readFile(svgUrl, 'utf8');
const browser = await chromium.launch();
const pngImages = [];
try {
  for (const size of sizes) {
    const page = await browser.newPage({ viewport: { width: size, height: size } });
    const dataUrl = `data:image/svg+xml;base64,${Buffer.from(svgMarkup).toString('base64')}`;
    await page.setContent(
      `<style>html,body{margin:0;background:transparent}</style><img src="${dataUrl}" width="${size}" height="${size}">`,
    );
    pngImages.push(await page.screenshot({ omitBackground: true }));
    await page.close();
  }
} finally {
  await browser.close();
}

// ICO layout: 6-byte header, one 16-byte directory entry per image, then the PNG payloads.
const headerSize = 6;
const entrySize = 16;
const header = Buffer.alloc(headerSize);
header.writeUInt16LE(0, 0); // reserved
header.writeUInt16LE(1, 2); // type 1 = icon
header.writeUInt16LE(sizes.length, 4);

let payloadOffset = headerSize + entrySize * sizes.length;
const entries = sizes.map((size, index) => {
  const entry = Buffer.alloc(entrySize);
  entry.writeUInt8(size, 0); // width (0 would mean 256)
  entry.writeUInt8(size, 1); // height
  entry.writeUInt8(0, 2); // palette size
  entry.writeUInt8(0, 3); // reserved
  entry.writeUInt16LE(1, 4); // colour planes
  entry.writeUInt16LE(32, 6); // bits per pixel
  entry.writeUInt32LE(pngImages[index].length, 8);
  entry.writeUInt32LE(payloadOffset, 12);
  payloadOffset += pngImages[index].length;
  return entry;
});

await writeFile(icoUrl, Buffer.concat([header, ...entries, ...pngImages]));
console.log(`Wrote ${fileURLToPath(icoUrl)} (${sizes.join(', ')} px)`);
