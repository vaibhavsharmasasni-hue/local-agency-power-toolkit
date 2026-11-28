-- Migration 030: call_recordings table
-- Call recording metadata for simulated calls.

CREATE TABLE IF NOT EXISTS call_recordings (
    id VARCHAR(36) PRIMARY KEY,
    call_id VARCHAR(36) NOT NULL,
    format VARCHAR(10) NOT NULL DEFAULT 'wav',
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    storage_path VARCHAR(500) NOT NULL,
    encryption_key_id VARCHAR(100),
    is_encrypted INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ix_recording_call_idx UNIQUE (call_id)
);

CREATE INDEX IF NOT EXISTS ix_recording_call
    ON call_recordings (call_id);
CREATE INDEX IF NOT EXISTS ix_recording_created
    ON call_recordings (created_at);
