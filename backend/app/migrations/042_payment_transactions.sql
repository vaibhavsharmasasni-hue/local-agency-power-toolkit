-- Migration 042: payment_transactions table
-- Simulated payment transactions for completed calls.

CREATE TABLE IF NOT EXISTS payment_transactions (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    call_record_id VARCHAR(36),
    amount_cents INTEGER NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'INR',
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    provider VARCHAR(20) NOT NULL DEFAULT 'SIMULATED',
    provider_transaction_id VARCHAR(100),
    idempotency_key VARCHAR(100) NOT NULL UNIQUE,
    metadata TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    CONSTRAINT fk_payment_tenant FOREIGN KEY (tenant_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_payment_call_record FOREIGN KEY (call_record_id)
        REFERENCES call_records(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_payment_tenant_status
    ON payment_transactions (tenant_id, status);
CREATE INDEX IF NOT EXISTS ix_payment_tenant_created
    ON payment_transactions (tenant_id, created_at);
CREATE INDEX IF NOT EXISTS ix_payment_call_record
    ON payment_transactions (call_record_id);
CREATE INDEX IF NOT EXISTS ix_payment_idempotency
    ON payment_transactions (idempotency_key);

-- Migration 042b: payment_webhook_events table
-- Simulated webhook events from payment provider.

CREATE TABLE IF NOT EXISTS payment_webhook_events (
    id VARCHAR(36) PRIMARY KEY,
    transaction_id VARCHAR(36) NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    payload TEXT NOT NULL,
    signature_verified BOOLEAN NOT NULL DEFAULT 0,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_webhook_transaction FOREIGN KEY (transaction_id)
        REFERENCES payment_transactions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_webhook_transaction
    ON payment_webhook_events (transaction_id);
CREATE INDEX IF NOT EXISTS ix_webhook_event_type
    ON payment_webhook_events (event_type);
CREATE INDEX IF NOT EXISTS ix_webhook_processed
    ON payment_webhook_events (processed_at);