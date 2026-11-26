-- Migration 019: Negotiation Intelligence & Commercial Guardrails
-- Week 4 - Command 019-R7 (SE-07)

CREATE TABLE IF NOT EXISTS negotiation_policy (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    product_service_catalog_id TEXT REFERENCES client_product_service_catalog(id) ON DELETE SET NULL,
    base_price REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'INR',
    pricing_unit TEXT,
    max_discount_percent REAL NOT NULL DEFAULT 0.0,
    min_approved_price REAL NOT NULL,
    approved_payment_terms TEXT,
    contract_duration_months INTEGER,
    offer_validity_days INTEGER,
    approved_concessions TEXT NOT NULL DEFAULT '[]',
    commercial_restrictions TEXT NOT NULL DEFAULT '[]',
    human_approval_threshold REAL,
    knowledge_version TEXT,
    status TEXT NOT NULL DEFAULT 'APPROVED',
    audit_history TEXT NOT NULL DEFAULT '[]',
    version_history TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS negotiation_record (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    negotiation_policy_id TEXT REFERENCES negotiation_policy(id) ON DELETE SET NULL,
    conversation_session_id TEXT REFERENCES conversation_session(id) ON DELETE SET NULL,
    conversation_turn_id TEXT REFERENCES conversation_turn(id) ON DELETE SET NULL,
    objection_record_id TEXT REFERENCES objection_record(id) ON DELETE SET NULL,
    request_type TEXT NOT NULL DEFAULT 'UNKNOWN',
    customer_request TEXT NOT NULL,
    requested_price REAL,
    requested_discount_percent REAL,
    calculated_price REAL,
    calculated_discount_percent REAL,
    disposition TEXT NOT NULL DEFAULT 'INSUFFICIENT_INFORMATION',
    suggested_alternative TEXT,
    required_approvals TEXT NOT NULL DEFAULT '[]',
    supporting_evidence TEXT NOT NULL DEFAULT '[]',
    missing_information TEXT NOT NULL DEFAULT '[]',
    recommended_action TEXT,
    status TEXT NOT NULL DEFAULT 'CUSTOMER_REQUEST',
    approval_actor TEXT,
    approval_timestamp TEXT,
    knowledge_version TEXT,
    policy_version TEXT,
    audit_history TEXT NOT NULL DEFAULT '[]',
    version_history TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_np_client_company ON negotiation_policy(client_company_id);
CREATE INDEX IF NOT EXISTS idx_np_status ON negotiation_policy(status);
CREATE INDEX IF NOT EXISTS idx_nr_client_company ON negotiation_record(client_company_id);
CREATE INDEX IF NOT EXISTS idx_nr_policy ON negotiation_record(negotiation_policy_id);
CREATE INDEX IF NOT EXISTS idx_nr_disposition ON negotiation_record(disposition);
CREATE INDEX IF NOT EXISTS idx_nr_status ON negotiation_record(status);
CREATE INDEX IF NOT EXISTS idx_nr_created_at ON negotiation_record(created_at);