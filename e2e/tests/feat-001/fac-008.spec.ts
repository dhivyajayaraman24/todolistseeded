import { expect, test } from '@playwright/test';

import {
  expectRepresentativeList,
  representativeTaskIds,
  resetTasks,
  taskSection,
} from '../../support/tasks';
import { provisionedAccount, signIn } from '../../support/foundation';

test('Retry after failed first list load shows saved tasks', { tag: ['@FEAT-001', '@FAC-008'] }, async ({ page }) => {
  await test.step('Given the first list read cannot be completed', async () => {
    resetTasks(representativeTaskIds);
    let failed = false;
    await page.route((url) => url.pathname === '/api/tasks', async (route) => {
      if (!failed && route.request().method() === 'GET') {
        failed = true;
        await route.fulfill({
          contentType: 'application/json',
          status: 503,
          body: JSON.stringify({
            code: 'persistence_error',
            message: 'Tasks could not be loaded. Please retry.',
          }),
        });
        return;
      }
      await route.continue();
    });
  });

  await test.step('When the user opens Your task list', async () => {
    await page.goto('/');
    if (await page.getByRole('button', { name: 'Sign in' }).isVisible()) {
      await signIn(page, provisionedAccount.email, provisionedAccount.password);
    }
  });

  await test.step('Then a retriable load error is shown instead of saved empty sections', async () => {
    await expect(page.getByRole('alert')).toContainText('Tasks could not be loaded. Please retry.');
    await expect(page.getByRole('button', { name: 'Retry' })).toBeVisible();
    await expect(taskSection(page, 'Open')).toHaveCount(0);
    await expect(taskSection(page, 'Done')).toHaveCount(0);
  });

  await test.step('When the user retries loading the list', async () => {
    await page.getByRole('button', { name: 'Retry' }).click();
  });

  await test.step('Then Open and Done show the saved representative task titles', async () => {
    await expectRepresentativeList(page);
  });
});
