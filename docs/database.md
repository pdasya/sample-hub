# Database

What the tables mean and how they belong together. The columns with their types are in the models in [`shared/db`](../apps/api/src/sample_hub_api/shared/db), and the rules for writing tables are in the [database skill](../.claude/skills/database/SKILL.md).

So far there are only the tables for accounts. The tables for series, samples, pieces, attempts, files and events come with their own tasks, see the [Roadmap](https://github.com/pdasya/sample-hub/issues/157).

## Accounts

```mermaid
erDiagram
    accounts ||--o| account_passwords : "signs in with"
    accounts ||--o{ account_sessions : "is signed in through"
```

### `accounts`

One row is one person. The account does not know how the person signs in: each way of signing in has a table of its own, so a university sign-in can be added as one more table.

- `email` is kept as typed, but is unique without regard to upper and lower case. Only visible ASCII characters are allowed, because two addresses that look the same could otherwise each have an account.

### `account_passwords`

The password of an account, at most one. An account that signs in another way has no row here. Deleted together with the account.

- `password_hash` is an Argon2id hash. The application and the database both refuse any other text, so that a password is never stored as typed.

### `account_sessions`

One row is one signed-in browser. Signing out deletes the row, and deleting the account deletes all its sessions.

- `token_hash` is the SHA-256 hash of the token in the cookie. The token itself is not stored, so a copy of the database lets nobody sign in.
- `expires_at` is the moment from which the session is no longer valid.
