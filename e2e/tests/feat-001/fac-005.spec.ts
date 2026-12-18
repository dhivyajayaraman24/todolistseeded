import { expect, test } from '@playwright/test';

import {
  addTask,
  appUrl,
  expectSectionContainsTitlesInOrder,
  expectTaskInSectionOnly,
  markDone,
  openSignedInTasks,
  reopenTask,
  representativeTaskIds,
  resetTasks,
  titles,
} from '../../support/tasks';
import { provisionedAccount, signIn } from '../../support/foundation';

test('Saved task changes survive browser restart', { tag: ['@FEAT-001', '@FAC-005'] }, async ({ page, browser }) => {
  await test.step('Given the user is signed in to the saved list', async () => {
    resetTasks(representativeTaskIds);
    await openSignedInTasks(page);
    await expectSectionContainsTitlesInOrder(page, 'Open', [
      'Send April invoices',
      "Confirm Friday's supplier delivery",
      'Restock shipping labels',
    ]);
    await expectSectionContainsTitlesInOrder(page, 'Done', [
      "Reconcile last week's receipts",
      'Reply to the wholesale inquiry',
    ]);
  });

  await test.step('When the user adds Pick up the cleaned table linens', async () => {
    await addTask(page, titles.restart);
    await expectTaskInSectionOnly(page, titles.restart, 'Open');
  });

  await test.step('And the user marks Pick up the cleaned table linens done', async () => {
    await markDone(page, titles.restart);
    await expectTaskInSectionOnly(page, titles.restart, 'Done');
  });

  await test.step('And the user reopens Pick up the cleaned table linens', async () => {
    await reopenTask(page, titles.restart);
    await expectTaskInSectionOnly(page, titles.restart, 'Open');
  });

  await test.step('And the browser is closed and reopened', async () => {
    await page.context().close();
    const context = await browser.newContext();
    page = await context.newPage();
    await page.goto(appUrl);
  });

  await test.step('And the user signs in again if prompted', async () => {
    if (await page.getByRole('button', { name: 'Sign in' }).isVisible()) {
      await signIn(page, provisionedAccount.email, provisionedAccount.password);
    }
    await expect(page.getByText('Your task list', { exact: true })).toBeVisible();
  });

  await test.step('Then Your task list shows Pick up the cleaned table linens in Open', async () => {
    await expectTaskInSectionOnly(page, titles.restart, 'Open');
  });

  await test.step('And the representative saved titles keep their sections and newest-first order', async () => {
    await expectSectionContainsTitlesInOrder(page, 'Open', [
      'Send April invoices',
      "Confirm Friday's supplier delivery",
      'Restock shipping labels',
    ]);
    await expectSectionContainsTitlesInOrder(page, 'Done', [
      "Reconcile last week's receipts",
      'Reply to the wholesale inquiry',
    ]);
  });
});
