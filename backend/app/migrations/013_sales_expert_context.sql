-- Migration 013: AI Sales Expert foundation (Week 4, SE-01, Command 019-R1).
-- Sales opportunity context (versioned internal sales context from Lead Hunter brief)
-- and sales preparation session (local internal sales preparation session).

CREATE TABLE IF NOT EXISTS sales_opportunity_context (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    candidate_id VARCHAR(36) NOT NULL,
    research_job_id VARCHAR(36) NOT NULL,
    crm_opportunity_reference VARCHAR(255),
    brief_schema_version VARCHAR(50) NOT NULL DEFAULT '1.0',
    research_priority VARCHAR(50),
    company_name VARCHAR(255) NOT NULL,
    readiness_state VARCHAR(50) NOT NULL DEFAULT 'RESEARCH_CONTEXT_AVAILABLE',
    authorization_level VARCHAR(50) NOT NULL DEFAULT 'NOT_GRANTED',
    context_snapshot TEXT,  -- JSON immutable sales opportunity context snapshot
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_soc_tenant FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_soc_candidate FOREIGN KEY (candidate_id) REFERENCES research_candidates(id) ON DELETE CASCADE,
    CONSTRAINT fk_soc_job FOREIGN KEY (research_job_id) REFERENCES research_jobs(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_sales_opportunity_context_tenant ON sales_opportunity_context (client_company_id);
CREATE INDEX IF NOT EXISTS ix_sales_opportunity_context_candidate ON sales_opportunity_context (candidate_id);
CREATE INDEX IF NOT EXISTS ix_sales_opportunity_context_job ON sales_opportunity_context (research_job_id);
CREATE INDEX IF NOT EXISTS ix_sales_opportunity_context_created ON sales_opportunity_context (created_at);

CREATE TABLE IF NOT EXISTS sales_preparation_session (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    candidate_id VARCHAR(36) NOT NULL,
    research_job_id VARCHAR(36) NOT NULL,
    sales_opportunity_context_id VARCHAR(36) NOT NULL,
    session_state VARCHAR(50) NOT NULL DEFAULT 'CREATED',
    sales_policy_version VARCHAR(50) NOT NULL DEFAULT '1.0',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sps_tenant FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    CONSTRAINT fk_sps_candidate FOREIGN KEY (candidate_id) REFERENCES research_candidates(id) ON DELETE CASCADE,
    CONSTRAINT fk_sps_job FOREIGN KEY (research_job_id) REFERENCES research_jobs(id) ON DELETE CASCADE,
    CONSTRAINT fk_sps_context FOREIGN KEY (sales_opportunity_context_id) REFERENCES sales_opportunity_context(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_sales_preparation_session_tenant ON sales_preparation_session (client_company_id);
CREATE INDEX IF NOT EXISTS ix_sales_preparation_session_candidate ON sales_preparation_session (candidate_id);
CREATE INDEX IF NOT EXISTS ix_sales_preparation_session_job ON sales_preparation_session (research_job_id);
CREATE INDEX IF NOT EXISTS ix_sales_preparation_session_state ON sales_preparation_session (session_state);
CREATE INDEX IF NOT EXISTS ix_sales_preparation_session_created ON sales_preparation_session (created_at);