-- Migration 021: Proposal Intelligence
-- Week 4 - Command 019-R8 (SE-08)

CREATE TABLE IF NOT EXISTS proposal (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    sales_opportunity_context_id TEXT REFERENCES sales_opportunity_context(id) ON DELETE SET NULL,
    customer_discovery_id TEXT REFERENCES customer_discovery(id) ON DELETE SET NULL,
    negotiation_record_id TEXT REFERENCES negotiation_record(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'DRAFT',
    currency TEXT NOT NULL DEFAULT 'INR',
    line_items TEXT NOT NULL DEFAULT '[]',
    subtotal_paise INTEGER,
    discount_paise INTEGER,
    tax_paise INTEGER,
    total_paise INTEGER,
    scope_of_work TEXT,
    deliverables TEXT NOT NULL DEFAULT '[]',
    exclusions TEXT NOT NULL DEFAULT '[]',
    approved_payment_terms TEXT,
    validity_days INTEGER,
    supporting_evidence TEXT NOT NULL DEFAULT '[]',
    approval_history TEXT NOT NULL DEFAULT '[]',
    version_history TEXT NOT NULL DEFAULT '[]',
    audit_history TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_prop_client_company ON proposal(client_company_id);
CREATE INDEX IF NOT EXISTS idx_prop_opportunity ON proposal(sales_opportunity_context_id);
CREATE INDEX IF NOT EXISTS idx_prop_status ON proposal(status);
CREATE INDEX IF NOT EXISTS idx_prop_created_at ON proposal(created_at);