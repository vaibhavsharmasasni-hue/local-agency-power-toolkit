-- Migration 028: consent_records table
-- Tenant-scoped consent records for communication permissions.

CREATE TABLE IF NOT EXISTS consent_records (
    id VARCHAR(36) PRIMARY KEY,
    contact_id VARCHAR(36) NOT NULL,
    prospect_id VARCHAR(36),
    client_id VARCHAR(36),
    tenant_id VARCHAR(36) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    status VARCHAR(50) NOT NULL DEFAULT 'UNKNOWN',
    provenance VARCHAR(50) NOT NULL DEFAULT 'THIRD_PARTY_SOURCE',
    purpose VARCHAR(50) NOT NULL DEFAULT 'SALES_OUTREACH',
    channel VARCHAR(50) NOT NULL DEFAULT 'VOICE',
    contact_value TEXT,
    contact_value_hash VARCHAR(64) NOT NULL,
    expires_at TIMESTAMP,
    preferred_window_start VARCHAR(5),
    preferred_window_end VARCHAR(5),
    timezone VARCHAR(50),
    revoked_at TIMESTAMP,
    revocation_reason TEXT,
    revoked_by VARCHAR(36),
    verified_at TIMESTAMP,
    verification_method VARCHAR(100),
    verification_reference VARCHAR(200),
    requires_human_approval INTEGER NOT NULL DEFAULT 0,
    approved_by VARCHAR(36),
    approved_at TIMESTAMP,
    notes TEXT,
    source_campaign_id VARCHAR(36),
    source_opportunity_id VARCHAR(36),
    CONSTRAINT fk_consent_records_contact FOREIGN KEY (contact_id)
        REFERENCES contacts(id) ON DELETE CASCADE,
    CONSTRAINT fk_consent_records_prospect FOREIGN KEY (prospect_id)
        REFERENCES prospect_companies(id) ON DELETE SET NULL,
    CONSTRAINT fk_consent_records_client FOREIGN KEY (client_id)
        REFERENCES client_companies(id) ON DELETE SET NULL,
    CONSTRAINT fk_consent_records_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_consent_records_contact
    ON consent_records (contact_id);
CREATE INDEX IF NOT EXISTS ix_consent_records_tenant
    ON consent_records (tenant_id);
CREATE INDEX IF NOT EXISTS ix_consent_records_status
    ON consent_records (status);
CREATE INDEX IF NOT EXISTS ix_consent_records_purpose
    ON consent_records (purpose);
CREATE INDEX IF NOT EXISTS ix_consent_records_channel
    ON consent_records (channel);
CREATE INDEX IF NOT EXISTS ix_consent_records_expires
    ON consent_records (expires_at);
