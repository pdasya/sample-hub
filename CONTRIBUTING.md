# Contributing

Nothing goes into `main` directly. Every change is made in a branch and reaches `main` through a pull request that the maintainer reviews and merges.

[`CLAUDE.md`](CLAUDE.md) holds the project rules, for people as well as for coding agents. Read it first. This file adds how a task becomes a pull request.

**The repository is public.** Issues, commits, pull requests, code, tests and screenshots contain only invented data. See ["The repository is public"](CLAUDE.md#the-repository-is-public).

## From a task to a pull request

1. Choose an open [issue](https://github.com/pdasya/sample-hub/issues). The [Roadmap](https://github.com/pdasya/sample-hub/issues/157) shows the order. The issues under "Blocked by" must be closed first, and the labels `needs-input` and `decision` mean that something still has to be provided or decided.
2. Unless you are the maintainer or an agent working for them, comment on the issue that you are taking it, so that nobody else starts the same work.
3. Set the project up as described in the [README](README.md#setup).
4. Create a branch from the latest `main`. Without write access to the repository, do this in a fork.
5. Make the change and run the [checks](#checks).
6. Open a pull request into `main`. The template shows what belongs in the description.

For work that has no issue yet, [open one](https://github.com/pdasya/sample-hub/issues/new/choose) first. The template asks for a description, acceptance criteria and an expected result.

## Task codes

An issue title starts with a task code: letters for the area and a number, as in `[W2] Redo with a reason opens a new attempt`. A new task takes the next free number of its area, counting closed issues too. If you are not sure about the area, leave the code out and the maintainer adds it. The maintainer, or an agent working for them, also sets the milestone and the `area:` labels, which name the parts of the repository that change. The Roadmap shows the planned order; a task added later is found through its milestone.

| Code | Area                                                               |
| ---- | ------------------------------------------------------------------ |
| `F`  | foundation: repository, local stack, checks, CI                    |
| `DX` | instructions, skills and review agents for coding agents           |
| `U`  | base of the web app: components, navigation, shared states         |
| `G`  | group: accounts, sign-in, roles, invitations                       |
| `C`  | core data: tables, event log, units, calculated status             |
| `S`  | series: parameters, access, choice of steps, adding samples        |
| `MX` | matrix of samples and steps                                        |
| `W`  | work on steps and samples: attempts, bulk changes, history         |
| `K`  | crystals, pellets and other pieces, resynthesis                    |
| `Q`  | queues of samples ready for a step                                 |
| `D`  | files, and confirming that a step is done                          |
| `IM` | import of existing tracking tables                                 |
| `H`  | finding the way: workspace, sample list, search, phone, CSV export |
| `I`  | hosting, deployment, monitoring, backups                           |
| `V`  | validation of the first version: e2e, speed, access, browsers      |
| `IN` | instrument data: file readers and charts                           |
| `T`  | teamwork: comments, mentions, personal workspace, guests           |
| `AM` | analysis modules                                                   |

A new area gets a new code, added to this table in the same pull request.

## Branches

Name a branch `<letters>-<number>-<short-summary>`: the task code with a hyphen, then a few lowercase words joined by hyphens.

| Issue title                                   | Branch                 |
| --------------------------------------------- | ---------------------- |
| `[F2] Local stack in Docker Compose`          | `F-2-local-stack`      |
| `[W2] Redo with a reason opens a new attempt` | `W-2-redo-with-reason` |

## Checks

| Changed                            | Run                                            |
| ---------------------------------- | ---------------------------------------------- |
| anything, documentation included   | `pnpm lint`                                    |
| TypeScript                         | `pnpm typecheck`, `pnpm test` and `pnpm build` |
| Python                             | `pnpm check:py`                                |
| a route or a schema of the API     | `pnpm api:generate`                            |
| Dockerfiles, Compose, dependencies | `docker compose up --build --wait`             |

The README explains what the checks of [TypeScript](README.md#check-the-typescript-code) and [Python](README.md#check-the-python-code) need and how to fix what they find. `pnpm check` runs all of them at once, except the containers. GitHub runs the same checks on every pull request.

## Pull requests

- One task per pull request. Start the title with the task code and say what the change does: `[F5] Check import boundaries with linters`.
- Write `Closes #<issue number>` in the description, so that merging closes the issue.
- For each acceptance criterion of the issue, say how it is met. If one is not met, say so and why.
- List what you checked and what you could not check.
- `main` accepts a pull request only when the jobs `Python`, `TypeScript` and `Containers` have passed and the branch is up to date with `main`. If `main` has moved on, merge it into your branch.

### Review by agents

The agents in [`.claude/agents`](.claude/agents) review a pull request when the maintainer or the task asks for it. Only those that match the changed files run, before the maintainer reads the change.

- Whoever ran the agents posts the findings, as one GitHub review of the type "Comment", never as an approval. Each finding is a comment on its line, with the severity, the names of the agents that found it, the fix and the evidence. The same finding from several agents is one comment. A finding outside the diff goes into the summary.
- The summary says which agents ran and why the others did not, the number of findings per severity, and what was not checked.
- Answer every finding, in its thread or, for one from the summary, in a comment on the pull request: the commit that fixes it, or why it stays as it is.

### Merging

Only the maintainer merges, always with **Squash and merge**, so that each task is one commit on `main`. The commit title is the title of the pull request, and the message describes the result of the whole branch. GitHub suggests a text made from the commits, so the maintainer edits it before merging. The branch is deleted afterwards.

## Code style

Linters enforce most of the style, and the formatting can be fixed automatically: with `pnpm format`, and for Python with `uv run ruff format .`. The rules behind them, and where the rest is written down:

- **Rules no linter checks:** units, visible strings and comments are covered in [`CLAUDE.md`](CLAUDE.md#code-rules-linters-cannot-check), access, events and original files in ["Data and access"](CLAUDE.md#data-and-access).
- **Where code goes:** the [architecture skill](.claude/skills/architecture/SKILL.md) says where a table, route, screen or module belongs and what may import what. Read [`docs/architecture.md`](docs/architecture.md) before adding a dependency.
- **TypeScript:** arrow functions, and factory functions instead of classes, except for errors. Braces around every block, and a blank line before each `return` and `if`. Compare a value from a fixed set, such as an error code, with a member of an `enum`, not with a string: `error.code === ApiErrorCode.WrongCredentials`. String literals of a library stay as they are.
- **Python:** strict types, no `print`, lines of up to 100 characters.
- **File names:** kebab-case in `apps/web` and for TypeScript in `packages`, such as `sample-card.tsx`. Python modules use snake_case.
- **Complexity:** long or deeply nested functions give a warning and do not fail the checks. Split such a function along its own steps when you change it.
- **Tests:** the [testing skill](.claude/skills/testing/SKILL.md) says what to test and how.
- **Documents:** the [documentation skill](.claude/skills/documentation/SKILL.md) says which document changes together with which code.

The files in `.claude/skills` are written for coding agents, but they are plain Markdown and useful to everyone. Many are third-party guides: where one says something else than `CLAUDE.md` or the architecture skill, the project rules win.
