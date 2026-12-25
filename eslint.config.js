import js from "@eslint/js";
import stylistic from "@stylistic/eslint-plugin";
import { defineConfig, globalIgnores } from "eslint/config";
import preferArrow from "eslint-plugin-prefer-arrow-functions";
import reactHooks from "eslint-plugin-react-hooks";
import simpleImportSort from "eslint-plugin-simple-import-sort";
import tseslint from "typescript-eslint";

export default defineConfig(
  // Skills are mostly third-party copies, see .claude/skills/THIRD_PARTY.md.
  globalIgnores(["**/dist/**", ".venv/**", ".claude/**"]),
  {
    files: ["scripts/**/*.mjs"],
    languageOptions: { globals: { console: "readonly", process: "readonly" } },
  },
  js.configs.recommended,
  tseslint.configs.strict,
  tseslint.configs.stylistic,
  {
    files: ["{apps,packages}/**/*.{ts,tsx}"],
    plugins: { "react-hooks": reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      // A warning does not fail the checks, and a missing dependency is a real bug.
      "react-hooks/exhaustive-deps": "error",
    },
  },
  {
    plugins: {
      "@stylistic": stylistic,
      "prefer-arrow-functions": preferArrow,
      "simple-import-sort": simpleImportSort,
    },
    rules: {
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/consistent-type-imports": [
        "error",
        { fixStyle: "inline-type-imports" },
      ],
      "dot-notation": "error",
      curly: ["error", "all"],
      // Stateful helpers are factories; only errors are classes, as `instanceof` needs them.
      "no-restricted-syntax": [
        "error",
        {
          selector:
            ":matches(ClassDeclaration, ClassExpression):not([superClass.name=/Error$/])",
          message:
            "Write a factory function that keeps its state in a plain object.",
        },
      ],
      "simple-import-sort/imports": [
        "error",
        {
          groups: [
            ["^node:"],
            ["^@?\\w"],
            ["^@/"],
            ["^\\."],
            // CSS last, in its written order, as the cascade depends on it.
            ["^\\u0000"],
          ],
        },
      ],
      "simple-import-sort/exports": "error",
      "prefer-arrow-functions/prefer-arrow-functions": [
        "error",
        {
          returnStyle: "unchanged",
          allowNamedFunctions: false,
          classPropertiesAllowed: false,
        },
      ],
      "@stylistic/padding-line-between-statements": [
        "error",
        { blankLine: "always", prev: "*", next: ["return", "if"] },
      ],
    },
  },
  // Complexity warns and does not fail.
  {
    files: ["{apps,packages}/*/src/**/*.{ts,tsx}"],
    ignores: ["**/*.test.{ts,tsx}"],
    rules: {
      complexity: ["warn", 10],
      "max-depth": ["warn", 4],
      "max-lines-per-function": [
        "warn",
        { max: 80, skipBlankLines: true, skipComments: true },
      ],
      "max-params": ["warn", 4],
    },
  },
  // A stub of a browser class must be a class, as the code under test calls it with `new`.
  {
    files: ["**/*.test.{ts,tsx}"],
    rules: {
      "@typescript-eslint/no-empty-function": "off",
      "no-restricted-syntax": "off",
    },
  },
);
