-- Migration 016: Consultative Selling & Solution Matching
-- Week 4 - Command 019-R4 (SE-04)

CREATE TABLE IF NOT EXISTS solution_match (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    customer_discovery_id TEXT REFERENCES customer_discovery(id) ON DELETE SET NULL,
    sales_opportunity_context_id TEXT REFERENCES sales_opportunity_context(id) ON DELETE SET NULL,
    sales_preparation_session_id TEXT REFERENCES sales_preparation_session(id) ON DELETE SET NULL,
    product_service_catalog_id TEXT REFERENCES client_product_service_catalog(id) ON DELETE SET NULL,
    disposition TEXT NOT NULL DEFAULT 'INSUFFICIENT_INFORMATION',
    matched_requirements TEXT NOT NULL DEFAULT '[]',
    unmatched_requirements TEXT NOT NULL DEFAULT '[]',
    supporting_evidence TEXT NOT NULL DEFAULT '[]',
    proposed_benefit TEXT,
    known_limitations TEXT NOT NULL DEFAULT '[]',
    unresolved_dependencies TEXT NOT NULL DEFAULT '[]',
    clarification_questions TEXT NOT NULL DEFAULT '[]',
    human_approval_required INTEGER NOT NULL DEFAULT 1,
    match_score REAL NOT NULL DEFAULT 0.0,
    is_stale INTEGER NOT NULL DEFAULT 0,
    stale_reason TEXT,
    product_version TEXT,
    discovery_version INTEGER,
    matching_policy_version TEXT NOT NULL DEFAULT '1.0',
    audit_history TEXT NOT NULL DEFAULT '[]',
    version_history TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_sm_client_company ON solution_match(client_company_id);
CREATE INDEX IF NOT EXISTS idx_sm_discovery ON solution_match(customer_discovery_id);
CREATE INDEX IF NOT EXISTS idx_sm_disposition ON solution_match(disposition);
CREATE INDEX IF NOT EXISTS idx_sm_created_at ON solution_match(created_at);