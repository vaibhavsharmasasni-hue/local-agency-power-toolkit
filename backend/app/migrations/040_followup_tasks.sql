-- Migration 040: followup_tasks table
-- Instantiated follow-up tasks for specific contacts/opportunities.

CREATE TABLE IF NOT EXISTS followup_tasks (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    campaign_id VARCHAR(36),
    sequence_id VARCHAR(36),
    template_id VARCHAR(36),
    contact_id VARCHAR(36) NOT NULL,
    opportunity_id VARCHAR(36),
    channel VARCHAR(50) NOT NULL,
    subject TEXT,
    body TEXT NOT NULL,
    variables_used TEXT,
    scheduled_at TIMESTAMP NOT NULL,
    timezone VARCHAR(50) NOT NULL DEFAULT 'UTC',
    status VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    executed_at TIMESTAMP,
    execution_result TEXT,
    error_message TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    max_retries INTEGER NOT NULL DEFAULT 3,
    created_by VARCHAR(36) NOT NULL,
    updated_by VARCHAR(36),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_task_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_task_campaign FOREIGN KEY (campaign_id)
        REFERENCES campaigns(id) ON DELETE SET NULL,
    CONSTRAINT fk_task_sequence FOREIGN KEY (sequence_id)
        REFERENCES followup_sequences(id) ON DELETE SET NULL,
    CONSTRAINT fk_task_template FOREIGN KEY (template_id)
        REFERENCES followup_templates(id) ON DELETE SET NULL,
    CONSTRAINT fk_task_contact FOREIGN KEY (contact_id)
        REFERENCES contacts(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_task_tenant_contact
    ON followup_tasks (tenant_id, contact_id);
CREATE INDEX IF NOT EXISTS ix_task_tenant_status_scheduled
    ON followup_tasks (tenant_id, status, scheduled_at);
CREATE INDEX IF NOT EXISTS ix_task_sequence
    ON followup_tasks (sequence_id);
CREATE INDEX IF NOT EXISTS ix_task_campaign
    ON followup_tasks (campaign_id);
