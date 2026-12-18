import { expect, test } from '@playwright/test';

import {
  addTask,
  expectRepresentativeList,
  expectTaskInSectionOnly,
  openSignedInTasks,
  representativeTaskIds,
  resetTasks,
  taskSection,
  titles,
} from '../../support/tasks';

test('A title-only submission adds one Open task', { tag: ['@FEAT-001', '@FAC-003'] }, async ({ page }) => {
  await test.step('Given the saved list already shows the representative task titles', async () => {
    resetTasks(representativeTaskIds);
    await openSignedInTasks(page);
    await expectRepresentativeList(page);
  });

  await test.step('When the user adds Call Morgan about the spring catalog', async () => {
    await addTask(page, titles.add);
  });

  await test.step('Then Call Morgan about the spring catalog appears once at the top of Open', async () => {
    await expectTaskInSectionOnly(page, titles.add, 'Open');
    await expect(taskSection(page, 'Open').getByRole('listitem').first()).toContainText(titles.add);
  });

  await test.step('And the user is not asked for any other task details', async () => {
    await expect(page.getByRole('textbox')).toHaveCount(1);
    await expect(page.getByLabel('Due date')).toHaveCount(0);
    await expect(page.getByLabel('Description')).toHaveCount(0);
    await expect(page.getByLabel('Priority')).toHaveCount(0);
  });
});

test('Blank titles show inline feedback and add nothing', { tag: ['@FEAT-001', '@FAC-003'] }, async ({ page }) => {
  await test.step('Given the saved list already shows the representative task titles', async () => {
    resetTasks(representativeTaskIds);
    await openSignedInTasks(page);
    await expectRepresentativeList(page);
  });

  await test.step('When the user submits an empty title', async () => {
    await page.getByLabel('Task title').fill(titles.empty);
    await page.getByRole('button', { name: 'Add' }).click();
  });

  await test.step('Then inline title feedback asks for a task title', async () => {
    await expect(page.getByText('Enter a task title.')).toBeVisible();
    await expect(page.getByLabel('Task title')).toBeFocused();
  });

  await test.step('And the saved list is unchanged', async () => {
    await expectRepresentativeList(page);
    await expect(taskSection(page, 'Open').getByRole('listitem')).toHaveCount(3);
    await expect(taskSection(page, 'Done').getByRole('listitem')).toHaveCount(2);
  });

  await test.step('When the user submits a title made only of spaces', async () => {
    await page.getByLabel('Task title').fill(titles.whitespace);
    await page.getByRole('button', { name: 'Add' }).click();
  });

  await test.step('Then inline title feedback asks for a task title', async () => {
    await expect(page.getByText('Enter a task title.')).toBeVisible();
    await expect(page.getByLabel('Task title')).toBeFocused();
  });

  await test.step('And the saved list is still unchanged', async () => {
    await expectRepresentativeList(page);
    await expect(taskSection(page, 'Open').getByRole('listitem')).toHaveCount(3);
    await expect(taskSection(page, 'Done').getByRole('listitem')).toHaveCount(2);
  });
});
