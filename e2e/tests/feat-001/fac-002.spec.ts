import { expect, test } from '@playwright/test';

import {
  expectRepresentativeList,
  expectSectionTitles,
  expectTitleCount,
  openSignedInTasks,
  representativeTaskIds,
  resetTasks,
  taskSection,
} from '../../support/tasks';

test('Mixed task sections show newest tasks first', { tag: ['@FEAT-001', '@FAC-002'] }, async ({ page }) => {
  await test.step('Given the saved list has Open and Done tasks added at known times', async () => {
    resetTasks(representativeTaskIds);
  });

  await test.step('When the user opens Your task list', async () => {
    await openSignedInTasks(page);
  });

  await test.step('Then Open appears above Done', async () => {
    const openTop = await taskSection(page, 'Open').boundingBox();
    const doneTop = await taskSection(page, 'Done').boundingBox();
    expect(openTop?.y).toBeLessThan(doneTop?.y ?? 0);
  });

  await test.step("And Open shows Send April invoices before Confirm Friday's supplier delivery before Restock shipping labels", async () => {
    await expectSectionTitles(page, 'Open', [
      'Send April invoices',
      "Confirm Friday's supplier delivery",
      'Restock shipping labels',
    ]);
  });

  await test.step("And Done shows Reconcile last week's receipts before Reply to the wholesale inquiry", async () => {
    await expectSectionTitles(page, 'Done', [
      "Reconcile last week's receipts",
      'Reply to the wholesale inquiry',
    ]);
  });

  await test.step('And each saved task title appears once', async () => {
    await expectRepresentativeList(page);
    await expectTitleCount(page, 'Send April invoices', 1);
    await expectTitleCount(page, "Confirm Friday's supplier delivery", 1);
    await expectTitleCount(page, 'Restock shipping labels', 1);
    await expectTitleCount(page, "Reconcile last week's receipts", 1);
    await expectTitleCount(page, 'Reply to the wholesale inquiry', 1);
  });
});

test('Empty sections keep their headings and messages', { tag: ['@FEAT-001', '@FAC-002'] }, async ({ page }) => {
  await test.step('Given the saved list has no Open tasks and no Done tasks', async () => {
    resetTasks([]);
  });

  await test.step('When the user opens Your task list', async () => {
    await openSignedInTasks(page);
  });

  await test.step('Then the Open heading remains visible with its empty message', async () => {
    const open = taskSection(page, 'Open');
    await expect(open.getByRole('heading', { name: 'Open' })).toBeVisible();
    await expect(open.getByText('No open tasks. Add a task above to get started.')).toBeVisible();
  });

  await test.step('And the Done heading remains visible with its empty message', async () => {
    const done = taskSection(page, 'Done');
    await expect(done.getByRole('heading', { name: 'Done' })).toBeVisible();
    await expect(done.getByText('No completed tasks yet. Tasks you mark done appear here.')).toBeVisible();
  });
});
