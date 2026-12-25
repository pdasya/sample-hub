# Architecture and stack

Status: architecture and stack accepted on 2026-12-25.

## Core and modules

Sample Hub is one application with a small core. Analysis tools such as SeeBand, Thermal and XRD are packages connected when the application is built. The [decision record](decisions/core-and-modules.md) says what belongs to the core and what to a module, how modules exchange results, and why.

## What the first version must contain

- A file, a measurement and a result are separate entities.
- Original files never change, and each has a checksum.
- Step types and quantities with their units are data in the database, not code.
- A linter checks the import boundaries between the core and modules.

## Stack

| Part                        | Choice                                                                     |
| --------------------------- | -------------------------------------------------------------------------- |
| Interface                   | React, TypeScript, Vite, Tailwind and shadcn, as in seeband-web            |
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
