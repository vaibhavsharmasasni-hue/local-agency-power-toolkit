-- Migration 018: Intelligent Objection Handling
-- Week 4 - Command 019-R6 (SE-06)

CREATE TABLE IF NOT EXISTS objection_record (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    conversation_session_id TEXT REFERENCES conversation_session(id) ON DELETE SET NULL,
    conversation_turn_id TEXT REFERENCES conversation_turn(id) ON DELETE SET NULL,
    category TEXT NOT NULL DEFAULT 'UNKNOWN',
    customer_statement TEXT NOT NULL,
    classification_basis TEXT,
    supporting_evidence TEXT NOT NULL DEFAULT '[]',
    response_proposal TEXT,
    clarification_question TEXT,
    known_limitations TEXT NOT NULL DEFAULT '[]',
    recommended_action TEXT,
    status TEXT NOT NULL DEFAULT 'DETECTED',
    resolution_confirmed_by TEXT,
    resolution_confirmed_at TEXT,
    knowledge_version TEXT,
    discovery_version INTEGER,
    audit_history TEXT NOT NULL DEFAULT '[]',
    version_history TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_or_client_company ON objection_record(client_company_id);
CREATE INDEX IF NOT EXISTS idx_or_session ON objection_record(conversation_session_id);
CREATE INDEX IF NOT EXISTS idx_or_category ON objection_record(category);
CREATE INDEX IF NOT EXISTS idx_or_status ON objection_record(status);
CREATE INDEX IF NOT EXISTS idx_or_created_at ON objection_record(created_at);