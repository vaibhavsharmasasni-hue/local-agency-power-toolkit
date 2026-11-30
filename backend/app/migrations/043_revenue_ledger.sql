-- Migration 043: revenue_ledger_entries table
-- Immutable append-only revenue ledger with audit trail.

CREATE TABLE IF NOT EXISTS revenue_ledger_entries (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    transaction_id VARCHAR(36),
    entry_type VARCHAR(20) NOT NULL,
    amount_cents INTEGER NOT NULL,
    running_balance_cents INTEGER NOT NULL,
    description VARCHAR(500) NOT NULL,
    correlation_id VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ledger_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_ledger_transaction FOREIGN KEY (transaction_id)
        REFERENCES payment_transactions(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_ledger_tenant_correlation
    ON revenue_ledger_entries (tenant_id, correlation_id);
CREATE INDEX IF NOT EXISTS ix_ledger_tenant_created
    ON revenue_ledger_entries (tenant_id, created_at);
CREATE INDEX IF NOT EXISTS ix_ledger_transaction
    ON revenue_ledger_entries (transaction_id);
CREATE INDEX IF NOT EXISTS ix_ledger_entry_type
    ON revenue_ledger_entries (entry_type);
CREATE INDEX IF NOT EXISTS ix_ledger_correlation
    ON revenue_ledger_entries (correlation_id);

-- Migration 043b: revenue_ledger_snapshots table
-- Periodic snapshots for fast balance queries.

CREATE TABLE IF NOT EXISTS revenue_ledger_snapshots (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    as_of_date TIMESTAMP NOT NULL,
    total_revenue_cents INTEGER NOT NULL DEFAULT 0,
    total_refunds_cents INTEGER NOT NULL DEFAULT 0,
    net_revenue_cents INTEGER NOT NULL DEFAULT 0,
    entry_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_snapshot_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT uq_snapshot_tenant_date UNIQUE (tenant_id, as_of_date)
);

CREATE INDEX IF NOT EXISTS ix_snapshot_tenant_date
    ON revenue_ledger_snapshots (tenant_id, as_of_date);