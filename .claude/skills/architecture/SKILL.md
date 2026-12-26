---
name: architecture
description: Where code belongs in Sample Hub and which rules its data model must keep. Use when adding or moving a table, API route, screen, file reader, analysis module, package or dependency, when deciding between `apps/api`, `apps/web` and `packages`, or when working with samples, pieces, shared synthesis, steps, attempts, statuses, files or results.
---

# Sample Hub architecture

One application with a small core. The core owns samples, pieces, steps, files, access rights and results. Analysis tools (SeeBand, XRD, Thermal) are modules: versioned packages connected when the application is built. `docs/decisions/core-and-modules.md` holds this decision, its reasons and what is still open, `docs/architecture.md` the stack.

## What exists today

The base, with series that have routes but no screen yet, steps that a series gets only when it is created, and samples, syntheses, pieces, attempts, files and measurements that have only tables: an API with `/api/ready` (`domains/health`), signing in and out at `/api/session` (`domains/sign_in`), signing up at `/api/sign-ups` (`domains/sign_up`), signing in with Google at `/api/external-sign-in` (`domains/external_sign_in`), replacing a forgotten password at `/api/password-resets` (`domains/password_reset`), the workspaces of a person at `/api/workspaces` (`domains/workspaces`), invitations into them (`domains/invitations`), the quantities with their units at `/api/quantities` (`domains/quantities`), series with their parameters and steps at `/api/workspaces/{workspace_id}/series` (`domains/series`) and the step types to choose from and the step templates, which can also be changed, at `/step-types` and `/step-templates` of a workspace (`domains/steps`), a web app with navigation and routes (`apps/web/src/app`), of whose screens only signing in, signing up, the steps after Google, replacing a forgotten password and answering an invitation (`pages/sign-in`, `pages/sign-up`, `pages/external-sign-in`, `pages/password-reset`, `pages/invitation`, inside `AuthLayout` of `widgets/auth-layout`) and the members of a workspace with its invitations (`pages/members`) exist, with the basic components (`shared/ui`) and the API client with its generated types (`shared/api`), and no packages. PostgreSQL and the file store run in Docker Compose. The database has the tables for accounts, their passwords, their accounts at other services and their sessions (`shared/db/accounts.py`). `shared/auth` creates accounts (`create_account()`, the only way to do it), says how one signs in (`find_sign_in_ways()`: it can have no password), checks passwords, keeps sessions, limits attempts with one address (`count_attempt()`), remembers the browsers that have signed in to an account (`known_browsers.py`) and holds the codes sent by email (`codes.py`). `shared/db/samples.py` has the tables for series, the roles in them (`SeriesMember`), their parameters, syntheses, samples with their parameter values, and tags, and `shared/db/pieces.py` the one for pieces. `shared/db/steps.py` has the tables for step types, the steps of a series with their requirements, and the steps that a sample skips, `shared/db/step_templates.py` the ones for step templates, which every workspace has of its own (a trigger copies the ready ones into a new workspace, `describe_copied_templates()` in `shared/step_templates.py` names them in its event, and a query for them starts with `select_step_templates()` in `shared/access/step_templates.py`), and `shared/db/attempts.py` the one for attempts. A service that adds a step to a series filters the types with `is_usable_in()` (`shared/access/step_types.py`). When a piece moves to another sample, the database moves its attempts along. `find_cell_statuses()` in `shared/progress/cells.py` works out the status of each step of the samples that a query selects; it does not check access, so that query filters with `open_series_ids()`. `shared/db/files.py` has the tables for original files, measurements and the links between them; nothing puts a file into the store yet. `shared/db/quantities.py` has the tables for quantities and units. `find_unit()` in `shared/quantities.py` gives the unit of a quantity by its symbol and refuses one that does not fit; `to_si()` and `from_si()` convert. A trigger fills `value_si` of a parameter value, so never set it. `check_formula()` in `shared/formula.py` refuses a chemical formula that it cannot read. The event log is there too (`shared/db/events.py`), and `record_event()` in `shared/events.py` writes to it; so far signing up, a new password, linking a Google account, invitations and changes of workspaces, their members and series use it. The lifespan in `app/main.py` opens the database engine and the file store: `shared/db/engine.py` holds the engine, and `shared/files/store.py` is the only code that talks to the file store. A setting is a field in `app/settings.py`, and its local value goes to `compose.yaml` and `apps/api/local.env`. A real secret goes only to `.env`, which git ignores, and its empty name to `.env.example`. What an email says is an `Email` of paragraphs, a `Code` and a `Button` (`shared/email/content.py`), which writes both the text and the HTML. An email of signing up or with a code goes through `Mailer.send_soon()` (`shared/email/mailer.py`), after the commit, and is not repeated. Any other email, and all work that must not get lost, is a stored job: a task in `domains/<domain>/worker.py`, added with `queue_job()` (`shared/jobs.py`) before the commit and run by `app/worker.py`, which lists it in `TASKS`. Its arguments are only ids, and it may run twice. A setting that only the API needs still has to be set for the worker. Anyone can sign up, and the account is created when the code from the email is entered, or by the first sign-in with Google. Only joining a workspace of someone else needs an invitation. The account gets its personal workspace (`shared/db/workspaces.py`) in the same transaction; anyone can create shared ones, whose members have a role each (`WorkspaceMember`). An invitation (`Invitation`) belongs to an email address, and only an account with it can accept. `can_manage` of a workspace tells the web app whether to show the buttons for members; never work it out from the role there. There is no module yet. `scripts/add-local-account.sql` adds an invented account to a local database, and `app/add_invented_series.py` two invented series in which every state of a step occurs.

A route that signs a person in takes `browser: Browser` and `cookies: SetSignInCookies` (`shared/http/sign_in.py`), passes the first to `replace_session()` and sets both cookies with the second. A route that needs a signed-in person takes `account: SignedInAccount` (`shared/http/sign_in.py`), which answers 401 with `not_signed_in` to everyone else. A route that uses the database takes `session: DatabaseSession` (`shared/http/session.py`). A route about one workspace has `{workspace_id}` in its path and takes `access: OpenWorkspace` if it only reads, or `access: ManagedWorkspace` if it changes the workspace itself or its members (`shared/http/workspace.py`). They answer 404 to everyone who may not open it and 403 if the role does not allow the action. A route that changes data in a workspace, but not in a series, takes `access: EditableWorkspace`. `access` holds the workspace and the role. What a role may do is only in `ALLOWED_ACTIONS` (`shared/access/roles.py`); never compare roles in a route. `tests/test_access.py` fails for a route without the check. A query that reads across workspaces filters with `workspace_id.in_(open_workspace_ids(account.id))` (`shared/access/workspaces.py`). A route about something inside a workspace also filters it by `access.workspace.id`. A route about one series, or about anything in it, has `{series_id}` in its path too and takes `access: OpenSeries`, `EditableSeries` or `ManagedSeries` (`shared/http/series.py`) instead, because a series can be closed or changed only by some; the same test checks it. A query that reads across series filters with `series_id.in_(open_series_ids(account.id))` (`shared/access/series.py`), and a service that changes something in a series checks the right again after locking it, as `lock_series()` in `domains/series/service.py` does.

Every error of the API has the form `ErrorResponse` (`shared/errors.py`), except the 503 of `/api/ready`. A route reports a missing record with `HTTPException(404)` and a refused change with `HTTPException(403)`. An error that needs a code of its own is an `ApiError`, such as `ApiError(409, "edit_conflict", …)`, and a new code goes to `ErrorCode`, from which the web types are generated. It also goes to the enum `ApiErrorCode` of the web app (`shared/api/errors.ts`); `pnpm typecheck` fails until it does.

In the web app, `app/layout` holds the navigation and `app/routes/router.tsx` the routes. An address without its own page shows `pages/not-built`: the task that builds the screen replaces that element in the router. Addresses are in `PATHS` (`shared/config`), and those of the screens inside a workspace in `workspacePaths(workspaceId)`. The route of such a screen stands below `InsideWorkspace` (`app/routes/inside-workspace.tsx`), which shows it only for a workspace that the person can open, and starts it afresh for another one. The screen reads the ID with `useParams()`. `WorkspaceSwitcher` in `app/layout` switches between workspaces and creates new ones. `PageHeading` also names the browser tab, so each page has exactly one. `shared/ui/screen-states.tsx` has the states that every screen uses instead of its own: `LoadingState`, `EmptyState`, `ErrorState`, `NoAccessState`, and `LoadFailedState`, which chooses between them by the error of a query. Every route inside `SignedInOnly` (`app/routes/signed-in-only.tsx`) sends a person without a session to the sign-in screen and back afterwards. The way back is a `ReturnState` (`shared/lib/return-state.ts`) in the history entry, and the pages for signing in, signing up and a new password pass it on to each other. A route for people without an account, such as signing up or an invitation, stands next to the sign-in route, outside of it. A screen that fails while it is drawn is replaced by `pages/unexpected-error`.

A screen loads data with `useQuery(apiQuery(path, { params }))` and changes it with `useMutation({ mutationFn: (body: Body) => apiRequest("patch", path, { params, body }) })`, both from `@shared/api`. Path, parameters, body and answer are typed. Every failure is an `ApiError` with a `code`; never show its `message`. Show `LoadFailedState` if `isLoadingError`, not `isError`, so that a failed refresh does not replace data that is shown. A failed change stays on its screen, with `ChangeFailedAlert` (`shared/ui/change-failed-alert.tsx`) next to the action. A form that needs texts of its own passes them to `FailureAlert`, and `Field` (`shared/ui/field.tsx`) is an input with its label and error; with `type="password"` it has a button that shows the password, and `isSending` hides it again. `EmailCodeForm` asks for the code that confirms an address, `CodeField` is its field, and `NewPasswordFields` a new password typed twice. The key of a query is its path and then its options, so `invalidateQueries({ queryKey: [path] })` reaches it with any parameters. `useQuery(sessionQuery)` says who is signed in. A query that gets `not_signed_in` leads to the sign-in screen by itself, unless a form has unsaved input; a change that gets it stays on its screen, with a link to sign in in a new tab. A form inside `SignedInOnly` calls `useUnsavedInput(isUnsaved)` (`shared/lib/unsaved-input.ts`) with whether it holds something that a person would have to type again. Then the screen stays open under `SignedOutCover` when the session has ended, until the same person has signed in again in another tab. The input stays in the form and is never stored. Do not call it for a form with a password. The form does not load anything again after a change refused with `not_signed_in`: that would cover its message. Do not turn on retries for a change, and do not call `fetch` directly.

Everything below is the agreed target or, where marked _proposed_, a convention to follow until the task that builds it decides otherwise. Check that a file or helper exists before you import it or tell someone to use it. If your task needs one that is missing, look for its issue in the [Roadmap](https://github.com/pdasya/sample-hub/issues/157) before you build it. The pull request that builds a part updates this section and removes its _proposed_ mark.

## Where new code goes

| New thing                                  | Place                                                                                                                                                                        |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API route                                  | `apps/api/src/sample_hub_api/domains/<domain>/router.py`, with its models in `schemas.py` and its logic in `service.py`. A new domain only for a new group of endpoints      |
| Table                                      | `shared/db/` of the API, because several domains read the same tables, with an Alembic migration in `apps/api/migrations` in the same pull request |
| Work after a change that must not get lost | a task in `domains/<domain>/worker.py`, listed in `app/worker.py`                                                                                                              |
| Rule that two domains need                 | `shared/` of the API                                                                                                                                                         |
| Status, readiness or percentage            | `shared/progress/` of the API, and nowhere else. So far it has the status (`cells.py`); readiness and percentages are [#40](https://github.com/pdasya/sample-hub/issues/40) |
| "May this person do this"                  | `shared/access/` of the API, used by every route. It decides who may open a workspace or a series and what each role may do there                                                                                                                |
| Screen                                     | `apps/web/src/pages/<screen>`, with its route in `apps/web/src/app/routes`                                                                                                   |
| Part of a screen                           | `widgets` for a large block, `features` for an action of the user, `entities` for how a sample, piece or step is shown, `shared` for what knows nothing about samples        |
| API types for the web app                  | generated from OpenAPI by `pnpm api:generate`, imported from `@shared/api`, never written by hand                                                                                                                                |
| Step type, step template, quantity or unit | a record in the database, not a list or an enum in code. A quantity, a unit or a step template for every new workspace is added by a migration, and the conversion of a unit to `tests/shared/test_quantities.py`                                                                                                                      |
| Instrument file reader                     | the package of the module that understands that measurement, `packages/<module>`. See "File readers"                                                                         |
| Formula, fit or phase analysis             | `packages/<module>`. Band fits and table parsing come from `seeband_core` of seeband-web and are not rewritten here                                                          |
| Analysis module                            | its own folder `packages/<module>`: a Python package, and an npm package if it has a panel. A Python package is also added to the uv workspace, see `packages/README.md`     |
| Import of a tracking table (CSV, Excel)    | a domain of the API. It describes samples and statuses, not a measurement, so it is not a module                                                                             |

## Imports

`pnpm lint` (Steiger and ESLint) and `pnpm check:py` (import-linter, contracts in the root `pyproject.toml`) check these rules. The linters recognise a module by its package name, see `packages/README.md`. If one of them fails, move the code or raise it; do not add an exception.

- **API:** `app → domains → shared`, only downward. A domain never imports another domain: what both need goes to `shared`. A `worker.py`, which runs in a separate process, imports neither FastAPI nor a router.
- **Web app:** Feature-Sliced Design, `app → pages → widgets → features → entities → shared`, only downward. Another slice is imported only through its `index.ts`.
- **Core and modules:** `domains`, `shared` and every web layer below `app` never import a module. Only the `app` layer of the API and of the web app imports them. It passes them down through an interface defined in `shared`: a plain list fixed at build time, not a registry that finds modules by itself.
- **Modules never import or call each other.** Thermal reads the electronic thermal conductivity and the density as results stored by the core, not from the SeeBand or XRD package.
- **A module does not know the application:** no FastAPI, no database session, no file store, no access rights. It receives data with units and returns data with units.

## Where the FastAPI skill does not apply

The `fastapi` skill comes with the package and does not know this project. Here:

- **The app is built by `create_app()`**, not by a module-level `app`. `pnpm dev:api` starts that factory, so do not switch to `fastapi dev` or an entrypoint in `pyproject.toml`.
- **A model that the API returns extends `ResponseModel`** (`shared/schemas.py`), also when it is nested in another. Otherwise a field with a default is optional in the web types. Request models extend `BaseModel`. A route never uses `response_model_exclude_none`, `_unset` or `_defaults`: they leave out fields that the web types promise.
- **The name of a route function names the operation** in OpenAPI and in the web types, so it is unique in the whole API: `list_series`, not `list_all`.
- **Tables use SQLAlchemy and Alembic**, not SQLModel. Tables and the Pydantic schemas of the API stay separate.
- **Types are checked by mypy**, not by ty.
- **Hosting is not chosen.** Do not deploy to FastAPI Cloud or set up telemetry exporters.
- **`fastapi[standard]` and Asyncer are not installed, and HTTPX2 only for the tests.** Adding one to the application is a decision about the stack, see `docs/architecture.md`.

## Data model

- **A series** has any number of equal parameters, none of them the main one, and its own step plan: which steps, which are optional, what each step is done on, and what must be done before it. The order of columns says nothing about dependencies.
- **A sample** is one combination of the parameters of its series and one row of the matrix. It always belongs to a series.
- **A synthesis** can be shared by several samples, for example when parts of one batch are annealed at different temperatures.
- **A piece** is a crystal, powder, pellet, bar or disc with its own record, dimensions and progress. It belongs to one sample at a time, and keeps its history if it moves to another. A bar or disc knows the pellet it was cut from.
- **An attempt** is one execution of a step.
- **A file, a measurement and a result are three entities.** One file can belong to several measurements, and a measurement can exist before its file. A result is what a module calculated.

Never write `if step == "xrd"` in the core. If the behaviour of a step depends on its kind, that is a property of the step type: preparation or measurement, what counts as its result, what it is done on.

### Attempts

- Repeating a step adds an attempt. The earlier attempt stays with its files, and nothing overwrites it.
- If the step is done on a piece, the attempt names the piece. If it is done on the whole synthesis, the attempt names the synthesis and no sample.
- At most one attempt of a sample's step is the main one, also across pieces. Plots and modules read that one. An attempt marked Redo cannot be the main one.
- What a repeat does depends on the step:

| Repeated                                                    | Effect                                                                                                                                                    |
| ----------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Measurement                                                 | new attempt in the same step                                                                                                                              |
| Annealing                                                   | new attempt in the same sample. Later measurements of the annealed crystals go to history and are open again; other crystals keep theirs                  |
| Annealing at another temperature that is a series parameter | the crystal moves to the sample with that temperature                                                                                                     |
| Sintering (SPS) with the same parameters                    | new pellet in the same sample. The old pellet, its pieces and their data go to history, and those steps are open again; measurements on powder stay valid |
| Synthesis                                                   | new sample linked to the old one, which is marked as dropped. For a shared synthesis, a person chooses which samples are replaced                         |

History can be opened but does not count in statuses or percentages. Not decided yet: which attempt becomes the main one when the main one goes to history. Ask the maintainer instead of choosing silently.

### Shared synthesis

Weighing, synthesis and measurements on powder belong to the synthesis and are recorded there once: `done_on` of such a step is `synthesis`, also for powder. Every linked sample reads their status and files through the link. Never copy them to the samples, or they drift apart. Such a step takes one line in a queue, but is a cell of every linked sample and counts in the percentage of each.

### Status

One place on the server turns attempts into the status of a cell. The matrix, grid, queues, home page, sample page and export all take it from there. The web app shows the status it receives and never works it out, and no table holds a second copy that is edited by hand.

- **Cell:** Done if the result is confirmed on at least one piece of the right type. Otherwise the first of these that any piece has: Redo, In progress, To do. Attempts in history are ignored. A confirmed result outside history counts also when another attempt was added after it, so an extra measurement does not undo Done. A result that is no longer valid goes to history: whoever starts a repeated preparation step also moves its earlier attempt on that piece there, or the cell would stay Done. Without one, the latest attempt on each piece decides: once a repeat has begun, the Redo before it no longer counts. A step done on the whole sample or on the shared synthesis has no pieces, and its own attempts decide. Skipped means that this sample does not need the step, whatever its attempts. Built: `find_cell_statuses()` in `shared/progress/cells.py`.
- **Done is confirmed by a person.** An upload only suggests it. The person who did the step confirms, or the owner of the series for them. A measurement needs a file, a number such as density needs its value and unit, and weighing needs the masses. Synthesis, annealing, sintering and cutting need no file. The same check serves one cell and a bulk action. Only the import of a tracking table differs: old preparation steps come in as Done, and a weighing without masses gets a mark.
- **Ready and waiting** are calculated from the step plan and cannot be set. A step is ready when every step required before it is Done or Skipped. A measurement imported from a tracking table without its file stays In progress, but does not hold up later steps.
- **Percentage:** Done steps divided by required steps. Skipped, optional and hidden steps and dropped samples do not count. A sample set aside leaves the queues but still counts.
- **A hidden step** keeps its attempts and does not hold up later steps.

## Storage

Sample Hub stores measurements, unlike seeband-web. The rules on access, events, original files and units are in `CLAUDE.md`. Where they are built:

- **Every service that changes data** saves the change and its event in one transaction, with `record_event()` from `shared/events.py`. A bulk action is one event with a list of samples.
- **File content goes to the file store,** behind the S3 interface, with its checksum in the database. Only the API's storage code talks to the store. A download goes through the same access check as the series.
- **Values are stored in SI,** next to what a person typed, and converted for display in `shared/quantities.py`. The original file keeps the source units, and the conversion is recorded.
- **A result is added, never overwritten.** It keeps the module's version, its parameters and links to its inputs, so that an outdated one can be recognised.
- **Logs hold no measurements, passwords or request bodies.**

## Modules

A module declares which data it accepts, calculates, and returns a result. The core loads the inputs, checks access, runs the module and stores the result.

- A long calculation runs in a separate process that can be stopped. `async` does not make it parallel.
- A separate service is an exception, for heavy or conflicting dependencies.
- Do not build a module registry, an SDK or loading at run time. The contract will be derived from two real modules, SeeBand and Thermal.

### File readers

A reader takes the content of a file and returns a table with units. It stores nothing and never changes the file.

An XRD reader, for example:

1. The code that reads the format goes to `packages/xrd`, one module per format, with tests on invented files. The core knows nothing about diffraction.
2. The `app` layer of the API adds it to the list of readers that it passes to the core. No domain imports it.
3. The core has already stored the original file, passes its content to the reader, and stores the returned table separately from the file.
4. If the reader does not recognise the file or fails, the file stays stored and is marked as having no plot.
5. The plot of the pattern is a panel of the same module and gets its data from the API.

If a task seems to need breaking one of these rules, stop and raise it instead of working around it.
