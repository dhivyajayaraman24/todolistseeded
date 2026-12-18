module.exports = {
  collectCoverageFrom: [
    'src/App.jsx',
    'src/auth/SignIn.jsx',
    'src/auth/sessionApi.js',
    'src/tasks/TaskSection.jsx',
    'src/tasks/taskApi.js',
    'src/tasks/taskState.js',
  ],
  coverageProvider: 'v8',
  testEnvironment: 'node',
};
