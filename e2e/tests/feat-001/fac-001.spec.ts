import { expect, test } from '@playwright/test';

import {
  expectRepresentativeList,
  representativeTaskIds,
  resetTasks,
  signInToTasks,
} from '../../support/tasks';

test('Provisioned sign-in opens the seeded task list', { tag: ['@FEAT-001', '@FAC-001'] }, async ({ page }) => {
  await test.step('Given the provisioned sample account has the saved personal task list', async () => {
    resetTasks(representativeTaskIds);
    await page.goto('/');
    await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible();
  });

  await test.step('When the user signs in with the provisioned sample account', async () => {
    await signInToTasks(page);
  });

  await test.step('Then Your task list opens directly', async () => {
    await expect(page.getByText('Your task list', { exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Personal task tracking' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Sign in' })).toHaveCount(0);
  });

  await test.step("And Open shows Send April invoices, Confirm Friday's supplier delivery, and Restock shipping labels", async () => {
    await expectRepresentativeList(page);
  });

  await test.step("And Done shows Reconcile last week's receipts and Reply to the wholesale inquiry", async () => {
    await expectRepresentativeList(page);
  });
});
