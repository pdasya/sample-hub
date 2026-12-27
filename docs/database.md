# Database

What the tables mean and how they belong together. The columns with their types are in the models in [`shared/db`](../apps/api/src/sample_hub_api/shared/db), and the rules for writing tables are in the [database skill](../.claude/skills/database/SKILL.md).

So far there are only the tables for accounts, workspaces, quantities with their units, series with their samples, syntheses and pieces, step types and step templates, the steps of a series with their attempts, files and measurements, and the event log. The table for calculated results comes with [#147](https://github.com/pdasya/sample-hub/issues/147), see the [Roadmap](https://github.com/pdasya/sample-hub/issues/157).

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
    series ||--o{ series_members : "is open to"
    workspace_members ||--o{ series_members : "gets a role through"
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

The rules for changing a series are in ["Series"](architecture.md#series), and who may do it in ["Access to a series"](architecture.md#access-to-a-series). How samples are created is in ["Creating samples"](architecture.md#creating-samples). No route uses the tables of syntheses and pieces yet. The API cannot delete a series, a synthesis, a sample or a piece; that comes with the trash, see [#87](https://github.com/pdasya/sample-hub/issues/87).

Parameters, values and tags have no `version` of their own. Whoever changes one also raises the `version` of its series or sample in the same transaction, so that two people do not overwrite each other. The database does not check this.

Whoever adds or changes a value locks the series of the sample first, `FOR KEY SHARE` or stronger. Adding a sample does it by itself, through the foreign key. Removing a parameter locks the series `FOR UPDATE`, so it waits for values that are being entered and cannot miss one.

### `series`

One row is one series of samples in one workspace. A workspace or an account with series cannot be deleted. The API can change only the name, the formula and the access of the group, with the version.

- `name` can repeat within a workspace.
- `formula` is the general formula, with variables in it, as typed. The API refuses one that it cannot read; the database checks only the length and that it is one line. Empty means that the samples have none in common, as in a series for trials.
- `owner_id` is the person whose series it is. The database does not check that they belong to the workspace, and someone who left it stays the owner here without having access.
- `group_access` says what members of the workspace may do without a role of their own: `none`, `view` or `edit`. A new series has `view`.
- `version` goes up with every change, as in `workspace_members`.

### `series_members`

One row is the role that one member of the workspace was given in one series. The owner of the series has no row. A person has at most one role in a series. Deleted together with the series.

- `workspace_id` is always the one of the series. It is repeated here so that the database can refuse a person who does not belong to the workspace. A member with such a role cannot be removed from the workspace before it, so the API removes both together.
- `role` is `editor` or `viewer`. It is the only thing that the API can change. There is no `version`: a change names the role that was shown before.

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
- `synthesis_id` is the batch that the sample comes from, always one of the same series. Empty means that it is not known yet, as in every new sample until [#53](https://github.com/pdasya/sample-hub/issues/53). The database does not check that the values of the samples of one batch fit together.
- `label` is what people call the ID of the sample and write on its container. It is unique within the workspace, and two that differ only in upper and lower case count as the same. Invisible characters and the special spaces and dashes that a table or a file name can bring along are refused, because two labels could then look the same. Letters of different alphabets that look alike are not recognised. The key of the row is `id`.
- `composition` is the nominal composition, as typed. Empty means that none was given.
- `storage_place` says where the sample is, in the words of the group. Empty means unknown.
- `drop_reason` says why the sample was dropped, for example because its ampoule broke. Empty means that it is not dropped. A dropped sample keeps all its data. The API cannot change this column yet; that comes with [#86](https://github.com/pdasya/sample-hub/issues/86).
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
- `sample_id` is the sample that the piece belongs to now. A crystal that moves to another sample stays the same row, so everything that refers to it moves along, its [attempts](#attempts) included. The event of the move names both samples. A piece can move only within its series. The database does not check that both samples come from the same synthesis. Every service that moves pieces has to, or the piece would get the weighing of another batch.
- `label` is what people call the ID of the piece. The rules are those of `samples.label`. It is unique among the pieces of the workspace, so a piece can keep it when it moves. The database does not check that it differs from the labels of samples and syntheses.
- `kind` is `crystal`, `powder`, `pellet`, `bar` or `disc`. The API can correct a wrong one, because it cannot delete the piece. Once the piece has attempts, the database refuses that.
- `cut_from_id` is the pellet that a bar or a disc was cut from. These two always have one, and the other kinds never do. The pellet is of the same series, but can belong to another sample, because each of the two can move alone.
- `cut_from_kind` is always `pellet`. The database fills it in and uses it to refuse a bar that was cut from anything else.
- `version` goes up with every change, as in `workspace_members`.

## Steps and attempts

```mermaid
erDiagram
    workspaces |o--o{ step_types : "adds"
    units |o--o{ step_types : "is the usual unit of"
    step_types ||--o{ series_steps : "is used as"
    series ||--o{ series_steps : "plans"
    series_steps ||--o{ step_requirements : "waits for"
    series_steps ||--o{ step_requirements : "is waited for by"
    samples ||--o{ skipped_steps : "does without"
    series_steps ||--o{ skipped_steps : "is skipped by"
    series_steps ||--o{ attempts : "is done in"
    syntheses |o--o{ attempts : "goes through"
    samples |o--o{ attempts : "goes through"
    pieces |o--o{ attempts : "goes through"
    accounts |o--o{ attempts : "did"
    accounts |o--o{ attempts : "confirmed"
    workspaces |o--o{ step_templates : "has"
    step_templates ||--o{ template_steps : "consists of"
    step_types ||--o{ template_steps : "is used as"
    template_steps ||--o{ template_requirements : "waits for"
    template_steps ||--o{ template_requirements : "is waited for by"
```

So far the steps of a series are only written when it is created. No route changes attempts or skipped steps yet; the [matrix](architecture.md#matrix) and the panel of its cells read them. No table holds the status of a cell in the matrix. It is worked out from the attempts and the skipped steps, in [`cells.py`](../apps/api/src/sample_hub_api/shared/progress/cells.py). Neither does one say that a step can be done now or what percentage is done: [`series.py`](../apps/api/src/sample_hub_api/shared/progress/series.py) works that out from the statuses and the plan.

Steps, requirements and skipped steps have no `version` of their own. Whoever changes a step or a requirement also raises the `version` of the series, and whoever skips a step the one of the sample, as for [parameters and values](#series-and-samples).

### `step_types`

One row is one type of step, such as an annealing or a Hall measurement. A new type is only a new row: the code asks for the properties below, never for a particular type. The API can add types to a workspace, but cannot change or delete any, because that would change what earlier steps mean. A type with steps cannot be deleted, nor a workspace with types.

- `workspace_id` is the workspace that the type belongs to. Empty means a built-in type, which every workspace can use. Migrations add those.
- `code` is the permanent name of a built-in type, such as `annealing`. Types of a workspace have none. The API may not write this column, so it cannot add a built-in type.
- `name` is unique within the workspace, whatever the letter case, and among the built-in types.
- `kind` is `preparation` or `measurement`.
- `result` is what a step needs before it can be confirmed as done: a `file`, a `number`, the `masses` of a weighing, or nothing but the confirmation (`check`).
- `unit_id` is the usual unit of a result that is a number, and also says which quantity it is. It is set exactly for those.
- `done_on` is what the step is usually done on, with the values of `series_steps.done_on`. A step that does not come from a template starts with it.

What a repeated step does to later ones is not stored yet, see [#73](https://github.com/pdasya/sample-hub/issues/73) and [#92](https://github.com/pdasya/sample-hub/issues/92).

### `series_steps`

One row is one step in the plan of one series. Together the rows are the plan. Deleted together with the series. A step with attempts or skipped by a sample cannot be deleted, only hidden. The API cannot change its type.

- `step_type_id` is a built-in type or one of the same workspace. The database does not check that. Every service that adds steps calls `check_types_and_names()` (`shared/step_plans.py`), or it would show a type of another workspace.
- `name` is chosen by a person. The web app suggests the one of the template step, or of the type if the step does not come from a template. It is unique among the visible steps of the series, whatever the letter case.
- `done_on` is what the step is done on: the whole batch (`synthesis`), the whole `sample`, or a piece, named by its `kind`. It cannot change once the step has attempts. A measurement on powder of the whole batch is done on the `synthesis`, so that it is recorded once for all its samples. `powder` is for a powder that is a piece of one sample.
- `position` gives the order of the columns, the smallest first. Two steps can have the same one, so lists sort by `position` and `id`. It says nothing about what has to be done first.
- `is_optional` means that the step does not count in the percentage.
- `is_hidden` means that the step was removed from the plan. It keeps its attempts, its requirements and its place, and can be shown again unless a visible step has taken its name.

### `step_requirements`

One row says that `required_step_id` has to be done before `step_id`, both of the same series. Deleted together with either of the two steps. Whoever deletes a step names the requirements that go with it in the event. The database refuses a step that requires itself, but not a longer circle. The API refuses that when a series is created (`check_no_circle()` in `shared/step_plans.py`), and whatever changes requirements later has to do the same.

### `step_templates`

One row is a set of steps that a new series can start with. The web app copies the steps into the form for a new series, and the series does not remember the template, so a changed template does not change existing series. Every workspace has templates of its own and can change everything in them. Deleted together with the workspace.

- `workspace_id` is the workspace that the template belongs to. Empty means a ready template: the original that every new workspace gets a copy of. Nobody sees or uses an original itself. A trigger on `workspaces` makes the copies, so no way of adding a workspace can forget them. A copy is like any other template of the workspace, so a migration that changes a ready template reaches only workspaces that are added later.
- `code` is the permanent name of a ready template, such as `crystals`. Templates of a workspace have none. The API may not write this column, so it cannot add a ready template.
- `name` is unique within the workspace, whatever the letter case, and among the ready templates.
- `is_default` marks the template that a form chooses at first. At most one of a workspace has it.
- `version` also goes up when only the steps change, because steps and requirements have none of their own.

### `template_steps`

One row is one step of a template. Deleted together with the template. A change of the steps replaces all rows of the template, and the event has the old and the new list. `name`, `done_on`, `position` and `is_optional` mean the same as in `series_steps`. The names of the steps of one template differ, whatever the letter case. A step type that a template uses cannot be deleted.

- `step_type_id` is a built-in type or one of the same workspace, as in `series_steps`. The database does not check that. The service that saves a template does.
- `is_extra` means that a new series gets the step only if a person adds its type. The row says how the step fits into this set: a Hall measurement is done on a crystal after the annealing in one, and on a bar after pressing in another. A template has at most one extra step of a type.

### `template_requirements`

One row says that `required_step_id` has to be done before `step_id`, both of the same template, as in `step_requirements`. Deleted together with either of the two steps. If a series does not get the required step because it is an extra one, the web app takes what that one requires instead. The API refuses a usual step that waits for an extra one, and a circle. For the ready templates a test checks both.

### `skipped_steps`

One row says that one sample does not need one step of its series. Deleting the row takes that back. Deleted together with the sample.

### `attempts`

One row is one execution of a step. Repeating the step adds a row, and the earlier one stays. A step without an attempt is still to be done, so there is no state for that. A step, a synthesis, a sample, a piece or an account with attempts cannot be deleted. The API cannot delete an attempt or move it to another step or piece. How to mark one that was entered by mistake is not decided yet; the first route that adds attempts needs it, see [#62](https://github.com/pdasya/sample-hub/issues/62). Sorting by `id` gives the order in which attempts were added.

- `series_id` and `done_on` are always the ones of the step. They are repeated here so that the database can compare them with the synthesis, the sample and the piece.
- `synthesis_id` is set exactly for a step on the whole batch. The attempt is stored once, and every sample reads it through its `synthesis_id`. A sample without a synthesis can have no attempts of such a step.
- `sample_id` is set for all other steps.
- `piece_id` is set exactly for a step on a piece. The piece is of that kind and of that sample. When it moves to another sample, the database changes `sample_id` of its attempts, also of the main ones, but not their `version`. Every service that moves pieces therefore raises the `version` of these attempts in the same transaction. Otherwise someone who still sees the attempt at the old sample could confirm it for the new one. If both samples have a main attempt of the same step, the move is refused until one of them is no longer the main one.
- `state` is `in_progress`, `done` or `redo`.
- `redo_reason` says why the step has to be repeated. It is set exactly in the state `redo`.
- `is_main` marks the attempt that plots and modules read. A step has at most one for each sample, across all its pieces, or for each synthesis. One in the state `redo` cannot be the main one.
- `is_in_history` means that the attempt is no longer valid because an earlier step was repeated. It does not count in any status. Which attempt becomes the main one when the main one goes to history is not decided yet, see [#64](https://github.com/pdasya/sample-hub/issues/64). The database allows a main attempt in history until then.
- `performed_by_id` and `started_at` say who did the work and when it began. Empty means unknown, as after an import.
- `confirmed_by_id` and `confirmed_at` say who confirmed that the step is done, and when. Both are set in the state `done` and empty in the state `in_progress`. An attempt in the state `redo` keeps them if it had been confirmed before. The database does not check that the step has the file, the number or the masses that its type asks for.
- `version` goes up with every change that the API makes, as in `workspace_members`.

## Files and measurements

```mermaid
erDiagram
    workspaces ||--o{ files : "holds"
    accounts ||--o{ files : "uploaded"
    series ||--o{ measurements : "contains"
    attempts ||--o{ measurements : "produces"
    measurements ||--o{ measurement_files : "is recorded in"
    files ||--o{ measurement_files : "is linked by"
```

No route uses these tables yet. Three things are kept apart:

- **A file** is what an instrument wrote. It never changes.
- **A measurement** is what was measured in one attempt. It can exist before its file, and one file can belong to several measurements.
- **A result** is what a module calculated. Its table comes with [#147](https://github.com/pdasya/sample-hub/issues/147) and will refer to these rows without changing them. The same holds for the tables that [readers](https://github.com/pdasya/sample-hub/issues/130) get from files.

A number that a person types as the result of a step, such as a density, comes with [#105](https://github.com/pdasya/sample-hub/issues/105). A file of a preparation step or of a whole sample, which belongs to no measurement, gets its link with [#94](https://github.com/pdasya/sample-hub/issues/94).

### `files`

One row is one original file in one workspace. The content is in the file store, and the row is added only once it is there completely. The API cannot change or delete a row, so a correction is another file. A workspace or an account with files cannot be deleted.

- `workspace_id` says where the file belongs, not who may see it. A file with no measurement yet belongs to no series, and one that is linked from several series can belong to a closed one too. The routes decide access through the series, see [#95](https://github.com/pdasya/sample-hub/issues/95).
- `name` is the name on the computer of the person, without folders and otherwise unchanged. Names can repeat, so the file store cannot use them as addresses. `id` never repeats.
- `sha256` is the checksum of the content as it was uploaded. It is unique within the workspace, so the same content is stored once, whatever its name. Whoever uploads it again gets the row of the first upload, with the name and the person from then. The service therefore records the name that came this time in the event of the upload, and shows the first name and person only to someone who may open a series of that file. Another workspace has a row of its own.
- `size_bytes` is the size of the content. An empty file is refused.
- `uploaded_by_id` and `created_at` say who uploaded the file and when. The database sets the time.

### `measurements`

One row is one measurement in one attempt. The person confirms the attempt, not the measurement. An attempt can have several, for example when the diffusivity and the heat capacity of one step come from two instruments. An attempt with measurements cannot be deleted. The API cannot delete a measurement or move it to another attempt. When a crystal moves to another sample, its measurements move along with the attempts.

- `workspace_id` and `series_id` are always the ones of the attempt. They are repeated here so that the database can compare the workspace with the one of the files.
- `name` tells the measurements of one attempt apart. It is unique within the attempt, whatever the letter case. Empty is the usual case of only one, and at most one can be without a name.

The database does not check that the step of the attempt is a measurement. Every service that adds one has to.

A measurement has no `version` of its own. Whoever adds or renames one, or adds or removes a file, also raises the `version` of its attempt in the same transaction. Otherwise a person could confirm an attempt whose files have just been changed.

### `measurement_files`

One row says that one file belongs to one measurement, both of the same workspace. The two can be of different series. Deleting the row takes the file from this measurement only: the file itself and its other links stay. A measurement or a file with links cannot be deleted.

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

- `account.created`, with the account, its password or its account at another service, its personal workspace and the step templates copied into it
- `external_account.linked`, when an account got another way of signing in
- `account_password.changed`, when a forgotten password was replaced, with the accounts at other services that were disconnected
- `workspace.created`, for a shared workspace with its owner as the first member and the step templates copied into it. The migration also wrote one, for the personal workspaces of accounts that were older than workspaces
- `workspace.renamed`
- `invitation.created`, `invitation.accepted`, `invitation.declined` and `invitation.revoked`. The first one also names the invitation that was replaced, and the second one the new member. They leave out the address, because an event cannot be deleted
- `workspace_member.role_changed` and `workspace_member.removed`, both with the workspace, the account and the role, and with the invitations that were revoked for it
- `step_template.created`, `step_template.changed` and `step_template.deleted`, with the whole list of steps if it changed. The first two also name the template that is no longer the default one
- `step_template.copied`, for the ready templates copied into workspaces that were older than them, without the steps. Only the migration and the script for a local account write it
- `series.created`, with its parameters, its steps and what each step waits for, and `series.changed`
- `series_parameter.added`, `series_parameter.renamed` and `series_parameter.removed`. The last one also names each value that was removed with it and the samples that had them
- `series.filled` and `workspace_member.added`, only from the command that adds [invented series](../README.md#invented-series) to a local database. The first one names all rows added for one synthesis, or the steps of a series

### `events`

One row is one action of a person or of the application itself, saved together with the change. A bulk action is one row. The API can read and add rows, but not change or delete them.

- `created_at` is the start of the transaction that made the change. The database sets it.
- `actor_id` is the account that acted. Empty means that the application acted by itself. An account with events cannot be deleted.
- `action` is the kind of object and what happened to it, such as `account.renamed`.
- `changes` is a list with one entry for each changed object: its `kind`, its `id`, and the changed fields with their values in `old` and `new`. `old` is `null` for a created object, `new` for a deleted one. A changed password has both empty: that it changed is recorded, the value is not. A number that is not finite is the text `NaN`, `Infinity` or `-Infinity`, because JSON has no such numbers.
- `sample_ids` lists every sample whose history shows the event, also when the changed object is a piece, an attempt or a shared synthesis. These are not foreign keys, so the event stays when a sample is deleted for good. It is empty if the action concerns no sample.
