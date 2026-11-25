-- Migration 012: research feedback and monitoring tables (Stage 16).
-- Command 018-R30. LOCAL-DEVELOPMENT ONLY.
-- Stores human feedback on research quality and enables monitoring
-- aggregation over actual stored research events (no live fetch, no
-- autonomous policy changes).

CREATE TABLE IF NOT EXISTS research_feedback (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    candidate_id VARCHAR(36) NOT NULL,
    research_job_id VARCHAR(36) NOT NULL,
    reviewer_id VARCHAR(36) NOT NULL,
    reviewer_actor VARCHAR(255) NOT NULL,
    feedback_reason VARCHAR(100) NOT NULL,
    feedback_reason_other VARCHAR(255),
    evidence_references TEXT,  -- JSON array of evidence IDs
    review_decision VARCHAR(50) NOT NULL,
    policy_version VARCHAR(50) NOT NULL DEFAULT '1.0',
    job_context TEXT,  -- JSON immutable snapshot of job context
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_feedback_tenant FOREIGN KEY (client_company_id)
        REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_feedback_candidate FOREIGN KEY (candidate_id)
        REFERENCES research_candidates(id) ON DELETE CASCADE,
    CONSTRAINT fk_feedback_job FOREIGN KEY (research_job_id)
        REFERENCES research_jobs(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_research_feedback_tenant
    ON research_feedback (client_company_id);
CREATE INDEX IF NOT EXISTS ix_research_feedback_candidate
    ON research_feedback (candidate_id);
CREATE INDEX IF NOT EXISTS ix_research_feedback_job
    ON research_feedback (research_job_id);
CREATE INDEX IF NOT EXISTS ix_research_feedback_created
    ON research_feedback (created_at);

-- Monitoring snapshots table (computed-on-demand cache, not authoritative).
CREATE TABLE IF NOT EXISTS research_monitoring_snapshot (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    metric_name VARCHAR(100) NOT NULL,
    metric_value REAL NOT NULL,
    numerator INTEGER NOT NULL DEFAULT 0,
    denominator INTEGER NOT NULL DEFAULT 0,
    sample_size INTEGER NOT NULL DEFAULT 0,
    period_start TIMESTAMP NOT NULL,
    period_end TIMESTAMP NOT NULL,
    computed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    limitations TEXT,  -- JSON or free text
    CONSTRAINT fk_monitoring_tenant FOREIGN KEY (client_company_id)
        REFERENCES client_companies(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_research_monitoring_tenant
    ON research_monitoring_snapshot (client_company_id);
CREATE INDEX IF NOT EXISTS ix_research_monitoring_metric
    ON research_monitoring_snapshot (metric_name, computed_at);
