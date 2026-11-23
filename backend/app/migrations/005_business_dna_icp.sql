-- Migration 005: Lead Hunter V2 Stage 01 (Business DNA) + Stage 02 (ICP).
-- Command 018-R14. Tenant-scoped, JSON multi-value fields.

CREATE TABLE IF NOT EXISTS business_profiles (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL UNIQUE,
    business_name VARCHAR(255),
    product_categories TEXT NOT NULL DEFAULT '[]',
    offerings TEXT NOT NULL DEFAULT '[]',
    problems_solved TEXT NOT NULL DEFAULT '[]',
    target_markets TEXT NOT NULL DEFAULT '[]',
    target_geography TEXT NOT NULL DEFAULT '[]',
    positioning TEXT,
    value_propositions TEXT NOT NULL DEFAULT '[]',
    exclusions TEXT NOT NULL DEFAULT '[]',
    delivery_constraints TEXT NOT NULL DEFAULT '[]',
    differentiators TEXT NOT NULL DEFAULT '[]',
    required_qualifications TEXT NOT NULL DEFAULT '[]',
    missing_fields TEXT NOT NULL DEFAULT '[]',
    version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_business_profile_tenant FOREIGN KEY (client_company_id)
        REFERENCES client_companies(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_business_profiles_tenant
    ON business_profiles (client_company_id);

CREATE TABLE IF NOT EXISTS ideal_customer_profiles (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    business_profile_id VARCHAR(36) NOT NULL,
    name VARCHAR(255) NOT NULL,
    target_industries TEXT NOT NULL DEFAULT '[]',
    target_geography TEXT NOT NULL DEFAULT '[]',
    size_bands TEXT NOT NULL DEFAULT '[]',
    business_activities TEXT NOT NULL DEFAULT '[]',
    legal_status TEXT NOT NULL DEFAULT '[]',
    company_types TEXT NOT NULL DEFAULT '[]',
    buyer_roles TEXT NOT NULL DEFAULT '[]',
    positive_fit TEXT NOT NULL DEFAULT '[]',
    negative_fit TEXT NOT NULL DEFAULT '[]',
    min_evidence VARCHAR(255),
    version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_icp_tenant FOREIGN KEY (client_company_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_icp_business_profile FOREIGN KEY (business_profile_id)
        REFERENCES business_profiles(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_icp_tenant ON ideal_customer_profiles (client_company_id);
CREATE INDEX IF NOT EXISTS ix_icp_business_profile ON ideal_customer_profiles (business_profile_id);