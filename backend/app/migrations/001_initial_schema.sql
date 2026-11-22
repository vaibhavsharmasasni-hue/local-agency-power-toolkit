-- 001_initial_schema.sql
-- Initial CRM schema matching SQLAlchemy models.
-- Applied automatically by run_migrations() on first boot.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS client_companies (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    industry VARCHAR(100),
    website VARCHAR(255),
    product_service_description TEXT,
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_client_company_name
    ON client_companies(name);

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
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_prospect_companies_client_company_id
    ON prospect_companies(client_company_id);
CREATE INDEX IF NOT EXISTS ix_prospect_companies_name
    ON prospect_companies(name);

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
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (prospect_company_id) REFERENCES prospect_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_contacts_client_company_id
    ON contacts(client_company_id);
CREATE INDEX IF NOT EXISTS ix_contacts_prospect_company_id
    ON contacts(prospect_company_id);
CREATE INDEX IF NOT EXISTS ix_contacts_email
    ON contacts(email);

CREATE UNIQUE INDEX IF NOT EXISTS uq_contact_email_client_company
    ON contacts(email, client_company_id);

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
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (prospect_company_id) REFERENCES prospect_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_leads_client_company_id
    ON leads(client_company_id);
CREATE INDEX IF NOT EXISTS ix_leads_prospect_company_id
    ON leads(prospect_company_id);
CREATE INDEX IF NOT EXISTS ix_leads_contact_id
    ON leads(contact_id);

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
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (lead_id) REFERENCES leads(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_deals_client_company_id
    ON deals(client_company_id);
CREATE INDEX IF NOT EXISTS ix_deals_lead_id
    ON deals(lead_id);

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
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (lead_id) REFERENCES leads(id) ON DELETE SET NULL,
    FOREIGN KEY (deal_id) REFERENCES deals(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_crm_activities_client_company_id
    ON crm_activities(client_company_id);
CREATE INDEX IF NOT EXISTS ix_crm_activities_lead_id
    ON crm_activities(lead_id);
CREATE INDEX IF NOT EXISTS ix_crm_activities_deal_id
    ON crm_activities(deal_id);
CREATE INDEX IF NOT EXISTS ix_crm_activities_activity_type
    ON crm_activities(activity_type);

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
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE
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

CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(50) PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
