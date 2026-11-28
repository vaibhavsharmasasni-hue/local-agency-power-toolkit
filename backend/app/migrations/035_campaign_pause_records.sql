-- Migration 035: campaign_pause_records table
-- Campaign pause/emergency stop records for job cancellation.

CREATE TABLE IF NOT EXISTS campaign_pause_records (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    campaign_id VARCHAR(36) NOT NULL,
    pause_type VARCHAR(50) NOT NULL,
    reason TEXT,
    affected_job_count INTEGER NOT NULL DEFAULT 0,
    cancelled_job_ids TEXT,
    initiated_by VARCHAR(36) NOT NULL,
    resolved INTEGER NOT NULL DEFAULT 0,
    resolved_at TIMESTAMP,
    resolved_by VARCHAR(36),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_pause_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_pause_campaign FOREIGN KEY (campaign_id)
        REFERENCES campaigns(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_pause_campaign_resolved
    ON campaign_pause_records (campaign_id, resolved);
