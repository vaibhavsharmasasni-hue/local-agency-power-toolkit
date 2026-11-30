-- P-05: Refund & Reconciliation Engine
-- Migration 046: refund_requests, refund_audit_logs, reconciliation_exceptions

-- Create refund_requests table
CREATE TABLE refund_requests (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    payment_transaction_id VARCHAR(36) NOT NULL REFERENCES payment_transactions(id),
    invoice_id VARCHAR(36) REFERENCES invoices(id),
    commission_calculation_id VARCHAR(36) REFERENCES commission_calculations(id),
    amount_cents INTEGER NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'INR',
    status VARCHAR(20) NOT NULL DEFAULT 'REQUESTED',
    refund_type VARCHAR(20) NOT NULL,
    reason VARCHAR(500) NOT NULL,
    idempotency_key VARCHAR(100) NOT NULL UNIQUE,
    requested_by VARCHAR(36) NOT NULL REFERENCES reviewer_accounts(id),
    reviewed_by VARCHAR(36) REFERENCES reviewer_accounts(id),
    approved_by VARCHAR(36) REFERENCES reviewer_accounts(id),
    processed_by VARCHAR(36) REFERENCES reviewer_accounts(id),
    requested_at DATETIME NOT NULL DEFAULT (datetime('now')),
    reviewed_at DATETIME,
    approved_at DATETIME,
    processed_at DATETIME,
    completed_at DATETIME,
    rejected_at DATETIME,
    rejection_reason VARCHAR(500),
    simulated_refund_transaction_id VARCHAR(100),
    metadata JSON NOT NULL DEFAULT '{}'
);

CREATE INDEX ix_refund_tenant_status ON refund_requests(tenant_id, status);
CREATE INDEX ix_refund_payment ON refund_requests(payment_transaction_id);
CREATE INDEX ix_refund_invoice ON refund_requests(invoice_id);
CREATE INDEX ix_refund_commission ON refund_requests(commission_calculation_id);
CREATE INDEX ix_refund_idempotency ON refund_requests(idempotency_key);
CREATE INDEX ix_refund_requested_at ON refund_requests(requested_at);

-- Create refund_audit_logs table
CREATE TABLE refund_audit_logs (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    refund_request_id VARCHAR(36) NOT NULL REFERENCES refund_requests(id),
    event_type VARCHAR(30) NOT NULL,
    from_status VARCHAR(20),
    to_status VARCHAR(20),
    actor_id VARCHAR(36) NOT NULL REFERENCES reviewer_accounts(id),
    actor_role VARCHAR(20) NOT NULL,
    details JSON NOT NULL DEFAULT '{}',
    created_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX ix_refund_audit_refund ON refund_audit_logs(refund_request_id);
CREATE INDEX ix_refund_audit_tenant ON refund_audit_logs(tenant_id);
CREATE INDEX ix_refund_audit_created ON refund_audit_logs(created_at);

-- Create reconciliation_exceptions table
CREATE TABLE reconciliation_exceptions (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    payment_transaction_id VARCHAR(36) REFERENCES payment_transactions(id),
    ledger_entry_id VARCHAR(36) REFERENCES revenue_ledger_entries(id),
    exception_type VARCHAR(30) NOT NULL,
    severity VARCHAR(20) NOT NULL DEFAULT 'WARNING',
    description VARCHAR(500) NOT NULL,
    expected_amount_cents INTEGER,
    actual_amount_cents INTEGER,
    status VARCHAR(20) NOT NULL DEFAULT 'OPEN',
    resolved_by VARCHAR(36) REFERENCES reviewer_accounts(id),
    resolved_at DATETIME,
    resolution_notes VARCHAR(500),
    created_at DATETIME NOT NULL DEFAULT (datetime('now')),
    metadata JSON NOT NULL DEFAULT '{}'
);

CREATE INDEX ix_recon_exc_tenant_status ON reconciliation_exceptions(tenant_id, status);
CREATE INDEX ix_recon_exc_payment ON reconciliation_exceptions(payment_transaction_id);
CREATE INDEX ix_recon_exc_ledger ON reconciliation_exceptions(ledger_entry_id);
CREATE INDEX ix_recon_exc_type ON reconciliation_exceptions(exception_type);
CREATE INDEX ix_recon_exc_created ON reconciliation_exceptions(created_at);