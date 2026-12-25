# Third-party skills

| Skill                         | Source                                                                                                                                                                                                                                                                                        | Commit                                                                                    | License                                                                  | How it got here                                    |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ | -------------------------------------------------- |
| `shadcn`                      | [shadcn-ui/ui](https://github.com/shadcn-ui/ui/tree/4233ed1caded8c38f4bc14b14afe1f93ebcaf966/skills/shadcn)                                                                                                                                                                                   | `4233ed1caded8c38f4bc14b14afe1f93ebcaf966`                                                | MIT, in [`shadcn/LICENSE.md`](shadcn/LICENSE.md)                         | copied, changed as below                           |
| `vercel-composition-patterns` | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills/tree/18e8440f8e9eebe072fe1617bf19af957e942a97/skills/composition-patterns)                                                                                                                                             | `18e8440f8e9eebe072fe1617bf19af957e942a97`                                                | MIT, declared in `SKILL.md`; the upstream repository has no license file | copied, unmodified                                 |
| `vercel-react-best-practices` | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills/tree/18e8440f8e9eebe072fe1617bf19af957e942a97/skills/react-best-practices)                                                                                                                                             | `18e8440f8e9eebe072fe1617bf19af957e942a97`                                                | MIT, declared in `SKILL.md`; the upstream repository has no license file | copied, changed as below                           |
| `feature-sliced-design`       | [feature-sliced/skills](https://github.com/feature-sliced/skills/tree/0707f9e409bffaec0a1e8ae7ed7e629b03b981c0/feature-sliced-design)                                                                                                                                                         | `0707f9e409bffaec0a1e8ae7ed7e629b03b981c0`                                                | MIT, declared in the upstream `README.md`; there is no license file      | copied, changed as below                           |
| `database`                    | [17tayyy/fastapi-production-rules](https://github.com/17tayyy/fastapi-production-rules/tree/f1944c3fa910ceb51cb5c6ef0a51bcb6297c5ee1/references) and [brynary/postgres-style-guide](https://github.com/brynary/postgres-style-guide/tree/c68ea72782454789dbd8a9a2b374aa9101da64ed/guidelines) | `f1944c3fa910ceb51cb5c6ef0a51bcb6297c5ee1` and `c68ea72782454789dbd8a9a2b374aa9101da64ed` | MIT, both in [`database/LICENSE.md`](database/LICENSE.md)                | written for this project from both guides          |
| `testing`                     | [17tayyy/fastapi-production-rules](https://github.com/17tayyy/fastapi-production-rules/blob/f1944c3fa910ceb51cb5c6ef0a51bcb6297c5ee1/references/testing.md)                                                                                                                                   | `f1944c3fa910ceb51cb5c6ef0a51bcb6297c5ee1`                                                | MIT, in [`testing/LICENSE.md`](testing/LICENSE.md)                       | written for this project from the guide            |
| `fastapi`                     | bundled in the installed [`fastapi`](https://github.com/fastapi/fastapi) package                                                                                                                                                                                                              | follows `uv.lock`                                                                         | MIT, the license of the package                                          | linked by `scripts/setup-claude.sh`, not committed |

`shadcn` and `scripts/setup-claude.sh` came through [seeband-web](https://github.com/pdasya/seeband-web/tree/1f385280f5019c5f4255f834940ed04c3421882c), commit `1f385280f5019c5f4255f834940ed04c3421882c`, MIT.

## Changes to `shadcn`

- `shadcn@latest` is pinned to `4.23.0` in every file, because the skill runs a command each time it loads. This is the version of seeband-web, where the first components come from.
- That command uses `pnpm dlx`, points at `apps/web`, and does not stop the skill from loading when it fails.
- `allowed-tools` holds only commands that read.
- The "Sample Hub rules" section is added.

## Changes to `vercel-react-best-practices`

- 23 of the 70 rules are removed: Next.js and server rendering (`server-*`, `async-api-routes`, `async-suspense-boundaries`, `bundle-dynamic-imports`, `bundle-defer-third-party`, `rendering-hydration-*`, `rendering-script-defer-async`), SWR (`client-swr-dedup`, `client-event-listeners`), fetching without TanStack Query (`rendering-usetransition-loading`), imports past `index.ts` (`bundle-barrel-imports`), caches that outlive a sign-out (`js-cache-function-results`), and rounding of SVG coordinates, which would move the points of a plot (`rendering-svg-precision`).
- `REFERENCE.md`, `README.md`, `metadata.json` and the templates are removed: they repeat the rules or serve their build.
- The "Sample Hub rules" section is added, and the description names this project. The remaining rule files are unmodified.

## Changes to `feature-sliced-design`

- Removed, because `architecture` decides otherwise: the advice against `widgets`, starting without `entities`, imports between two slices of one layer (strategy D). `@x` needs the maintainer's agreement.
- Removed, because it does not apply: Next.js, Nuxt, Astro, Vue, Redux, migration of an existing project, token storage, the hand-written API client and DTOs, installing Steiger. This drops `migration-guide.md`, `framework-integration.md` and `growth-walkthrough.md`. `auth-and-api.md` is cut down to `api-requests.md`, `state-management.md` to `tanstack-query.md`.
- File names in the examples are kebab-case, and imports use the alias of each layer, `@shared/ui` instead of `@/shared/ui`.
- The "Sample Hub rules" section is added, and the description names this project.

## What `database` and `testing` leave out

ArdiQ and Redis, ty, `organization_id` on every table, the `app/` layout and response wrappers of the first guide; events and `updated_at` by triggers and `numeric` for measurements of the second. Where the two differ, names of constraints and `text` follow the second.

## TanStack Table

Its skills come inside the npm packages `@tanstack/react-table` and `@tanstack/table-core`, in the folder `skills`. The pull request that installs the package links the ones it needs in `scripts/setup-claude.sh`, like `fastapi`, and adds them to this table, to `.gitignore` and to `CLAUDE.md`. The skills for the migration from version 8 are not needed.

To update a copied skill, read the upstream diff first, copy the new files, reapply the changes above and update the commit here.
