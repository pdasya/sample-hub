import js from "@eslint/js";
import stylistic from "@stylistic/eslint-plugin";
import { defineConfig, globalIgnores } from "eslint/config";
import preferArrow from "eslint-plugin-prefer-arrow-functions";
import reactHooks from "eslint-plugin-react-hooks";
import simpleImportSort from "eslint-plugin-simple-import-sort";
import tseslint from "typescript-eslint";

// The aliases of the web app, which would otherwise sort among the scopes of npm.
const LAYER_ALIASES = "@(app|pages|widgets|features|entities|shared)/";

// Stateful helpers are factories; only errors are classes, as `instanceof` needs them.
const NO_CLASSES = {
  selector:
    ":matches(ClassDeclaration, ClassExpression):not([superClass.name=/Error$/])",
  message: "Write a factory function that keeps its state in a plain object.",
};

/** Forbids imports whose path matches, `import()` and `import("...").Type` included. */
const forbidImports = (regex, message) => ({
  "no-restricted-imports": ["error", { patterns: [{ regex, message }] }],
  "no-restricted-syntax": [
    "error",
    NO_CLASSES,
    {
      // A selector cannot hold a slash inside its regular expression.
      selector: `:matches(ImportExpression, TSImportType)[source.value=/${regex.replaceAll("/", "\\u002F")}/]`,
      message,
    },
  ],
});

export default defineConfig(
  // Skills are mostly third-party copies, see .claude/skills/THIRD_PARTY.md.
  globalIgnores([
    "**/dist/**",
    ".venv/**",
    ".claude/**",
    "apps/web/src/shared/api/schema.d.ts",
  ]),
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
      "no-restricted-syntax": ["error", NO_CLASSES],
      "simple-import-sort/imports": [
        "error",
        {
          groups: [
            ["^node:"],
            [`^(?!${LAYER_ALIASES})@?\\w`],
            [`^${LAYER_ALIASES}`],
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
  // Steiger checks the layers and slices of the web app. It does not see the packages, so the
  // rules about analysis modules are here. They forbid every package of ours: a shared one that is
  // not a module, such as an API client, has to be excepted by name.
  {
    files: ["apps/web/src/{pages,widgets,features,entities,shared}/**"],
    rules: forbidImports(
      "^@sample-hub/|(^|/)packages/|/@x/",
      "The core does not import analysis modules, only src/app connects them. Slices do not use @x.",
    ),
  },
  {
    files: ["packages/**/*.{ts,tsx}"],
    rules: forbidImports(
      "^@sample-hub/|^([.][.]/)+(?![.][.]/|src/).+/src/",
      "A module imports neither another module nor the application. They exchange results through the core.",
    ),
  },
  // Complexity warns and does not fail; the folder of the shadcn components is left out.
  {
    files: ["{apps,packages}/*/src/**/*.{ts,tsx}"],
    ignores: ["**/*.test.{ts,tsx}", "apps/web/src/shared/ui/*.tsx"],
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
