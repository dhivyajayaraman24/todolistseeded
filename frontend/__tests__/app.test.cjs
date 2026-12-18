const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

const App = require('../src/App.jsx').default;

/**
 * run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
 * AC-001 verifies the scaffold React shell renders its source content.
 */
test('run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001 AC-001 verifies the React shell renders scaffold content', () => {
  const markup = renderToStaticMarkup(React.createElement(App));

  expect(markup).toContain('Personal task tracker');
  expect(markup).toContain('Confirm the deployed health check');
  expect(markup).toContain('/api');
});
