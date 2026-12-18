import { test } from '@playwright/test';

import {
  expectRetrySaveVisible,
  expectTaskInSectionOnly,
  failNextRequest,
  loseNextResponseAfterCommit,
  markDone,
  openSignedInTasks,
  reopenTask,
  representativeTaskIds,
  resetTasks,
  retrySave,
} from '../../support/tasks';

test("Failed complete keeps the task in its last confirmed section until retry", { tag: ['@FEAT-001', '@FAC-007'] }, async ({ page }) => {
  await test.step("Given Confirm Friday's supplier delivery is confirmed in Open", async () => {
    resetTasks(representativeTaskIds);
    await openSignedInTasks(page);
    await expectTaskInSectionOnly(page, "Confirm Friday's supplier delivery", 'Open');
  });

  await test.step('And the completion request cannot be confirmed', async () => {
    await failNextRequest(page, '**/api/tasks/task-confirm-supplier-delivery/status');
  });

  await test.step("When the user marks Confirm Friday's supplier delivery done", async () => {
    await markDone(page, "Confirm Friday's supplier delivery");
  });

  await test.step("Then Confirm Friday's supplier delivery remains in Open", async () => {
    await expectRetrySaveVisible(page);
    await expectTaskInSectionOnly(page, "Confirm Friday's supplier delivery", 'Open');
  });

  await test.step('When the user retries marking it done', async () => {
    await retrySave(page);
  });

  await test.step("Then Confirm Friday's supplier delivery moves to Done without reloading the page", async () => {
    await expectTaskInSectionOnly(page, "Confirm Friday's supplier delivery", 'Done');
  });
});

test("Failed reopen keeps the task in its last confirmed section until retry", { tag: ['@FEAT-001', '@FAC-007'] }, async ({ page }) => {
  await test.step("Given Reconcile last week's receipts is confirmed in Done", async () => {
    resetTasks(representativeTaskIds);
    await openSignedInTasks(page);
    await expectTaskInSectionOnly(page, "Reconcile last week's receipts", 'Done');
  });

  await test.step('And the reopen request cannot be confirmed', async () => {
    await failNextRequest(page, '**/api/tasks/task-reconcile-receipts/status');
  });

  await test.step("When the user reopens Reconcile last week's receipts", async () => {
    await reopenTask(page, "Reconcile last week's receipts");
  });

  await test.step("Then Reconcile last week's receipts remains in Done", async () => {
    await expectRetrySaveVisible(page);
    await expectTaskInSectionOnly(page, "Reconcile last week's receipts", 'Done');
  });

  await test.step('When the user retries reopening it', async () => {
    await retrySave(page);
  });

  await test.step("Then Reconcile last week's receipts moves to Open without reloading the page", async () => {
    await expectTaskInSectionOnly(page, "Reconcile last week's receipts", 'Open');
  });
});

test('Status retry accepts a committed change after a lost response', { tag: ['@FEAT-001', '@FAC-007'] }, async ({ page }) => {
  await test.step('Given Restock shipping labels was moved to Done but the confirmation response was lost', async () => {
    resetTasks(representativeTaskIds);
    await openSignedInTasks(page);
    await loseNextResponseAfterCommit(page, '**/api/tasks/task-restock-shipping-labels/status');
    await markDone(page, 'Restock shipping labels');
    await expectRetrySaveVisible(page);
    await expectTaskInSectionOnly(page, 'Restock shipping labels', 'Open');
  });

  await test.step('When the user retries marking Restock shipping labels done', async () => {
    await retrySave(page);
  });

  await test.step('Then Restock shipping labels is confirmed in Done without appearing back in Open', async () => {
    await expectTaskInSectionOnly(page, 'Restock shipping labels', 'Done');
  });

  await test.step('Given Reply to the wholesale inquiry was moved to Open but the confirmation response was lost', async () => {
    await loseNextResponseAfterCommit(page, '**/api/tasks/task-reply-wholesale-inquiry/status');
    await reopenTask(page, 'Reply to the wholesale inquiry');
    await expectRetrySaveVisible(page);
    await expectTaskInSectionOnly(page, 'Reply to the wholesale inquiry', 'Done');
  });

  await test.step('When the user retries reopening Reply to the wholesale inquiry', async () => {
    await retrySave(page);
  });

  await test.step('Then Reply to the wholesale inquiry is confirmed in Open without appearing back in Done', async () => {
    await expectTaskInSectionOnly(page, 'Reply to the wholesale inquiry', 'Open');
  });
});
