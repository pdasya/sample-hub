# Database

What the tables mean and how they belong together. The columns with their types are in the models in [`shared/db`](../apps/api/src/sample_hub_api/shared/db), and the rules for writing tables are in the [database skill](../.claude/skills/database/SKILL.md).

So far there are only the tables for accounts, workspaces, quantities with their units, series with their samples, syntheses and pieces, and the event log. The tables for steps, attempts and files come with their own tasks, see the [Roadmap](https://github.com/pdasya/sample-hub/issues/157).

The API signs in as the role `sample_hub_api`, which owns no table and gets its rights table by table in the migrations.

## Accounts

```mermaid
erDiagram
    accounts ||--o| account_passwords : "signs in with"
    accounts ||--o{ external_accounts : "signs in with"
    accounts ||--o{ account_sessions : "is signed in through"
    accounts ||--o{ known_browsers : "has signed in before from"
```

`sign_ups`, `external_sign_ins`, `password_resets`, `sign_in_attempts`, `email_attempts` and `password_reset_attempts` are not in the diagram because they refer to no other table. The reasons for this structure are in ["Accounts and sign-in"](architecture.md#accounts-and-sign-in).

### `accounts`

One row is one person. It is created when the address is confirmed: by the code sent to it, or by a service such as Google that runs the mailbox.

- `email` is kept as typed. Two addresses that differ only in upper and lower case count as the same.

### `account_passwords`

The password of an account, at most one. An account that was created with Google has no row here. Deleted together with the account.

- `password_hash` is an Argon2id hash. A text that does not start with `$argon2id$` is refused.

### `external_accounts`

One row is one account at another service that opens an account here. An account can have several, also of one service. Deleted together with the account. A new password deletes them. The API can read, add and delete rows, but not change them.

- `provider` is `google`.
- `subject` is the permanent identifier at the service, unique within it. The address there is not stored, because it can change.

### `account_sessions`

One row is one signed-in browser. A session ends when its row is deleted or when it expires. A new password and deleting the account delete all its sessions. Expired rows are deleted when someone signs in.

- `token_hash` is the SHA-256 hash of the token that the browser gets. The token itself is not stored.
- `expires_at` is the moment from which the session is no longer valid.

### `known_browsers`

One row is one browser that has signed in to one account before, and counts its attempts since then. It gives no access. A browser where several people have signed in has a row for each of their accounts. The next sign-in of the browser to the same account replaces the row, also after signing out in between. If the browser loses the cookie, the row stays until it expires. Only the 10 accounts that signed in last keep their row for one browser. A new password and deleting the account delete all rows of the account. Expired rows are deleted when someone signs in. The API can change only the count.

- `token_hash` is the SHA-256 hash of the token in the cookie of the browser. The token itself is not stored.
- `attempts` stops at the limit, as in `sign_in_attempts`.
- `attempts_reset_at` is the moment from which the count starts anew. It is empty as long as there are no attempts.
- `expires_at` is the moment from which the browser is no longer known.

### `sign_in_attempts`

One row counts the attempts to sign in with one address, whether it has an account or not. Attempts from a browser that is known for the account are counted in `known_browsers` instead. The row is deleted when that address signs in from a browser that was not known, or gets a new password, or when anyone signs in or gets a new password after `resets_at`.

- `email_hash` is the SHA-256 hash of the address in lower case. The address itself is not stored, because it may belong to a stranger.
- `attempts` stops at the limit: refused attempts are not counted.
- `resets_at` is the moment from which the count starts anew. Attempts do not move it.

### `sign_ups`

One row is one person who filled in the sign-up form and has not entered the code yet. The right code deletes the row and creates the account. Rows older than a day whose code has expired are deleted when someone signs up. Several rows can have the same address. An address that already has an account also gets a row, so that the answers do not differ, but its code is never sent.

- `password_hash` is the hash of the password for the future account.
- `code_hash` is the Argon2id hash of the latest code. The code itself is not stored.
- `code_attempts` counts the codes entered since the latest one was sent, the right one included.
- `code_expires_at` is the moment from which the code no longer works. A new one can still be requested.

### `external_sign_ins`

One row is one browser that signs in with another service and is not finished. It is deleted when the person is signed in. Rows older than a day are deleted when someone starts such a sign-in.

- `token_hash` is the SHA-256 hash of the token in the cookie of the browser. The token itself is not stored.
- `is_answered` is set as soon as the service has answered, so that the answer works once.
- `subject`, `name` and `email` are what the service said. They are empty until then, and also if the answer was refused.
- `is_email_confirmed` means that the service runs the mailbox or that the right code was entered. If the row still exists then, the address has an account, and its password is awaited.
- `code_hash`, `code_attempts` and `code_expires_at` are as in `sign_ups`. The hash is empty if no code was needed.

### `password_resets`

One row is one request for a new password whose code has not been entered yet. The right code changes the password and deletes all rows of the address. Rows whose code has expired are deleted when someone asks for a new password. Several rows can have the same address, each with a code of its own. An address without an account, or whose account has no password, gets a row too, so that the answers do not differ, but its code is never sent.

- `email` is kept as typed. The email goes to the address in `accounts`.
- `code_hash`, `code_attempts` and `code_expires_at` are as in `sign_ups`.

### `email_attempts`

One row counts the emails that were requested for one mailbox, whether it has an account or not. It has the same columns as `sign_in_attempts`, and is deleted when someone asks for a code by email, for signing up, a new password or a sign-in with Google, after `resets_at`.

- `email_hash` is the SHA-256 hash of the address in lower case, without dots and without a part after `+` in front of the `@`. Many providers deliver such spellings to one mailbox.

### `password_reset_attempts`

One row counts the codes for a new password that were entered for one address, whether it has an account or not. It has the same columns as `sign_in_attempts`, with the same hash of the address. It is deleted when the right code is entered, or when anyone asks for a new password after `resets_at`.

## Workspaces

```mermaid
erDiagram
    accounts ||--o| workspaces : "has as personal"
    accounts ||--o{ workspace_members : "belongs through"
    workspaces ||--o{ workspace_members : "is shared with"
    workspaces ||--o{ invitations : "is offered through"
    accounts ||--o{ invitations : "sent"
```

The rules behind it are in ["Workspaces"](architecture.md#workspaces).

### `workspaces`

One row is one workspace, personal or shared. The API can read and add rows and change the name with the version, but not whose a workspace is, and it cannot delete one.

- `personal_account_id` is the account whose personal workspace it is, at most one for each account. Empty means a shared workspace. An account with a personal workspace cannot be deleted.
- `name` is set exactly for shared workspaces. Two can have the same name.
- `version` goes up with every change, as in `workspace_members`.

### `workspace_members`

One row is one person in one shared workspace. Removing the person deletes the row, and the event log keeps who it was. An account or a workspace with members cannot be deleted. The API can change only the role of a row, with its version.

- `role` is `owner`, `editor` or `viewer`. What each may do is in ["Workspaces"](architecture.md#workspaces). The database does not check that an owner remains; the API does.
- `version` goes up with every change. A change names the version it was made for, and is refused if there is a newer one.
- A personal workspace has no rows here, not even for its owner. A row for one would open it to nobody.

### `invitations`

One row is one email address that was invited into a shared workspace. Rows stay after the invitation has ended, so that its link can say what happened. The rules are in ["Invitations"](architecture.md#invitations). The API can change only `outcome` and `email_sent_at`, and cannot delete a row. A workspace or an account with invitations cannot be deleted.

- `email` is kept as typed. It can belong to someone without an account.
- `role` is the one that the person gets by accepting.
- `invited_by_id` is the owner who sent it.
- `expires_at` is the moment from which it cannot be accepted any more.
- `email_sent_at` is empty until the mail server has taken the email.
- `outcome` is `accepted`, `declined`, `revoked` or `replaced`. Empty means that nothing of this has happened, also after `expires_at`. At most one row for each address in a workspace has it empty.

## Quantities and units

```mermaid
erDiagram
    quantities ||--o{ units : "is measured in"
```

Both tables are the same for every workspace. Migrations fill them, and the API can only read them, so a new quantity or unit comes with a migration. How values are converted is in ["Quantities and units"](architecture.md#quantities-and-units).

### `quantities`

One row is one physical quantity, such as the Seebeck coefficient. One with units cannot be deleted.

- `code` is what the API and modules call it, such as `seebeck_coefficient`.
- `name` is its English name for people.
- The quantity `number` is for values without a unit, such as a composition x. Its unit is `1`, which screens do not show.

### `units`

One row is one unit of one quantity. The same symbol can belong to several quantities: `nm` is a unit of a length and of a lattice parameter. A unit in use cannot be deleted. Sorting by `id` gives the order for lists.

- `symbol` is unique within the quantity, and the letter case counts. For the prefix micro only the micro sign is accepted, not the Greek letter that looks the same.
- `si_factor` and `si_offset` convert to SI: value in SI = value × `si_factor` + `si_offset`. Only °C has an offset, 273.15. Each quantity has one unit with the factor 1 and no offset, which is the SI unit.
- `is_default` marks the unit that screens show unless a person chose another. Each quantity has one; the database refuses a second, and a test checks that none is missing.

A migration that corrects a factor, an offset or the unit of a parameter must also calculate `value_si` of the parameter values again, with `UPDATE sample_parameter_values SET value = value`.

## Series and samples

```mermaid
erDiagram
    workspaces ||--o{ series : "holds"
    accounts ||--o{ series : "owns"
    series ||--o{ series_parameters : "varies"
    series ||--o{ samples : "consists of"
    series ||--o{ syntheses : "is made in"
    syntheses |o--o{ samples : "is shared by"
    series ||--o{ pieces : "contains"
    samples ||--o{ pieces : "is divided into"
    pieces |o--o{ pieces : "is cut into"
    accounts |o--o{ samples : "is in charge of"
    samples ||--o{ sample_parameter_values : "has"
    series_parameters ||--o{ sample_parameter_values : "is given by"
    units ||--o{ series_parameters : "is the unit of"
    samples ||--o{ sample_tags : "is marked with"
```

The rules for changing a series are in ["Series"](architecture.md#series). No route uses the tables of samples, syntheses and pieces yet. The API cannot delete a series, a synthesis, a sample or a piece; that comes with the trash, see [#87](https://github.com/pdasya/sample-hub/issues/87).

Parameters, values and tags have no `version` of their own. Whoever changes one also raises the `version` of its series or sample in the same transaction, so that two people do not overwrite each other. The database does not check this.

Whoever adds or changes a value locks the series of the sample first, `FOR KEY SHARE` or stronger. Adding a sample does it by itself, through the foreign key. Removing a parameter locks the series `FOR UPDATE`, so it waits for values that are being entered and cannot miss one.

### `series`

One row is one series of samples in one workspace. A workspace or an account with series cannot be deleted. The API can change only the name and the formula, with the version.

- `name` can repeat within a workspace.
- `formula` is the general formula, with variables in it, as typed. The API refuses one that it cannot read; the database checks only the length and that it is one line. Empty means that the samples have none in common, as in a series for trials.
- `owner_id` is the person whose series it is. The database does not check that they belong to the workspace.
- `version` goes up with every change, as in `workspace_members`.

### `series_parameters`

One row is one quantity that varies in a series, such as a composition or an annealing temperature. A series can have any number of them, also none. All are equal, so nothing marks a main one. Sorting by `id` gives the order in which they were added. Deleted together with the series. A parameter that has values cannot be deleted before them. The API removes them together if the request names their number, and the event keeps the values.

- `name` is unique within the series. Upper and lower case differ.
- `unit_id` is the unit in which the values were entered. It also says which quantity varies, because each unit belongs to one. The API cannot change it, because that would change what every value means.

### `syntheses`

One row is one batch of material. Several samples of a series can share it, for example when parts of it are annealed at different temperatures. A series with syntheses cannot be deleted, nor a synthesis with samples. The API cannot move a synthesis to another series, because the steps done on it belong to the plan of its series. The API cannot delete a synthesis that has lost its samples either, so it keeps its label. The link between a repeated synthesis and the earlier one comes with [#75](https://github.com/pdasya/sample-hub/issues/75).

- `workspace_id` is always the one of the series, as in `samples`.
- `label` is what people call the ID of the synthesis. The rules are those of `samples.label`. It is unique among the syntheses of the workspace.
- `version` goes up with every change, as in `workspace_members`.

### `samples`

One row is one sample: one combination of the parameters of its series. A repeated synthesis gives another sample with the same values, so a combination can occur more than once. A series or an account with samples cannot be deleted. The API cannot move a sample to another series.

- `workspace_id` is always the one of the series. It is repeated here so that the database can keep `label` unique in the workspace.
- `synthesis_id` is the batch that the sample comes from, always one of the same series. Empty means that it is not known yet. The database does not check that the values of the samples of one batch fit together.
- `label` is what people call the ID of the sample and write on its container. It is unique within the workspace, and two that differ only in upper and lower case count as the same. Invisible characters and the special spaces and dashes that a table or a file name can bring along are refused, because two labels could then look the same. Letters of different alphabets that look alike are not recognised. The key of the row is `id`.
- `composition` is the nominal composition, as typed. Empty means that none was given.
- `storage_place` says where the sample is, in the words of the group. Empty means unknown.
- `responsible_id` is the person in charge. Empty means that there is none. The database does not check that they belong to the workspace.
- `version` goes up with every change, as in `workspace_members`.

### `sample_parameter_values`

One row is the value of one parameter for one sample. If there is no row, the value is not known. The database refuses a parameter of another series. Deleted together with the sample.

- `series_id` is always the one of the sample and of the parameter. It is repeated here so that the database can compare them.
- `value` is the number in the unit of the parameter, with the decimal places that were entered: `0.10` stays `0.10`. An exponent is not kept: `1.5e3` becomes `1500`. It is what was intended, not a measurement.
- `value_si` is the same value in the SI unit of the quantity, for comparing and calculating. The trigger `set_value_si` calculates it whenever the row is written and replaces anything else that is sent, so the two cannot differ. A value too large or too small for double precision is refused.

### `sample_tags`

One row is one tag of one sample. A sample cannot have the same tag twice, whatever the letter case. Deleted together with the sample.

### `pieces`

One row is one piece of a sample with a record of its own: a crystal, a powder, a pellet, a bar or a disc. A sample with pieces cannot be deleted, nor a pellet that something was cut from. Dimensions, the storage place and dropping a piece come with [#72](https://github.com/pdasya/sample-hub/issues/72).

- `workspace_id` and `series_id` are always the ones of the sample.
- `sample_id` is the sample that the piece belongs to now. A crystal that moves to another sample stays the same row, so everything that refers to it moves along. The event of the move names both samples. A piece can move only within its series. The database does not check that both samples come from the same synthesis. Every service that moves pieces has to, or the piece would get the weighing of another batch.
- `label` is what people call the ID of the piece. The rules are those of `samples.label`. It is unique among the pieces of the workspace, so a piece can keep it when it moves. The database does not check that it differs from the labels of samples and syntheses.
- `kind` is `crystal`, `powder`, `pellet`, `bar` or `disc`. The API can correct a wrong one, because it cannot delete the piece.
- `cut_from_id` is the pellet that a bar or a disc was cut from. These two always have one, and the other kinds never do. The pellet is of the same series, but can belong to another sample, because each of the two can move alone.
- `cut_from_kind` is always `pellet`. The database fills it in and uses it to refuse a bar that was cut from anything else.
- `version` goes up with every change, as in `workspace_members`.

## Stored jobs

`procrastinate_jobs`, `procrastinate_events`, `procrastinate_periodic_defers` and `procrastinate_workers` belong to [Procrastinate](https://procrastinate.readthedocs.io), which keeps the job queue in them. They refer to no table of ours, and no model describes them. The rules behind the queue are in ["Stored jobs"](architecture.md#stored-jobs).

One row of `procrastinate_jobs` is one job, with the name of its task and the ids it needs. A finished job is deleted. One that was given up stays, with the status `failed`.

The migration contains the schema of the version that it was written for. A test fails when an installed update needs a change of the tables. That change is then a new migration with the SQL files that come with the package.

## Event log

```mermaid
erDiagram
    accounts |o--o{ events : "did"
```

The rules behind it are in ["Event log"](architecture.md#event-log). So far there are these:

- `account.created`, with the account, its password or its account at another service, and its personal workspace
- `external_account.linked`, when an account got another way of signing in
- `account_password.changed`, when a forgotten password was replaced, with the accounts at other services that were disconnected
- `workspace.created`, for a shared workspace with its owner as the first member. The migration also wrote one, for the personal workspaces of accounts that were older than workspaces
- `workspace.renamed`
- `invitation.created`, `invitation.accepted`, `invitation.declined` and `invitation.revoked`. The first one also names the invitation that was replaced, and the second one the new member. They leave out the address, because an event cannot be deleted
- `workspace_member.role_changed` and `workspace_member.removed`, both with the workspace, the account and the role, and with the invitations that were revoked for it
- `series.created`, with its parameters, and `series.changed`
- `series_parameter.added`, `series_parameter.renamed` and `series_parameter.removed`. The last one also names each value that was removed with it and the samples that had them

### `events`

One row is one action of a person or of the application itself, saved together with the change. A bulk action is one row. The API can read and add rows, but not change or delete them.

- `created_at` is the start of the transaction that made the change. The database sets it.
- `actor_id` is the account that acted. Empty means that the application acted by itself. An account with events cannot be deleted.
- `action` is the kind of object and what happened to it, such as `account.renamed`.
- `changes` is a list with one entry for each changed object: its `kind`, its `id`, and the changed fields with their values in `old` and `new`. `old` is `null` for a created object, `new` for a deleted one. A changed password has both empty: that it changed is recorded, the value is not. A number that is not finite is the text `NaN`, `Infinity` or `-Infinity`, because JSON has no such numbers.
- `sample_ids` lists every sample whose history shows the event, also when the changed object is a piece, an attempt or a shared synthesis. These are not foreign keys, so the event stays when a sample is deleted for good. It is empty if the action concerns no sample.
