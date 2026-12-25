# Packages

Code shared by the apps, and analysis modules, each in its own folder. There are none yet.

pnpm picks up every folder here that has a `package.json`. A Python package must also be added to `members` under `[tool.uv.workspace]` in the root `pyproject.toml`.

Names matter, because the linters recognise a package by its name:

- **npm:** `@sample-hub/<package>`. The web app may import such a package only in `src/app`. If a package is shared code and not an analysis module, except it by name in `eslint.config.js`.
- **Python:** the import name of a module is `sample_hub_modules.<module>`, so its code is in `packages/<module>/src/sample_hub_modules/<module>`. `sample_hub_modules` itself has no `__init__.py`, as several packages share it. The first module also adds `"sample_hub_modules"` to `root_packages` under `[tool.importlinter]` in the root `pyproject.toml`; without it, nothing checks what the modules import.
