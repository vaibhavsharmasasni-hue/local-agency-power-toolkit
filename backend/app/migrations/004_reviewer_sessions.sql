-- Migration 004: reviewer sessions for server-side revocation.
-- Command 018-R9. LOCAL-DEVELOPMENT ONLY.
-- Enables logout and password-change to revoke tokens server-side so a
-- copied session token cannot be replayed after logout.

CREATE TABLE IF NOT EXISTS reviewer_sessions (
    id VARCHAR(36) PRIMARY KEY,            -- jti (session id)
    reviewer_id VARCHAR(36) NOT NULL,
    client_company_id VARCHAR(36) NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_reviewer_sessions_reviewer
    ON reviewer_sessions (reviewer_id);
CREATE INDEX IF NOT EXISTS ix_reviewer_sessions_expires
    ON reviewer_sessions (expires_at);