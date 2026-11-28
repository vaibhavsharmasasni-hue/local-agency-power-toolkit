-- Migration 033: scheduled_call_jobs table
-- Durable scheduled call jobs with idempotency and retry control.

CREATE TABLE IF NOT EXISTS scheduled_call_jobs (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    campaign_id VARCHAR(36) NOT NULL,
    contact_id VARCHAR(36) NOT NULL,
    opportunity_id VARCHAR(36),
    scheduled_at TIMESTAMP NOT NULL,
    timezone VARCHAR(50) NOT NULL DEFAULT 'UTC',
    job_type VARCHAR(50) NOT NULL DEFAULT 'OUTBOUND_CALL',
    priority INTEGER NOT NULL DEFAULT 50,
    sequence_number INTEGER NOT NULL DEFAULT 0,
    direction VARCHAR(20) NOT NULL DEFAULT 'outbound',
    phone_number VARCHAR(50) NOT NULL,
    language VARCHAR(10) NOT NULL DEFAULT 'en',
    max_attempts INTEGER NOT NULL DEFAULT 3,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    cooldown_duration_hours INTEGER NOT NULL DEFAULT 24,
    last_attempt_at TIMESTAMP,
    last_error TEXT,
    idempotency_key VARCHAR(100) NOT NULL UNIQUE,
    status VARCHAR(50) NOT NULL DEFAULT 'SCHEDULED',
    permission_checked_at TIMESTAMP,
    permission_result TEXT,
    consent_record_id VARCHAR(36),
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    call_id VARCHAR(36),
    cancelled_at TIMESTAMP,
    cancellation_reason TEXT,
    cancelled_by VARCHAR(36),
    created_by VARCHAR(36) NOT NULL,
    updated_by VARCHAR(36),
    job_metadata TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_jobs_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_jobs_campaign FOREIGN KEY (campaign_id)
        REFERENCES campaigns(id) ON DELETE CASCADE,
    CONSTRAINT fk_jobs_contact FOREIGN KEY (contact_id)
        REFERENCES contacts(id) ON DELETE CASCADE,
    CONSTRAINT uq_tenant_idempotency_key UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS ix_job_tenant_status_scheduled
    ON scheduled_call_jobs (tenant_id, status, scheduled_at);
CREATE INDEX IF NOT EXISTS ix_job_campaign_status
    ON scheduled_call_jobs (campaign_id, status);
CREATE INDEX IF NOT EXISTS ix_job_contact_status
    ON scheduled_call_jobs (contact_id, status);
CREATE INDEX IF NOT EXISTS ix_job_priority_scheduled
    ON scheduled_call_jobs (priority, scheduled_at);
