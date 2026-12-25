---
name: documentation
description: Which document of Sample Hub changes together with the code, and how to write it. Use when a change affects setup, commands, the database schema, an API route, the stack, a formula or calculated values, when a decision is made that is hard to reverse, and when writing or editing a README, anything in `docs`, a decision record, the changelog, `CONTRIBUTING.md` or `CLAUDE.md`.
---

# Sample Hub documentation

A document changes in the same pull request as the code it describes. "Later" is not an option: if the document cannot be updated yet, the change is not finished.

## What to update

Go through the whole table: one change often touches several rows.

| Change                                                                       | Update                                                                                                                                   |
| ---------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Table, column, constraint or relationship in the database                    | `docs/database.md`, unless the meaning stays the same. See [below](#database-schema)                                                     |
| Command, required version, port or step of the setup                         | root `README.md`, and "Commands" in `CLAUDE.md` for a new command or one that is listed there                                            |
| Job or check in CI                                                           | "Checks on GitHub" in the root `README.md`, and "Checks" in `CONTRIBUTING.md`                                                            |
| API route or schema                                                          | its docstring and field descriptions, which become the OpenAPI description, then `pnpm api:generate`                                     |
| Decision that is hard to reverse                                             | a [decision record](#decision-records), with a summary and a link in `docs/architecture.md`                                              |
| Dependency or service that belongs to the stack                              | "Stack" in `docs/architecture.md`                                                                                                        |
| Part that a skill calls missing or _proposed_ is built, or built differently | that skill. For the application as a whole, "What exists today" in `architecture`                                                        |
| Purpose or use of a package or module                                        | the `README.md` of that package. A new naming rule goes to `packages/README.md`                                                          |
| Formula, unit or model assumption                                            | the `README.md` of the module that calculates it, matching the code exactly, with the source of the formula                              |
| Values that were already calculated or shown come out differently            | the [changelog](#changelog)                                                                                                              |
| Skill, agent or project rule                                                 | the file that lists the others of its kind, for Claude `CLAUDE.md`. For anything copied or adapted, also the `THIRD_PARTY.md` next to it |
| Task code, or a rule for issues, branches and pull requests                  | `CONTRIBUTING.md`                                                                                                                        |

If no row fits, no document has to change. Do not write one to have something.

Then search the repository for the old name, command or statement (`git grep`), and correct every document that still repeats it.

## Database schema

`docs/database.md` explains the tables to someone who has not read the code. A pull request with a migration that changes what the tables mean is not ready without it.

- **Each table:** what one row stands for, how it relates to other tables, and what happens to it when the row it belongs to is deleted.
- **Columns:** only what the name and type do not say: the unit, what an empty value means, who may see it, why a constraint exists. The full list of columns is in the models.
- **Diagram:** every table and every foreign key, no columns.
- **A migration that changes no meaning,** such as a new index, changes nothing here. Say so in the pull request.

## Decision records

A decision is hard to reverse if changing it later would touch stored data, many files or the way people work. A choice inside one file is not. The maintainer makes the decision; the record writes down what was decided.

- One file for each topic: `docs/decisions/<topic>.md`, in kebab-case, without a number. [`core-and-modules.md`](../../../docs/decisions/core-and-modules.md) is the example.
- **Contents:** status with the date, context, decision, reasons, rejected options with why, cost, and what is not decided yet.
- When a decision changes, update the record: new status and date, and the previous choice under the rejected options with the reason for leaving it. Two records never contradict each other.
- A question that is still open is written as open, with a link to its issue. Never fill it with a guess.

## Changelog

`CHANGELOG.md` in the root is for people who use the values, not a list of pull requests. It does not exist yet, because nothing is calculated yet. The first pull request that changes values someone may already have used creates it.

An entry says what changed, why, from which date or version, which stored results are affected and what to do with them. The newest entry comes first. An error in published values is named as an error.

## How to write

- **English,** as everything in the repository.
- **Lead with the answer.** Short sentences, everyday words, concrete values with units.
- **One place for each fact.** Other documents link to it, so that they cannot drift apart. `README.md` is for running the project, `CONTRIBUTING.md` for the path of a task, `docs` for how and why it is built, `CLAUDE.md` and the skills for the rules.
- **Describe what exists.** Mark a plan as a plan, with a link to its issue. No history of how the text came about.
- **State known problems plainly.** Do not soften them or leave them out.
- **Do not document what the code or a linter already makes obvious.**
- **Numbers only from real runs,** with the environment when a measurement depends on it.
- **Only invented samples and values, labelled as invented.** The repository is public, see `CLAUDE.md`. This includes diagrams and screenshots.

## Before the pull request

- [ ] Every row of the table that fits the change is done.
- [ ] Commands that you added or changed were run as written, except those that delete data. Links open.
- [ ] `pnpm lint` passes. It also checks the formatting of Markdown, except in `.claude/skills`.
