-- Migration 041: audit_logs table
-- Immutable audit log for security-critical events.

CREATE TABLE IF NOT EXISTS audit_logs (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    action VARCHAR(50) NOT NULL,
    resource_type VARCHAR(50) NOT NULL,
    resource_id VARCHAR(36) NOT NULL,
    changes TEXT,
    ip_address VARCHAR(45),
    user_agent TEXT,
    integrity_hash VARCHAR(64) NOT NULL,
    timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_logs_user FOREIGN KEY (user_id)
        REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_audit_user_action
    ON audit_logs (user_id, action);
CREATE INDEX IF NOT EXISTS ix_audit_resource
    ON audit_logs (resource_type, resource_id);
CREATE INDEX IF NOT EXISTS ix_audit_timestamp
    ON audit_logs (timestamp);
CREATE INDEX IF NOT EXISTS ix_audit_integrity
    ON audit_logs (integrity_hash);
