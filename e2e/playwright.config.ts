import { defineConfig, devices } from '@playwright/test';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const e2eDir = path.dirname(fileURLToPath(import.meta.url));
const sqlitePath = path.join(e2eDir, '.tmp', 'foundation.sqlite3');
const databaseUrl = `sqlite:///${sqlitePath}`;
const frontendUrl = 'http://127.0.0.1:5173';
const backendUrl = 'http://127.0.0.1:8000';

function shellQuote(value: string) {
  return `'${value.replaceAll("'", "'\\''")}'`;
}

function envEntry(name: string, value: string) {
  return `${name}=${shellQuote(value)}`;
}

const seedEnv = [
  envEntry('DATABASE_URL', databaseUrl),
  envEntry('APP_ENV', 'local'),
  envEntry('SEED_INITIAL_LOGIN', 'true'),
  envEntry('SEED_ADMIN_EMAIL', 'demo@example.com'),
  envEntry('SEED_ADMIN_PASSWORD', 'correct horse battery staple'),
  envEntry('SEED_ADMIN_ROLE', 'administrator'),
  envEntry('SEED_ADMIN_FORCE_RESET', 'true'),
  envEntry('SHOW_LOGIN_CREDENTIALS', 'true'),
  envEntry('TRUSTED_ORIGINS', frontendUrl),
].join(' ');

export default defineConfig({
  testDir: './tests',
  workers: 1,
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL: frontendUrl,
    headless: true,
    trace: 'on',
    screenshot: 'on',
    video: 'on',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: [
    {
      command: [
        'mkdir -p .tmp',
        'test -x .tmp/backend-venv/bin/python || python3 -m venv .tmp/backend-venv',
        '.tmp/backend-venv/bin/python -m pip install -r ../backend/requirements.txt',
        `${seedEnv} PYTHONPATH=../backend .tmp/backend-venv/bin/python support/seed_auth.py`,
        `${seedEnv} PYTHONPATH=../backend .tmp/backend-venv/bin/python -m uvicorn api.main:app --host 127.0.0.1 --port 8000`,
      ].join(' && '),
      cwd: e2eDir,
      url: `${backendUrl}/health`,
      reuseExistingServer: false,
      timeout: 180000,
    },
    {
      command: 'npm install && npm run dev -- --host 127.0.0.1 --port 5173',
      cwd: path.join(e2eDir, '..', 'frontend'),
      url: frontendUrl,
      reuseExistingServer: false,
      timeout: 180000,
    },
  ],
});
