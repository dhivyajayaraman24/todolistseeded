/**
 * @jest-environment jsdom
 */

import '@testing-library/jest-dom';
import {
  act,
  cleanup,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {
  afterEach,
  beforeEach,
  expect,
  jest,
  test,
} from '@jest/globals';

import TaskPage from '../TaskPage.jsx';

const originalCrypto = globalThis.crypto;

function jsonResponse(payload, status = 200) {
  return {
    json: async () => payload,
    ok: status >= 200 && status < 300,
    status,
  };
}

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, reject, resolve };
}

function renderTaskPage(onSessionRejected = jest.fn()) {
  return {
    onSessionRejected,
    ...render(
      <TaskPage
        headingRef={{ current: null }}
        onSessionRejected={onSessionRejected}
      />,
    ),
  };
}

beforeEach(() => {
  Object.defineProperty(globalThis, 'crypto', {
    configurable: true,
    value: { randomUUID: jest.fn(() => 'creation-request-1') },
  });
  window.requestAnimationFrame = (callback) => {
    callback();
    return 1;
  };
});

afterEach(() => {
  cleanup();
  delete globalThis.fetch;
  Object.defineProperty(globalThis, 'crypto', {
    configurable: true,
    value: originalCrypto,
  });
});

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
 * AC-008 verifies loading resolves into a true empty task list with confirmed
 * zero counts instead of a read-error state.
 */
test(
  'run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004 AC-008 renders loading then true empty state',
  async () => {
    const load = deferred();
    globalThis.fetch = jest.fn(() => load.promise);

    renderTaskPage();

    expect(screen.getByText('Loading tasks...')).toBeInTheDocument();

    await act(async () => {
      load.resolve(jsonResponse([]));
      await load.promise;
    });

    expect(await screen.findByText('No open tasks. Add a task above to get started.'))
      .toBeInTheDocument();
    expect(screen.getByLabelText('0 Open tasks')).toHaveTextContent('0');
    expect(screen.getByLabelText('0 Done tasks')).toHaveTextContent('0');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  },
);

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
 * AC-008 verifies load failures show an in-page Retry and successful retry
 * renders confirmed server tasks and counts.
 */
test(
  'run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004 AC-008 retries read errors in page',
  async () => {
    const user = userEvent.setup();
    globalThis.fetch = jest.fn()
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce(jsonResponse([{
        id: 'task-1',
        title: 'Recovered task',
        status: 'open',
        creation_order: '4',
      }]));

    renderTaskPage();

    expect(await screen.findByRole('alert'))
      .toHaveTextContent('Tasks could not be loaded. Please retry.');
    await user.click(screen.getByRole('button', { name: 'Retry' }));

    expect(await screen.findByText('Recovered task')).toBeInTheDocument();
    expect(screen.getByLabelText('1 Open tasks')).toHaveTextContent('1');
    expect(globalThis.fetch).toHaveBeenCalledTimes(2);
  },
);

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
 * AC-008 verifies keyboard submission, title validation, pending state,
 * confirmed-only rendering and focus behavior after a saved Add.
 */
test(
  'run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004 AC-008 validates and adds confirmed tasks from keyboard submit',
  async () => {
    const user = userEvent.setup();
    const add = deferred();
    globalThis.fetch = jest.fn()
      .mockResolvedValueOnce(jsonResponse([]))
      .mockImplementationOnce(() => add.promise);

    renderTaskPage();

    const input = await screen.findByLabelText('Task title');
    await user.type(input, '   ');
    await user.keyboard('{Enter}');

    expect(screen.getByText('Enter a task title.')).toBeInTheDocument();
    expect(input).toHaveFocus();

    await user.clear(input);
    await user.type(input, 'Write release note');
    await user.keyboard('{Enter}');

    expect(screen.getByRole('button', { name: 'Adding...' })).toBeDisabled();
    expect(screen.queryByText('Write release note')).not.toBeInTheDocument();

    await act(async () => {
      add.resolve(jsonResponse({
        id: 'task-2',
        title: 'Write release note',
        status: 'open',
        creation_order: '8',
      }, 201));
      await add.promise;
    });

    expect(await screen.findByText('Write release note')).toBeInTheDocument();
    expect(screen.getByLabelText('1 Open tasks')).toHaveTextContent('1');
    expect(input).toHaveFocus();
    expect(input).toHaveValue('');
    expect(globalThis.fetch).toHaveBeenLastCalledWith('/api/tasks', expect.objectContaining({
      body: JSON.stringify({
        title: 'Write release note',
        creation_request_id: 'creation-request-1',
      }),
      method: 'POST',
    }));
  },
);

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
 * AC-008 verifies uncertain save failures keep only confirmed tasks visible
 * and use the same in-page Retry action to reconcile the saved record.
 */
test(
  'run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004 AC-008 retries uncertain add without previewing unconfirmed tasks',
  async () => {
    const user = userEvent.setup();
    globalThis.fetch = jest.fn()
      .mockResolvedValueOnce(jsonResponse([]))
      .mockRejectedValueOnce(new Error('dropped response'))
      .mockResolvedValueOnce(jsonResponse({
        id: 'task-3',
        title: 'Retry saved task',
        status: 'open',
        creation_order: '9',
      }));

    renderTaskPage();

    const input = await screen.findByLabelText('Task title');
    await user.type(input, 'Retry saved task');
    await user.click(screen.getByRole('button', { name: 'Add' }));

    const retry = await screen.findByRole('button', { name: 'Retry' });
    expect(retry).toHaveFocus();
    expect(screen.queryByText('Retry saved task')).not.toBeInTheDocument();

    await user.click(retry);

    expect(await screen.findByText('Retry saved task')).toBeInTheDocument();
    expect(globalThis.fetch.mock.calls[1][1].body).toBe(
      globalThis.fetch.mock.calls[2][1].body,
    );
  },
);

/**
 * run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
 * AC-008 verifies protected task state is cleared when a write receives a
 * session rejection.
 */
test(
  'run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004 AC-008 clears protected state on session rejection',
  async () => {
    const user = userEvent.setup();
    const onSessionRejected = jest.fn();
    globalThis.fetch = jest.fn()
      .mockResolvedValueOnce(jsonResponse([{
        id: 'task-4',
        title: 'Private task',
        status: 'open',
        creation_order: '10',
      }]))
      .mockResolvedValueOnce(jsonResponse({
        code: 'unauthorized',
        message: 'Sign in to continue.',
      }, 401));

    renderTaskPage(onSessionRejected);

    expect(await screen.findByText('Private task')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Mark done Private task' }));

    await waitFor(() => {
      expect(onSessionRejected).toHaveBeenCalledTimes(1);
    });
    expect(screen.queryByText('Private task')).not.toBeInTheDocument();
    expect(screen.getByLabelText('Task title')).toHaveValue('');
  },
);
