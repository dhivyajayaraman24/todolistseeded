import { SESSION_ERROR_TYPES } from './sessionApi.js';

function errorMessageForSession(error) {
  if (error?.type === SESSION_ERROR_TYPES.throttled) {
    return 'Too many sign-in attempts. Please wait a moment and try again.';
  }

  if (error?.type === SESSION_ERROR_TYPES.service) {
    return 'The sign-in service is unavailable. Please try again.';
  }

  return 'Invalid email or password.';
}

function firstInvalidField(errors) {
  if (errors.email) {
    return 'email';
  }

  if (errors.password) {
    return 'password';
  }

  return null;
}

function fieldDescribedBy(errorId, hasError) {
  return hasError ? errorId : undefined;
}

export { errorMessageForSession, fieldDescribedBy, firstInvalidField };
