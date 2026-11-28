-- Migration 031: webhook_endpoints table
-- Webhook endpoint configuration with encrypted secrets.

CREATE TABLE IF NOT EXISTS webhook_endpoints (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    name VARCHAR(100) NOT NULL,
    url VARCHAR(500) NOT NULL,
    events TEXT NOT NULL,
    secret_encrypted VARCHAR(500) NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    retry_policy TEXT,
    created_by VARCHAR(36) NOT NULL,
    updated_by VARCHAR(36),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_webhook_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT uq_tenant_webhook_name UNIQUE (tenant_id, name)
);

CREATE INDEX IF NOT EXISTS ix_webhook_tenant_active
    ON webhook_endpoints (tenant_id, active);
