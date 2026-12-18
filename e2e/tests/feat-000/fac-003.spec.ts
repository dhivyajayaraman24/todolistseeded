import { expect, test } from '@playwright/test';

import {
  foundationSeedCases,
  openSignIn,
  provisionedAccount,
} from '../../support/foundation';

test('Sample account card follows backend preview availability', { tag: ['@FEAT-000', '@FAC-003'] }, async ({ page }) => {
  await test.step('Given the user is on Sign in', async () => {
    const seedCases = foundationSeedCases('FAC-003');
    expect(seedCases).toHaveLength(2);
    await openSignIn(page);
  });

  await test.step('When preview login details are enabled by the backend', async () => {
    const response = await page.request.get('/api/preview/login-credentials');
    expect(response.status()).toBe(200);
    await page.reload();
  });

  await test.step('Then the Sample account card shows the backend-provided initial login details', async () => {
    const sampleAccount = page.getByLabel('Sample account');
    await expect(sampleAccount).toBeVisible();
    await expect(sampleAccount.getByText(provisionedAccount.email)).toBeVisible();
    await expect(sampleAccount.getByText(provisionedAccount.role)).toBeVisible();
    await expect(sampleAccount.getByText(provisionedAccount.password)).toBeVisible();
  });

  await test.step('When preview login details are disabled by the backend', async () => {
    await page.route('**/api/preview/login-credentials', async (route) => {
      await route.fulfill({
        status: 404,
        headers: {
          'Cache-Control': 'no-store',
          Pragma: 'no-cache',
        },
        body: JSON.stringify({ detail: 'Not Found' }),
        contentType: 'application/json',
      });
    });
    await page.reload();
  });

  await test.step('Then the Sample account card is absent', async () => {
    await expect(page.getByLabel('Sample account')).toHaveCount(0);
  });
});
