import sqlite3
from datetime import datetime, timezone, timedelta
import uuid

conn = sqlite3.connect('D:/vam ai agency/backend/crm_dev.db')
cur = conn.cursor()
tenant_id = 'dev-client-00000000-0000-0000-0000-000000000001'
now = datetime.now(timezone.utc)

def create_job(target_industry):
    jid = str(uuid.uuid4())
    cur.execute(
        "INSERT INTO research_jobs (id, client_company_id, target_industry, target_geography, target_product_service, max_candidates, research_status, error_details, business_profile_id, icp_id, icp_snapshot, is_deleted, deleted_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (jid, tenant_id, target_industry, None, None, 100, 'pending', None, None, None, None, 0, None, now.isoformat(), now.isoformat())
    )
    return jid

def create_candidate(cid, cname, job_id, industry, region):
    cur.execute(
        "INSERT INTO research_candidates (id, client_company_id, research_job_id, company_name, normalized_name, website, domain, industry, city, region, business_description, published_services, data_source, source_url, research_status, verification_status, qualification_score, qualification_explanation, qualification_confidence, is_duplicate, duplicate_of, is_imported_to_crm, crm_prospect_id, is_deleted, deleted_at, created_at, updated_at, icp_assessment, intelligence_dossier) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (cid, tenant_id, job_id, cname, cname.lower(), None, None, industry, None, region, 'SaaS', None, 'SYNTHETIC_FIXTURE', None, 'review_ready', 'insufficient_evidence', 0, None, 'low', 0, None, 0, None, 0, None, now.isoformat(), now.isoformat(), None, None)
    )

def create_evidence(eid, cid, source_url, fact, obs_ts):
    cur.execute(
        "INSERT INTO research_evidence (id, client_company_id, candidate_id, source_url, source_title, source_classification, fact_supported, observation_timestamp, confidence, verification_outcome, is_deleted, deleted_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (eid, tenant_id, cid, source_url, 'Synthetic Source', 'fixture', fact, obs_ts, 'medium', 'verified', 0, None, obs_ts, obs_ts)
    )

# Create 10-candidate cohort
job10 = create_job('benchmark-10')
for i in range(10):
    cid = str(uuid.uuid4())
    create_candidate(cid, 'Bench10 Co ' + str(i), job10, 'software', 'United States')
    eid = str(uuid.uuid4())
    obs_ts = (now - timedelta(days=i+1)).isoformat()
    create_evidence(eid, cid, 'offline://synthetic-alpha/Bench10-' + str(i), 'Bench10 Co ' + str(i) + ' builds widgets', obs_ts)

# Create 50-candidate cohort
job50 = create_job('benchmark-50')
for i in range(50):
    cid = str(uuid.uuid4())
    create_candidate(cid, 'Bench50 Co ' + str(i), job50, 'software', 'United States')
    eid = str(uuid.uuid4())
    obs_ts = (now - timedelta(days=i+1)).isoformat()
    create_evidence(eid, cid, 'offline://synthetic-alpha/Bench50-' + str(i), 'Bench50 Co ' + str(i) + ' builds widgets', obs_ts)

conn.commit()
print('10-candidate job: ' + job10)
print('50-candidate job: ' + job50)
conn.close()
