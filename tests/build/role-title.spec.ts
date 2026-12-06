import { test, expect } from '@playwright/test';
import { ROLE_TITLE_MAX_LENGTH } from '../../src/role-lead';
import { buildCopyWithEdit } from './site-copy';

// The title block keeps a role's title (up to its first comma, semicolon, or full stop) on one line, so the schema
// requires one of at most ROLE_TITLE_MAX_LENGTH characters (src/role-lead.ts). DALABx's title is that long, so the
// site builds with a title at the limit and fails with one a character over it.
test('a role whose title is one character too long fails the build and names the rule', async ({}, testInfo) => {
  test.setTimeout(240_000);
  const title = 'Software and AI engineering trainee';
  expect(title.length).toBe(ROLE_TITLE_MAX_LENGTH + 1);
  const { status, output } = buildCopyWithEdit(
    testInfo,
    'src/content/projects/dalabx.md',
    'role: Software and AI engineering intern; I worked on the backend, then built the defect detector.',
    `role: ${title}; I worked on the backend, then built the defect detector.`,
  );
  expect(status, output).not.toBe(0);
  expect(output).toContain(`start the role with its title: at most ${ROLE_TITLE_MAX_LENGTH} characters`);
  expect(output).toContain('dalabx');
});
