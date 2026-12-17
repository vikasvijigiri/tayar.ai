module.exports = {
  preset: "@react-native/jest-preset",
  testMatch: ["<rootDir>/audit-tests/**/*.test.js"],
  collectCoverageFrom: ["src/components/ActionButton.tsx"],
  coverageDirectory: "../audit-reports/engineering/component-coverage",
  coverageReporters: ["text", "json-summary"],
  clearMocks: true,
};
