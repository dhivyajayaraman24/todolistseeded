export const TASK_API_ERROR_TYPES = {
  auth: 'auth',
  conflict: 'conflict',
  service: 'service',
  validation: 'validation',
};

export class TaskApiError extends Error {
  constructor(message, type, status = 0, options = {}) {
    super(message);
    this.name = 'TaskApiError';
    this.type = type;
    this.status = status;
    this.field = options.field;
    this.unconfirmed = Boolean(options.unconfirmed);
  }
}

function fallbackCreationRequestId() {
  return [
    Date.now().toString(36),
    Math.random().toString(36).slice(2),
  ].join('-');
}

export function createCreationRequestId() {
  if (globalThis.crypto?.randomUUID) {
    return globalThis.crypto.randomUUID();
  }

  return fallbackCreationRequestId();
}

function normalizeTask(task) {
  if (!isTaskRecord(task)) {
    throw new TaskApiError(
      'Task data from the server was malformed. Please retry.',
      TASK_API_ERROR_TYPES.service,
      0,
    );
  }

  return {
    id: task.id,
    title: task.title,
    status: task.status,
    creation_order: task.creation_order,
  };
}

function normalizeTasks(payload) {
  if (!Array.isArray(payload)) {
    throw new TaskApiError(
      'Task data from the server was malformed. Please retry.',
      TASK_API_ERROR_TYPES.service,
      0,
    );
  }

  return payload.map((task) => normalizeTask(task));
}

function isTaskRecord(task) {
  return Boolean(task)
    && typeof task === 'object'
    && !Array.isArray(task)
    && typeof task.id === 'string'
    && typeof task.title === 'string'
    && (task.status === 'open' || task.status === 'done')
    && typeof task.creation_order === 'string';
}

async function safeJson(response) {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function messageFromPayload(payload, fallback) {
  if (payload && typeof payload.message === 'string') {
    return payload.message;
  }

  return fallback;
}

async function errorFromResponse(response, fallbackMessage) {
  const payload = await safeJson(response);

  if (response.status === 401) {
    return new TaskApiError(
      'Your session has expired. Please sign in again.',
      TASK_API_ERROR_TYPES.auth,
      response.status,
    );
  }

  if (response.status === 422) {
    return new TaskApiError(
      messageFromPayload(payload, fallbackMessage),
      TASK_API_ERROR_TYPES.validation,
      response.status,
      { field: payload?.field },
    );
  }

  if (response.status === 409) {
    return new TaskApiError(
      messageFromPayload(payload, 'Creation request already used.'),
      TASK_API_ERROR_TYPES.conflict,
      response.status,
    );
  }

  return new TaskApiError(
    messageFromPayload(payload, fallbackMessage),
    TASK_API_ERROR_TYPES.service,
    response.status,
    { unconfirmed: response.status >= 500 },
  );
}

function networkError() {
  return new TaskApiError(
    'The save could not be confirmed. Please retry.',
    TASK_API_ERROR_TYPES.service,
    0,
    { unconfirmed: true },
  );
}

export async function fetchTasks() {
  let response;

  try {
    response = await fetch('/api/tasks', {
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
      },
      method: 'GET',
    });
  } catch {
    throw new TaskApiError(
      'Tasks could not be loaded. Please retry.',
      TASK_API_ERROR_TYPES.service,
      0,
    );
  }

  if (response.ok) {
    return normalizeTasks(await response.json());
  }

  throw await errorFromResponse(response, 'Tasks could not be loaded.');
}

export async function addTask({ title, creationRequestId }) {
  let response;

  try {
    response = await fetch('/api/tasks', {
      body: JSON.stringify({
        title,
        creation_request_id: creationRequestId,
      }),
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
      },
      method: 'POST',
    });
  } catch {
    throw networkError();
  }

  if (response.ok) {
    return normalizeTask(await response.json());
  }

  throw await errorFromResponse(response, 'The save could not be confirmed.');
}

export async function updateTaskStatus({ taskId, status }) {
  let response;

  try {
    response = await fetch(`/api/tasks/${encodeURIComponent(taskId)}/status`, {
      body: JSON.stringify({ status }),
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
      },
      method: 'PUT',
    });
  } catch {
    throw networkError();
  }

  if (response.ok) {
    return normalizeTask(await response.json());
  }

  throw await errorFromResponse(response, 'The save could not be confirmed.');
}
