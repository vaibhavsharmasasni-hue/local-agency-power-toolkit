-- 001_initial_schema.sql
-- Complete CRM schema sole source of truth for database initialization
-- All tables columns indexes foreign keys and constraints are defined here
-- Migration runner applies this file SQLAlchemy create_all is NOT used
-- in production initialization path to avoid duplicate column conflicts

PRAGMA foreign_keys = ON;

-- Client companies — tenant root. Soft-delete via is_deleted/deleted_at.
CREATE TABLE IF NOT EXISTS client_companies (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    industry VARCHAR(100),
    website VARCHAR(255),
    product_service_description TEXT,
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    is_active INTEGER NOT NULL DEFAULT 1,
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_client_company_name
    ON client_companies(name);

CREATE INDEX IF NOT EXISTS ix_client_companies_is_deleted
    ON client_companies(is_deleted);

-- Prospect companies — child of client_companies.
CREATE TABLE IF NOT EXISTS prospect_companies (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    name VARCHAR(255) NOT NULL,
    website VARCHAR(255),
    domain VARCHAR(100),
    industry VARCHAR(100),
    city VARCHAR(100),
    state VARCHAR(100),
    business_size VARCHAR(50),
    data_source VARCHAR(100),
    verification_status VARCHAR(50) NOT NULL DEFAULT 'unverified',
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_prospect_companies_client_company_id
    ON prospect_companies(client_company_id);
CREATE INDEX IF NOT EXISTS ix_prospect_companies_name
    ON prospect_companies(name);
CREATE INDEX IF NOT EXISTS ix_prospect_companies_is_deleted
    ON prospect_companies(is_deleted);

CREATE UNIQUE INDEX IF NOT EXISTS uq_prospect_company_tenant_id
    ON prospect_companies(client_company_id, id);

-- Contacts — child of client_companies + prospect_companies.
-- Composite FK (client_company_id, prospect_company_id) ensures a contact
-- cannot reference a prospect from a different tenant.
CREATE TABLE IF NOT EXISTS contacts (
    id VARCHAR(36) PRIMARY KEY,
    prospect_company_id VARCHAR(36) NOT NULL,
    client_company_id VARCHAR(36) NOT NULL,
    name VARCHAR(255) NOT NULL,
    job_title VARCHAR(255),
    email VARCHAR(255),
    phone VARCHAR(50),
    source VARCHAR(100),
    verification_status VARCHAR(50) NOT NULL DEFAULT 'unverified',
    outreach_eligibility VARCHAR(50) NOT NULL DEFAULT 'UNKNOWN',
    is_suppressed INTEGER NOT NULL DEFAULT 0,
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (prospect_company_id) REFERENCES prospect_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (client_company_id, prospect_company_id)
        REFERENCES prospect_companies(client_company_id, id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_contacts_client_company_id
    ON contacts(client_company_id);
CREATE INDEX IF NOT EXISTS ix_contacts_prospect_company_id
    ON contacts(prospect_company_id);
CREATE INDEX IF NOT EXISTS ix_contacts_email
    ON contacts(email);
CREATE INDEX IF NOT EXISTS ix_contacts_is_deleted
    ON contacts(is_deleted);

CREATE UNIQUE INDEX IF NOT EXISTS uq_contact_email_client_company
    ON contacts(email, client_company_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_contact_tenant_id
    ON contacts(client_company_id, id);

-- Leads — child of client_companies + prospect_companies + optional contact.
CREATE TABLE IF NOT EXISTS leads (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    prospect_company_id VARCHAR(36) NOT NULL,
    contact_id VARCHAR(36),
    source VARCHAR(100) NOT NULL DEFAULT 'manual',
    qualification_score INTEGER NOT NULL DEFAULT 0,
    qualification_reasoning TEXT,
    lead_stage VARCHAR(50) NOT NULL DEFAULT 'new',
    verification_status VARCHAR(50) NOT NULL DEFAULT 'unverified',
    contact_eligibility VARCHAR(50) NOT NULL DEFAULT 'UNKNOWN',
    assigned_agent VARCHAR(50),
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (prospect_company_id) REFERENCES prospect_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE SET NULL,
    FOREIGN KEY (client_company_id, prospect_company_id)
        REFERENCES prospect_companies(client_company_id, id) ON DELETE CASCADE,
    FOREIGN KEY (client_company_id, contact_id)
        REFERENCES contacts(client_company_id, id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_leads_client_company_id
    ON leads(client_company_id);
CREATE INDEX IF NOT EXISTS ix_leads_prospect_company_id
    ON leads(prospect_company_id);
CREATE INDEX IF NOT EXISTS ix_leads_contact_id
    ON leads(contact_id);
CREATE INDEX IF NOT EXISTS ix_leads_is_deleted
    ON leads(is_deleted);

CREATE UNIQUE INDEX IF NOT EXISTS uq_lead_tenant_id
    ON leads(client_company_id, id);

-- Deals — child of client_companies + leads.
-- Composite FK (client_company_id, lead_id) ensures a deal cannot reference
-- a lead from a different tenant.
CREATE TABLE IF NOT EXISTS deals (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    lead_id VARCHAR(36) NOT NULL,
    product_service VARCHAR(255),
    quoted_amount NUMERIC(12, 2),
    currency VARCHAR(10) NOT NULL DEFAULT 'USD',
    deal_stage VARCHAR(50) NOT NULL DEFAULT 'open',
    expected_close_date DATE,
    actual_close_date DATE,
    lost_reason TEXT,
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (lead_id) REFERENCES leads(id) ON DELETE CASCADE,
    FOREIGN KEY (client_company_id, lead_id)
        REFERENCES leads(client_company_id, id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_deals_client_company_id
    ON deals(client_company_id);
CREATE INDEX IF NOT EXISTS ix_deals_lead_id
    ON deals(lead_id);
CREATE INDEX IF NOT EXISTS ix_deals_is_deleted
    ON deals(is_deleted);

CREATE UNIQUE INDEX IF NOT EXISTS uq_deal_tenant_id
    ON deals(client_company_id, id);

-- CRM activities — child of client_companies + optional lead/deal.
CREATE TABLE IF NOT EXISTS crm_activities (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    lead_id VARCHAR(36),
    deal_id VARCHAR(36),
    activity_type VARCHAR(50) NOT NULL,
    occurred_at VARCHAR(50),
    actor_type VARCHAR(50) NOT NULL DEFAULT 'system',
    activity_summary TEXT,
    execution_status VARCHAR(50) NOT NULL DEFAULT 'completed',
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (lead_id) REFERENCES leads(id) ON DELETE SET NULL,
    FOREIGN KEY (deal_id) REFERENCES deals(id) ON DELETE SET NULL,
    FOREIGN KEY (client_company_id, lead_id)
        REFERENCES leads(client_company_id, id) ON DELETE SET NULL,
    FOREIGN KEY (client_company_id, deal_id)
        REFERENCES deals(client_company_id, id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_crm_activities_client_company_id
    ON crm_activities(client_company_id);
CREATE INDEX IF NOT EXISTS ix_crm_activities_lead_id
    ON crm_activities(lead_id);
CREATE INDEX IF NOT EXISTS ix_crm_activities_deal_id
    ON crm_activities(deal_id);
CREATE INDEX IF NOT EXISTS ix_crm_activities_activity_type
    ON crm_activities(activity_type);
CREATE INDEX IF NOT EXISTS ix_crm_activities_is_deleted
    ON crm_activities(is_deleted);

CREATE UNIQUE INDEX IF NOT EXISTS uq_crm_activity_tenant_id
    ON crm_activities(client_company_id, id);

-- Audit events — append-only. RESTRICT on client company deletion to
-- preserve history when a tenant is soft-deleted.
CREATE TABLE IF NOT EXISTS audit_events (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    entity_id VARCHAR(255) NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    actor VARCHAR(255),
    correlation_id VARCHAR(255),
    event_payload TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS ix_audit_events_client_company_id
    ON audit_events(client_company_id);
CREATE INDEX IF NOT EXISTS ix_audit_events_entity_type
    ON audit_events(entity_type);
CREATE INDEX IF NOT EXISTS ix_audit_events_entity_id
    ON audit_events(entity_id);
CREATE INDEX IF NOT EXISTS ix_audit_events_event_type
    ON audit_events(event_type);
CREATE INDEX IF NOT EXISTS ix_audit_events_correlation_id
    ON audit_events(correlation_id);

-- Migration tracking table.
CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(50) PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
