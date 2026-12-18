module.exports = {
  collectCoverageFrom: [
    'src/App.jsx',
    'src/auth/SignIn.jsx',
    'src/auth/sessionApi.js',
  ],
  coverageProvider: 'v8',
  testEnvironment: 'node',
};
