# Sample Hub

Tracks series of samples from weighing and synthesis to measurement: what is done, what is not, and which files and results belong to each sample. `docs/architecture.md` holds the architecture and the stack. Read it before adding a dependency, a module or a new kind of data. For a module, also read `docs/decisions/core-and-modules.md`.

## Commands

- First setup: see `README.md`. In a cloud session of Claude Code run `sh scripts/setup-cloud.sh` before the first check, and again if the database does not answer
- Every check at once: `pnpm check`. It needs the database
- Run everything: `pnpm dev`, which needs Docker. In the background: `docker compose up --build --wait`, then `docker compose down`. Never add `--volumes`: it deletes the local data
- Run the code without containers: `docker compose up --wait db files mail`, `pnpm db:migrate`, then `pnpm dev:api`, `pnpm dev:worker` (stored jobs, such as some emails) and `pnpm dev:web`, each in its own terminal
- An account to sign in with locally: `docker compose exec -T db psql --username sample_hub < scripts/add-local-account.sql`, see `README.md`
- Two invented series to look at locally: `pnpm db:add-invented-series`, see `README.md`
- Database migrations: `pnpm db:migrate` applies them to the local database and sets the password that the API signs in with. `pnpm dev` and `docker compose up` do it by themselves. Writing one: see the `database` skill
- TypeScript types: `pnpm typecheck`, which also fails if the API types are older than `apps/api/openapi.json`
- After a change of a route or a schema of the API: `pnpm api:generate`, and commit `apps/api/openapi.json` and `apps/web/src/shared/api/schema.d.ts`. Never edit them or write API types by hand: use `Schema<"Name">` and `paths` from `@shared/api`
- Tests of the web app: `pnpm test`
- Production build of the web app: `pnpm build`
- ESLint, file names, formatting, unused code and import boundaries of the web app: `pnpm lint`; `pnpm format` fixes the formatting
- Python linter, formatter, import boundaries, types and tests: `pnpm check:py`. The tests need PostgreSQL 18: `docker compose up --wait db`
- CI in `.github/workflows/ci.yml` runs all of this and starts the containers, on every pull request and on `main`. A check added to `pnpm check:py` goes there too

The pull request that adds a command, a skill or an agent also adds it to this file, and removes any rule here that a linter now checks.

## Skills

- `architecture`: where a new table, API route, screen, file reader or module goes, and the rules for attempts, shared synthesis and statuses. Load it before writing code in `apps` or `packages`.
- `database`: tables, SQLAlchemy models, transactions and migrations. Load it before changing any of them.
- `documentation`: which document changes together with which code, and how to write it. Load it before opening a pull request and before writing a document.
- `testing`: what to test and how: the API on a real PostgreSQL, the web app with Vitest. Load it before writing tests.
- `feature-sliced-design`: whether code stays in its page or becomes a widget, feature or entity, and how slices are named and imported.
- `vercel-react-best-practices`: React performance and hooks, for a Vite app.
- `fastapi`: guidance of the installed FastAPI version. `scripts/setup-claude.sh` links it, see `README.md`.
- `shadcn`: components of the web app and the shadcn CLI, at a pinned version.
- `vercel-composition-patterns`: React component APIs without piles of boolean props.

All except `architecture` and `documentation` are third-party or adapted from third-party guides, see `.claude/skills/THIRD_PARTY.md`. Project rules win over them; `architecture` lists where FastAPI's advice does not apply.

## Agents

- `code-reviewer`, `python-reviewer`, `fastapi-reviewer`, `typescript-reviewer`, `react-reviewer`, `security-reviewer`: reviewers in `.claude/agents` that only read and report. Run them when asked, and only those that match the changed files. How to post what they find: "Review by agents" in `CONTRIBUTING.md`.
- `data-reviewer`: the same kind of reviewer for migrations, access rights, the event log and original files.
- All except `data-reviewer` are adapted from a third party, see `.claude/THIRD_PARTY.md`.
- Codex has its own roles in `.codex/agents`, described in `AGENTS.md`. It reads the skills through the link `.agents/skills`.

## Branches and pull requests

- Work only in a branch. Never commit or push to `main`, and never merge a pull request or turn on auto-merge: the maintainer reviews it and decides. Permission to implement is not permission to merge.
- Every issue title starts with a task code, listed in `CONTRIBUTING.md`. `[F1] Set up monorepo skeleton` gives the branch `F-1-monorepo-skeleton` and a pull request title that starts with `[F1]`. Do not use `claude/...` names.
- One task per pull request, with `Closes #<issue number>` in the description.
- Commits, issues, pull requests, code and documentation are in English.

## The repository is public

- Never add real data: no measurements, sample lists, instrument files or tracking tables, not even as a test fixture or a screenshot. Use invented samples and values, and say that they are invented.
- The same holds for commits, issues and pull requests. Also leave out personal details, unpublished work and links that only insiders can open.

## Data and access

- The API checks access on every request, for reading as well as for changing. Hiding a button in the web app is not a check.
- Every change of data writes an event in the same database transaction: who, when, what, the old value and the new one. Only sign-in sessions, browsers that are known from an earlier sign-in, the counts of attempts, sign-ups that are not confirmed yet, sign-ins through another service that are not finished, requests for a new password and records of background jobs write none: they are not data of the group. Accounts, passwords, roles and access rights are.
- An uploaded original file never changes and is never overwritten. A correction is a new file, and anything calculated from a file is stored separately.
- Preserve source values and units. Record conversions and exclusions, and never alter a measurement silently.

## Code rules linters cannot check

- Make units explicit: in the name when the unit is fixed, for example `temperature_k`, or stored next to the value when the quantity is data.
- Keep every visible string of the web app in the strings of the slice that shows it (`config/strings.ts`), or in `shared/config` when several slices share it; never inline. Wrap the texts in `localized()`, so that another language is one more file next to them.
- Write a comment only for what the code cannot say: units, formulas and their sources, a non-obvious why, privacy and safety invariants. No restated names, history or task codes. Docstrings that become OpenAPI descriptions stay.
