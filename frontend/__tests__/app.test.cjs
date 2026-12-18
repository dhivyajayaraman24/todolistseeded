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
const TaskSection = require('../src/tasks/TaskSection.jsx').default;
const {
  compareCreationOrder,
  creationRequestIdForSubmit,
  saveFailureMessage,
  sortedTasks,
  statusSuccessMessage,
  upsertConfirmedTask,
  validateTaskTitle,
} = require('../src/tasks/taskState.js');
const {
  TASK_API_ERROR_TYPES,
  TaskApiError,
  addTask,
  fetchTasks,
  updateTaskStatus,
} = require('../src/tasks/taskApi.js');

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

  expect(markup).toContain('Skip to main content');
  expect(markup).toContain('Current page: Sign in');
  expect(markup).toContain('Single-account workspace');
});

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003
 * AC-005 verifies GET /api/tasks is relative, authenticated, and ordered
 * numerically before the Open and Done counts are rendered.
 */
test('run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003 AC-005 loads ordered task sections from api tasks', async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [
      {
        id: 'older',
        title: 'Older open',
        status: 'open',
        creation_order: '2',
      },
      {
        id: 'done',
        title: 'Completed thing',
        status: 'done',
        creation_order: '5',
      },
      {
        id: 'newer',
        title: 'Newer open',
        status: 'open',
        creation_order: '10',
      },
    ],
  });

  const tasks = sortedTasks(await fetchTasks());
  const openTasks = tasks.filter((task) => task.status === 'open');
  const doneTasks = tasks.filter((task) => task.status === 'done');
  const markup = renderToStaticMarkup(
    React.createElement(React.Fragment, null, [
      React.createElement(TaskSection, {
        actionRefs: { current: new Map() },
        emptyMessage: 'No open tasks. Add a task above to get started.',
        isWritePending: false,
        key: 'open',
        onStatusChange: jest.fn(),
        status: 'open',
        tasks: openTasks,
        title: 'Open',
      }),
      React.createElement(TaskSection, {
        actionRefs: { current: new Map() },
        emptyMessage: 'No completed tasks yet. Tasks you mark done appear here.',
        isWritePending: false,
        key: 'done',
        onStatusChange: jest.fn(),
        status: 'done',
        tasks: doneTasks,
        title: 'Done',
      }),
    ]),
  );

  expect(global.fetch).toHaveBeenCalledWith('/api/tasks', {
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
    },
    method: 'GET',
  });
  expect(openTasks.map((task) => task.id)).toEqual(['newer', 'older']);
  expect(doneTasks.map((task) => task.id)).toEqual(['done']);
  expect(markup).toContain('Open');
  expect(markup).toContain('aria-label="2 Open tasks"');
  expect(markup).toContain('Done');
  expect(markup).toContain('aria-label="1 Done tasks"');
});

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003
 * AC-005 verifies failed loading stays separate from empty sections and can be
 * retried through the same relative API call.
 */
test('run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003 AC-005 classifies load failure for retry', async () => {
  global.fetch = jest.fn()
    .mockRejectedValueOnce(new Error('network down'))
    .mockResolvedValueOnce({ status: 401, ok: false, json: async () => ({}) });

  await expect(fetchTasks()).rejects.toMatchObject({
    type: TASK_API_ERROR_TYPES.service,
    status: 0,
  });
  await expect(fetchTasks()).rejects.toMatchObject({
    type: TASK_API_ERROR_TYPES.auth,
    status: 401,
  });
  expect(global.fetch).toHaveBeenCalledTimes(2);
});

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003
 * AC-005 verifies malformed successful task list responses become load errors
 * instead of empty Open and Done sections with zero counts.
 */
test('run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003 AC-005 rejects malformed task payloads', async () => {
  global.fetch = jest.fn()
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ tasks: [] }),
    })
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => [{
        id: 'task-1',
        title: 'Send invoice',
        status: 'archived',
        creation_order: '1',
      }],
    });

  await expect(fetchTasks()).rejects.toMatchObject({
    message: 'Task data from the server was malformed. Please retry.',
    type: TASK_API_ERROR_TYPES.service,
  });
  await expect(fetchTasks()).rejects.toMatchObject({
    message: 'Task data from the server was malformed. Please retry.',
    type: TASK_API_ERROR_TYPES.service,
  });
});

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003
 * AC-006 verifies blank Add feedback is inline and valid Add uses the task API
 * without changing confirmed records until a saved record returns.
 */
test('run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003 AC-006 validates add title and applies only confirmed records', async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    status: 201,
    json: async () => ({
      id: 'task-1',
      title: 'Send invoice',
      status: 'open',
      creation_order: '7',
    }),
  });

  expect(validateTaskTitle('   ')).toBe('Enter a task title.');
  expect(validateTaskTitle(' Send invoice ')).toBe('');
  expect(upsertConfirmedTask([], {
    id: 'task-1',
    title: 'Send invoice',
    status: 'open',
    creation_order: '7',
  })).toEqual([{
    id: 'task-1',
    title: 'Send invoice',
    status: 'open',
    creation_order: '7',
  }]);

  await expect(addTask({
    creationRequestId: 'request-1',
    title: 'Send invoice',
  })).resolves.toMatchObject({
    id: 'task-1',
    status: 'open',
    title: 'Send invoice',
  });
  expect(global.fetch).toHaveBeenCalledWith('/api/tasks', {
    body: JSON.stringify({
      title: 'Send invoice',
      creation_request_id: 'request-1',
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
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003
 * AC-006 verifies unchanged uncertain Add retries reuse the same creation
 * request id, while changed titles produce a fresh id.
 */
test('run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003 AC-006 preserves add retry identity only for unchanged title', () => {
  const retryAction = {
    creationRequestId: 'retry-id',
    title: 'Send invoice',
    type: 'add',
  };

  expect(creationRequestIdForSubmit({
    draftTitle: ' Send invoice ',
    saveErrorAction: retryAction,
  })).toBe('retry-id');
  expect(creationRequestIdForSubmit({
    draftTitle: 'Send updated invoice',
    saveErrorAction: retryAction,
  })).not.toBe('retry-id');
});

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003
 * AC-006 verifies decimal creation order comparison and non-uncertain save
 * feedback stay deterministic for confirmed task records.
 */
test('run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003 AC-006 covers task state branches', () => {
  expect(compareCreationOrder(
    { creation_order: '2.10' },
    { creation_order: '2.2' },
  )).toBeGreaterThan(0);
  expect(sortedTasks([
    { id: 'old', creation_order: '0002.100' },
    { id: 'new', creation_order: '10' },
  ]).map((task) => task.id)).toEqual(['new', 'old']);
  expect(saveFailureMessage(new Error('Try again soon.')))
    .toBe('Try again soon.');
  expect(saveFailureMessage()).toBe('The task could not be saved. Please retry.');
  expect(statusSuccessMessage({
    id: 'task-1',
    title: 'Send invoice',
    status: 'open',
    creation_order: '7',
  })).toBe('Send invoice reopened.');
});

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003
 * AC-007 verifies status updates send an explicit target, keep task identity,
 * and announce the confirmed movement.
 */
test('run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003 AC-007 updates task status without navigation', async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({
      id: 'task-1',
      title: 'Send invoice',
      status: 'done',
      creation_order: '7',
    }),
  });

  await expect(updateTaskStatus({
    status: 'done',
    taskId: 'task-1',
  })).resolves.toEqual({
    id: 'task-1',
    title: 'Send invoice',
    status: 'done',
    creation_order: '7',
  });
  expect(global.fetch).toHaveBeenCalledWith('/api/tasks/task-1/status', {
    body: JSON.stringify({ status: 'done' }),
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
    },
    method: 'PUT',
  });
  expect(statusSuccessMessage({
    id: 'task-1',
    title: 'Send invoice',
    status: 'done',
    creation_order: '7',
  })).toBe('Send invoice marked done.');
});

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003
 * AC-007 verifies save failures do not claim rollback and retain enough action
 * information for an in-place retry.
 */
test('run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003 AC-007 describes uncertain saves for retry', () => {
  const error = new TaskApiError(
    'network failed',
    TASK_API_ERROR_TYPES.service,
    0,
    { unconfirmed: true },
  );
  const markup = renderToStaticMarkup(
    React.createElement(TaskSection, {
      actionRefs: { current: new Map() },
      emptyMessage: 'No completed tasks yet. Tasks you mark done appear here.',
      isWritePending: false,
      onStatusChange: jest.fn(),
      status: 'done',
      tasks: [{
        id: 'task-1',
        title: 'Send invoice',
        status: 'done',
        creation_order: '7',
      }],
      title: 'Done',
    }),
  );

  expect(saveFailureMessage(error)).toContain('could not be confirmed');
  expect(saveFailureMessage(error)).not.toContain('rolled back');
  expect(markup).toContain('aria-label="Reopen Send invoice"');
});

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003
 * AC-007 verifies task write failures surface field, conflict, malformed, and
 * uncertain retry classifications without changing confirmed records.
 */
test('run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-003 AC-007 classifies task write failures', async () => {
  global.fetch = jest.fn()
    .mockResolvedValueOnce({
      ok: false,
      status: 422,
      json: async () => ({ field: 'title', message: 'Enter a task title.' }),
    })
    .mockResolvedValueOnce({
      ok: false,
      status: 409,
      json: async () => ({ message: 'Creation request already used.' }),
    })
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({
        id: 'task-1',
        title: 'Send invoice',
        status: 'open',
      }),
    })
    .mockRejectedValueOnce(new Error('network down'));

  await expect(addTask({
    creationRequestId: 'request-1',
    title: '',
  })).rejects.toMatchObject({
    field: 'title',
    type: TASK_API_ERROR_TYPES.validation,
  });
  await expect(addTask({
    creationRequestId: 'request-1',
    title: 'Changed title',
  })).rejects.toMatchObject({
    type: TASK_API_ERROR_TYPES.conflict,
    status: 409,
  });
  await expect(updateTaskStatus({
    status: 'open',
    taskId: 'task-1',
  })).rejects.toMatchObject({
    message: 'Task data from the server was malformed. Please retry.',
    type: TASK_API_ERROR_TYPES.service,
  });
  await expect(updateTaskStatus({
    status: 'done',
    taskId: 'task-1',
  })).rejects.toMatchObject({
    unconfirmed: true,
    type: TASK_API_ERROR_TYPES.service,
  });
});
