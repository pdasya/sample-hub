---
name: testing
description: How Sample Hub tests the API, the database and the analysis packages with pytest on a real PostgreSQL, and the web app with Vitest. Use when writing or changing tests, fixtures or factories, when a new route, service, constraint, migration, file reader or component needs tests, or when a test is flaky or passes on its own and fails in the suite.
---

# Testing

Adapted from an open guide, see `../THIRD_PARTY.md`. The API is tested with `uv run pytest`, and `pnpm check:py` runs it together with the linter and mypy, which checks the tests too. The fixtures are in `apps/api/tests/conftest.py`. The factories are in `apps/api/tests/factories.py`. The names in the examples of the reference are invented. The web app has its own section [below](#web-app).

Fixtures, factories and full examples: [references/api-tests.md](references/api-tests.md).

## Principles

- **PostgreSQL of the version in production, never SQLite** and never a mocked session. Constraints, locks and types are part of what is tested.
- **The schema comes from the migrations,** not from `create_all()`. So the tests also see the constraints, grants and reference rows that only a migration creates.
- **Each test gets a clean database** through a transaction that is rolled back. It does not depend on the order or on data of another test.
- **Through HTTP by default:** route, validation, access, response and saved data in one test. A rule with many branches, such as the status of a cell, is tested by calling its function directly.
- **A test checks behaviour,** not which internal function was called. Mock only what is outside: email, the network, the clock.
- **A failing test is not weakened to pass.** Find out whether the code or the expectation is wrong. If the expectation was wrong, say so in the pull request.

## Every route

- [ ] It works: status code, response, saved rows.
- [ ] Not signed in: 401.
- [ ] A series that the person cannot see: 404, the same answer as for one that does not exist. Reading routes too.
- [ ] Visible, but without the right to change it: 403, and nothing has changed.
- [ ] Wrong input and unknown fields: 422.
- [ ] A name that is taken or an outdated version: 409.

One test goes through all routes of the application and fails on a route without an access check, so a new route cannot be forgotten.

## Every change of data

- [ ] One event with who, what, the old value and the new one.
- [ ] If the change fails, there is no event, and the other way round.
- [ ] A bulk action is one event with the list of samples.

## Rules of Sample Hub that need a test where they are touched

- **Attempts:** a repeat adds one, and the earlier attempt with its files is unchanged. At most one main attempt.
- **Shared synthesis:** its status is visible on every linked sample and stored once.
- **Status:** each row of the rules in `architecture` is a case of a parametrised test: several pieces, history, skipped, hidden step.
- **Units:** the conversion there and back returns the start value, and a unit of another quantity is refused. Check one value against a number worked out by hand, because a wrong factor survives the round trip.
- **Original file:** the downloaded bytes equal the uploaded ones, also after a correction.
- **Lists:** the number of SQL statements is the same for 2 samples and for 20.
- **File reader:** a valid file, a truncated one, a wrong encoding, a decimal comma, missing columns. It refuses what it does not recognise and returns no partial table.

## Web app

`pnpm test` runs Vitest with Testing Library in jsdom, as in seeband-web. Do not add other tools on your own.

- **Next to the code:** `screen-states.test.tsx` beside `screen-states.tsx`. Import from `vitest`: there are no globals, so each file with `render` has `afterEach(cleanup)`.
- **Find elements as a person does:** by role and name, not by class or test id. Take the expected text from the strings of the slice, not from a copy.
- **jsdom draws nothing.** Layout, colours, focus rings and overflow are checked in a browser. A browser function it lacks, such as `matchMedia`, is stubbed in the test that needs it.

## Numbers

- Compare with `pytest.approx` and a stated `rel` or `abs`, chosen from the precision of the data. Never `==` for calculated values, never a tolerance raised until the test passes.
- `pytest.approx` uses `abs=1e-12` by default, and it wins for small SI values: 3e-13 equals 4e-13. For such quantities set `abs=0` and `rel`.
- The expected value comes from a formula worked out by hand, a limiting case or a published reference named in a comment. A number copied from the output of the code tests nothing.

## Data in tests

The repository is public. Samples, files and values are invented and say so: `INVENTED-01`, a header line `invented data` in a file. Never cut a piece out of a real instrument file; write a small one in the same format. For a whole series with every state of a step, repeated attempts and dropped samples, call `add_invented_series(session)` from `sample_hub_api.app.add_invented_series`. A new case that several tests need goes there. Addresses end in `@example.com`.

## Flaky tests

- No `sleep`. Pass the time in as a parameter, or wait for a condition with a limit.
- `now()` in PostgreSQL is the start of the transaction. In a test that is one transaction, so every `created_at` is the same. Sort by `id`, or set the time in the factory.
- No random values without a fixed seed.
- Two connections cannot see each other's uncommitted rows, so a test of simultaneous edits needs its own committed data and cleans up after itself. It deletes its own rows, never with `TRUNCATE ... CASCADE`, which also empties tables that the migrations fill, such as `step_types`.

## Names and places

Tests mirror the code: `apps/api/tests/domains/<domain>/test_<module>.py`, for a package `packages/<module>/tests`. Tests of the web app are next to their code. The name says what is expected: `test_viewer_cannot_rename_sample`, not `test_rename_2`.
