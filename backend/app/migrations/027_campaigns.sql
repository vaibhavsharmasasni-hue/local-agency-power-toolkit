-- Migration 027: campaigns table
-- Tenant-scoped campaign configuration for simulated calls.

CREATE TABLE IF NOT EXISTS campaigns (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    purpose VARCHAR(100) NOT NULL,
    client_company_id VARCHAR(36) NOT NULL,
    approved_opportunity_cohort TEXT,
    mode VARCHAR(50) NOT NULL DEFAULT 'SIMULATION_ONLY',
    status VARCHAR(50) NOT NULL DEFAULT 'DRAFT',
    calling_preference VARCHAR(50) NOT NULL DEFAULT 'BUSINESS_HOURS',
    custom_window_start VARCHAR(5),
    custom_window_end VARCHAR(5),
    timezone VARCHAR(50) NOT NULL DEFAULT 'UTC',
    primary_language VARCHAR(10) NOT NULL DEFAULT 'en',
    supported_languages TEXT,
    priority_rule VARCHAR(50) NOT NULL DEFAULT 'SCORE_DESC',
    max_attempts_per_contact INTEGER NOT NULL DEFAULT 3,
    cooldown_duration_hours INTEGER NOT NULL DEFAULT 24,
    escalation_policy VARCHAR(50) NOT NULL DEFAULT 'QUEUE_FOR_REVIEW',
    escalation_contact_ids TEXT,
    budget_limit REAL,
    budget_spent REAL NOT NULL DEFAULT 0.0,
    budget_currency VARCHAR(3) NOT NULL DEFAULT 'INR',
    pause_reason TEXT,
    termination_reason TEXT,
    emergency_stop_at TIMESTAMP,
    requires_approval INTEGER NOT NULL DEFAULT 1,
    approved_by VARCHAR(36),
    approved_at TIMESTAMP,
    created_by VARCHAR(36) NOT NULL,
    updated_by VARCHAR(36),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_campaigns_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_campaigns_client FOREIGN KEY (client_company_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT uq_tenant_campaign_name UNIQUE (tenant_id, name)
);

CREATE INDEX IF NOT EXISTS ix_campaign_tenant_status
    ON campaigns (tenant_id, status);

CREATE INDEX IF NOT EXISTS ix_campaign_client_status
    ON campaigns (client_company_id, status);
