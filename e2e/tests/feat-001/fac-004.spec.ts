import { expect, test } from '@playwright/test';

import {
  expectTaskInSectionOnly,
  markDone,
  openSignedInTasks,
  reopenTask,
  resetTasks,
  taskSection,
} from '../../support/tasks';

test('Complete and reopen keep title and destination order', { tag: ['@FEAT-001', '@FAC-004'] }, async ({ page }) => {
  await test.step('Given the saved list shows Send April invoices at the top of Open', async () => {
    resetTasks([
      'task-send-april-invoices',
      'task-confirm-supplier-delivery',
      'task-restock-shipping-labels',
      'task-reconcile-receipts',
      'task-reply-wholesale-inquiry',
    ]);
    await openSignedInTasks(page);
    await expect(taskSection(page, 'Open').getByRole('listitem').first()).toContainText('Send April invoices');
  });

  await test.step('When the user marks Send April invoices done', async () => {
    await markDone(page, 'Send April invoices');
  });

  await test.step('Then Send April invoices moves to Done only after the change is confirmed', async () => {
    await expectTaskInSectionOnly(page, 'Send April invoices', 'Done');
  });

  await test.step('And Send April invoices keeps its title and appears ahead of the older Done tasks', async () => {
    const doneItems = taskSection(page, 'Done').getByRole('listitem');
    await expect(doneItems).toHaveCount(3);
    await expect(doneItems.nth(0)).toContainText('Send April invoices');
    await expect(doneItems.nth(1)).toContainText("Reconcile last week's receipts");
    await expect(doneItems.nth(2)).toContainText('Reply to the wholesale inquiry');
  });

  await test.step('When the user reopens Send April invoices', async () => {
    await reopenTask(page, 'Send April invoices');
  });

  await test.step('Then Send April invoices moves back to Open only after the change is confirmed', async () => {
    await expectTaskInSectionOnly(page, 'Send April invoices', 'Open');
  });

  await test.step('And Send April invoices keeps its title and returns ahead of the older Open tasks', async () => {
    const openItems = taskSection(page, 'Open').getByRole('listitem');
    await expect(openItems).toHaveCount(3);
    await expect(openItems.nth(0)).toContainText('Send April invoices');
    await expect(openItems.nth(1)).toContainText("Confirm Friday's supplier delivery");
    await expect(openItems.nth(2)).toContainText('Restock shipping labels');
  });
});
