# Sample Hub

Sample Hub tracks series of samples from weighing and synthesis to measurement: what is done, what is not, and which files and results belong to each sample. The first version is for one research group that works mostly with crystals.

The project has just started: the web app, the API, the database and the file store run, and people can sign up and sign in, but there is nothing to use yet. The [Roadmap](https://github.com/pdasya/sample-hub/issues/157) lists the tasks.

- [Architecture and stack](docs/architecture.md)
- [Database](docs/database.md)
- [Decision: core and analysis modules](docs/decisions/core-and-modules.md)

## Repository

| Folder     | Purpose                           |
| ---------- | --------------------------------- |
| `apps/web` | web app: React, TypeScript, Vite  |
| `apps/api` | HTTP API: Python, FastAPI         |
| `packages` | shared code and analysis modules  |
| `docs`     | architecture, database, decisions |

## Setup

Running the application needs [Docker](https://docs.docker.com/get-started/get-docker/) with Compose 2.24 or newer, for example Docker Desktop, and pnpm.

Editors, checks and running without containers also need the dependencies on your computer. This requires [Node.js](https://nodejs.org) 24.18 or newer, [pnpm](https://pnpm.io) 12 and [uv](https://docs.astral.sh/uv/). uv installs Python 3.13 if needed.

```sh
pnpm install
uv sync
```

If you work with Claude Code or Codex, also link the FastAPI skill that comes with the installed package. Run it again after recreating `.venv` or changing the Python version:

```sh
sh scripts/setup-claude.sh
```

Codex reads `AGENTS.md`, its roles in `.codex/agents` and the same skills as Claude Code. It loads the roles only if you trust the project when it asks, and only in a chat started after that. To see them without starting a model, run `codex debug prompt-input` in the repository.

### Claude Code

[`.claude/settings.json`](.claude/settings.json) turns on two plugins that show Claude type errors right after an edit. Each person installs them and their language servers once:

```sh
claude plugin install pyright-lsp@claude-plugins-official --scope project
claude plugin install typescript-lsp@claude-plugins-official --scope project
npm install -g pyright typescript-language-server
```

Cloud sessions [do not start language servers](https://code.claude.com/docs/en/plugins/code-intelligence). There Claude checks the types with `pnpm typecheck` and mypy.

A new cloud session prepares itself with one command, which `CLAUDE.md` tells Claude to run. It switches to Node.js 24, installs the dependencies, and starts Docker and PostgreSQL:

```sh
sh scripts/setup-cloud.sh
```

The containers of the web app and the API are not built there: the image builds cannot reach the network through the proxy of the session. The Containers job on GitHub checks them.

## Run

```sh
pnpm dev
```

This starts the web app, the API, the worker that runs stored jobs, PostgreSQL, the file store and a mail server for tests in Docker, brings the tables of the database up to date, and passes every change of the code to them. The first start downloads the images and takes a few minutes. Ctrl+C stops everything.

- Web app: http://localhost:5173
- API description: http://localhost:5173/api/docs
- State of the database and the file store: http://localhost:5173/api/ready
- Emails that the application sends: http://localhost:8025. The local mail server delivers none of them

If another project uses port 5173, choose a different one: `SAMPLE_HUB_PORT=5174 pnpm dev`. PostgreSQL uses port 5432, the file store 8333, and the mail server 1025 and 8025. All ports are open only to your own computer.

To get an account, sign up at http://localhost:5173/sign-up with an invented address and take the code from http://localhost:8025. Or, while the application runs, add an invented person to the local database, who signs in with `person@example.com` and `invented-password`:

```sh
docker compose exec -T db psql --username sample_hub < scripts/add-local-account.sql
```

### Invented series

To see the application with data, add two invented series to the local database while it runs:

```sh
pnpm db:add-invented-series
```

It adds the shared workspace "Invented Group" with a series of 100 crystal samples from 20 syntheses and one of 8 sintered samples. In them, every state of a step occurs, as well as repeated attempts, dropped samples and skipped steps. The workspace has two members, who are created if they do not exist: `person@example.com`, the owner, and `colleague@example.com`, an editor. Both sign in with `invented-password`; an account that existed before keeps its own password. Each run adds another workspace, and nothing that is there already changes. The command refuses a database that is not on your computer.

What each sample shows is described in [`add_invented_series.py`](apps/api/src/sample_hub_api/app/add_invented_series.py). There are no screens for series yet, so for now only the workspace and its members are visible in the web app.

### Sign in with Google

The button is there only if the API knows a client of Google. Everything else works without one. To try it locally:

1. In the [Google Cloud console](https://console.cloud.google.com/auth/clients), create a client of the type "Web application" with the redirect address `http://localhost:5173/sign-in/google`. A new project first asks for a name and the audience: choose "External".
2. Copy `.env.example` to `.env` and put the client ID and the secret there. Git ignores `.env`. Never put them anywhere else in the repository, which is public.
3. Start the application again.

With another `SAMPLE_HUB_PORT` the redirect address has that port, and Google needs to know it too.

### In the background

To start in the background, without passing on changes: `docker compose up --build --wait`, and `docker compose down` to stop.

The database and the files are kept in Docker volumes and survive a restart. `docker compose down --volumes` deletes them for good. The passwords in `compose.yaml` protect nothing, so never keep real data here.

### Without containers for the code

To run the API and the web app directly, for example with a debugger, start each command in its own terminal:

```sh
docker compose up --wait db files mail
pnpm db:migrate
pnpm dev:api
pnpm dev:worker
pnpm dev:web
```

The API then uses port 8000 and reads its settings from `apps/api/local.env`, as the worker does. Without the worker, only the emails of signing up and with a code are sent. It does not reload changed code: start it again. It signs in to the database as `sample_hub_api`, which cannot change the tables. Run `pnpm db:migrate` again if the database refuses its password: that sets it anew. Migrations sign in as the owner of the tables, with the address in `apps/api/local-migrate.env`.

## Check everything

```sh
docker compose up --wait db
pnpm check
```

It runs all checks of the two sections below and the production build of the web app.

## Check the TypeScript code

```sh
pnpm lint
pnpm typecheck
pnpm test
pnpm format
```

`pnpm lint` checks the code style with ESLint, kebab-case file names, the formatting of all files that Prettier supports, unused code with knip, and the import boundaries of the web app with ESLint and Steiger. Complex functions only give a warning. `pnpm format` fixes the formatting, `pnpm exec eslint --fix .` most of the code style.

`pnpm test` runs the tests of the web app with Vitest. A test is in the file `<name>.test.tsx` next to the code it tests. To repeat the tests while you work: `pnpm --filter @sample-hub/web exec vitest`.

## API types

The web app takes the types of the API from its OpenAPI description. After changing a route or a schema of the API, update both files and commit them:

```sh
pnpm api:generate
```

It writes the description to `apps/api/openapi.json` and the types to `apps/web/src/shared/api/schema.d.ts`. Do not edit them by hand. The tests of the API fail if the description is out of date, and `pnpm typecheck` fails if the types are.

## Check the Python code

```sh
pnpm check:py
```

It runs the linter, the formatter, the import boundaries (import-linter), strict types and the tests of the Python code. `uv run ruff check --fix .` and `uv run ruff format .` correct what can be corrected automatically.

The tests need a PostgreSQL 18 server and a superuser, because they create databases and roles. By default they look for user, password and database `sample_hub` on `localhost:5432`, which `docker compose up --wait db` starts. For another server, set `TEST_DATABASE_URL`:

```sh
TEST_DATABASE_URL=postgresql+psycopg://user:password@localhost:5433/postgres pnpm check:py
```

Each run creates a database and a role of its own and drops them at the end. It changes no other database. Only the role `sample_hub_api`, which the migrations create, stays on the server.

## Checks on GitHub

Every pull request runs three jobs, defined in [`ci.yml`](.github/workflows/ci.yml):

- **Python:** the steps of `pnpm check:py`, with the tests on PostgreSQL 18, and the migrations on an empty database
- **TypeScript:** `pnpm lint`, `pnpm typecheck`, `pnpm test` and `pnpm build`
- **Containers:** builds and starts the whole stack, then asks the web app and `/api/ready`, and looks in the log whether the worker has started

Actions are pinned to a commit, with the version in a comment.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) describes how a task becomes a pull request.

## License

[MIT](LICENSE)
