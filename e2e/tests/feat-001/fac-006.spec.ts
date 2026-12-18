import { expect, test } from '@playwright/test';

import {
  addTask,
  expectRepresentativeList,
  expectRetrySaveVisible,
  expectTaskInSectionOnly,
  failNextRequest,
  loseNextResponseAfterCommit,
  openSignedInTasks,
  representativeTaskIds,
  resetTasks,
  retrySave,
  taskSection,
  titles,
} from '../../support/tasks';

test('Failed add keeps the entered title for retry', { tag: ['@FEAT-001', '@FAC-006'] }, async ({ page }) => {
  await test.step('Given the saved list is unchanged because the add request cannot be confirmed', async () => {
    resetTasks(representativeTaskIds);
    await openSignedInTasks(page);
    await failNextRequest(page, '**/api/tasks');
  });

  await test.step('When the user tries to add Schedule the May printer service', async () => {
    await addTask(page, titles.retryAdd);
  });

  await test.step('Then Schedule the May printer service remains available to submit again', async () => {
    await expectRetrySaveVisible(page);
    await expect(page.getByLabel('Task title')).toHaveValue(titles.retryAdd);
  });

  await test.step('And the confirmed Open and Done lists are unchanged', async () => {
    await expectRepresentativeList(page);
    await expect(taskSection(page, 'Open').getByRole('listitem')).toHaveCount(3);
    await expect(taskSection(page, 'Done').getByRole('listitem')).toHaveCount(2);
  });

  await test.step('When the user retries the add', async () => {
    await retrySave(page);
  });

  await test.step('Then Schedule the May printer service appears exactly once at the top of Open', async () => {
    await expectTaskInSectionOnly(page, titles.retryAdd, 'Open');
    await expect(taskSection(page, 'Open').getByRole('listitem').first()).toContainText(titles.retryAdd);
  });
});

test('Add retry confirms one committed task after a lost response', { tag: ['@FEAT-001', '@FAC-006'] }, async ({ page }) => {
  await test.step('Given Schedule the May printer service was saved but the confirmation response was lost', async () => {
    resetTasks([]);
    await openSignedInTasks(page);
    await loseNextResponseAfterCommit(page, '**/api/tasks');
    await addTask(page, titles.retryAdd);
    await expectRetrySaveVisible(page);
  });

  await test.step('When the user retries the add', async () => {
    await retrySave(page);
  });

  await test.step('Then Schedule the May printer service is confirmed exactly once in Open', async () => {
    await expectTaskInSectionOnly(page, titles.retryAdd, 'Open');
    await expect(page.getByText(titles.retryAdd, { exact: true })).toHaveCount(1);
  });

  await test.step('And the entered title is no longer shown as an unconfirmed draft', async () => {
    await expect(page.getByLabel('Task title')).toHaveValue('');
    await expect(page.getByRole('alert')).toHaveCount(0);
  });
});
