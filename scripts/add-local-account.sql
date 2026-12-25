-- An invented person to sign in with on a local machine: person@example.com, invented-password.
-- The password is public, so never run this on a server.
WITH account AS (
    INSERT INTO accounts (name, email)
    VALUES ('Invented Person', 'person@example.com')
    ON CONFLICT (lower(email)) DO NOTHING
    RETURNING id
)
INSERT INTO account_passwords (account_id, password_hash)
SELECT id, '$argon2id$v=19$m=65536,t=3,p=4$kDMKXNp1CLbppVg+0X5Vww$eiw3M+ZO9il4YDgAeAy8FiIaMD8Jw4uv65dOjZTkhH4'
FROM account;
