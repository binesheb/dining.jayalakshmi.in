BEGIN;
CREATE TABLE IF NOT EXISTS dining_vendor.identities (
 subject text PRIMARY KEY, username text NOT NULL UNIQUE CHECK(username=lower(username) AND length(username) BETWEEN 3 AND 100), password_hash text NOT NULL, enabled boolean NOT NULL DEFAULT true
);
CREATE TABLE IF NOT EXISTS dining_vendor.sessions (
 token_hash text PRIMARY KEY, subject text NOT NULL REFERENCES dining_vendor.identities(subject), expires_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS dining_vendor.login_attempts (
 username text NOT NULL, attempted_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS vendor_attempt_lookup ON dining_vendor.login_attempts(username,attempted_at);
COMMIT;
