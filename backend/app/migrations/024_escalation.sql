CREATE TABLE IF NOT EXISTS escalation_record (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL,
    customer_id TEXT,
    opportunity_id TEXT,
    originating_workflow TEXT NOT NULL,
    escalation_category TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'MEDIUM',
    reason TEXT NOT NULL,
    supporting_evidence TEXT,
    blocking_conditions TEXT,
    requested_action TEXT NOT NULL,
    required_permission TEXT NOT NULL,
    assigned_reviewer TEXT,
    status TEXT NOT NULL DEFAULT 'OPEN',
    created_at TEXT NOT NULL,
    resolved_at TEXT,
    resolution_history TEXT,
    is_archived INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_escalation_tenant_status
    ON escalation_record (client_company_id, status);
