-- Migration 020: Exact Monetary Persistence (Integer Minor Units / Paise)
-- Week 4 - Command 019-R7B
-- Converts Float monetary fields to Integer paise for exact arithmetic

-- Recreate negotiation_policy with integer monetary fields
CREATE TABLE IF NOT EXISTS negotiation_policy_new (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    product_service_catalog_id TEXT REFERENCES client_product_service_catalog(id) ON DELETE SET NULL,
    base_price_paise INTEGER NOT NULL,
    currency TEXT NOT NULL DEFAULT 'INR',
    pricing_unit TEXT,
    max_discount_percent REAL NOT NULL DEFAULT 0.0,
    min_approved_price_paise INTEGER NOT NULL,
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

-- Copy existing data (convert Float INR to integer paise)
INSERT INTO negotiation_policy_new (
    id, client_company_id, product_service_catalog_id,
    base_price_paise, currency, pricing_unit, max_discount_percent,
    min_approved_price_paise, approved_payment_terms, contract_duration_months,
    offer_validity_days, approved_concessions, commercial_restrictions,
    human_approval_threshold, knowledge_version, status, audit_history,
    version_history, is_active, created_at, updated_at
)
SELECT
    id, client_company_id, product_service_catalog_id,
    CAST(ROUND(base_price * 100) AS INTEGER),
    currency, pricing_unit, max_discount_percent,
    CAST(ROUND(min_approved_price * 100) AS INTEGER),
    approved_payment_terms, contract_duration_months,
    offer_validity_days, approved_concessions, commercial_restrictions,
    human_approval_threshold, knowledge_version, status, audit_history,
    version_history, is_active, created_at, updated_at
FROM negotiation_policy;

DROP TABLE negotiation_policy;
ALTER TABLE negotiation_policy_new RENAME TO negotiation_policy;

-- Recreate negotiation_record with integer monetary fields
CREATE TABLE IF NOT EXISTS negotiation_record_new (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    negotiation_policy_id TEXT REFERENCES negotiation_policy(id) ON DELETE SET NULL,
    conversation_session_id TEXT REFERENCES conversation_session(id) ON DELETE SET NULL,
    conversation_turn_id TEXT REFERENCES conversation_turn(id) ON DELETE SET NULL,
    objection_record_id TEXT REFERENCES objection_record(id) ON DELETE SET NULL,
    request_type TEXT NOT NULL DEFAULT 'UNKNOWN',
    customer_request TEXT NOT NULL,
    requested_price_paise INTEGER,
    requested_discount_percent REAL,
    calculated_price_paise INTEGER,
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

INSERT INTO negotiation_record_new (
    id, client_company_id, negotiation_policy_id, conversation_session_id,
    conversation_turn_id, objection_record_id, request_type, customer_request,
    requested_price_paise, requested_discount_percent, calculated_price_paise,
    calculated_discount_percent, disposition, suggested_alternative,
    required_approvals, supporting_evidence, missing_information,
    recommended_action, status, approval_actor, approval_timestamp,
    knowledge_version, policy_version, audit_history, version_history,
    is_active, created_at, updated_at
)
SELECT
    id, client_company_id, negotiation_policy_id, conversation_session_id,
    conversation_turn_id, objection_record_id, request_type, customer_request,
    CASE WHEN requested_price IS NOT NULL THEN CAST(ROUND(requested_price * 100) AS INTEGER) ELSE NULL END,
    requested_discount_percent,
    CASE WHEN calculated_price IS NOT NULL THEN CAST(ROUND(calculated_price * 100) AS INTEGER) ELSE NULL END,
    calculated_discount_percent, disposition, suggested_alternative,
    required_approvals, supporting_evidence, missing_information,
    recommended_action, status, approval_actor, approval_timestamp,
    knowledge_version, policy_version, audit_history, version_history,
    is_active, created_at, updated_at
FROM negotiation_record;

DROP TABLE negotiation_record;
ALTER TABLE negotiation_record_new RENAME TO negotiation_record;

CREATE INDEX IF NOT EXISTS idx_np_client_company ON negotiation_policy(client_company_id);
CREATE INDEX IF NOT EXISTS idx_np_status ON negotiation_policy(status);
CREATE INDEX IF NOT EXISTS idx_nr_client_company ON negotiation_record(client_company_id);
CREATE INDEX IF NOT EXISTS idx_nr_policy ON negotiation_record(negotiation_policy_id);
CREATE INDEX IF NOT EXISTS idx_nr_disposition ON negotiation_record(disposition);
CREATE INDEX IF NOT EXISTS idx_nr_status ON negotiation_record(status);
CREATE INDEX IF NOT EXISTS idx_nr_created_at ON negotiation_record(created_at);