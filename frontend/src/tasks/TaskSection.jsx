function StatusIcon({ status }) {
  if (status === 'done') {
    return (
      <span className="task-status-icon task-status-icon-done" aria-hidden="true">
        <svg viewBox="0 0 24 24">
          <path d="m6 12.4 3.4 3.4L18.5 7" />
        </svg>
      </span>
    );
  }

  return (
    <span className="task-status-icon" aria-hidden="true">
      <svg viewBox="0 0 24 24">
        <circle cx="12" cy="12" r="6.5" />
      </svg>
    </span>
  );
}

export default function TaskSection({
  actionRefs,
  emptyMessage,
  isWritePending,
  onStatusChange,
  status,
  tasks,
  title,
}) {
  const actionLabel = status === 'done' ? 'Reopen' : 'Mark done';
  const targetStatus = status === 'done' ? 'open' : 'done';

  return (
    <section className="task-section" aria-labelledby={`${status}-tasks-title`}>
      <header className="task-section-heading">
        <h2 id={`${status}-tasks-title`}>{title}</h2>
        <span className="task-count" aria-label={`${tasks.length} ${title} tasks`}>
          {tasks.length}
        </span>
      </header>

      {tasks.length === 0 ? (
        <p className="empty-message">{emptyMessage}</p>
      ) : (
        <ul className="task-list">
          {tasks.map((task) => (
            <li className="task-card" key={task.id}>
              <div className="task-title-group">
                <StatusIcon status={task.status} />
                <span className="task-title">{task.title}</span>
              </div>
              <button
                ref={(element) => {
                  const key = `${task.id}:${task.status}`;
                  if (element) {
                    actionRefs.current.set(key, element);
                    return;
                  }

                  actionRefs.current.delete(key);
                }}
                aria-label={`${actionLabel} ${task.title}`}
                className="task-action"
                disabled={isWritePending}
                onClick={() => {
                  onStatusChange({
                    taskId: task.id,
                    targetStatus,
                    title: task.title,
                  });
                }}
                type="button"
              >
                {actionLabel}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
