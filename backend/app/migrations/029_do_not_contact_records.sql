-- Migration 029: do_not_contact_records table
-- Do-not-contact registry for consent revocation enforcement.

CREATE TABLE IF NOT EXISTS do_not_contact_records (
    id VARCHAR(36) PRIMARY KEY,
    contact_id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    reason TEXT NOT NULL,
    source VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    CONSTRAINT fk_dnc_contact FOREIGN KEY (contact_id)
        REFERENCES contacts(id) ON DELETE CASCADE,
    CONSTRAINT fk_dnc_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE
);
