"""Isolated benchmark for Stage 13 opportunity prioritization (10/50/200 candidates).

Uses a temp SQLite database — does not touch crm_dev.db.
"""
import os
import time
import uuid
import tempfile
from datetime import datetime, timezone

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.crud import client_company, research_job, research_candidate, research_evidence
from app.schemas import ClientCompanyCreate, ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate
from app.services.research.opportunity_prioritization import prioritize_job

TENANT = "dev-client-00000000-0000-0000-0000-0000-0000-000000000001"


def bench(count):
    tmp = tempfile.mkdtemp()
    db_path = os.path.join(tmp, "bench.db")
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk(dbapi_conn, rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    run_migrations(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    s = Session()

    # Seed tenant.
    if client_company.get(s, id=TENANT) is None:
        obj = client_company.create(s, obj_in=ClientCompanyCreate(name="bench", industry="x", status="active"))
        obj.id = TENANT
        s.add(obj)
    s.commit()

    # Seed job.
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="software"), client_company_id=TENANT)
    s.commit()
    jid = str(job.id)

    # Seed candidates + evidence.
    now = datetime.now(timezone.utc)
    for i in range(count):
        cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(
            company_name=f"Bench{count} Co {i:04d}", industry="software", region="United States"),
            client_company_id=TENANT, extra={"research_job_id": jid})
        s.commit()
        cid = str(cand.id)
        research_evidence.create(s, obj_in=ResearchEvidenceCreate(
            source_url=f"offline://synthetic-alpha/Bench{count}-{i}",
            fact_supported=f"Bench{count} Co {i} builds widgets",
            confidence="high", verification_outcome="verified",
        ), client_company_id=TENANT, extra={"candidate_id": cid})
        s.commit()

    # Warm-up (compiles SQL).
    _ = prioritize_job(s, job_id=jid, client_company_id=TENANT, limit=200, offset=0)

    # Timed run.
    start = time.perf_counter()
    result = prioritize_job(s, job_id=jid, client_company_id=TENANT, limit=200, offset=0)
    elapsed_ms = (time.perf_counter() - start) * 1000

    payload = result
    # Approximate payload size.
    import json
    payload_bytes = len(json.dumps(payload, default=str).encode("utf-8"))

    s.close()
    engine.dispose()

    return {
        "candidate_count": count,
        "processed": payload["processed_candidates"],
        "total": payload["total_candidates"],
        "distribution": payload["priority_distribution"],
        "elapsed_ms": round(elapsed_ms, 2),
        "payload_bytes": payload_bytes,
        "request_count": 1,
    }


if __name__ == "__main__":
    print("candidates,processed,total,distribution,elapsed_ms,payload_bytes,request_count")
    for count in (10, 50, 200):
        r = bench(count)
        dist = ",".join(f"{k}:{v}" for k, v in sorted(r["distribution"].items()))
        print(f"{r['candidate_count']},{r['processed']},{r['total']},\"{dist}\",{r['elapsed_ms']},{r['payload_bytes']},{r['request_count']}")
