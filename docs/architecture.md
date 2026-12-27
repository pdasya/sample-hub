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

| Part                        | Choice                                                                   |
| --------------------------- | ------------------------------------------------------------------------ |
| Interface                   | React, TypeScript, Vite, Tailwind and shadcn, as in seeband-web          |
| Navigation in the web app   | React Router, with the routes listed in code                             |
| Matrix of samples and steps | TanStack Table                                                           |
| Dragging steps              | dnd-kit                                                                  |
| Tests of the web app        | Vitest with Testing Library and jsdom, as in seeband-web                 |
| API                         | Python and FastAPI                                                       |
| Requests of the web app     | openapi-fetch with the generated types, and TanStack Query               |
| API types                   | TypeScript types generated from the API's OpenAPI description            |
| Database                    | PostgreSQL 18, with SQLAlchemy and Alembic                               |
| Files                       | Behind an S3-compatible interface, so that the host can change           |
| Job queue                   | Procrastinate, which keeps it in PostgreSQL                              |
| Email                       | SMTP, with Mailpit as the local mail server                              |
| Sign-in                     | Email and password, or Google                                            |
| Repository                  | Public, separate from seeband-web                                        |
| Hosting                     | Cloud, provider not chosen. Docker Compose on a local machine until then |

No real data is uploaded until the university's rules on keeping it in the cloud are known.

### Requests and errors

- **One error format.** Every error of the API has a `code`, a `message` for developers and `details` about a wrong request. The web app chooses its text by the code and never shows the message, because a message can hold data. A validation error leaves out the submitted value, but its message can still quote a part of the request to the person who sent it. The only exception is `/api/ready`, whose 503 says what is down.
- **A code, not only a status.** A 409 can mean that someone else changed the record or that a name is taken, and these need different texts.
- **Queries are repeated once,** and only if the connection was lost or the server is unavailable for a moment.
- **A session that ends while a screen is open** leads to the sign-in screen as soon as something is loaded, and back to the same address afterwards. A change that is refused for this reason stays on its screen, and the person signs in in another tab. A screen with unsaved input also stays open when the session is checked again, for example on returning to its tab: a cover hides it, and the person signs in in another tab, because signing in with Google leaves the page. The input stays where it was typed and is stored nowhere, so closing or reloading the tab loses it, which the browser asks about first. It is dropped with everything else when another person signs in.
- **Leaving a page with unsaved input is asked about first:** a link, Back, another workspace, signing out, and closing or reloading the tab. For the last one the browser shows its own text.
- **When a person signs out or another one signs in, everything the web app has loaded is dropped,** also if it happened in another tab, because the next person may have other rights. Only under the cover of a screen with unsaved input does it wait until the person gives the input up or somebody else signs in.
- **A change is never repeated by itself,** also not when the connection comes back: it may have been saved although the answer was lost. The person is told to check.

### Database access

Decided on 2026-12-25: the API uses SQLAlchemy asynchronously (`AsyncSession`), with the `psycopg` 3 driver.

- **Why:** one request can wait for the database and the file store at the same time. Related rows have to be loaded explicitly, so a query for each sample of a series shows up as an error instead of a slow matrix. Changing synchronous code to asynchronous later would touch every service.
- **Cost:** the code is harder to debug, and a blocking call inside `async def` stops all other requests. Parsing and calculations therefore run outside of it. For one group the difference in speed is not noticeable.
- **Driver:** `psycopg` 3 works both ways, and Procrastinate uses it too, so there is one driver.

### Accounts and sign-in

- **Anyone can sign up, but an account alone opens no shared data.** A person joins a shared workspace only by [invitation](#invitations).
- **The account is separate from the way of signing in.** `accounts` holds the person's name and email address, `account_passwords` the hash of the password, and `external_accounts` the accounts at other services that open it. So an account can have several ways of signing in, and a new one changes nothing about the account. There is no university sign-in.
- **An email address is unique regardless of letter case**, through a unique index on `lower(email)`. It is stored as typed, and only visible ASCII characters are accepted, so that invisible characters or lookalikes from other alphabets cannot make a second address that looks the same.
- **Passwords:** Argon2id from `argon2-cffi`, with 64 MiB of memory (the second recommended option of RFC 9106). The API and the database refuse a value that does not start like an Argon2id hash, `$argon2id$`.
- **A new password**, also one that replaces a forgotten one, has at least 15 characters, and no kind of character is required, as [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html) recommends for signing in with a password alone. The email address, one part repeated and well-known sequences are refused.
- **A new password is compared with a list of common and leaked ones,** and refused with a code of its own if it is there, also in small letters or without spaces. The list is the Python package [`bad-passwords`](https://pypi.org/project/bad-passwords/) (MIT licence), made from the common passwords of [SecLists](https://github.com/danielmiessler/SecLists/tree/master/Passwords/Common-Credentials) (MIT licence too). About 341,000 of its passwords have at least 15 characters. It is installed with the API, so nothing derived from a password leaves the server, and signing up depends on no other service. A new version of the list comes with a new version of the package: `uv lock --upgrade-package bad-passwords`. Passwords that were set before stay valid.
- **Sessions are rows in PostgreSQL**, not signed tokens, so that signing out or changing a password ends them at once. The browser gets a random token, and the database keeps only its SHA-256. Signing out deletes the row. A session lasts 30 days from signing in, however often it is used.
- **The token travels in a cookie** that scripts cannot read (`HttpOnly`), that is sent only over HTTPS (`Secure`) and that a browser accepts only from this very host (`__Host-`). On a local machine there is no HTTPS, and Safari refuses such a cookie there, so `SAMPLE_HUB_SESSION_COOKIE_SECURE=false` turns the last two off.
- **Other sites cannot act for a signed-in person.** Their changing requests come without the cookie (`SameSite=Lax`). A subdomain of the same domain does get it sent, but cannot send JSON or `DELETE`, because the API allows no other origin. A `POST` with a form (`multipart/form-data`) or without a body is not covered by this: the task that adds the first one that acts for a signed-in person has to check the origin.
- **10 attempts for one address within 15 minutes**, then the API refuses that address until the 15 minutes are over, also with the right password. A successful sign-in from a new browser starts the count anew. Counting happens in PostgreSQL before the password is checked, so that neither a restart nor simultaneous requests get around it.
- **A browser that has signed in to an account before has 10 attempts of its own,** so a stranger who keeps entering wrong passwords does not block it. Any way of signing in makes the browser known, for a year from the latest time. It keeps a random token for each account in a cookie of its own, protected like the one of the session, and the database keeps only the SHA-256. The cookie stays after signing out and gives no access: the password is still checked. The token works only for its account and is replaced at each sign-in. Copies of a cookie share one count, because it belongs to the token. A new password makes all browsers of the account unknown, except the one where it was set: whoever knew the old password could have collected such cookies. A shared computer is known for the 10 accounts that signed in there last.
- **The answer does not say whether an address has an account.** A wrong password and an unknown address get the same answer after the same calculation, and unknown addresses are blocked too.
- **A code from an email confirms the address, and only then the account is created.** So every account has a confirmed address, which invitations rely on, and nobody signs in before. Entering the code also signs in. A code, not a link, because mail scanners open links and would use them up. The web app keeps the id of the sign-up and the address in the history entry of the browser, so the page still asks for the code after a phone has reloaded it. The password is never kept there.
- **A code has 6 digits and works for 15 minutes, once, and for at most 5 attempts.** A new one replaces the old one. The database keeps it as an Argon2id hash, because all codes could be tried against a fast hash in a moment.
- **Each sign-up has its own password and code.** Whoever signs up with the address of someone else neither gets the code nor changes the sign-up of its owner.
- **Signing up does not say whether an address has an account either.** A known address goes through the same steps with the same answers, and only the email differs. It is sent apart from the request, so the time of the answer shows nothing.
- **A forgotten password is replaced with a code from an email,** with the same length, lifetime and number of attempts as at sign-up. The code and the new password are sent together, so nothing between the two steps has to be kept or protected. The code belongs to the request that asked for it, so a stranger who asks for another one does not make the owner's code useless. Earlier codes work until they expire or one of them is used.
- **A new password ends every session of the account,** [disconnects other services](#signing-in-with-another-service) and starts one in the browser where it was set. A sign-in with the old password that is still being checked at that moment gets no session either. The owner gets an email about the change, sent by a [stored job](#stored-jobs).
- **10 codes for one address within a day,** however many emails were sent, because a guessed code here opens an existing account. That leaves a chance of about 0.4 % within a year of nonstop guessing. The right code starts the count anew. Until the day is over, no new code is sent either, because it could not work, and the answer is the same for an address without an account.
- **An account without a password** gets no code when someone asks for a new one. The email says how it signs in instead, for example with Google.
- **Asking for a new password does not say whether an address has an account.** The answers and the work are the same, only no email is sent if there is none. The page says "if" for this reason.
- **5 emails to one mailbox within an hour,** for signing up, for a new password and for a sign-in with Google together. Spellings that many providers deliver to one mailbox, such as `a.b+x@` and `ab@`, share the count. With 5 attempts for each code, a stranger has 25 guesses an hour for one address, and its owner gets 5 emails for them.
- **Known limits.** Anyone who knows a person's address can keep them from signing in with the password in a new browser or after clearing the cookies, 15 minutes at a time, from signing up, an hour at a time, or from replacing a forgotten password, a day at a time. They can also find out that too many wrong codes were entered for an address, but not whether it has an account. Sessions that are already open go on working. Someone who keeps guessing sign-up codes for one address for a year has a chance of about 20 % to open an account with it, and its owner gets 120 emails a day meanwhile. The list of leaked passwords holds the common ones, not every password that ever leaked, as a service such as Pwned Passwords would. Because of a bug in `bad-passwords` 1.1.0, 256 of its long entries are not found either: the last line of each of its files for 20 and more bytes. Nothing limits the total number of emails, so random addresses can use up the quota of the mail provider. Attempts are not limited per sender, because the address of the sender can be trusted only when the proxy of the server is known, see [#119](https://github.com/pdasya/sample-hub/issues/119). At most four passwords are checked at a time in each API process, so that a flood of attempts cannot use up the memory, but it would make everyone else wait. The size of a request is not limited either; that also belongs to the proxy.

### Signing in with another service

Google is the only one, with OpenID Connect. ORCID is not offered, because it does not send the email address of the person.

- **An account there is recognised by its permanent identifier** (`sub`), never by its email address, which can change and be given to someone else. Later changes of the address there change nothing here.
- **The first time creates an account,** with the name and the address from the service and a personal workspace. It needs no password.
- **If the address already has an account, nothing is linked by itself.** The person first enters the password of that account, and then both ways open it. The owner gets an email about it, sent by a [stored job](#stored-jobs).
- **A new password disconnects the other services.** Whoever had read the mailbox of the owner could have set a password and linked a Google account of their own, and would otherwise keep the access. A sign-in with Google that is under way at that moment gets no session either. The owner connects Google again by entering the new password once.
- **An address counts as confirmed only if Google runs the mailbox:** Gmail, or Google Workspace, as [Google describes](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token). Google checked any other address once, and it can belong to someone else by now. It gets a code by email, with the rules of signing up. Whether it has an account is said only after the right code.
- **The browser goes to the service and comes back to the web app** at `/sign-in/google` with a code. The web app passes it to the API, which exchanges it for an ID token with the client secret.
- **The way back, for example to an invitation,** waits in the session storage of the tab, because the history entry does not come back from another site.
- **An answer works once, and only in the browser that asked for it.** That browser keeps a random token in a cookie like the one of the session. `state`, `nonce` and the PKCE verifier are derived from it, and the database keeps only its SHA-256. Otherwise a link from a stranger could sign a person in to the account of the stranger.
- **The signature of the ID token is not checked,** because the API gets the token from the service itself over HTTPS. [OpenID Connect](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation) allows this. Issuer, audience, expiry and nonce are checked. A token that comes from a browser must never be accepted this way.
- **`urllib` of the standard library, in a thread,** sends the one request that is needed, so there is no dependency for it.
- **Without its settings a service does not exist:** the API refuses it and the web app shows no button.
- **Known limits.** There is no page to link or unlink a service later; only a new password unlinks. An account whose only way in is a Google account that no longer exists cannot be opened by its owner. Nothing limits how many sign-ins are started; each one is a small row that is deleted after a day. At most four answers are checked at Google at a time in each API process. So a flood of invented answers makes other people wait for up to 10 seconds and then try again. The limit for each sender comes with [#119](https://github.com/pdasya/sample-hub/issues/119).

### Workspaces

- **All data of samples belongs to a workspace,** and access is decided for each workspace separately. A series belongs to one, and its samples are always in the same one.
- **Every account has exactly one personal workspace,** created in the same transaction as the account. The database refuses a second one. Another way of creating accounts has to create the workspace too.
- **A personal workspace is open to its owner and to nobody else.** The column `personal_account_id` alone decides this, so no list of members can open it, and nobody can be invited into it.
- **It cannot be deleted while the account exists.** The API has no right to delete a workspace or to change whose it is.
- **A workspace of someone else looks like one that does not exist:** 404 with the same answer.
- **Anyone with an account can create shared workspaces,** and becomes the owner and first member of each. It has a name that its owners can change. Names can repeat, because a list shows a person only their own workspaces. Nothing limits how many one person creates.
- **A shared workspace is open to its members,** each with one role. A role counts only in its own workspace.

  | Role   | See the data and the members | Add and change data | Manage members and roles |
  | ------ | ---------------------------- | ------------------- | ------------------------ |
  | Owner  | yes                          | yes                 | yes                      |
  | Editor | yes                          | yes                 | no                       |
  | Viewer | yes                          | no                  | no                       |

- **This table is in the code once,** in `shared/access/roles.py`. Every route about a workspace names the action it needs, and a test fails for a route that does not. Who may see and change which series is decided [on top of it](#access-to-a-series).
- **Two owners who change the same role, or rename the workspace, do not overwrite each other.** The second one gets 409 with `edit_conflict` and sees the current value first.
- **A workspace always keeps an owner.** The last one can neither be removed nor get a lower role, also when two owners remove each other at the same moment.
- **A removed member loses access with the next request.** Their account and what they added stay.
- **The open workspace is in the address of every screen,** as in `/workspaces/<id>/series`, so a link opens the same one for a colleague. `/` leads to the personal workspace.
- **The screen for members shows everyone the same lists,** and only owners the buttons. Whether a person is one is said by `can_manage` in the answer of the API, and `can_edit` says who may add data such as a new series, so that the table above stays the only place with the rule. An owner who gives up their own role or leaves is asked first, because only another owner can undo it.

### Series

- **Owners and Editors of the workspace create series.** Whoever creates one is its owner. Who sees and changes it is described in ["Access to a series"](#access-to-a-series).
- **A series has up to 50 equal parameters, also none,** and the API has no field for a main one.
- **One version for the whole series.** Two people who change it at the same time, also two different parameters, do not overwrite each other: the second one gets 409 with `edit_conflict`.
- **A parameter names its quantity and a unit of it,** see ["Quantities and units"](#quantities-and-units). A plain number, such as x, is the quantity `number` with the unit `1`. A unit that does not fit is refused with `unit_mismatch` next to the field.
- **The unit of a parameter never changes,** because that would change what every value means. A parameter with a wrong unit is removed and added again.
- **Removing a parameter also removes its values, but only as many as the person agreed to.** The request names their number. If it is another one by now, the answer is 409 with `parameter_has_values`, and nothing is removed. A value that was only changed meanwhile is not noticed. The event keeps the values, and the history of each sample shows it.
- **A new series is created with the whole list of its steps,** as the person put it together: which steps there are, their order, what each is done on, what it waits for and which are optional. The list can be empty. The API checks it like that of a template.
- **A template is only where the list starts.** The web app copies its steps (`/step-templates` of a workspace) into the form, where steps can be added, removed, renamed and moved. A step of any type can be added, also a second one of the same type. The template may say how such an extra step fits in. If it does not, the step is as its type says and waits for nothing. So nothing that changes in the template meanwhile reaches the series unseen.
- **The order of the steps says nothing about what each waits for.** Moving one changes only the order. It is dragged by its handle, and the menu of the handle does the same from the keyboard and without dragging. If a step is removed in the form, the steps that waited for it wait for what it waited for. Adding it again restores that. Choosing in the form what a step waits for comes with [#48](https://github.com/pdasya/sample-hub/issues/48), and changing the steps of an existing series with [#84](https://github.com/pdasya/sample-hub/issues/84) and [#85](https://github.com/pdasya/sample-hub/issues/85).
- **Every workspace has its own step templates.** A new one starts with "Crystals", the default, and "Sintered samples". Owners and Editors change everything in them, delete them and add others. A change made there stays in that workspace, and a later change of the ready templates in the code does not reach it.
- **A template is saved as a whole,** with its name, whether it is the default, and the list of steps. So copying one, or saving the steps of a series as one, needs no route of its own: the web app sends the steps under a new name. The screen comes with [#246](https://github.com/pdasya/sample-hub/issues/246).
- **Steps that wait for each other in a circle are refused** with `circular_steps`. Two people who change the same template do not overwrite each other: the second one gets 409 with `edit_conflict`.
- **A series gets copies of the steps,** so a changed or deleted template does not change it.
- **A formula is kept as typed, and refused if it cannot be read** (`shared/formula.py`). The answer has a code for the reason and the place in the text. It is read by our own code, because it can have variables, as in `Bi2-xSbxTe3`. These are x, y, z and Greek letters. Any other needs an underscore before the amount, as in `Bi_{2-a}Sb_aTe3`, so that a mistyped element is not taken for a variable.
- **A formula can name several substances:** a sum such as `(1-x)PbTe-xSrTe`, additions such as `Bi2Te3 + 1 wt% Cu`, doping such as `SnSe:Na,Ag`, and a hydrate such as `CuSO4·5H2O`. `check_formula()` returns them one by one.
- **A minus or plus can also belong to an amount.** `Bi2Te3-xSex` is one substance with 3-x of tellurium. The sign separates two substances if there is a space before it, if an element follows it, if a percentage follows it, or if a number or the same variable stands before both substances, as in `(1-x)Bi2Te3-xSb2Te3`. `(1-x)SrTiO3-δ` is one substance. So `Bi2Te3-xSb2Te3` is read as one substance; `Bi2Te3 - xSb2Te3` is two. `(1-x)La3-xTe4` cannot be told apart and is read as two; `(1-x)La_{3-x}Te4` is one.
- **Nothing is calculated from a formula yet.** The substances to weigh ([#66](https://github.com/pdasya/sample-hub/issues/66)) and the nominal composition ([#67](https://github.com/pdasya/sample-hub/issues/67)) will need what the notation leaves open: whether at.% and mol% count the added substance itself, what a % without a word means, and which site a dopant takes. `(Bi,Sb)2Te3` and `SnSe:Na` name no amounts at all. That has to be asked for, not guessed.
- **What a formula cannot say:** charges, vacancies and a sum inside brackets. With a point instead of the dot, `CuSO4.5H2O` is read as 4.5 oxygen atoms. Nobody checks that a variable is also a parameter: an unknown deviation such as δ is none, and a parameter can have a longer name.

### Creating samples

- **One request creates a whole grid.** It has the values of each parameter, and the server creates one sample for each combination of them, except those that the request leaves out. The last parameter changes first, so 20 compositions at 5 temperatures give `ABC-001` to `ABC-005` for the first composition.
- **The IDs come from a pattern** such as `ABC-###`, where each `#` is a digit of the number. A combination that is left out takes no number. A request can start at any number, to go on with a series.
- **All samples are created, or none.** If some IDs are taken, the answer is 409 with `labels_taken` and names each of them. The database decides that while it saves, so two people who use the same IDs at the same moment do not get half a series each. IDs are unique in the whole workspace, so the answer can show that a series closed to this person has one.
- **A new series can bring its first samples along** (`samples` of `POST .../series`). Then both are saved in one transaction, or neither. The form for a new series uses this, so a taken ID does not leave an empty series behind. There the request names a parameter by its place in the list, because it has no ID yet.
- **Taken IDs can be asked for before saving** (`GET /api/workspaces/{workspace_id}/taken-sample-labels`). The form does this while the IDs are typed. It reserves nothing: the answer to saving decides. Only those who may add data to the workspace can ask, because the answer, like `labels_taken`, includes the IDs in closed series.
- **The form turns a range into values itself** and calculates them exactly, as whole numbers with decimal places: 0 to 0.3 in steps of 0.1 gives 0.3, not 0.30000000000000004. It shows each combination with its number. That preview has to count as the API does, with the last parameter changing first. A parameter without values stays unknown in the samples, and a series without any values, or with every combination left out, starts without samples. A combination that is left out stays out when another parameter gets values.
- **The request names the `version` of the series,** so that nobody fills a grid whose parameters were changed meanwhile. Creating samples does not raise it.
- **Values are sent as text,** because a JSON number would turn `0.10` into `0.1`. They are in the unit of the parameter. One that double precision cannot hold is refused.
- **A combination can occur again in a later request,** for a repeated synthesis, but not twice in one.
- **Shared fields can be copied from a sample of any series that the person sees:** the storage place, the tags and the person in charge, if that person sees the new series. The composition is not copied, because it depends on the parameters, nor the synthesis or the reason for dropping.
- **At most 1000 combinations at a time,** those that are left out included. All of them are written in one transaction, with one event.

### Matrix

- **One request returns the whole series** (`GET .../series/{series_id}/matrix`): the series with its parameters and steps, every sample with its values and its status at every step, and the percentages of the series, of each step and of each sample. The matrix, the parameter grid and the export are to read the same answer, so that they cannot differ.
- **Nothing is calculated for it.** The statuses, the percentages and what a step waits for come from `find_progress()` (`shared/progress/series.py`).
- **`waits_for` of a cell says what holds it up.** An empty list means that the step can be done now, and null that nothing is left to do.
- **Hidden steps are left out,** and dropped samples stay in, with their reason and without a percentage.
- **The cells of a sample have no step ID.** They are in the order of the steps of the matrix, which keeps the answer small.
- **There are no pages and no filters.** The number of queries does not depend on the number of samples, and the web app filters and sorts what it has.
- **Measured on 2026-12-26** with invented samples that have 3 parameter values and 2 crystals each. This is the median of 12 requests in the test client, without a network, on a cloud machine with 4 processor cores and PostgreSQL 18.7 in a container:

  | Samples × steps | Attempts | Time   | Size   | Compressed with gzip |
  | --------------- | -------- | ------ | ------ | -------------------- |
  | 100 × 9         | 800      | 0.04 s | 89 kB  | 4 kB                 |
  | 500 × 20        | 10,000   | 0.17 s | 726 kB | 21 kB                |
  | 500 × 20        | 20,000   | 0.25 s | 573 kB | 20 kB                |

- **The web app draws all rows,** without pages and without leaving out those outside the frame. So the browser finds every sample with its own search, and printing has all of them. TanStack Table provides the columns and rows; its features for filtering and sorting are not switched on yet. The table scrolls inside its own frame, because only then can both the header and the sample IDs stay in place.
- **Measured on 2026-12-27** in headless Chromium with the production build and invented data, on the same kind of cloud machine as above. The browser got a made-up answer instead of waiting for the API, whose time is in the table above. A real series of 100 × 5, loaded from the API, opened in 0.13 s. Opening is the time from the click in the list to the drawn table, the middle one of 3; scrolling is the median time between two frames, and the longest one. The processor of a slow computer was imitated by slowing it down 4 times:

  | Samples × steps | Opening | Opening, slow | Scrolling     | Scrolling, slow |
  | --------------- | ------- | ------------- | ------------- | --------------- |
  | 100 × 9         | 0.19 s  | 0.42 s        | 17 ms, 29 ms  | 17 ms, 18 ms    |
  | 500 × 20        | 0.59 s  | 2.5 s         | 17 ms, 147 ms | 18 ms, 205 ms   |

- **A cell opens a panel, which loads its own details** (`GET .../series/{series_id}/samples/{sample_id}/steps/{step_id}`): every attempt with its person and date, those in history included, for each piece separately. So the answer for the whole matrix stays small. The API also says which pieces gave the cell its status (`decides_status()` in `shared/progress/cells.py`); the web app does not work it out. A piece that was replaced, such as a pellet after its sintering was repeated, has no status. No column says that: `find_replaced_pieces()` takes it from the attempts, which are then all in history.
- **The panel stands beside the matrix** from a window width of 80 rem, and lies over the page below that. When it closes, the chosen cell stays marked and has the focus, and the table is scrolled as before.
- **Every cell is a button.** With 500 × 20, measured as above, the matrix opens in about the same time as before, and choosing a cell takes 0.1 to 0.4 s, or 0.5 to 0.9 s on the slow computer. Most of that is the browser working out styles.
- **The keyboard walks the cells like a spreadsheet.** The table is an ARIA `grid` with one stop for the Tab key, which comes back to the last cell. The arrow keys, Home, End, PageUp and PageDown move between the cells of the steps, Ctrl with Home or End goes to the first or last one, and Enter opens the panel. At the edge an arrow key scrolls instead, which brings the parameters into sight. The names of the samples and the parameter values are not stops: a screen reader reads them with its own commands for tables. With 500 × 20, a step to the next cell takes about 0.03 s, or 0.1 to 0.3 s on the slow computer.
- **A status never depends on colour alone.** Each has its own sign, or an empty dashed box for a step that is still to do. The legend above the table names it, and the name of each cell for screen readers holds the sample, the step and the status.
- **Known limits.** The API does not compress its answers; that belongs to the proxy of the server, see [#119](https://github.com/pdasya/sample-hub/issues/119). The answer is put together from several queries, so a change that is saved in between can be in one part of it and not yet in another until it is loaded again. The panel of a cell reads the status and the attempts one after the other too, so the first route that changes attempts should make it read both from one snapshot. The percentages always count exactly the samples in the answer, and a parameter that is removed meanwhile is missing instead of looking empty.

### Access to a series

- **Every member of the workspace sees a new series, and only its owner changes it.** The owner can give members a role in it, open it for everyone to edit, or close it.
- **The roles are those of a workspace,** with the same table in `shared/access/roles.py`. In a series, managing means deciding who has access.

  | Role   | In a series                                                     |
  | ------ | --------------------------------------------------------------- |
  | Owner  | the person whose series it is. Sees, changes, decides on access |
  | Editor | sees and changes. Given by the owner                            |
  | Viewer | sees, also when the series is closed. Given by the owner        |

- **The higher role applies.** A person can have one directly, and one through the group: Viewer in a series that the group can see, Editor in one that is open for everyone to edit. So an Editor of a series can be a Viewer in the workspace.
- **Opening a series for everyone gives nobody more than their role in the workspace.** A Viewer there still only sees it, unless the owner of the series makes them an Editor.
- **An owner of the workspace has no special right to a series,** and does not see a closed one. Removing the owner of a closed series from the workspace does not open it either: its data stay, whoever has a role in it goes on working, and the owner has their access again when they come back. In a series that is not closed, the owners of the workspace are Editors while its owner is away. They cannot decide who has access, or a role that they give themselves would open the series to them after its owner has come back and closed it.
- **A closed series looks like one that does not exist:** it is in no list, and a link to it answers 404. Whoever has a role in it still sees it.
- **Whoever leaves the workspace loses their roles in its series,** so that they do not have them again after another invitation. The series they own stay theirs. A lower role in the workspace changes nothing about the roles in series.
- **`can_edit` and `can_manage` in the answer of the API tell the web app which buttons to show,** and the list of members says for each person where the role comes from.
- **Every route with a series in its path checks the access to it,** and a test fails for one that does not. A query across series filters with `open_series_ids()`. The right to change is checked again under the lock of the series, so a series that is closed in the meantime is not changed.
- **Known limits.** A closed series in which nobody has a role can be opened only by the administrator of the database if its owner does not come back. Nobody can give roles in a series whose owner is away. A change that is being saved at the moment when its author is removed from the workspace can still go through. A series cannot be given to another owner yet. In a personal workspace there is nobody to give a role to, so access cannot be changed there.

### Invitations

- **An owner invites an email address with a role.** The email brings a link that works for 7 days. On the page behind it a person accepts, and is in the workspace straight away, or declines.
- **Only an account with the invited address can answer.** Every account has a confirmed address, so it makes no difference whether it existed before. The API does not tell the owner whether it does.
- **The link is no secret key.** It holds the id of the invitation. Whoever has it sees the invited address, the workspace, the role and who sent it, but cannot join. That is why the page can say which address to sign in with. Once the invitation has ended, the link shows only how.
- **Whoever has to sign in, sign up or replace a password first comes back to the invitation,** with the invited address filled in. The way back travels in the history entry of the browser, so it is lost in another tab or browser. The link in the email still works there.
- **One open invitation for each address in a workspace.** Inviting again replaces it, which also sends the email again or changes the role. An invitation ends when it is accepted, declined, revoked or replaced, or after 7 days.
- **Someone who stops being an owner loses their open invitations too.** Otherwise they could come back as an owner through an invitation to another address of their own. All members see the list of open ones, and any owner can revoke them.
- **Nobody can be invited into a personal workspace.**
- **The email names only the confirmed address of the owner,** not their name or the workspace. Anyone can sign up and choose both, and could send their own text or link to strangers in our name. With a domain of their own, a person can still choose the part of the address before the `@`.
- **50 invitations by one person within a day,** for the same reason. They also count for the 5 emails to one mailbox within an hour, so an owner can notice that an address got other emails lately. The limit is for each account, and nothing limits how many accounts one person creates.
- **The email is a [stored job](#stored-jobs).** The list says when the mail server took it, so an owner sees if it did not.

### Email

- **`smtplib` of the standard library, in a thread**, so sending needs no dependency. Any provider with SMTP works. The connection is encrypted unless `SAMPLE_HUB_SMTP_SECURITY=none`, which is only for a mail server on the same machine.
- **An email of signing up or with a code is sent by the API after the change is saved, and not repeated.** If the mail server is down or the API restarts, it is lost, and the person requests a new code. Such an email is of no use later, and a code would have to be stored.
- **Every other email is sent by a [stored job](#stored-jobs),** because nobody would notice that it is missing.
- **Each email has two versions from one source,** plain text and HTML (`shared/email/content.py`). The HTML uses tables and styles on each element, because mail programs ignore most of modern CSS. The logo is a part of the email: pictures from the internet are often blocked and would tell when an email was opened.
- **The log names the kind of a failure,** without the address.
- **On a local machine** Mailpit catches every email and shows it at http://localhost:8025.

### Stored jobs

- **What must happen after a change is a job:** a row in PostgreSQL, saved in the same transaction as the change. So neither exists without the other. Procrastinate keeps the queue, and a separate process, the worker, runs it. It uses the code and the settings of the API but loads neither FastAPI nor the routes.
- **A job that fails is repeated 7 times,** after 1, 5 and 15 minutes and then after 1, 3, 6 and 12 hours, together almost a day. Stopping the worker in the middle of a job counts as one of them. An address that the mail server calls wrong is not tried again. Any other refusal is, because it can come from our own settings. A job that was given up stays in the table as `failed`, and the log says so. Nobody is told yet, see [#122](https://github.com/pdasya/sample-hub/issues/122).
- **A job can run twice,** for example if the worker is killed right after sending an email. So each one must do no harm the second time.
- **A job whose worker was killed starts again** within about five minutes, as soon as a worker runs. So does one that has been running for an hour, because then its end could not be saved. After 7 repeats it is given up.
- **A job holds only ids.** Email addresses, codes and tokens would stay in the table, in its backups and in the log. The worker looks them up when it runs the job.
- **A new version of the worker starts before the new API.** A worker gives up a job whose task it does not know.
- **Jobs write no events,** and their table `procrastinate_events` has nothing to do with the [event log](#event-log).

### Event log

- **The service writes the event**, not a database trigger, because only the service knows who acted and which changes belong to one action. It adds the event to the transaction of the change, so neither can be saved without the other.
- **One row is one action.** It lists every changed object with its old and new values, and separately the IDs of all samples it concerns, so that the history of one sample is found through an index.
- **The API cannot change or delete events.** It signs in to the database as `sample_hub_api`, which may only read and add them and cannot set their time. The migrations run as another role, which owns the tables. That role, and a superuser, can still change events: the log does not protect against the administrator of the database.
- **Written events are safe from a taken-over API, new ones are not.** It could add false events in anyone's name, or change data without an event.
- **Each installation needs its own PostgreSQL server.** Roles belong to the whole server, so two installations on one server would share `sample_hub_api` and its password.
- **Rights are granted per table**, in the migration that creates it. A forgotten grant shows up at once, because the tests use the rights of the API.
- **An account with events cannot be deleted**, so that it stays known who did what.

### Quantities and units

- **Quantities and units are rows in the database,** see [`quantities` and `units`](database.md#quantities-and-units). `GET /api/quantities` lists them for forms.
- **A value that a person typed is kept twice:** as typed, in the unit it was typed in, and converted to SI. The typed one is the original and is what a person sees again. The one in SI is for comparing, plotting and calculating, so nothing that calculates has to ask for the unit.
- **For parameter values the database converts,** in a trigger. The service only writes the typed value, so no code can forget the conversion or change one value without the other. Everywhere else `to_si()` and `from_si()` in `shared/quantities.py` do it, with the same factors. A test compares both for every unit.
- **A unit is accepted only together with its quantity.** `find_unit()` refuses µΩ·m for a Seebeck coefficient. It cannot notice a unit that fits but is the wrong one, such as V/K typed instead of µV/K.
- **The API converts for display, not the web app.** No route returns a measured value yet. A decimal number in an answer has its unit in the name of the field, or next to it in `unit`, or in `<name>_unit` if there are several. A test checks this for the fields of every `ResponseModel`. It skips whole numbers, which are mostly counts and versions, so their unit is checked in review.
- **Known limit.** A person cannot add a quantity or a unit; a migration does it.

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
