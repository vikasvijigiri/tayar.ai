import tseslint from "typescript-eslint";
import reactHooks from "eslint-plugin-react-hooks";
export default [
  { ignores: ["**/node_modules/**", "**/android/**", "**/ios/**"] },
  { files: ["**/*.ts", "**/*.tsx"], languageOptions: { parser: tseslint.parser, parserOptions: { ecmaVersion: "latest", sourceType: "module", ecmaFeatures: { jsx: true } } }, plugins: { "@typescript-eslint": tseslint.plugin, "react-hooks": reactHooks }, rules: { "no-debugger": "error", "no-empty": ["warn", { allowEmptyCatch: false }], "@typescript-eslint/no-explicit-any": "warn", "react-hooks/rules-of-hooks": "error", "react-hooks/exhaustive-deps": "warn" } }
];
