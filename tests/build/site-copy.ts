import { expect, type TestInfo } from '@playwright/test';
import { cpSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { dirname, join } from 'node:path';

// Top-level entries that are never needed to build the site (or are build outputs themselves).
const SKIPPED_ENTRIES = new Set([
  'node_modules',
  'dist',
  '.astro',
  '.git',
  '.superpowers',
  'test-results',
  'playwright-report',
  'tools',
]);

// Builds a copy of the site with one edit, `before` replaced by `after` in the file at `relativePath`, and returns the
// build's exit status and output. The copy lives in the test's output directory inside the repo, so Node resolves the
// repo's node_modules by walking up, while the copy still gets its own Astro cache and build output.
export function buildCopyWithEdit(
  testInfo: TestInfo,
  relativePath: string,
  before: string,
  after: string,
): { status: number | null; output: string } {
  const repoRoot = dirname(testInfo.config.configFile!);
  const siteCopy = testInfo.outputPath('site-copy');
  // Copied entry by entry: Node refuses to copy a directory into its own subdirectory.
  for (const entry of readdirSync(repoRoot)) {
    if (SKIPPED_ENTRIES.has(entry)) continue;
    cpSync(join(repoRoot, entry), join(siteCopy, entry), { recursive: true });
  }

  const editedFile = join(siteCopy, relativePath);
  const original = readFileSync(editedFile, 'utf8');
  expect(original).toContain(before);
  writeFileSync(editedFile, original.replace(before, after));

  const astroCli = join(repoRoot, 'node_modules', 'astro', 'bin', 'astro.mjs');
  const build = spawnSync(process.execPath, [astroCli, 'build'], { cwd: siteCopy, encoding: 'utf8' });
  return { status: build.status, output: `${build.stdout}\n${build.stderr}` };
}
