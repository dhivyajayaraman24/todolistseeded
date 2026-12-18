import { useEffect, useRef, useState } from 'react';

import SignIn from './auth/SignIn.jsx';
import {
  SESSION_ERROR_TYPES,
  checkCurrentSession,
} from './auth/sessionApi.js';

const SESSION_STATUS = {
  authenticated: 'authenticated',
  checking: 'checking',
  unauthenticated: 'unauthenticated',
};

const THEME = {
  dark: 'dark',
  light: 'light',
};

function ChecklistLogo() {
  return (
    <span className="brand-mark" aria-hidden="true">
      <svg viewBox="0 0 32 32">
        <rect height="24" rx="5" width="22" x="5" y="4" />
        <path d="m10 12 2 2 4-5" />
        <path d="M18 13h5" />
        <path d="m10 21 2 2 4-5" />
        <path d="M18 22h5" />
      </svg>
    </span>
  );
}

function MoonIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24">
      <path d="M18 15.6A7.2 7.2 0 0 1 8.4 6a7.5 7.5 0 1 0 9.6 9.6Z" />
    </svg>
  );
}

function SunIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2.5v2" />
      <path d="M12 19.5v2" />
      <path d="m4.6 4.6 1.4 1.4" />
      <path d="m18 18 1.4 1.4" />
      <path d="M2.5 12h2" />
      <path d="M19.5 12h2" />
      <path d="m4.6 19.4 1.4-1.4" />
      <path d="m18 6 1.4-1.4" />
    </svg>
  );
}

function Workspace({ headingRef, onSessionRejected }) {
  return (
    <section className="workspace-shell" aria-labelledby="workspace-title">
      <div>
        <p className="current-page">Your task list</p>
        <h1 id="workspace-title" ref={headingRef} tabIndex="-1">
          Your task list
        </h1>
        <p>
          The authenticated shell is ready. FEAT-001 will replace this heading
          with the live task list.
        </p>
      </div>
      <button
        className="secondary-button"
        onClick={onSessionRejected}
        type="button"
      >
        Clear protected UI
      </button>
    </section>
  );
}

function getInitialTheme() {
  if (
    typeof window !== 'undefined'
    && typeof window.matchMedia === 'function'
    && window.matchMedia('(prefers-color-scheme: dark)').matches
  ) {
    return THEME.dark;
  }

  return THEME.light;
}

function App() {
  const workspaceHeadingRef = useRef(null);
  const [sessionStatus, setSessionStatus] = useState(SESSION_STATUS.checking);
  const [sessionNotice, setSessionNotice] = useState('');
  const [theme, setTheme] = useState(getInitialTheme);

  function handleSessionRejected() {
    setSessionStatus(SESSION_STATUS.unauthenticated);
    setSessionNotice('');
  }

  function handleAuthenticated() {
    setSessionStatus(SESSION_STATUS.authenticated);
    setSessionNotice('');
  }

  function toggleTheme() {
    setTheme((currentTheme) => (
      currentTheme === THEME.light ? THEME.dark : THEME.light
    ));
  }

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    let isActive = true;

    checkCurrentSession()
      .then(() => {
        if (isActive) {
          setSessionStatus(SESSION_STATUS.authenticated);
        }
      })
      .catch((error) => {
        if (!isActive) {
          return;
        }

        setSessionStatus(SESSION_STATUS.unauthenticated);
        if (error?.type === SESSION_ERROR_TYPES.service) {
          setSessionNotice(
            'Sign in when the service is available. Your workspace is hidden.',
          );
        }
      });

    return () => {
      isActive = false;
    };
  }, []);

  useEffect(() => {
    if (sessionStatus === SESSION_STATUS.authenticated) {
      workspaceHeadingRef.current?.focus();
    }
  }, [sessionStatus]);

  const isDark = theme === THEME.dark;
  const currentPageLabel = sessionStatus === SESSION_STATUS.authenticated
    ? 'Your task list'
    : 'Sign in';

  return (
    <>
      <a className="skip-link" href="#main-content">
        Skip to sign-in
      </a>
      <div className="app-shell">
        <header className="masthead">
          <a className="brand" href="/" aria-label="Simple To-Do List home">
            <ChecklistLogo />
            <span>
              <strong>Simple To-Do List</strong>
              <small>Current page: {currentPageLabel}</small>
            </span>
          </a>
          <button
            aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            className="theme-toggle"
            onClick={toggleTheme}
            title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            type="button"
          >
            {isDark ? <SunIcon /> : <MoonIcon />}
          </button>
        </header>

        <main className="content-shell" id="main-content">
          {sessionStatus === SESSION_STATUS.checking ? (
            <section className="boot-panel" aria-live="polite">
              <p className="current-page">Checking session</p>
              <h1>Simple To-Do List</h1>
            </section>
          ) : null}

          {sessionStatus === SESSION_STATUS.unauthenticated ? (
            <>
              {sessionNotice ? (
                <p className="service-notice" role="status">
                  {sessionNotice}
                </p>
              ) : null}
              <SignIn onAuthenticated={handleAuthenticated} />
            </>
          ) : null}

          {sessionStatus === SESSION_STATUS.authenticated ? (
            <Workspace
              headingRef={workspaceHeadingRef}
              onSessionRejected={handleSessionRejected}
            />
          ) : null}
        </main>

        <footer className="shell-footer">Single-account workspace</footer>
      </div>
    </>
  );
}

export { THEME, Workspace, getInitialTheme };
export default App;
