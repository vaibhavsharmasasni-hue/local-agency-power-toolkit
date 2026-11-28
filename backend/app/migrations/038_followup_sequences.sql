-- Migration 038: followup_sequences table
-- Ordered sequences of follow-up templates for campaigns.

CREATE TABLE IF NOT EXISTS followup_sequences (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    campaign_id VARCHAR(36) NOT NULL,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    trigger_type VARCHAR(50) NOT NULL,
    trigger_conditions TEXT,
    max_steps INTEGER NOT NULL DEFAULT 5,
    stop_on_reply INTEGER NOT NULL DEFAULT 1,
    stop_on_meeting_booked INTEGER NOT NULL DEFAULT 1,
    status VARCHAR(50) NOT NULL DEFAULT 'DRAFT',
    created_by VARCHAR(36) NOT NULL,
    updated_by VARCHAR(36),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_sequence_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_sequence_campaign FOREIGN KEY (campaign_id)
        REFERENCES campaigns(id) ON DELETE CASCADE,
    CONSTRAINT uq_tenant_campaign_sequence_name UNIQUE (tenant_id, campaign_id, name)
);

CREATE INDEX IF NOT EXISTS ix_sequence_tenant_campaign
    ON followup_sequences (tenant_id, campaign_id);
CREATE INDEX IF NOT EXISTS ix_sequence_tenant_status
    ON followup_sequences (tenant_id, status);
