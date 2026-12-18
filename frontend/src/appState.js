const THEME = {
  dark: 'dark',
  light: 'light',
};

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

export { THEME, getInitialTheme };
