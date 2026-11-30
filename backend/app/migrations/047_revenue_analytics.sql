-- P-06: Revenue Analytics Intelligence
-- Migration 047: revenue_analytics, revenue_attribution, recurring_revenue_metrics, conversion_metrics, dashboard_configs

-- Create revenue_analytics table
CREATE TABLE revenue_analytics (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    period_start DATETIME NOT NULL,
    period_end DATETIME NOT NULL,
    granularity VARCHAR(20) NOT NULL,
    gross_collections_cents INTEGER NOT NULL DEFAULT 0,
    refunds_cents INTEGER NOT NULL DEFAULT 0,
    net_collections_cents INTEGER NOT NULL DEFAULT 0,
    outstanding_invoices_cents INTEGER NOT NULL DEFAULT 0,
    commission_liability_cents INTEGER NOT NULL DEFAULT 0,
    commission_paid_cents INTEGER NOT NULL DEFAULT 0,
    revenue_by_source JSON NOT NULL DEFAULT '{}',
    revenue_by_channel JSON NOT NULL DEFAULT '{}',
    revenue_by_campaign JSON NOT NULL DEFAULT '{}',
    revenue_by_product JSON NOT NULL DEFAULT '{}',
    mrr_cents INTEGER NOT NULL DEFAULT 0,
    arr_cents INTEGER NOT NULL DEFAULT 0,
    new_mrr_cents INTEGER NOT NULL DEFAULT 0,
    expansion_mrr_cents INTEGER NOT NULL DEFAULT 0,
    contraction_mrr_cents INTEGER NOT NULL DEFAULT 0,
    churned_mrr_cents INTEGER NOT NULL DEFAULT 0,
    net_new_mrr_cents INTEGER NOT NULL DEFAULT 0,
    leads_count INTEGER NOT NULL DEFAULT 0,
    qualified_leads_count INTEGER NOT NULL DEFAULT 0,
    opportunities_count INTEGER NOT NULL DEFAULT 0,
    closed_won_count INTEGER NOT NULL DEFAULT 0,
    closed_lost_count INTEGER NOT NULL DEFAULT 0,
    lead_to_opportunity_rate REAL NOT NULL DEFAULT 0.0,
    opportunity_to_win_rate REAL NOT NULL DEFAULT 0.0,
    overall_conversion_rate REAL NOT NULL DEFAULT 0.0,
    avg_deal_size_cents INTEGER NOT NULL DEFAULT 0,
    avg_sales_cycle_days REAL NOT NULL DEFAULT 0.0,
    computed_at DATETIME NOT NULL DEFAULT (datetime('now')),
    computation_metadata JSON NOT NULL DEFAULT '{}'
);

CREATE UNIQUE INDEX uq_analytics_tenant_period_granularity ON revenue_analytics(tenant_id, period_start, period_end, granularity);
CREATE INDEX ix_rev_analytics_tenant_period ON revenue_analytics(tenant_id, period_start, period_end);
CREATE INDEX ix_rev_analytics_tenant_granularity ON revenue_analytics(tenant_id, granularity);
CREATE INDEX ix_rev_analytics_computed ON revenue_analytics(computed_at);

-- Create revenue_attribution table
CREATE TABLE revenue_attribution (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    payment_transaction_id VARCHAR(36) NOT NULL REFERENCES payment_transactions(id),
    attribution_source VARCHAR(50) NOT NULL,
    attribution_channel VARCHAR(50) NOT NULL,
    campaign_id VARCHAR(36),
    product_service_id VARCHAR(36),
    amount_cents INTEGER NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'INR',
    attribution_date DATETIME NOT NULL,
    touchpoints JSON NOT NULL DEFAULT '{}',
    computed_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX ix_rev_attr_tenant_date ON revenue_attribution(tenant_id, attribution_date);
CREATE INDEX ix_rev_attr_tenant_source ON revenue_attribution(tenant_id, attribution_source);
CREATE INDEX ix_rev_attr_tenant_channel ON revenue_attribution(tenant_id, attribution_channel);
CREATE INDEX ix_rev_attr_campaign ON revenue_attribution(campaign_id);
CREATE INDEX ix_rev_attr_payment ON revenue_attribution(payment_transaction_id);

-- Create recurring_revenue_metrics table
CREATE TABLE recurring_revenue_metrics (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    subscription_id VARCHAR(36) NOT NULL REFERENCES customer_subscriptions(id),
    period_start DATETIME NOT NULL,
    period_end DATETIME NOT NULL,
    mrr_cents INTEGER NOT NULL DEFAULT 0,
    arr_cents INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(20) NOT NULL,
    previous_mrr_cents INTEGER NOT NULL DEFAULT 0,
    change_type VARCHAR(20),
    change_amount_cents INTEGER NOT NULL DEFAULT 0,
    computed_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX ix_recur_rev_tenant_period ON recurring_revenue_metrics(tenant_id, period_start, period_end);
CREATE INDEX ix_recur_rev_subscription ON recurring_revenue_metrics(subscription_id);
CREATE INDEX ix_recur_rev_status ON recurring_revenue_metrics(status);
CREATE INDEX ix_recur_rev_change_type ON recurring_revenue_metrics(change_type);

-- Create conversion_metrics table
CREATE TABLE conversion_metrics (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    period_start DATETIME NOT NULL,
    period_end DATETIME NOT NULL,
    granularity VARCHAR(20) NOT NULL,
    visitors_count INTEGER NOT NULL DEFAULT 0,
    leads_count INTEGER NOT NULL DEFAULT 0,
    mql_count INTEGER NOT NULL DEFAULT 0,
    sql_count INTEGER NOT NULL DEFAULT 0,
    opportunities_count INTEGER NOT NULL DEFAULT 0,
    proposals_sent_count INTEGER NOT NULL DEFAULT 0,
    closed_won_count INTEGER NOT NULL DEFAULT 0,
    closed_lost_count INTEGER NOT NULL DEFAULT 0,
    visitor_to_lead_rate REAL NOT NULL DEFAULT 0.0,
    lead_to_mql_rate REAL NOT NULL DEFAULT 0.0,
    mql_to_sql_rate REAL NOT NULL DEFAULT 0.0,
    sql_to_opportunity_rate REAL NOT NULL DEFAULT 0.0,
    opportunity_to_proposal_rate REAL NOT NULL DEFAULT 0.0,
    proposal_to_win_rate REAL NOT NULL DEFAULT 0.0,
    overall_conversion_rate REAL NOT NULL DEFAULT 0.0,
    avg_time_lead_to_mql_days REAL NOT NULL DEFAULT 0.0,
    avg_time_mql_to_sql_days REAL NOT NULL DEFAULT 0.0,
    avg_time_sql_to_opportunity_days REAL NOT NULL DEFAULT 0.0,
    avg_time_opportunity_to_close_days REAL NOT NULL DEFAULT 0.0,
    avg_sales_cycle_days REAL NOT NULL DEFAULT 0.0,
    conversion_by_source JSON NOT NULL DEFAULT '{}',
    conversion_by_campaign JSON NOT NULL DEFAULT '{}',
    computed_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX ix_conv_metrics_tenant_period ON conversion_metrics(tenant_id, period_start, period_end);
CREATE INDEX ix_conv_metrics_tenant_granularity ON conversion_metrics(tenant_id, granularity);

-- Create dashboard_configs table
CREATE TABLE dashboard_configs (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id),
    user_id VARCHAR(36) NOT NULL REFERENCES reviewer_accounts(id),
    config_name VARCHAR(100) NOT NULL DEFAULT 'default',
    widgets JSON NOT NULL DEFAULT '{"financial_summary": {"enabled": true, "position": 1, "size": "large"}, "revenue_trend": {"enabled": true, "position": 2, "size": "large"}, "revenue_by_source": {"enabled": true, "position": 3, "size": "medium"}, "recurring_revenue": {"enabled": true, "position": 4, "size": "medium"}, "conversion_funnel": {"enabled": true, "position": 5, "size": "large"}, "commission_summary": {"enabled": true, "position": 6, "size": "medium"}, "outstanding_invoices": {"enabled": true, "position": 7, "size": "medium"}, "top_campaigns": {"enabled": true, "position": 8, "size": "small"}}',
    default_period VARCHAR(20) NOT NULL DEFAULT 'THIS_MONTH',
    custom_period_start DATETIME,
    custom_period_end DATETIME,
    chart_type VARCHAR(20) NOT NULL DEFAULT 'LINE',
    currency VARCHAR(3) NOT NULL DEFAULT 'INR',
    is_default BOOLEAN NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT (datetime('now')),
    updated_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE UNIQUE INDEX uq_dashboard_config_tenant_user_name ON dashboard_configs(tenant_id, user_id, config_name);
CREATE INDEX ix_dashboard_config_tenant_user ON dashboard_configs(tenant_id, user_id);