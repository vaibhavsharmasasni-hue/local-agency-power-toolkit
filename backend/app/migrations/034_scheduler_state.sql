-- Migration 034: scheduler_state table
-- Scheduler worker state for restart recovery.

CREATE TABLE IF NOT EXISTS scheduler_state (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    worker_id VARCHAR(100) NOT NULL,
    claimed_job_ids TEXT,
    last_heartbeat TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active INTEGER NOT NULL DEFAULT 1,
    jobs_processed INTEGER NOT NULL DEFAULT 0,
    jobs_failed INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_scheduler_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT uq_tenant_worker UNIQUE (tenant_id, worker_id)
);

CREATE INDEX IF NOT EXISTS ix_scheduler_tenant_active
    ON scheduler_state (tenant_id, is_active);
