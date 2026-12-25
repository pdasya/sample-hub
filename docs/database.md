# Database

What the tables mean and how they belong together. The columns with their types are in the models in [`shared/db`](../apps/api/src/sample_hub_api/shared/db), and the rules for writing tables are in the [database skill](../.claude/skills/database/SKILL.md).

So far there are only the tables for accounts. The tables for series, samples, pieces, attempts, files and events come with their own tasks, see the [Roadmap](https://github.com/pdasya/sample-hub/issues/157).

## Accounts

```mermaid
erDiagram
    accounts ||--o| account_passwords : "signs in with"
    accounts ||--o{ account_sessions : "is signed in through"
```

Nothing creates or checks accounts and sessions yet: sign-in comes with [#26](https://github.com/pdasya/sample-hub/issues/26). The reasons for this structure are in ["Accounts and sign-in"](architecture.md#accounts-and-sign-in).

### `accounts`

One row is one person.

- `email` is kept as typed. Two addresses that differ only in upper and lower case count as the same.

### `account_passwords`

The password of an account, at most one. An account that signs in another way has no row here. Deleted together with the account.

- `password_hash` is an Argon2id hash. A text that does not start with `$argon2id$` is refused.

### `account_sessions`

One row is one signed-in browser. A session ends when its row is deleted or when it expires. Deleting the account deletes all its sessions.

- `token_hash` is the SHA-256 hash of the token that the browser gets. The token itself is not stored.
- `expires_at` is the moment from which the session is no longer valid.
