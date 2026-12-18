import { expect, test } from '@playwright/test';

import {
  foundationSeedCases,
  openSignIn,
  provisionedAccount,
  signIn,
} from '../../support/foundation';

test('Provisioned sign-in opens the workspace', { tag: ['@FEAT-000', '@FAC-001'] }, async ({ page }) => {
  await test.step('Given the provisioned account is available for sign-in', async () => {
    const [seedCase] = foundationSeedCases('FAC-001');
    expect(seedCase.account_source).toBe('backend_runtime_precondition');
    await openSignIn(page);
  });

  await test.step('When the user signs in with the provisioned account', async () => {
    await signIn(page, provisionedAccount.email, provisionedAccount.password);
  });

  await test.step('Then the workspace opens directly from Sign in', async () => {
    await expect(page.getByRole('heading', { name: 'Your task list' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Your task list' })).toBeFocused();
    await expect(page.getByRole('button', { name: 'Sign in' })).toBeHidden();
  });
});
