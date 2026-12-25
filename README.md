# Sample Hub

Sample Hub tracks series of samples from weighing and synthesis to measurement: what is done, what is not, and which files and results belong to each sample. The first version is for one research group that works mostly with crystals.

The project has just started: the web app and the API run, but they are still empty. The [Roadmap](https://github.com/pdasya/sample-hub/issues/157) lists the tasks.

- [Architecture and stack](docs/architecture.md)

## Repository

| Folder     | Purpose                          |
| ---------- | -------------------------------- |
| `apps/web` | web app: React, TypeScript, Vite |
| `apps/api` | HTTP API: Python, FastAPI        |
| `packages` | shared code and analysis modules |
| `docs`     | architecture and decisions       |

## Setup

Requires [Node.js](https://nodejs.org) 24.18 or newer, [pnpm](https://pnpm.io) 12 and [uv](https://docs.astral.sh/uv/). uv installs Python 3.13 if needed.

```sh
pnpm install
uv sync
```

If you work with Claude Code, also link the FastAPI skill that comes with the installed package. Run it again after recreating `.venv` or changing the Python version:

```sh
sh scripts/setup-claude.sh
```

## Run

Start each in its own terminal:

```sh
pnpm dev:api
pnpm dev:web
```

- Web app: http://localhost:5173
- API description: http://localhost:5173/api/docs, which the web app's server passes to the API on port 8000

## Check the TypeScript code

```sh
pnpm lint
pnpm typecheck
pnpm format
```

`pnpm lint` checks the code style with ESLint, kebab-case file names, the formatting of all files that Prettier supports, and unused code with knip. Complex functions only give a warning. `pnpm format` fixes the formatting, `pnpm exec eslint --fix .` most of the code style.

## Check the Python code

```sh
pnpm check:py
```

It runs the linter, the formatter, strict types and the tests of the Python code. `uv run ruff check --fix .` and `uv run ruff format .` correct what can be corrected automatically.

The tests need a PostgreSQL 18 server and a role that may create databases. By default they look for user, password and database `sample_hub` on `localhost:5432`. For another server, set `TEST_DATABASE_URL`:

```sh
TEST_DATABASE_URL=postgresql+psycopg://user:password@localhost:5433/postgres pnpm check:py
```

Each run creates a database of its own and drops it at the end. It changes no other database.

## License

[MIT](LICENSE)
