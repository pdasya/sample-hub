// Files of the web app and TypeScript files of the packages are named in kebab-case, as
// `sample-card.tsx`. Python modules keep snake_case, as a module name cannot hold a hyphen.
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";

const CHECKED = [
  "apps/web",
  ":(glob)packages/**/*.ts",
  ":(glob)packages/**/*.tsx",
];
// Names that tools and conventions fix.
const FIXED_NAMES = new Set(["README.md", "LICENSE", "Dockerfile"]);
const KEBAB_PART = "[a-z0-9]+(?:-[a-z0-9]+)*";
const KEBAB_NAME = new RegExp(`^${KEBAB_PART}(?:\\.${KEBAB_PART})*$`);

const files = execFileSync(
  "git",
  [
    "ls-files",
    "-z",
    "--cached",
    "--others",
    "--exclude-standard",
    "--deduplicate",
    "--",
    ...CHECKED,
  ],
  { encoding: "utf8" },
)
  .split("\0")
  // A renamed file stays in the index under its old name until it is staged.
  .filter((path) => path !== "" && existsSync(path));
const wrong = files.filter((path) => {
  const name = path.slice(path.lastIndexOf("/") + 1);

  return (
    !FIXED_NAMES.has(name) && !name.startsWith(".") && !KEBAB_NAME.test(name)
  );
});

if (wrong.length > 0) {
  console.error(`Name these files in kebab-case:\n${wrong.join("\n")}`);
  process.exit(1);
}
