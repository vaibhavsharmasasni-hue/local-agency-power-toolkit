-- 002_lead_hunter_schema.sql
-- Lead Hunter research engine schema.
-- All tables are tenant-scoped (client_company_id) with composite tenant
-- foreign keys and soft-delete via is_deleted/deleted_at.
-- Migration runner applies this file. SQLAlchemy create_all is NOT used.

PRAGMA foreign_keys = ON;

-- Research jobs — a request to research businesses matching criteria.
-- Owned by a single client company (tenant). No cross-tenant access.
CREATE TABLE IF NOT EXISTS research_jobs (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    target_industry VARCHAR(100),
    target_geography VARCHAR(100),
    target_product_service VARCHAR(255),
    max_candidates INTEGER NOT NULL DEFAULT 25,
    research_status VARCHAR(50) NOT NULL DEFAULT 'pending',
    error_details TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_research_jobs_client_company_id
    ON research_jobs(client_company_id);
CREATE INDEX IF NOT EXISTS ix_research_jobs_status
    ON research_jobs(research_status);
CREATE INDEX IF NOT EXISTS ix_research_jobs_is_deleted
    ON research_jobs(is_deleted);

CREATE UNIQUE INDEX IF NOT EXISTS uq_research_job_tenant_id
    ON research_jobs(client_company_id, id);

-- Research candidates — companies discovered by a research job.
-- Each candidate references its owning job and tenant.
-- Composite FK (client_company_id, id) ensures no cross-tenant reference.
CREATE TABLE IF NOT EXISTS research_candidates (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    research_job_id VARCHAR(36) NOT NULL,
    company_name VARCHAR(255) NOT NULL,
    normalized_name VARCHAR(255) NOT NULL,
    website VARCHAR(255),
    domain VARCHAR(100),
    industry VARCHAR(100),
    city VARCHAR(100),
    region VARCHAR(100),
    business_description TEXT,
    published_services TEXT,
    data_source VARCHAR(100),
    source_url VARCHAR(255),
    research_status VARCHAR(50) NOT NULL DEFAULT 'discovered',
    verification_status VARCHAR(50) NOT NULL DEFAULT 'insufficient_evidence',
    qualification_score INTEGER NOT NULL DEFAULT 0,
    qualification_explanation TEXT,
    qualification_confidence VARCHAR(50) NOT NULL DEFAULT 'low',
    is_duplicate INTEGER NOT NULL DEFAULT 0,
    duplicate_of VARCHAR(36),
    is_imported_to_crm INTEGER NOT NULL DEFAULT 0,
    crm_prospect_id VARCHAR(36),
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (research_job_id) REFERENCES research_jobs(id) ON DELETE CASCADE,
    FOREIGN KEY (client_company_id, research_job_id)
        REFERENCES research_jobs(client_company_id, id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_research_candidates_client_company_id
    ON research_candidates(client_company_id);
CREATE INDEX IF NOT EXISTS ix_research_candidates_research_job_id
    ON research_candidates(research_job_id);
CREATE INDEX IF NOT EXISTS ix_research_candidates_normalized_name
    ON research_candidates(normalized_name);
CREATE INDEX IF NOT EXISTS ix_research_candidates_domain
    ON research_candidates(domain);
CREATE INDEX IF NOT EXISTS ix_research_candidates_research_status
    ON research_candidates(research_status);
CREATE INDEX IF NOT EXISTS ix_research_candidates_verification_status
    ON research_candidates(verification_status);
CREATE INDEX IF NOT EXISTS ix_research_candidates_is_duplicate
    ON research_candidates(is_duplicate);
CREATE INDEX IF NOT EXISTS ix_research_candidates_is_deleted
    ON research_candidates(is_deleted);

CREATE UNIQUE INDEX IF NOT EXISTS uq_research_candidate_tenant_id
    ON research_candidates(client_company_id, id);

-- Evidence records — source provenance for every candidate fact.
-- Each evidence record ties a candidate to a source URL and observation.
CREATE TABLE IF NOT EXISTS research_evidence (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    candidate_id VARCHAR(36) NOT NULL,
    source_url VARCHAR(255) NOT NULL,
    source_title VARCHAR(255),
    source_classification VARCHAR(50),
    fact_supported TEXT NOT NULL,
    observation_timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    confidence VARCHAR(50) NOT NULL DEFAULT 'low',
    verification_outcome VARCHAR(50) NOT NULL DEFAULT 'unverified',
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (candidate_id) REFERENCES research_candidates(id) ON DELETE CASCADE,
    FOREIGN KEY (client_company_id, candidate_id)
        REFERENCES research_candidates(client_company_id, id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_research_evidence_client_company_id
    ON research_evidence(client_company_id);
CREATE INDEX IF NOT EXISTS ix_research_evidence_candidate_id
    ON research_evidence(candidate_id);
CREATE INDEX IF NOT EXISTS ix_research_evidence_source_url
    ON research_evidence(source_url);
CREATE INDEX IF NOT EXISTS ix_research_evidence_confidence
    ON research_evidence(confidence);
CREATE INDEX IF NOT EXISTS ix_research_evidence_is_deleted
    ON research_evidence(is_deleted);

CREATE UNIQUE INDEX IF NOT EXISTS uq_research_evidence_tenant_id
    ON research_evidence(client_company_id, id);

-- Review decisions — human review outcomes for candidates.
-- Every decision references its candidate and tenant.
CREATE TABLE IF NOT EXISTS research_reviews (
    id VARCHAR(36) PRIMARY KEY,
    client_company_id VARCHAR(36) NOT NULL,
    candidate_id VARCHAR(36) NOT NULL,
    reviewer_actor VARCHAR(255) NOT NULL,
    decision VARCHAR(50) NOT NULL,
    reason TEXT,
    crm_import_reference VARCHAR(36),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_company_id) REFERENCES client_companies(id) ON DELETE CASCADE,
    FOREIGN KEY (candidate_id) REFERENCES research_candidates(id) ON DELETE CASCADE,
    FOREIGN KEY (client_company_id, candidate_id)
        REFERENCES research_candidates(client_company_id, id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_research_reviews_client_company_id
    ON research_reviews(client_company_id);
CREATE INDEX IF NOT EXISTS ix_research_reviews_candidate_id
    ON research_reviews(candidate_id);
CREATE INDEX IF NOT EXISTS ix_research_reviews_decision
    ON research_reviews(decision);
CREATE INDEX IF NOT EXISTS ix_research_reviews_created_at
    ON research_reviews(created_at);

CREATE UNIQUE INDEX IF NOT EXISTS uq_research_review_tenant_id
    ON research_reviews(client_company_id, id);
