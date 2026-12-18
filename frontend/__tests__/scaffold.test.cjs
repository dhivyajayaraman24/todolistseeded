const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');

test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001 AC-001 verifies frontend scripts and same-origin proxy scaffold', () => {
  const packageJson = JSON.parse(
    fs.readFileSync(path.join(root, 'package.json'), 'utf8'),
  );
  const viteConfig = fs.readFileSync(path.join(root, 'vite.config.js'), 'utf8');

  expect(packageJson.scripts.dev).toContain('vite');
  expect(packageJson.scripts.build).toBe('vite build');
  expect(viteConfig).toContain("'/api'");
  expect(viteConfig).toContain('127.0.0.1:8000');
});

test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001 AC-001 verifies the React shell has a root mount and application entry', () => {
  const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
  const main = fs.readFileSync(path.join(root, 'src', 'main.jsx'), 'utf8');
  const app = fs.readFileSync(path.join(root, 'src', 'App.jsx'), 'utf8');

  expect(html).toContain('<div id="root"></div>');
  expect(main).toContain('createRoot');
  expect(main).toContain('<StrictMode>');
  expect(app).toContain('Simple To-Do List');
  expect(app).toContain('SignIn');
});
