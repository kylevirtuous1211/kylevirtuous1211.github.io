import { defineConfig, devices } from '@playwright/test';

// Only process.env is needed here; this avoids adding @types/node as a dependency.
declare const process: { env: Record<string, string | undefined> };

const isCI = Boolean(process.env.CI);
// Never reuse a server that is already listening: it may be `astro dev` (default port 4321)
// or another test run with a different build, and the tests would silently check the wrong
// site. A dedicated port (overridable via PLAYWRIGHT_PORT) makes a clash fail loudly instead.
// A second run must use a separate checkout (a worktree), not just another port: both runs
// share dist/ and test-results/, and each run clears test-results/ on start, which deletes the
// other run's trace files mid-test (browserContext.close: ENOENT ... .playwright-artifacts-N).
const port = Number(process.env.PLAYWRIGHT_PORT ?? 4329);

export default defineConfig({
  testDir: './tests',
  fullyParallel: true,
  forbidOnly: isCI,
  // CI uploads no report (see .github/workflows/ci.yml), so it writes none either.
  reporter: 'list',
  use: {
    baseURL: `http://localhost:${port}`,
    // Kept in test-results/ for a local run. CI keeps none: a trace holds every page's DOM, and CI's artifacts are
    // public.
    trace: isCI ? 'off' : 'retain-on-failure',
  },
  projects: [
    {
      name: 'desktop',
      testDir: './tests/e2e',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } },
    },
    {
      // The browser window Kyle shares in the interview: a 1280x720 laptop screen leaves roughly 590 to 630px
      // of viewport under the tab strip, address bar, and taskbar, so 600 tall, not the full-screen 720.
      name: 'laptop',
      testDir: './tests/e2e',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 600 } },
    },
    {
      name: 'mobile',
      testDir: './tests/e2e',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 390, height: 844 },
        isMobile: true,
        hasTouch: true,
        deviceScaleFactor: 3,
      },
    },
    {
      // The narrowest phones still in use (iPhone SE 1st generation); only the site-wide layout guards run here.
      name: 'small-phone',
      testDir: './tests/e2e',
      testMatch: 'site-guards.spec.ts',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 320, height: 568 },
        isMobile: true,
        hasTouch: true,
        deviceScaleFactor: 2,
      },
    },
    {
      // A tablet in portrait (iPad); only the site-wide layout guards run here.
      name: 'tablet',
      testDir: './tests/e2e',
      testMatch: 'site-guards.spec.ts',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 768, height: 1024 },
        isMobile: true,
        hasTouch: true,
        deviceScaleFactor: 2,
      },
    },
    {
      // Builds a modified copy of the site; viewport-independent, so it runs once.
      name: 'build',
      testDir: './tests/build',
    },
    {
      // The private-word and phone rules the guards share, against the same cases as the Python guards' tests; it
      // needs no browser or viewport, so it runs once.
      name: 'rules',
      testDir: './tests/rules',
    },
    {
      // Reads the dist/ that the webServer command builds; viewport-independent, so it runs once. Only the
      // image width guard opens a browser, to decode every image file in dist/.
      name: 'dist',
      testDir: './tests/dist',
    },
  ],
  webServer: {
    // --ignore-lock: `astro preview` keeps one lock per project in .astro/preview.json, so without it a
    // preview the user is running (or one Playwright killed without cleanup) blocks the test server.
    // `--force` would kill the user's server instead. The port check above still catches real clashes.
    command: `pnpm build && pnpm preview --port ${port} --ignore-lock`,
    url: `http://localhost:${port}`,
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
