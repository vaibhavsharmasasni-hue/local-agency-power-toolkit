CREATE TABLE IF NOT EXISTS sales_progression (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL,
    opportunity_id TEXT NOT NULL,
    current_stage TEXT NOT NULL,
    previous_stage TEXT,
    transition_reason TEXT,
    supporting_evidence TEXT,
    blocking_conditions TEXT,
    readiness_status TEXT,
    recommended_action TEXT,
    authorized_by TEXT,
    created_at TEXT NOT NULL,
    is_archived INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_sales_progression_tenant_opp
    ON sales_progression (client_company_id, opportunity_id);
