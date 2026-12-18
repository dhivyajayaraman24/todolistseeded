import { expect, test } from '@playwright/test';

import { foundationSeedCases, openSignIn, signIn } from '../../support/foundation';

test('Invalid sign-in attempts keep account creation unavailable', { tag: ['@FEAT-000', '@FAC-002'] }, async ({ page }) => {
  await test.step('Given the user is on Sign in', async () => {
    const seedCases = foundationSeedCases('FAC-002');
    expect(seedCases).toHaveLength(3);
    await openSignIn(page);
  });

  await test.step('When the user submits missing, malformed, and incorrect sign-in details', async () => {
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page.getByText('Enter your email address.')).toBeVisible();
    await expect(page.getByText('Enter your password.')).toBeVisible();
    await expect(page.getByLabel('Email')).toBeFocused();

    await page.getByLabel('Email').fill('not-an-email');
    await page.getByLabel('Password').fill('any password');
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page.getByText('Enter a valid email address.')).toBeVisible();
    await expect(page.getByLabel('Email')).toBeFocused();

    await page.getByLabel('Email').fill('demo@example.com');
    await page.getByLabel('Password').fill('wrong password');
    await page.getByRole('button', { name: 'Sign in' }).click();
  });

  await test.step('Then inline feedback and a generic failure message are shown while Sign in remains visible', async () => {
    await expect(page.getByRole('alert')).toHaveText('Invalid email or password.');
    await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Simple To-Do List' })).toBeVisible();
    await expect(page.getByLabel('Email')).toBeVisible();
    await expect(page.getByLabel('Password')).toBeVisible();
  });

  await test.step('And no registration option is offered', async () => {
    await expect(page.getByRole('link', { name: /register|sign up|create account/i })).toHaveCount(0);
    await expect(page.getByRole('button', { name: /register|sign up|create account/i })).toHaveCount(0);
    await expect(page.getByText(/register|sign up|create account/i)).toHaveCount(0);
  });
});
