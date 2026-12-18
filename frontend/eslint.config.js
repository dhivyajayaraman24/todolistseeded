import js from '@eslint/js';
import reactHooks from 'eslint-plugin-react-hooks';
import reactRefresh from 'eslint-plugin-react-refresh';

const browserGlobals = {
  document: 'readonly',
  fetch: 'readonly',
  window: 'readonly',
};

const nodeTestGlobals = {
  __dirname: 'readonly',
  afterEach: 'readonly',
  expect: 'readonly',
  jest: 'readonly',
  require: 'readonly',
  test: 'readonly',
};

export default [
  {
    ignores: ['dist/**'],
  },
  js.configs.recommended,
  {
    files: ['src/**/*.{js,jsx}'],
    languageOptions: {
      ecmaVersion: 'latest',
      globals: browserGlobals,
      parserOptions: {
        ecmaFeatures: {
          jsx: true,
        },
        sourceType: 'module',
      },
    },
    plugins: {
      'react-hooks': reactHooks,
      'react-refresh': reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      'react-refresh/only-export-components': [
        'warn',
        { allowConstantExport: true },
      ],
    },
  },
  {
    files: ['__tests__/**/*.cjs'],
    languageOptions: {
      ecmaVersion: 'latest',
      globals: nodeTestGlobals,
      sourceType: 'commonjs',
    },
  },
];
