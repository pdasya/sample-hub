-- An invented person to sign in with on a local machine: person@example.com, invented-password.
-- The password is public, so never run this on a server.
WITH account AS (
    INSERT INTO accounts (name, email)
    VALUES ('Invented Person', 'person@example.com')
    ON CONFLICT (lower(email)) DO NOTHING
    RETURNING id, name, email
), workspace AS (
    INSERT INTO workspaces (personal_account_id)
    SELECT id FROM account
    RETURNING id, personal_account_id
), event AS (
    INSERT INTO events (action, changes, sample_ids)
    SELECT
        'account.created',
        jsonb_build_array(
            jsonb_build_object(
                'kind', 'account',
                'id', account.id,
                'old', NULL,
                'new', jsonb_build_object('name', name, 'email', email)
            ),
            jsonb_build_object(
                'kind', 'workspace',
                'id', workspace.id,
                'old', NULL,
                'new', jsonb_build_object('personal_account_id', personal_account_id)
            )
        ),
        '{}'
    FROM account
    JOIN workspace ON personal_account_id = account.id
)
INSERT INTO account_passwords (account_id, password_hash)
SELECT id, '$argon2id$v=19$m=65536,t=3,p=4$kDMKXNp1CLbppVg+0X5Vww$eiw3M+ZO9il4YDgAeAy8FiIaMD8Jw4uv65dOjZTkhH4'
FROM account;

-- The database has put step templates into the workspace. Only now can a query see them.
INSERT INTO events (action, changes, sample_ids)
SELECT
    'step_template.copied',
    jsonb_agg(
        jsonb_build_object(
            'kind', 'step_template',
            'id', step_templates.id,
            'old', NULL,
            'new', jsonb_build_object(
                'workspace_id', workspace_id,
                'name', step_templates.name,
                'is_default', is_default
            )
        )
        ORDER BY step_templates.id
    ),
    '{}'
FROM step_templates
JOIN workspaces ON workspaces.id = workspace_id
JOIN accounts ON accounts.id = personal_account_id
WHERE accounts.email = 'person@example.com'
    AND NOT EXISTS (
        SELECT FROM events
        WHERE changes @> jsonb_build_array(jsonb_build_object('id', step_templates.id))
    )
HAVING count(*) > 0;
