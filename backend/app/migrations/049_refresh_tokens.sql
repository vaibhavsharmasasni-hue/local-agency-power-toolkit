-- Phase 01: Durable refresh-token replay protection.
-- Migration 049: refresh_tokens table for single-use enforcement.
-- Replaces in-memory _used_refresh_tokens set with database persistence.

CREATE TABLE IF NOT EXISTS refresh_tokens (
    token VARCHAR(512) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    client_company_id VARCHAR(36) NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    expires_at DATETIME NOT NULL,
    is_used INTEGER NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS ix_refresh_tokens_user ON refresh_tokens(user_id);
CREATE INDEX IF NOT EXISTS ix_refresh_tokens_tenant ON refresh_tokens(client_company_id);
CREATE INDEX IF NOT EXISTS ix_refresh_tokens_expires ON refresh_tokens(expires_at);
CREATE INDEX IF NOT EXISTS ix_refresh_tokens_used ON refresh_tokens(is_used);
