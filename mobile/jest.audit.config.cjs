const path = require("node:path");
module.exports = {
  preset: "@react-native/jest-preset",
  transform: {
    "^.+\\.[jt]sx?$": ["babel-jest", { configFile: path.join(__dirname, "babel.audit.cjs"), babelrc: false }],
  },
  testMatch: ["<rootDir>/audit-tests/**/*.test.js"],
  collectCoverageFrom: [
    "src/components/ActionButton.tsx",
    "src/components/FormField.tsx",
    "src/components/PageHeader.tsx",
    "src/components/PremiumVisuals.tsx",
    "src/components/CourseDiscovery.tsx",
    "src/theme/authLayout.ts",
  ],
  coverageDirectory: "../audit-reports/engineering/component-coverage",
  coverageReporters: ["text", "json-summary"],
  // These thresholds apply only to the explicit component instrumentation scope above.
  coverageThreshold: { global: { branches: 90, functions: 90, lines: 90, statements: 90 } },
  clearMocks: true,
};
