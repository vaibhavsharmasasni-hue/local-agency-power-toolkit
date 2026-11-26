-- Migration 014: Client Product & Service Intelligence
-- Week 4 - Command 019-R2 (SE-02)
-- Tenant-isolated, versioned, evidence-grounded product/service knowledge system

CREATE TABLE IF NOT EXISTS client_product_service_catalog (
    id TEXT PRIMARY KEY,
    client_company_id TEXT NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    version TEXT NOT NULL DEFAULT '1.0',
    features TEXT NOT NULL DEFAULT '[]',
    approved_benefits TEXT NOT NULL DEFAULT '[]',
    target_customers TEXT NOT NULL DEFAULT '[]',
    suitable_use_cases TEXT NOT NULL DEFAULT '[]',
    eligibility_criteria TEXT NOT NULL DEFAULT '[]',
    deliverables TEXT NOT NULL DEFAULT '[]',
    exclusions TEXT NOT NULL DEFAULT '[]',
    limitations TEXT NOT NULL DEFAULT '[]',
    dependencies TEXT NOT NULL DEFAULT '[]',
    approved_differentiators TEXT NOT NULL DEFAULT '[]',
    approved_faqs TEXT NOT NULL DEFAULT '[]',
    supporting_evidence TEXT NOT NULL DEFAULT '[]',
    approval_status TEXT NOT NULL DEFAULT 'DRAFT',
    approved_pricing REAL,
    currency TEXT NOT NULL DEFAULT 'USD',
    pricing_model TEXT,
    pricing_conditions TEXT NOT NULL DEFAULT '[]',
    package_inclusions TEXT NOT NULL DEFAULT '[]',
    package_exclusions TEXT NOT NULL DEFAULT '[]',
    minimum_commitment TEXT,
    payment_terms TEXT,
    cancellation_terms TEXT,
    tax_information TEXT,
    discount_authority TEXT,
    escalation_rules TEXT NOT NULL DEFAULT '[]',
    knowledge_lifecycle TEXT NOT NULL DEFAULT 'DRAFT',
    approved_by TEXT,
    approved_at TEXT,
    approval_history TEXT NOT NULL DEFAULT '[]',
    version_history TEXT NOT NULL DEFAULT '[]',
    audit_history TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_cpsc_client_company ON client_product_service_catalog(client_company_id);
CREATE INDEX IF NOT EXISTS idx_cpsc_approval_status ON client_product_service_catalog(approval_status);
CREATE INDEX IF NOT EXISTS idx_cpsc_knowledge_lifecycle ON client_product_service_catalog(knowledge_lifecycle);
CREATE INDEX IF NOT EXISTS idx_cpsc_name ON client_product_service_catalog(name);
CREATE INDEX IF NOT EXISTS idx_cpsc_created_at ON client_product_service_catalog(created_at);