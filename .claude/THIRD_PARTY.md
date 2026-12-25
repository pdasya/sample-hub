# Third-party agents

| Agents                                                                                                               | Source                                                                                               | Commit                                     | License                                                    |
| -------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------ | ---------------------------------------------------------- |
| `code-reviewer`, `python-reviewer`, `fastapi-reviewer`, `typescript-reviewer`, `react-reviewer`, `security-reviewer` | [affaan-m/ECC](https://github.com/affaan-m/ECC/tree/b38be6a7f6350964d59328b52f0624e1d1d552d1/agents) | `b38be6a7f6350964d59328b52f0624e1d1d552d1` | MIT, in [`agents/ECC-LICENSE.txt`](agents/ECC-LICENSE.txt) |

They came through [seeband-web](https://github.com/pdasya/seeband-web/tree/1f385280f5019c5f4255f834940ed04c3421882c/.claude/agents), commit `1f385280f5019c5f4255f834940ed04c3421882c`, MIT, and are adapted rather than copied:

- "Sample Hub rules" and "Findings" are the same in all files of `agents`, also in `data-reviewer`, which is written for this project. Change them in all files together.
- The checklists are shorter and hold the rules of this project. Parts about Next.js, Node.js servers, Django and Flask are removed.
- A missing access check is an error for `security-reviewer`. In seeband-web, which has no accounts, it is not.

To update an agent, read the changes upstream since the commit above, carry over what is useful by hand, and update the commit here.
