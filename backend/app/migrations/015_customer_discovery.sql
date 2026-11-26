-- Migration 015: Customer Discovery & Requirement Analysis
-- Week 4 - Command 019-R3 (SE-03)
-- Structured, evidence-grounded customer discovery engine

CREATE TABLE IF NOT EXISTS customer_discovery (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    sales_opportunity_context_id TEXT REFERENCES sales_opportunity_context(id) ON DELETE SET NULL,
    sales_preparation_session_id TEXT REFERENCES sales_preparation_session(id) ON DELETE SET NULL,
    research_candidate_id TEXT,
    business_situation TEXT NOT NULL DEFAULT '{}',
    business_problems TEXT NOT NULL DEFAULT '{}',
    requirements TEXT NOT NULL DEFAULT '{}',
    commercial_context TEXT NOT NULL DEFAULT '{}',
    discovery_questions TEXT NOT NULL DEFAULT '[]',
    evidence_provenance TEXT NOT NULL DEFAULT '[]',
    discovery_readiness TEXT NOT NULL DEFAULT 'DISCOVERY_NOT_STARTED',
    version INTEGER NOT NULL DEFAULT 1,
    version_history TEXT NOT NULL DEFAULT '[]',
    audit_history TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_cd_client_company ON customer_discovery(client_company_id);
CREATE INDEX IF NOT EXISTS idx_cd_opportunity ON customer_discovery(sales_opportunity_context_id);
CREATE INDEX IF NOT EXISTS idx_cd_session ON customer_discovery(sales_preparation_session_id);
CREATE INDEX IF NOT EXISTS idx_cd_readiness ON customer_discovery(discovery_readiness);
CREATE INDEX IF NOT EXISTS idx_cd_created_at ON customer_discovery(created_at);