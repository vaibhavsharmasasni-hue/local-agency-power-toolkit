-- Migration 025: users table for application authentication and authorization.
-- Provides user management with roles: ADMIN, MANAGER, USER, AGENT.
-- Tenant-scoped via client_company_id.

CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    email VARCHAR(255) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'USER',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_users_tenant FOREIGN KEY (client_company_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT uq_user_tenant_email UNIQUE (client_company_id, email)
);

CREATE INDEX IF NOT EXISTS ix_users_tenant
    ON users (client_company_id);

CREATE INDEX IF NOT EXISTS ix_users_email
    ON users (email);