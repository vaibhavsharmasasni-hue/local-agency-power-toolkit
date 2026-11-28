-- Migration 036: campaign_schedules table
-- Recurring schedule for campaigns with timezone-aware execution.

CREATE TABLE IF NOT EXISTS campaign_schedules (
    id VARCHAR(36) PRIMARY KEY,
    campaign_id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    name VARCHAR(255) NOT NULL,
    cron_expression VARCHAR(100) NOT NULL,
    timezone VARCHAR(50) NOT NULL DEFAULT 'UTC',
    start_date TIMESTAMP,
    end_date TIMESTAMP,
    max_calls_per_window INTEGER NOT NULL DEFAULT 50,
    priority_boost INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    last_run_at TIMESTAMP,
    next_run_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_schedule_campaign FOREIGN KEY (campaign_id)
        REFERENCES campaigns(id) ON DELETE CASCADE,
    CONSTRAINT fk_schedule_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT uq_campaign_schedule_name UNIQUE (campaign_id, name)
);

CREATE INDEX IF NOT EXISTS ix_schedule_tenant_active_next
    ON campaign_schedules (tenant_id, is_active, next_run_at);
