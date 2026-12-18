const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

const App = require('../src/App.jsx').default;
const { Workspace } = require('../src/App.jsx');
const { THEME, getInitialTheme } = require('../src/appState.js');
const SignIn = require('../src/auth/SignIn.jsx').default;
const {
  errorMessageForSession,
  fieldDescribedBy,
  firstInvalidField,
} = require('../src/auth/signInHelpers.js');
const {
  SESSION_ERROR_TYPES,
  SessionApiError,
  checkCurrentSession,
  createSession,
  fetchPreviewLoginCredentials,
  validateSignInFields,
} = require('../src/auth/sessionApi.js');

afterEach(() => {
  delete global.fetch;
  delete global.window;
});

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004
 * AC-009 verifies missing and malformed inputs produce field-level feedback.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 AC-009 validates sign-in input before submit', () => {
  expect(validateSignInFields({ email: '', password: '' })).toEqual({
    email: 'Enter your email address.',
    password: 'Enter your password.',
  });

  expect(validateSignInFields({ email: 'not-an-email', password: 'secret' }))
    .toEqual({ email: 'Enter a valid email address.' });
});

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004
 * AC-009 verifies invalid credentials do not expose registration controls.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 AC-009 keeps the sign-in screen account-management free', async () => {
  global.fetch = jest.fn().mockResolvedValue({ status: 401 });

  await expect(
    createSession({ email: 'person@example.com', password: 'wrong' }),
  ).rejects.toMatchObject({
    type: SESSION_ERROR_TYPES.invalidCredentials,
    status: 401,
  });

  const markup = renderToStaticMarkup(
    React.createElement(SignIn, { onAuthenticated: jest.fn() }),
  );

  expect(markup).toContain('Sign in');
  expect(markup).not.toContain('Create account');
  expect(markup).not.toContain('Register');
  expect(markup).not.toContain('Reset password');
});

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004
 * AC-010 verifies sign-in posts credentials to the real session route.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 AC-010 posts to api session', async () => {
  global.fetch = jest.fn().mockResolvedValue({ status: 204 });

  await expect(
    createSession({ email: 'person@example.com', password: 'correct' }),
  ).resolves.toBe(true);

  expect(global.fetch).toHaveBeenCalledWith('/api/session', {
    body: JSON.stringify({
      email: 'person@example.com',
      password: 'correct',
    }),
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
    },
    method: 'POST',
  });
});

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004
 * AC-010 verifies the authenticated destination renders the workspace heading.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 AC-010 renders the workspace heading destination', () => {
  const markup = renderToStaticMarkup(
    React.createElement(Workspace, {
      headingRef: { current: null },
      onSessionRejected: jest.fn(),
    }),
  );

  expect(markup).toContain('Your task list');
  expect(markup).toContain('tabindex="-1"');
});

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004
 * AC-010 verifies the shell current-page label follows authenticated state.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 AC-010 labels the authenticated shell destination', () => {
  const app = renderToStaticMarkup(React.createElement(App));
  const workspace = renderToStaticMarkup(
    React.createElement(Workspace, {
      headingRef: { current: null },
      onSessionRejected: jest.fn(),
    }),
  );

  expect(app).toContain('Current page: Sign in');
  expect(workspace).toContain('Your task list');
});

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004
 * AC-011 verifies preview credentials appear only when provided by the API.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 AC-011 conditionally renders sample credentials', () => {
  const hidden = renderToStaticMarkup(
    React.createElement(SignIn, { onAuthenticated: jest.fn() }),
  );
  const shown = renderToStaticMarkup(
    React.createElement(SignIn, {
      initialPreviewCredentials: {
        email: 'sample@example.com',
        password: 'preview-pass',
        role: 'owner',
      },
      onAuthenticated: jest.fn(),
    }),
  );

  expect(hidden).not.toContain('Sample account');
  expect(hidden).not.toContain('sample@example.com');
  expect(shown).toContain('Sample account');
  expect(shown).toContain('sample@example.com');
  expect(shown).toContain('preview-pass');
});

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004
 * AC-011 verifies the preview API returns values only for successful payloads.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 AC-011 reads preview credentials without persistence', async () => {
  global.fetch = jest.fn()
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({
        email: 'sample@example.com',
        password: 'preview-pass',
        role: 'owner',
      }),
    })
    .mockResolvedValueOnce({ ok: false, status: 404 });

  await expect(fetchPreviewLoginCredentials()).resolves.toEqual({
    email: 'sample@example.com',
    password: 'preview-pass',
    role: 'owner',
  });
  await expect(fetchPreviewLoginCredentials()).resolves.toBeNull();

  expect(global.fetch).toHaveBeenCalledWith('/api/preview/login-credentials', {
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
    },
    method: 'GET',
  });
});

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004
 * AC-010 verifies session bootstrap accepts active sessions and rejects stale
 * sessions before protected UI is shown.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 AC-010 checks the current session before rendering workspace', async () => {
  global.fetch = jest.fn()
    .mockResolvedValueOnce({ status: 204 })
    .mockResolvedValueOnce({ status: 401 });

  await expect(checkCurrentSession()).resolves.toBe(true);
  await expect(checkCurrentSession()).rejects.toMatchObject({
    type: SESSION_ERROR_TYPES.rejected,
    status: 401,
  });

  expect(global.fetch).toHaveBeenCalledWith('/api/session', {
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
    },
    method: 'GET',
  });
});

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004
 * AC-009 verifies recoverable throttle and service errors keep sign-in usable.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 AC-009 classifies recoverable sign-in failures', async () => {
  global.fetch = jest.fn()
    .mockResolvedValueOnce({ status: 429 })
    .mockRejectedValueOnce(new Error('network unavailable'));

  await expect(
    createSession({ email: 'person@example.com', password: 'secret' }),
  ).rejects.toMatchObject({
    type: SESSION_ERROR_TYPES.throttled,
    status: 429,
  });
  await expect(
    createSession({ email: 'person@example.com', password: 'secret' }),
  ).rejects.toMatchObject({
    type: SESSION_ERROR_TYPES.service,
    status: 0,
  });
});

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004
 * AC-011 verifies incomplete preview payloads are not rendered or persisted.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 AC-011 ignores incomplete preview credential payloads', async () => {
  global.fetch = jest.fn()
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ email: 'sample@example.com' }),
    })
    .mockRejectedValueOnce(new Error('preview disabled'));

  await expect(fetchPreviewLoginCredentials()).resolves.toBeNull();
  await expect(fetchPreviewLoginCredentials()).resolves.toBeNull();
});

test('classifies additional session and preview response branches', async () => {
  global.fetch = jest.fn()
    .mockResolvedValueOnce({ status: 503 })
    .mockRejectedValueOnce(new Error('session unavailable'))
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({
        email: 'sample@example.com',
        password: 'preview-pass',
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => null,
    });

  await expect(checkCurrentSession()).rejects.toMatchObject({
    type: SESSION_ERROR_TYPES.service,
    status: 503,
  });
  await expect(checkCurrentSession()).rejects.toMatchObject({
    type: SESSION_ERROR_TYPES.service,
    status: 0,
  });
  await expect(fetchPreviewLoginCredentials()).resolves.toEqual({
    email: 'sample@example.com',
    password: 'preview-pass',
    role: '',
  });
  await expect(fetchPreviewLoginCredentials()).resolves.toBeNull();
});

test('covers sign-in helper branch behavior', () => {
  expect(firstInvalidField({ email: 'Required.' })).toBe('email');
  expect(firstInvalidField({ password: 'Required.' })).toBe('password');
  expect(firstInvalidField({})).toBeNull();
  expect(fieldDescribedBy('email-error', true)).toBe('email-error');
  expect(fieldDescribedBy('email-error', false)).toBeUndefined();
  expect(errorMessageForSession(
    new SessionApiError('wait', SESSION_ERROR_TYPES.throttled, 429),
  )).toBe('Too many sign-in attempts. Please wait a moment and try again.');
  expect(errorMessageForSession(
    new SessionApiError('down', SESSION_ERROR_TYPES.service, 503),
  )).toBe('The sign-in service is unavailable. Please try again.');
  expect(errorMessageForSession(
    new SessionApiError('bad', SESSION_ERROR_TYPES.invalidCredentials, 401),
  )).toBe('Invalid email or password.');
});

test('covers theme preference and sample credential role branches', () => {
  global.window = {
    matchMedia: jest.fn().mockReturnValue({ matches: true }),
  };

  const app = renderToStaticMarkup(React.createElement(App));
  const withoutRole = renderToStaticMarkup(
    React.createElement(SignIn, {
      initialPreviewCredentials: {
        email: 'sample@example.com',
        password: 'preview-pass',
        role: '',
      },
      onAuthenticated: jest.fn(),
    }),
  );

  expect(getInitialTheme()).toBe(THEME.dark);
  expect(app).toContain('Switch to light mode');
  expect(withoutRole).toContain('Sample account');
  expect(withoutRole).not.toContain('<dt>Role</dt>');
});

test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-004 verifies shell landmarks remain present during bootstrap', () => {
  const markup = renderToStaticMarkup(React.createElement(App));

  expect(markup).toContain('Skip to sign-in');
  expect(markup).toContain('Current page: Sign in');
  expect(markup).toContain('Single-account workspace');
});
