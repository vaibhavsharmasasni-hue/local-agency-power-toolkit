-- Migration 017: Conversation Intelligence
-- Week 4 - Command 019-R5 (SE-05)

CREATE TABLE IF NOT EXISTS conversation_session (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    sales_opportunity_context_id TEXT REFERENCES sales_opportunity_context(id) ON DELETE SET NULL,
    sales_preparation_session_id TEXT REFERENCES sales_preparation_session(id) ON DELETE SET NULL,
    customer_discovery_id TEXT REFERENCES customer_discovery(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    conversation_policy_version TEXT NOT NULL DEFAULT '1.0',
    approved_knowledge_version TEXT,
    discovery_version INTEGER,
    audit_history TEXT NOT NULL DEFAULT '[]',
    version_history TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS conversation_turn (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    conversation_session_id TEXT NOT NULL REFERENCES conversation_session(id) ON DELETE CASCADE,
    turn_number INTEGER NOT NULL,
    speaker TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    provenance TEXT NOT NULL DEFAULT 'CUSTOMER_STATED',
    turn_type TEXT NOT NULL DEFAULT 'MESSAGE',
    evidence_refs TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_cs_client_company ON conversation_session(client_company_id);
CREATE INDEX IF NOT EXISTS idx_cs_opportunity ON conversation_session(sales_opportunity_context_id);
CREATE INDEX IF NOT EXISTS idx_cs_status ON conversation_session(status);
CREATE INDEX IF NOT EXISTS idx_ct_session ON conversation_turn(conversation_session_id);
CREATE INDEX IF NOT EXISTS idx_ct_turn_number ON conversation_turn(turn_number);