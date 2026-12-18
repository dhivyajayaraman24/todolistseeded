import {
  TASK_API_ERROR_TYPES,
  createCreationRequestId,
} from './taskApi.js';

function compareDecimalStrings(leftValue, rightValue) {
  const left = normalizeDecimalParts(leftValue);
  const right = normalizeDecimalParts(rightValue);

  if (left.integer.length !== right.integer.length) {
    return left.integer.length - right.integer.length;
  }

  const integerComparison = left.integer.localeCompare(right.integer);
  if (integerComparison !== 0) {
    return integerComparison;
  }

  const fractionLength = Math.max(left.fraction.length, right.fraction.length);
  const leftFraction = left.fraction.padEnd(fractionLength, '0');
  const rightFraction = right.fraction.padEnd(fractionLength, '0');

  return leftFraction.localeCompare(rightFraction);
}

function normalizeDecimalParts(value) {
  const [integerPart, fractionPart = ''] = String(value).split('.');
  const integer = integerPart.replace(/^0+/, '') || '0';
  const fraction = fractionPart.replace(/0+$/, '');

  return { fraction, integer };
}

export function compareCreationOrder(left, right) {
  return compareDecimalStrings(right.creation_order, left.creation_order);
}

export function sortedTasks(tasks) {
  return [...tasks].sort(compareCreationOrder);
}

export function upsertConfirmedTask(tasks, nextTask) {
  const nextById = new Map(tasks.map((task) => [task.id, task]));
  nextById.set(nextTask.id, nextTask);
  return sortedTasks(Array.from(nextById.values()));
}

export function saveFailureMessage(error) {
  if (error?.unconfirmed) {
    return 'The save could not be confirmed. Retry to check the saved task state.';
  }

  return error?.message || 'The task could not be saved. Please retry.';
}

export function isAuthError(error) {
  return error?.type === TASK_API_ERROR_TYPES.auth;
}

export function validateTaskTitle(title) {
  return title.trim() === '' ? 'Enter a task title.' : '';
}

export function creationRequestIdForSubmit({ draftTitle, saveErrorAction }) {
  const title = draftTitle.trim();

  if (saveErrorAction?.type === 'add' && saveErrorAction.title === title) {
    return saveErrorAction.creationRequestId;
  }

  return createCreationRequestId();
}

export function statusSuccessMessage(task) {
  return task.status === 'done'
    ? `${task.title} marked done.`
    : `${task.title} reopened.`;
}
