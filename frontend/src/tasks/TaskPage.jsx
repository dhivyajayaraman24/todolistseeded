import { useCallback, useEffect, useId, useRef, useState } from 'react';

import TaskSection from './TaskSection.jsx';
import {
  TASK_API_ERROR_TYPES,
  addTask,
  fetchTasks,
  updateTaskStatus,
} from './taskApi.js';
import {
  creationRequestIdForSubmit,
  isAuthError,
  saveFailureMessage,
  sortedTasks,
  statusSuccessMessage,
  upsertConfirmedTask,
  validateTaskTitle,
} from './taskState.js';

const LOAD_STATUS = {
  error: 'error',
  loaded: 'loaded',
  loading: 'loading',
};

export default function TaskPage({ headingRef, onSessionRejected }) {
  const titleId = useId();
  const titleErrorId = useId();
  const inputRef = useRef(null);
  const retryRef = useRef(null);
  const actionRefs = useRef(new Map());
  const [tasks, setTasks] = useState([]);
  const [loadStatus, setLoadStatus] = useState(LOAD_STATUS.loading);
  const [loadError, setLoadError] = useState('');
  const [draftTitle, setDraftTitle] = useState('');
  const [fieldError, setFieldError] = useState('');
  const [pendingAction, setPendingAction] = useState(null);
  const [saveError, setSaveError] = useState(null);
  const [liveMessage, setLiveMessage] = useState('');
  const [pendingFocus, setPendingFocus] = useState(null);

  const clearPrivateTaskState = useCallback(() => {
    setTasks([]);
    setDraftTitle('');
    setFieldError('');
    setSaveError(null);
    setPendingAction(null);
    setLiveMessage('');
    setLoadError('');
  }, []);

  const handleAuthFailure = useCallback(() => {
    clearPrivateTaskState();
    onSessionRejected();
  }, [clearPrivateTaskState, onSessionRejected]);

  const loadTasks = useCallback(async () => {
    setLoadStatus(LOAD_STATUS.loading);
    setLoadError('');

    try {
      const loadedTasks = await fetchTasks();
      setTasks(sortedTasks(loadedTasks));
      setLoadStatus(LOAD_STATUS.loaded);
    } catch (error) {
      if (isAuthError(error)) {
        handleAuthFailure();
        return;
      }

      setLoadError(error?.message || 'Tasks could not be loaded. Please retry.');
      setLoadStatus(LOAD_STATUS.error);
    }
  }, [handleAuthFailure]);

  useEffect(() => {
    let isActive = true;

    async function loadInitialTasks() {
      setLoadStatus(LOAD_STATUS.loading);
      setLoadError('');

      try {
        const loadedTasks = await fetchTasks();
        if (isActive) {
          setTasks(sortedTasks(loadedTasks));
          setLoadStatus(LOAD_STATUS.loaded);
        }
      } catch (error) {
        if (!isActive) {
          return;
        }

        if (isAuthError(error)) {
          handleAuthFailure();
          return;
        }

        setLoadError(error?.message || 'Tasks could not be loaded. Please retry.');
        setLoadStatus(LOAD_STATUS.error);
      }
    }

    loadInitialTasks();

    return () => {
      isActive = false;
    };
  }, [handleAuthFailure]);

  useEffect(() => {
    if (saveError) {
      retryRef.current?.focus();
    }
  }, [saveError]);

  useEffect(() => {
    if (!pendingFocus) {
      return;
    }

    const key = `${pendingFocus.taskId}:${pendingFocus.status}`;
    const action = actionRefs.current.get(key);
    if (action) {
      action.focus();
      setPendingFocus(null);
    }
  }, [tasks, pendingFocus]);

  async function performAdd(action) {
    setPendingAction(action);
    setFieldError('');
    setSaveError(null);

    try {
      const confirmedTask = await addTask({
        title: action.title,
        creationRequestId: action.creationRequestId,
      });
      setTasks((currentTasks) => upsertConfirmedTask(currentTasks, confirmedTask));
      setDraftTitle('');
      setLiveMessage(`Added ${confirmedTask.title}.`);
      window.requestAnimationFrame(() => {
        inputRef.current?.focus();
      });
    } catch (error) {
      if (isAuthError(error)) {
        handleAuthFailure();
        return;
      }

      if (error?.type === TASK_API_ERROR_TYPES.validation
        && error.field === 'title') {
        setFieldError(error.message || 'Enter a task title.');
        window.requestAnimationFrame(() => {
          inputRef.current?.focus();
        });
        return;
      }

      setSaveError({
        action,
        message: saveFailureMessage(error),
      });
    } finally {
      setPendingAction(null);
    }
  }

  async function performStatusChange(action) {
    setPendingAction(action);
    setSaveError(null);

    try {
      const confirmedTask = await updateTaskStatus({
        taskId: action.taskId,
        status: action.targetStatus,
      });
      setTasks((currentTasks) => upsertConfirmedTask(currentTasks, confirmedTask));
      setPendingFocus({
        taskId: confirmedTask.id,
        status: confirmedTask.status,
      });
      setLiveMessage(statusSuccessMessage(confirmedTask));
    } catch (error) {
      if (isAuthError(error)) {
        handleAuthFailure();
        return;
      }

      setSaveError({
        action,
        message: saveFailureMessage(error),
      });
    } finally {
      setPendingAction(null);
    }
  }

  function handleDraftChange(event) {
    setDraftTitle(event.target.value);
    setFieldError('');
  }

  function handleSubmit(event) {
    event.preventDefault();

    if (pendingAction) {
      return;
    }

    const title = draftTitle.trim();
    const titleError = validateTaskTitle(draftTitle);
    if (titleError) {
      setFieldError(titleError);
      inputRef.current?.focus();
      return;
    }

    const creationRequestId = creationRequestIdForSubmit({
      draftTitle,
      saveErrorAction: saveError?.action,
    });

    performAdd({
      creationRequestId,
      title,
      type: 'add',
    });
  }

  function handleRetrySave() {
    if (!saveError?.action || pendingAction) {
      return;
    }

    if (saveError.action.type === 'add') {
      performAdd(saveError.action);
      return;
    }

    performStatusChange(saveError.action);
  }

  const openTasks = tasks.filter((task) => task.status === 'open');
  const doneTasks = tasks.filter((task) => task.status === 'done');
  const isWritePending = Boolean(pendingAction);
  const describedBy = fieldError ? titleErrorId : undefined;

  return (
    <section className="workspace-shell task-page" aria-labelledby="workspace-title">
      <div className="task-page-heading">
        <p className="current-page">Your task list</p>
        <h1 id="workspace-title" ref={headingRef} tabIndex="-1">
          Personal task tracking
        </h1>
        <p>Open tasks appear first, followed by done tasks in creation order.</p>
      </div>

      <form className="add-task-form" noValidate onSubmit={handleSubmit}>
        <h2>Add a task</h2>
        <div className="add-task-row">
          <div className="field-group task-title-field">
            <label htmlFor={titleId}>Task title</label>
            <input
              ref={inputRef}
              aria-describedby={describedBy}
              aria-invalid={Boolean(fieldError)}
              disabled={isWritePending}
              id={titleId}
              name="title"
              onChange={handleDraftChange}
              placeholder="e.g. Send the monthly invoice"
              type="text"
              value={draftTitle}
            />
            {fieldError ? (
              <p className="field-error" id={titleErrorId}>
                {fieldError}
              </p>
            ) : null}
          </div>
          <button
            className="primary-button add-task-button"
            disabled={isWritePending}
            type="submit"
          >
            {pendingAction?.type === 'add' ? 'Adding...' : 'Add'}
          </button>
        </div>
      </form>

      <p className="sr-only" role="status" aria-live="polite">
        {liveMessage}
      </p>

      {saveError ? (
        <div className="save-error-banner" role="alert">
          <p>{saveError.message}</p>
          <button
            ref={retryRef}
            className="secondary-button"
            disabled={isWritePending}
            onClick={handleRetrySave}
            type="button"
          >
            Retry
          </button>
        </div>
      ) : null}

      {loadStatus === LOAD_STATUS.loading ? (
        <div className="task-state-panel" role="status">
          Loading tasks...
        </div>
      ) : null}

      {loadStatus === LOAD_STATUS.error ? (
        <div className="task-state-panel task-load-error" role="alert">
          <p>{loadError}</p>
          <button className="secondary-button" onClick={loadTasks} type="button">
            Retry
          </button>
        </div>
      ) : null}

      {loadStatus === LOAD_STATUS.loaded ? (
        <div className="task-sections">
          <TaskSection
            actionRefs={actionRefs}
            emptyMessage="No open tasks. Add a task above to get started."
            isWritePending={isWritePending}
            onStatusChange={(action) => {
              performStatusChange({ ...action, type: 'status' });
            }}
            status="open"
            tasks={openTasks}
            title="Open"
          />
          <TaskSection
            actionRefs={actionRefs}
            emptyMessage="No completed tasks yet. Tasks you mark done appear here."
            isWritePending={isWritePending}
            onStatusChange={(action) => {
              performStatusChange({ ...action, type: 'status' });
            }}
            status="done"
            tasks={doneTasks}
            title="Done"
          />
        </div>
      ) : null}
    </section>
  );
}
