-- P-07: AI Sales Expert Coaching Engine
-- Migration 048: call_analyses, coaching_recommendations, coaching_sessions

-- Create call_analyses table
CREATE TABLE call_analyses (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    call_record_id VARCHAR(36) NOT NULL REFERENCES call_records(id) ON DELETE CASCADE,
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    overall_score REAL NOT NULL,
    categories JSON NOT NULL DEFAULT '{}',
    strengths JSON NOT NULL DEFAULT '[]',
    improvements JSON NOT NULL DEFAULT '[]',
    key_moments JSON NOT NULL DEFAULT '[]',
    transcript_analysis JSON NOT NULL DEFAULT '{}',
    generated_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX ix_call_analysis_tenant_generated ON call_analyses(tenant_id, generated_at);
CREATE INDEX ix_call_analysis_call_record ON call_analyses(call_record_id);

-- Create coaching_recommendations table
CREATE TABLE coaching_recommendations (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    call_analysis_id VARCHAR(36) NOT NULL REFERENCES call_analyses(id) ON DELETE CASCADE,
    category VARCHAR(50) NOT NULL,
    priority VARCHAR(20) NOT NULL DEFAULT 'MEDIUM',
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    example_good TEXT,
    example_bad TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX ix_coaching_rec_tenant_category ON coaching_recommendations(tenant_id, category);
CREATE INDEX ix_coaching_rec_analysis ON coaching_recommendations(call_analysis_id);
CREATE INDEX ix_coaching_rec_status ON coaching_recommendations(status);

-- Create coaching_sessions table
CREATE TABLE coaching_sessions (
    id VARCHAR(36) PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    tenant_id VARCHAR(36) NOT NULL REFERENCES client_companies(id) ON DELETE CASCADE,
    reviewer_id VARCHAR(36) NOT NULL REFERENCES reviewer_accounts(id) ON DELETE CASCADE,
    recommendations JSON NOT NULL DEFAULT '[]',
    notes TEXT,
    completed_at DATETIME,
    created_at DATETIME NOT NULL DEFAULT (datetime('now')),
    updated_at DATETIME NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX ix_coaching_session_tenant_created ON coaching_sessions(tenant_id, created_at);
CREATE INDEX ix_coaching_session_reviewer ON coaching_sessions(reviewer_id);