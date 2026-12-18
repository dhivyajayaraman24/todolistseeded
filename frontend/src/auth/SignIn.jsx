import { useEffect, useId, useRef, useState } from 'react';

import {
  SESSION_ERROR_TYPES,
  createSession,
  fetchPreviewLoginCredentials,
  validateSignInFields,
} from './sessionApi.js';

function LockIcon() {
  return (
    <svg aria-hidden="true" className="lock-icon" viewBox="0 0 24 24">
      <path d="M7.5 10V8.1a4.5 4.5 0 0 1 9 0V10" />
      <rect height="9.5" rx="2" width="13" x="5.5" y="10" />
      <path d="M12 14v2.4" />
    </svg>
  );
}

function ChecklistIllustration() {
  const items = ['Review today', 'Update list', 'Close loop'];

  return (
    <div className="checklist-illustration" aria-hidden="true">
      <div className="paper-stack">
        {items.map((item) => (
          <div className="illustration-row" key={item}>
            <span className="check-mark" />
            <span>{item}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function SampleCredentialsCard({ credentials }) {
  if (!credentials) {
    return null;
  }

  return (
    <aside className="sample-card" aria-label="Sample account">
      <p className="sample-label">Sample account</p>
      <dl>
        <div>
          <dt>Email</dt>
          <dd>{credentials.email}</dd>
        </div>
        {credentials.role ? (
          <div>
            <dt>Role</dt>
            <dd>{credentials.role}</dd>
          </div>
        ) : null}
        <div>
          <dt>Password</dt>
          <dd>{credentials.password}</dd>
        </div>
      </dl>
    </aside>
  );
}

export function errorMessageForSession(error) {
  if (error?.type === SESSION_ERROR_TYPES.throttled) {
    return 'Too many sign-in attempts. Please wait a moment and try again.';
  }

  if (error?.type === SESSION_ERROR_TYPES.service) {
    return 'The sign-in service is unavailable. Please try again.';
  }

  return 'Invalid email or password.';
}

export function firstInvalidField(errors) {
  if (errors.email) {
    return 'email';
  }

  if (errors.password) {
    return 'password';
  }

  return null;
}

export function fieldDescribedBy(errorId, hasError) {
  return hasError ? errorId : undefined;
}

export default function SignIn({
  initialPreviewCredentials = null,
  onAuthenticated,
}) {
  const emailId = useId();
  const passwordId = useId();
  const emailErrorId = useId();
  const passwordErrorId = useId();
  const formErrorId = useId();
  const emailRef = useRef(null);
  const passwordRef = useRef(null);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [previewCredentials, setPreviewCredentials] = useState(
    initialPreviewCredentials,
  );

  useEffect(() => {
    let isActive = true;

    if (initialPreviewCredentials) {
      return () => {
        isActive = false;
      };
    }

    fetchPreviewLoginCredentials().then((credentials) => {
      if (isActive && credentials) {
        setPreviewCredentials(credentials);
      }
    });

    return () => {
      isActive = false;
    };
  }, [initialPreviewCredentials]);

  function focusInvalidField(nextErrors) {
    const invalidField = firstInvalidField(nextErrors);
    if (invalidField === 'email') {
      emailRef.current?.focus();
      return;
    }

    if (invalidField === 'password') {
      passwordRef.current?.focus();
    }
  }

  function handleEmailChange(event) {
    setEmail(event.target.value);
    setErrors((currentErrors) => ({ ...currentErrors, email: undefined }));
    setFormError('');
  }

  function handlePasswordChange(event) {
    setPassword(event.target.value);
    setErrors((currentErrors) => ({
      ...currentErrors,
      password: undefined,
    }));
    setFormError('');
  }

  async function handleSubmit(event) {
    event.preventDefault();

    if (isSubmitting) {
      return;
    }

    const nextErrors = validateSignInFields({ email, password });
    setErrors(nextErrors);
    setFormError('');

    if (Object.keys(nextErrors).length > 0) {
      focusInvalidField(nextErrors);
      return;
    }

    setIsSubmitting(true);
    try {
      await createSession({ email: email.trim(), password });
      setPassword('');
      onAuthenticated();
    } catch (error) {
      setFormError(errorMessageForSession(error));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="signin-grid" aria-labelledby="signin-title">
      <div className="editorial-panel">
        <p className="panel-kicker">Checklist workspace</p>
        <h2>Keep the day tidy.</h2>
        <ChecklistIllustration />
      </div>

      <div className="form-panel">
        <div className="form-heading">
          <span className="lock-mark">
            <LockIcon />
          </span>
          <div>
            <p className="current-page">Sign in</p>
            <h1 id="signin-title">Simple To-Do List</h1>
          </div>
        </div>
        <p className="signin-copy">
          Sign in to view and update your task list.
        </p>

        {formError ? (
          <p className="form-alert" id={formErrorId} role="alert">
            {formError}
          </p>
        ) : null}

        <form className="signin-form" noValidate onSubmit={handleSubmit}>
          <div className="field-group">
            <label htmlFor={emailId}>Email</label>
            <input
              ref={emailRef}
              aria-describedby={fieldDescribedBy(
                emailErrorId,
                Boolean(errors.email),
              )}
              aria-invalid={Boolean(errors.email)}
              autoComplete="email"
              id={emailId}
              inputMode="email"
              name="email"
              onChange={handleEmailChange}
              type="email"
              value={email}
            />
            {errors.email ? (
              <p className="field-error" id={emailErrorId}>
                {errors.email}
              </p>
            ) : null}
          </div>

          <div className="field-group">
            <label htmlFor={passwordId}>Password</label>
            <input
              ref={passwordRef}
              aria-describedby={fieldDescribedBy(
                passwordErrorId,
                Boolean(errors.password),
              )}
              aria-invalid={Boolean(errors.password)}
              autoComplete="current-password"
              id={passwordId}
              name="password"
              onChange={handlePasswordChange}
              type="password"
              value={password}
            />
            {errors.password ? (
              <p className="field-error" id={passwordErrorId}>
                {errors.password}
              </p>
            ) : null}
          </div>

          <button
            aria-describedby={formError ? formErrorId : undefined}
            className="primary-button"
            disabled={isSubmitting}
            type="submit"
          >
            {isSubmitting ? 'Signing in...' : 'Sign in'}
          </button>
        </form>

        <SampleCredentialsCard credentials={previewCredentials} />
      </div>
    </section>
  );
}
