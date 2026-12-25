# Third-party skills

| Skill                         | Source                                                                                                                                            | Commit                                     | License                                                                  | Copied or linked                                   |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------ | ------------------------------------------------------------------------ | -------------------------------------------------- |
| `shadcn`                      | [shadcn-ui/ui](https://github.com/shadcn-ui/ui/tree/4233ed1caded8c38f4bc14b14afe1f93ebcaf966/skills/shadcn)                                       | `4233ed1caded8c38f4bc14b14afe1f93ebcaf966` | MIT, in [`shadcn/LICENSE.md`](shadcn/LICENSE.md)                         | copied, changed as below                           |
| `vercel-composition-patterns` | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills/tree/18e8440f8e9eebe072fe1617bf19af957e942a97/skills/composition-patterns) | `18e8440f8e9eebe072fe1617bf19af957e942a97` | MIT, declared in `SKILL.md`; the upstream repository has no license file | copied, unmodified                                 |
| `fastapi`                     | bundled in the installed [`fastapi`](https://github.com/fastapi/fastapi) package                                                                  | follows `uv.lock`                          | MIT, the license of the package                                          | linked by `scripts/setup-claude.sh`, not committed |

`shadcn` and `scripts/setup-claude.sh` came through [seeband-web](https://github.com/pdasya/seeband-web/tree/1f385280f5019c5f4255f834940ed04c3421882c), commit `1f385280f5019c5f4255f834940ed04c3421882c`, MIT.

## Changes to `shadcn`

- `shadcn@latest` is pinned to `4.23.0` in every file, because the skill runs a command each time it loads. This is the version of seeband-web, where the first components come from.
- That command uses `pnpm dlx` and points at `apps/web`.
- `allowed-tools` holds only commands that read.
- The "Sample Hub rules" section is added.

To update a copied skill, read the upstream diff first, copy the new files, reapply the changes above and update the commit here.
