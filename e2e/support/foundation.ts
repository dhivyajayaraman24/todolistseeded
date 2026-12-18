import { expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

export const provisionedAccount = {
  email: 'demo@example.com',
  password: 'correct horse battery staple',
  role: 'administrator',
};

export function foundationSeedCases(facId: 'FAC-001' | 'FAC-002' | 'FAC-003') {
  const seedPath = path.join(
    process.cwd(),
    'fixtures',
    'feat-000-foundation.seed.json',
  );
  const seed = JSON.parse(fs.readFileSync(seedPath, 'utf-8'));
  return seed.scenarios[facId].map((caseId: string) => seed.cases[caseId]);
}

export async function openSignIn(page: Page) {
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible();
  await expect(page.getByLabel('Email')).toBeVisible();
  await expect(page.getByLabel('Password')).toBeVisible();
}

export async function signIn(page: Page, email: string, password: string) {
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
}
