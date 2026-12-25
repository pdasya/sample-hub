# Codex instructions

Read `CLAUDE.md` first: its rules apply to every coding agent, and this file does not repeat them. It adds only what differs in Codex.

## Skills

`.agents/skills` is a link to `.claude/skills`, so Codex and Claude Code read the same files. Edit them only in `.claude/skills`. `CLAUDE.md` says when to load which one.

- `fastapi` appears after `sh scripts/setup-claude.sh`.
- Some lines work only in Claude Code. Where `shadcn` has a command between `` !` `` and `` ` ``, run it yourself from the root of the repository, with `.claude/skills/shadcn` in place of `${CLAUDE_SKILL_DIR}`.

## Roles

Codex roles are in `.codex/agents`. `.codex/config.toml` sets their model and effort, and separately those of the main chat, which starts with low effort unless you choose another. The agents in `.claude/agents` are for Claude Code; `reviewer` reads them as checklists.

- `explorer`: finds the code, callers and tests for a question. Reads only.
- `worker`: implements a bounded change in the files it was given.
- `docs_worker`: updates documentation from verified facts.
- `reviewer`: reviews a change. Reads only. Run it when the user asks for a review.
- `validator`: runs the agreed checks once and reports the failures.

You may start `explorer`, `worker`, `docs_worker` and `validator` without asking when that saves work. Do a small, clear task yourself.

- Hand over the task, the checkout, the files the role owns, the acceptance criteria and what is already known, not the whole conversation.
- Only one agent writes to a file at a time.
- Scope, integration, commits, pull requests and the final answer stay with you.
- "Reads only" is an instruction, not a sandbox: roles have the permissions of the session.
- If a role is unavailable, say so instead of replacing it with a more expensive model.

A role that is added or removed here is also changed in the list above.
