-- Migration 039: followup_sequence_steps table
-- Individual steps in follow-up sequences.

CREATE TABLE IF NOT EXISTS followup_sequence_steps (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    sequence_id VARCHAR(36) NOT NULL,
    template_id VARCHAR(36) NOT NULL,
    step_number INTEGER NOT NULL,
    delay_hours_override INTEGER,
    conditions TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_step_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_step_sequence FOREIGN KEY (sequence_id)
        REFERENCES followup_sequences(id) ON DELETE CASCADE,
    CONSTRAINT fk_step_template FOREIGN KEY (template_id)
        REFERENCES followup_templates(id) ON DELETE CASCADE,
    CONSTRAINT uq_sequence_step_number UNIQUE (sequence_id, step_number)
);

CREATE INDEX IF NOT EXISTS ix_step_sequence_order
    ON followup_sequence_steps (sequence_id, step_number);
