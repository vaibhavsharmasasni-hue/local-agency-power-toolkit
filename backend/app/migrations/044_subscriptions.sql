-- P-03: Subscription & Invoice Management
-- Migration 044: subscription_plans, customer_subscriptions, invoices

-- Create subscription_plans table
CREATE TABLE subscription_plans (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    name VARCHAR(100) NOT NULL,
    description VARCHAR(500) NOT NULL DEFAULT '',
    amount_cents INTEGER NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'INR',
    billing_cycle VARCHAR(20) NOT NULL,
    features JSON NOT NULL DEFAULT '[]',
    is_active BOOLEAN NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX ix_subscription_plan_active ON subscription_plans(is_active);
CREATE INDEX ix_subscription_plan_tenant ON subscription_plans(tenant_id);

-- Create customer_subscriptions table
CREATE TABLE customer_subscriptions (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    plan_id VARCHAR(36) NOT NULL REFERENCES subscription_plans(id),
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    current_period_start DATETIME NOT NULL,
    current_period_end DATETIME NOT NULL,
    cancel_at_period_end BOOLEAN NOT NULL DEFAULT 0,
    metadata JSON NOT NULL DEFAULT '{}',
    created_at DATETIME NOT NULL DEFAULT (datetime('now')),
    updated_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX ix_subscription_tenant_status ON customer_subscriptions(tenant_id, status);
CREATE INDEX ix_subscription_tenant_period ON customer_subscriptions(tenant_id, current_period_end);
CREATE INDEX ix_subscription_plan ON customer_subscriptions(plan_id);

-- Create invoices table
CREATE TABLE invoices (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    subscription_id VARCHAR(36) NOT NULL REFERENCES customer_subscriptions(id),
    payment_transaction_id VARCHAR(36) REFERENCES payment_transactions(id),
    amount_cents INTEGER NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'INR',
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
    invoice_number VARCHAR(50) NOT NULL,
    period_start DATETIME NOT NULL,
    period_end DATETIME NOT NULL,
    due_date DATETIME NOT NULL,
    paid_at DATETIME,
    pdf_url VARCHAR(500),
    metadata JSON NOT NULL DEFAULT '{}',
    created_at DATETIME NOT NULL DEFAULT (datetime('now')),
    tenant_id VARCHAR(36) NOT NULL
);

CREATE UNIQUE INDEX uq_invoice_tenant_number ON invoices(tenant_id, invoice_number);
CREATE INDEX ix_invoice_subscription ON invoices(subscription_id);
CREATE INDEX ix_invoice_tenant_status ON invoices(tenant_id, status);
CREATE INDEX ix_invoice_due_date ON invoices(due_date);
CREATE INDEX ix_invoice_payment_transaction ON invoices(payment_transaction_id);