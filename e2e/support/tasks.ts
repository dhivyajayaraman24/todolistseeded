import { expect, type Locator, type Page } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

import { provisionedAccount, signIn } from './foundation';

export type FacId =
  | 'FAC-001'
  | 'FAC-002'
  | 'FAC-003'
  | 'FAC-004'
  | 'FAC-005'
  | 'FAC-006'
  | 'FAC-007'
  | 'FAC-008';

type SeedTask = {
  id: string;
  title: string;
  status: 'open' | 'done';
  creation_order: string;
};

const e2eDir = process.cwd();
const seedPath = path.join(
  e2eDir,
  'fixtures',
  'feat-001-personal-task-tracking.seed.json',
);
const databaseUrl = `sqlite:///${path.join(e2eDir, '.tmp', 'foundation.sqlite3')}`;
const backendPython = path.join(e2eDir, '.tmp', 'backend-venv', 'bin', 'python');
export const appUrl = 'http://127.0.0.1:5173/';

const seed = JSON.parse(fs.readFileSync(seedPath, 'utf-8'));
const tasksById = new Map<string, SeedTask>(
  seed.tasks.map((task: SeedTask) => [task.id, task]),
);

export const representativeTaskIds = seed.scenarios['FAC-001'] as string[];

export const titles = {
  add: seed.scenario_data.attempted_title_inputs.title_only_add as string,
  empty: seed.scenario_data.attempted_title_inputs.empty_title as string,
  whitespace: seed.scenario_data.attempted_title_inputs.whitespace_title as string,
  restart: seed.scenario_data.attempted_title_inputs.restart_persistence_title as string,
  retryAdd: seed.scenario_data.attempted_title_inputs.retry_add_title as string,
};

export function taskById(taskId: string) {
  const task = tasksById.get(taskId);
  if (!task) {
    throw new Error(`Missing seed task ${taskId}`);
  }
  return task;
}

export function tasksFor(facId: FacId) {
  return (seed.scenarios[facId] as string[]).map(taskById);
}

export function resetTasks(taskIds: string[]) {
  execFileSync(
    backendPython,
    [
      'support/seed_tasks.py',
      '--seed',
      seedPath,
      ...taskIds.flatMap((taskId) => ['--task-id', taskId]),
    ],
    {
      cwd: e2eDir,
      env: {
        ...process.env,
        APP_ENV: 'local',
        DATABASE_URL: databaseUrl,
        PYTHONPATH: path.join(e2eDir, '..', 'backend'),
      },
      stdio: 'pipe',
    },
  );
}

export async function signInToTasks(page: Page) {
  await page.goto(appUrl);
  await signIn(page, provisionedAccount.email, provisionedAccount.password);
  await expect(page.getByText('Your task list', { exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Personal task tracking' })).toBeVisible();
  await expect(page.getByLabel('Task title')).toBeVisible();
}

export async function openSignedInTasks(page: Page) {
  await page.goto(appUrl);
  if (await page.getByRole('button', { name: 'Sign in' }).isVisible()) {
    await signIn(page, provisionedAccount.email, provisionedAccount.password);
  }
  await expect(page.getByText('Your task list', { exact: true })).toBeVisible();
  await expect(page.getByLabel('Task title')).toBeVisible();
}

export function taskSection(page: Page, name: 'Open' | 'Done') {
  return page.getByRole('region', { name });
}

export function taskItem(page: Page, sectionName: 'Open' | 'Done', title: string) {
  return taskSection(page, sectionName).getByRole('listitem').filter({ hasText: title });
}

export async function expectSectionTitles(
  page: Page,
  sectionName: 'Open' | 'Done',
  expectedTitles: string[],
) {
  const section = taskSection(page, sectionName);
  await expect(section.getByRole('heading', { name: sectionName })).toBeVisible();
  const items = section.getByRole('listitem');
  await expect(items).toHaveCount(expectedTitles.length);
  for (const [index, title] of expectedTitles.entries()) {
    await expect(items.nth(index)).toContainText(title);
  }
}

export async function expectSectionContainsTitlesInOrder(
  page: Page,
  sectionName: 'Open' | 'Done',
  expectedTitles: string[],
) {
  const section = taskSection(page, sectionName);
  await expect(section.getByRole('heading', { name: sectionName })).toBeVisible();
  const items = section.getByRole('listitem');
  let previousIndex = -1;

  for (const title of expectedTitles) {
    const matchingItems = items.filter({ hasText: title });
    await expect(matchingItems).toHaveCount(1);
    const itemIndex = await matchingItems.first().evaluate((element) => {
      const siblings = Array.from(element.parentElement?.children ?? []);
      return siblings.indexOf(element);
    });
    expect(itemIndex).toBeGreaterThan(previousIndex);
    previousIndex = itemIndex;
  }
}

export async function expectTitleCount(page: Page, title: string, count: number) {
  await expect(page.getByText(title, { exact: true })).toHaveCount(count);
}

export async function expectRepresentativeList(page: Page) {
  await expectSectionTitles(page, 'Open', [
    'Send April invoices',
    "Confirm Friday's supplier delivery",
    'Restock shipping labels',
  ]);
  await expectSectionTitles(page, 'Done', [
    "Reconcile last week's receipts",
    'Reply to the wholesale inquiry',
  ]);
}

export async function addTask(page: Page, title: string) {
  await page.getByLabel('Task title').fill(title);
  await page.getByRole('button', { name: 'Add' }).click();
}

export async function markDone(page: Page, title: string) {
  await page.getByRole('button', { name: `Mark done ${title}` }).click();
}

export async function reopenTask(page: Page, title: string) {
  await page.getByRole('button', { name: `Reopen ${title}` }).click();
}

export async function expectTaskInSectionOnly(
  page: Page,
  title: string,
  sectionName: 'Open' | 'Done',
) {
  const otherSection = sectionName === 'Open' ? 'Done' : 'Open';
  await expect(taskItem(page, sectionName, title)).toHaveCount(1);
  await expect(taskItem(page, otherSection, title)).toHaveCount(0);
}

export async function failNextRequest(page: Page, matcher: string | RegExp) {
  let failed = false;
  await page.route(matcher, async (route) => {
    if (!failed) {
      failed = true;
      await route.abort('failed');
      await page.unroute(matcher);
      return;
    }
    await route.continue();
  });
}

export async function loseNextResponseAfterCommit(page: Page, matcher: string | RegExp) {
  let lost = false;
  await page.route(matcher, async (route) => {
    if (!lost) {
      lost = true;
      await route.fetch();
      await route.abort('failed');
      await page.unroute(matcher);
      return;
    }
    await route.continue();
  });
}

export async function retrySave(page: Page) {
  await page.getByRole('button', { name: 'Retry' }).click();
}

export async function expectRetrySaveVisible(page: Page) {
  await expect(page.getByRole('alert')).toContainText(
    'The save could not be confirmed. Retry to check the saved task state.',
  );
  await expect(page.getByRole('button', { name: 'Retry' })).toBeVisible();
}

export function sectionLocator(page: Page, sectionName: 'Open' | 'Done'): Locator {
  return taskSection(page, sectionName);
}
