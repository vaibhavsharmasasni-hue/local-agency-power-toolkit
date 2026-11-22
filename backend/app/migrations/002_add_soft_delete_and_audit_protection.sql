-- 002_add_soft_delete_and_audit_protection.sql
-- Adds soft-delete columns to business entities and protects audit history.
-- Applied by run_migrations() after 001_initial_schema.sql.

-- Soft-delete columns on client_companies
ALTER TABLE client_companies ADD COLUMN is_deleted INTEGER NOT NULL DEFAULT 0;
ALTER TABLE client_companies ADD COLUMN deleted_at TIMESTAMP;

-- Soft-delete columns on prospect_companies
ALTER TABLE prospect_companies ADD COLUMN is_deleted INTEGER NOT NULL DEFAULT 0;
ALTER TABLE prospect_companies ADD COLUMN deleted_at TIMESTAMP;

-- Soft-delete columns on contacts
ALTER TABLE contacts ADD COLUMN is_deleted INTEGER NOT NULL DEFAULT 0;
ALTER TABLE contacts ADD COLUMN deleted_at TIMESTAMP;

-- Soft-delete columns on leads
ALTER TABLE leads ADD COLUMN is_deleted INTEGER NOT NULL DEFAULT 0;
ALTER TABLE leads ADD COLUMN deleted_at TIMESTAMP;

-- Soft-delete columns on deals
ALTER TABLE deals ADD COLUMN is_deleted INTEGER NOT NULL DEFAULT 0;
ALTER TABLE deals ADD COLUMN deleted_at TIMESTAMP;

-- Soft-delete columns on crm_activities
ALTER TABLE crm_activities ADD COLUMN is_deleted INTEGER NOT NULL DEFAULT 0;
ALTER TABLE crm_activities ADD COLUMN deleted_at TIMESTAMP;

-- Index soft-delete columns for efficient filtering
CREATE INDEX IF NOT EXISTS ix_client_companies_is_deleted ON client_companies(is_deleted);
CREATE INDEX IF NOT EXISTS ix_prospect_companies_is_deleted ON prospect_companies(is_deleted);
CREATE INDEX IF NOT EXISTS ix_contacts_is_deleted ON contacts(is_deleted);
CREATE INDEX IF NOT EXISTS ix_leads_is_deleted ON leads(is_deleted);
CREATE INDEX IF NOT EXISTS ix_deals_is_deleted ON deals(is_deleted);
CREATE INDEX IF NOT EXISTS ix_crm_activities_is_deleted ON crm_activities(is_deleted);

-- Note: SQLite does not support ALTER TABLE to modify FOREIGN KEY ondelete
-- behavior. The audit_events.client_company_id FK on the existing database
-- retains ON DELETE CASCADE from 001. Fresh databases created via
-- create_all() will use ON DELETE RESTRICT (defined in the model).
-- Production deployments should recreate the audit_events table with RESTRICT
-- or use a tool that supports FK constraint modification (e.g., Alembic).
