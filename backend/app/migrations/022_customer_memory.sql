CREATE TABLE IF NOT EXISTS customer_memory (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    contact_id TEXT,
    opportunity_id TEXT,
    memory_category TEXT NOT NULL,
    memory_content TEXT NOT NULL,
    source_type TEXT NOT NULL,
    source_record_id TEXT,
    supporting_evidence TEXT,
    verification_status TEXT NOT NULL DEFAULT 'HYPOTHESIS',
    created_at TEXT NOT NULL,
    last_verified_at TEXT,
    validity_expires_at TEXT,
    revision_history TEXT,
    superseded_by TEXT,
    is_archived INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_customer_memory_tenant_customer
    ON customer_memory (client_company_id, customer_id);

CREATE INDEX IF NOT EXISTS idx_customer_memory_status
    ON customer_memory (client_company_id, verification_status);
