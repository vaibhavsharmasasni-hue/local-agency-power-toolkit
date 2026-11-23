-- Migration 003: reviewer accounts for local-development human review.
-- Command 018-R8. LOCAL-DEVELOPMENT ONLY. No default users are seeded;
-- accounts are created via a trusted CLI enrollment procedure.

CREATE TABLE IF NOT EXISTS reviewer_accounts (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    username VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'reviewer',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT uq_reviewer_tenant_username UNIQUE (client_company_id, username),
    CONSTRAINT fk_reviewer_tenant FOREIGN KEY (client_company_id)
        REFERENCES client_companies(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_reviewer_accounts_tenant
    ON reviewer_accounts (client_company_id);