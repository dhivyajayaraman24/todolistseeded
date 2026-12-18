export const SESSION_ERROR_TYPES = {
  invalidCredentials: 'invalidCredentials',
  throttled: 'throttled',
  rejected: 'rejected',
  service: 'service',
};

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export class SessionApiError extends Error {
  constructor(message, type, status = 0) {
    super(message);
    this.name = 'SessionApiError';
    this.type = type;
    this.status = status;
  }
}

export function validateSignInFields({ email, password }) {
  const errors = {};
  const trimmedEmail = email.trim();

  if (trimmedEmail === '') {
    errors.email = 'Enter your email address.';
  } else if (!EMAIL_PATTERN.test(trimmedEmail)) {
    errors.email = 'Enter a valid email address.';
  }

  if (password === '') {
    errors.password = 'Enter your password.';
  }

  return errors;
}

function sessionErrorForStatus(status) {
  if (status === 401) {
    return new SessionApiError(
      'Invalid email or password.',
      SESSION_ERROR_TYPES.invalidCredentials,
      status,
    );
  }

  if (status === 429) {
    return new SessionApiError(
      'Too many sign-in attempts. Please wait a moment and try again.',
      SESSION_ERROR_TYPES.throttled,
      status,
    );
  }

  return new SessionApiError(
    'The sign-in service is unavailable. Please try again.',
    SESSION_ERROR_TYPES.service,
    status,
  );
}

export async function checkCurrentSession() {
  let response;

  try {
    response = await fetch('/api/session', {
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
      },
      method: 'GET',
    });
  } catch {
    throw new SessionApiError(
      'The sign-in service is unavailable. Please try again.',
      SESSION_ERROR_TYPES.service,
      0,
    );
  }

  if (response.status === 204) {
    return true;
  }

  if (response.status === 401) {
    throw new SessionApiError(
      'Your session has expired. Please sign in again.',
      SESSION_ERROR_TYPES.rejected,
      response.status,
    );
  }

  throw sessionErrorForStatus(response.status);
}

export async function createSession({ email, password }) {
  let response;

  try {
    response = await fetch('/api/session', {
      body: JSON.stringify({ email, password }),
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
      },
      method: 'POST',
    });
  } catch {
    throw new SessionApiError(
      'The sign-in service is unavailable. Please try again.',
      SESSION_ERROR_TYPES.service,
      0,
    );
  }

  if (response.status === 204) {
    return true;
  }

  throw sessionErrorForStatus(response.status);
}

export async function fetchPreviewLoginCredentials() {
  let response;

  try {
    response = await fetch('/api/preview/login-credentials', {
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
      },
      method: 'GET',
    });
  } catch {
    return null;
  }

  if (response.status === 404) {
    return null;
  }

  if (!response.ok) {
    return null;
  }

  const payload = await response.json();
  if (!payload || !payload.email || !payload.password) {
    return null;
  }

  return {
    email: payload.email,
    password: payload.password,
    role: payload.role || '',
  };
}
