-- Migration 037: followup_templates table
-- Reusable follow-up templates for sales workflow automation.

CREATE TABLE IF NOT EXISTS followup_templates (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    campaign_id VARCHAR(36),
    name VARCHAR(100) NOT NULL,
    template_type VARCHAR(50) NOT NULL DEFAULT 'CUSTOM',
    channel VARCHAR(50) NOT NULL DEFAULT 'EMAIL',
    subject_template TEXT,
    body_template TEXT NOT NULL,
    variables TEXT,
    delay_hours INTEGER NOT NULL DEFAULT 24,
    priority INTEGER NOT NULL DEFAULT 50,
    conditions TEXT,
    status VARCHAR(50) NOT NULL DEFAULT 'DRAFT',
    version INTEGER NOT NULL DEFAULT 1,
    created_by VARCHAR(36) NOT NULL,
    updated_by VARCHAR(36),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_template_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_template_campaign FOREIGN KEY (campaign_id)
        REFERENCES campaigns(id) ON DELETE SET NULL,
    CONSTRAINT uq_tenant_template_name UNIQUE (tenant_id, name)
);

CREATE INDEX IF NOT EXISTS ix_template_tenant_type
    ON followup_templates (tenant_id, template_type);
CREATE INDEX IF NOT EXISTS ix_template_tenant_status
    ON followup_templates (tenant_id, status);
