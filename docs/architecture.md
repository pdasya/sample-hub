# Architecture and stack

Status: architecture and stack accepted on 2026-12-25.

## Decision

Sample Hub is one application with a small core. Analysis tools such as SeeBand, Thermal and XRD are modules: versioned Python and npm packages, connected when the application is built.

### Core

The core owns samples, pieces, steps, files, access rights and results. It knows nothing about band models or diffraction.

### Modules

A module declares which data it accepts, calculates, and returns a result. It may also bring its own panel for the interface.

- **Modules never call or import each other.** They exchange results through the core. For example, Thermal needs the electronic thermal conductivity from SeeBand and the density from XRD, and reads both as stored results.
- **The core does not import modules.** The application's entry point connects them.
- **Long calculations run in a separate process**, so that they do not block the API.
- **A separate service is an exception**, for a module with heavy or conflicting dependencies.

### Alternatives considered

| Option                     | Why not now                                                                                                      |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Plugins loaded at run time | Useful when other groups write and install modules. Needs a stable public API and isolation of third-party code. |
| A service for each module  | Adds network calls, API versions and deployments that one group does not need.                                   |

The cost of the decision: adding or updating a module needs a new build and deployment.

## What the first version must contain

- A file, a measurement and a result are separate entities.
- Original files never change, and each has a checksum.
- Step types and quantities with their units are data in the database, not code.
- A linter checks the import boundaries between the core and modules.

When the first module arrives, each result also stores the module's version, its parameters and links to its inputs. An outdated result can then be recognised.

Not now: a module registry, an SDK, microservices. The module contract will be derived from two real modules, SeeBand and Thermal.

## Stack

| Part                        | Choice                                                                     |
| --------------------------- | -------------------------------------------------------------------------- |
| Interface                   | React, TypeScript, Vite, Tailwind and shadcn, as in seeband-web            |
| Navigation in the web app   | React Router, with the routes listed in code                               |
| Matrix of samples and steps | TanStack Table                                                             |
| API                         | Python and FastAPI                                                         |
| API types                   | TypeScript types generated from the API's OpenAPI description              |
| Database                    | PostgreSQL 18, with SQLAlchemy and Alembic                                 |
| Files                       | Behind an S3-compatible interface, so that the host can change             |
| Job queue                   | Procrastinate, which keeps it in PostgreSQL, once a stored queue is needed |
| Sign-in                     | Email and password, by invitation. University sign-in can be added later   |
| Repository                  | Public, separate from seeband-web                                          |
| Hosting                     | Cloud, provider not chosen. Docker Compose on a local machine until then   |

No real data is uploaded until the university's rules on keeping it in the cloud are known.

### Database access

Decided on 2026-12-25: the API uses SQLAlchemy asynchronously (`AsyncSession`), with the `psycopg` 3 driver.

- **Why:** one request can wait for the database and the file store at the same time. Related rows have to be loaded explicitly, so a query for each sample of a series shows up as an error instead of a slow matrix. Changing synchronous code to asynchronous later would touch every service.
- **Cost:** the code is harder to debug, and a blocking call inside `async def` stops all other requests. Parsing and calculations therefore run outside of it. For one group the difference in speed is not noticeable.
- **Driver:** `psycopg` 3 works both ways, and Procrastinate uses it too, so there is one driver.

### Accounts and sign-in

- **The account is separate from the way of signing in.** `accounts` holds the person's name and email address, and `account_passwords` the hash of the password. Another way, such as a university sign-in, is one more table that points at the account, so no account has to be moved or changed.
- **An email address is unique regardless of letter case**, through a unique index on `lower(email)`. It is stored as typed, and only visible ASCII characters are accepted, so that invisible characters or lookalikes from other alphabets cannot make a second address that looks the same.
- **Passwords:** Argon2id from `argon2-cffi`, with 64 MiB of memory (the second recommended option of RFC 9106). The API and the database refuse a value that is not an Argon2id hash.
- **Sessions are rows in PostgreSQL**, not signed tokens, so that signing out or changing a password ends them at once. The browser gets a random token, and the database keeps only its SHA-256. Signing out deletes the row.

### File store

- **Client:** `aiobotocore`, the asynchronous version of the AWS client, for the same reason as the asynchronous database access. It works with any host that offers an S3 interface.
- **On a local machine:** SeaweedFS in one container, under the Apache 2.0 licence. MinIO is no longer an option, because its open edition was archived. The code knows only the S3 interface, so the choice for the server stays open.

## Code shared with seeband-web

[seeband-web](https://github.com/pdasya/seeband-web) is public, so its packages can be installed from git at a fixed commit.

| Part                                    | How Sample Hub gets it                                                                                                                                  |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fits and table parsing, `seeband_core`  | Git dependency                                                                                                                                          |
| Design tokens and header, `@seeband/ui` | Git dependency                                                                                                                                          |
| Buttons, tables, dialogs (shadcn)       | Copied, then maintained here                                                                                                                            |
| Charts, `transport-chart`               | Moved to a package of their own in seeband-web first, when Sample Hub needs plots                                                                       |
| Fit screen                              | Not shared: it depends on the session store of the whole application. At first Sample Hub can export a session file, which SeeBand Web can already open |
