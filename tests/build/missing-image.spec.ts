import { test, expect } from '@playwright/test';
import { buildCopyWithEdit } from './site-copy';

test('a content file that points at a missing image fails the build and names the file', async ({}, testInfo) => {
  test.setTimeout(240_000);
  const { status, output } = buildCopyWithEdit(
    testInfo,
    'src/content/projects/twinworld.md',
    'image: ../../assets/twinworld/pipeline.png',
    'image: ../../assets/twinworld/no-such-figure.png',
  );
  expect(status, output).not.toBe(0);
  expect(output).toContain('Could not find requested image');
  expect(output).toContain('no-such-figure.png');
});

// The gallery's photos go through `image()` as figures do, so a photo that is not there fails the build too.
test('a gallery photo that points at a missing image fails the build and names the file', async ({}, testInfo) => {
  test.setTimeout(240_000);
  const { status, output } = buildCopyWithEdit(
    testInfo,
    'src/content/projects/eurobot.md',
    'image: ../../assets/eurobot/team-photo.jpg',
    'image: ../../assets/eurobot/no-such-photo.jpg',
  );
  expect(status, output).not.toBe(0);
  expect(output).toContain('Could not find requested image');
  expect(output).toContain('no-such-photo.jpg');
});
