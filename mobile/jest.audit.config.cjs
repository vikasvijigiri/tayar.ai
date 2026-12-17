module.exports = {
  preset: "jest-expo",
  testMatch: ["<rootDir>/audit-tests/**/*.test.js"],
  collectCoverageFrom: ["src/components/ActionButton.tsx"],
  coverageDirectory: "../audit-reports/engineering/component-coverage",
  coverageReporters: ["text", "json-summary"],
  clearMocks: true,
};
