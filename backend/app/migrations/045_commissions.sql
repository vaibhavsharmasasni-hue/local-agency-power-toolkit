-- P-04: Commission Calculation
-- Migration 045: commission_rules, commission_calculations

-- Create commission_rules table
CREATE TABLE commission_rules (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    name VARCHAR(100) NOT NULL,
    rule_type VARCHAR(20) NOT NULL,
    config JSON NOT NULL DEFAULT '{}',
    is_active BOOLEAN NOT NULL DEFAULT 1,
    effective_from DATETIME NOT NULL,
    effective_to DATETIME,
    created_at DATETIME NOT NULL DEFAULT (datetime('now')),
    updated_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX ix_commission_rule_tenant_active ON commission_rules(tenant_id, is_active);
CREATE INDEX ix_commission_rule_effective ON commission_rules(effective_from, effective_to);
CREATE INDEX ix_commission_rule_tenant ON commission_rules(tenant_id);

-- Create commission_calculations table
CREATE TABLE commission_calculations (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    rule_id VARCHAR(36) NOT NULL REFERENCES commission_rules(id),
    call_record_id VARCHAR(36) REFERENCES call_records(id),
    payment_transaction_id VARCHAR(36) NOT NULL REFERENCES payment_transactions(id),
    gross_amount_cents INTEGER NOT NULL,
    commission_amount_cents INTEGER NOT NULL,
    split_details JSON NOT NULL DEFAULT '{}',
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    calculated_at DATETIME NOT NULL DEFAULT (datetime('now')),
    approved_at DATETIME,
    paid_at DATETIME,
    approved_by VARCHAR(36) REFERENCES reviewer_accounts(id),
    metadata JSON NOT NULL DEFAULT '{}'
);

CREATE INDEX ix_commission_calc_tenant_status ON commission_calculations(tenant_id, status);
CREATE INDEX ix_commission_calc_rule ON commission_calculations(rule_id);
CREATE INDEX ix_commission_calc_payment ON commission_calculations(payment_transaction_id);
CREATE INDEX ix_commission_calc_call ON commission_calculations(call_record_id);
CREATE INDEX ix_commission_calc_calculated ON commission_calculations(calculated_at);