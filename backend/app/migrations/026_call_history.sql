-- Migration 026: call_records table for simulated call history and audit.
-- Tenant-scoped persistent records of inbound and outbound calls.

CREATE TABLE IF NOT EXISTS call_records (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    direction VARCHAR(20) NOT NULL,
    call_id VARCHAR(36) NOT NULL UNIQUE,
    provider_event_id VARCHAR(100),
    contact_id VARCHAR(36),
    campaign_id VARCHAR(36),
    opportunity_id VARCHAR(36),
    consent_record_id VARCHAR(36),
    escalation_id VARCHAR(36),
    follow_up_id VARCHAR(36),
    initiated_at TIMESTAMP,
    connected_at TIMESTAMP,
    ended_at TIMESTAMP,
    duration_seconds INTEGER,
    outcome VARCHAR(50) NOT NULL DEFAULT 'UNKNOWN',
    disposition_notes TEXT,
    transcript TEXT,
    transcript_authorized INTEGER NOT NULL DEFAULT 0,
    dnc_checked INTEGER NOT NULL DEFAULT 0,
    consent_verified INTEGER NOT NULL DEFAULT 0,
    business_hours_verified INTEGER NOT NULL DEFAULT 0,
    created_by VARCHAR(36) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_call_records_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_call_records_contact FOREIGN KEY (contact_id)
        REFERENCES contacts(id) ON DELETE SET NULL,
    CONSTRAINT fk_call_records_campaign FOREIGN KEY (campaign_id)
        REFERENCES campaigns(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_call_record_tenant_direction
    ON call_records (tenant_id, direction);

CREATE INDEX IF NOT EXISTS ix_call_record_tenant_outcome
    ON call_records (tenant_id, outcome);

CREATE INDEX IF NOT EXISTS ix_call_record_tenant_created
    ON call_records (tenant_id, created_at);

CREATE INDEX IF NOT EXISTS ix_call_record_contact
    ON call_records (contact_id);

CREATE INDEX IF NOT EXISTS ix_call_record_campaign
    ON call_records (campaign_id);

CREATE INDEX IF NOT EXISTS ix_call_record_provider_id
    ON call_records (provider_event_id);
