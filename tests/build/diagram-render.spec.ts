import { test, expect } from '@playwright/test';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { DIAGRAM_DIR, RECORD_DIR, renderSvg, scaleFor } from '../../scripts/diagram-render.mjs';

// The tools tests check each numbered-column diagram's PNG against its render record, without a browser. Here CI's
// Chromium draws every committed SVG again: each must still render with every picture it names, in DM Sans only, at
// the size its record states. The pixels are not compared, since Linux and Windows rasterize text differently.
const records = readdirSync(RECORD_DIR).filter(name => name.endsWith('.json'));

test('there is a render record for at least one diagram', () => {
  expect(records.length).toBeGreaterThan(0);
});

for (const recordName of records) {
  const stem = recordName.slice(0, -'.json'.length);
  test(`the ${stem} diagram renders cleanly in DM Sans at its recorded size`, async ({ browser }) => {
    const record = JSON.parse(readFileSync(join(RECORD_DIR, recordName), 'utf8'));
    expect(record.scale).toBe(scaleFor(record.width));
    const context = await browser.newContext({ deviceScaleFactor: record.scale });
    try {
      const page = await context.newPage();
      const { width, height, complaints } = await renderSvg(page, join(DIAGRAM_DIR, `${stem}.svg`));
      expect(complaints).toEqual([]);
      expect({ width, height }).toEqual({ width: record.width, height: record.height });
    } finally {
      await context.close();
    }
  });
}
