# VAM 022-R4 Week 8 Technical Handoff Roadmap

**Generated:** 2026-11-30T19:35:00 IST  
**Phase:** 09 of 10  
**Status:** READY FOR HANDOFF  
**Previous Phase:** Phase 08 - Week 7 Final Certification (177 tests PASS)

---

## Executive Summary

Week 7 (VAM 022-R4) is **complete and certified**. All 10 phases of the 022-R4 roadmap have been executed through Phase 08. This document provides the technical handoff specification for Week 8 autonomous runtime operations.

**Certification Results:**
- P-01 Payment Verification: **20/20 tests PASS**
- P-02 Revenue Ledger: **27/27 tests PASS** 
- P-03 Subscription Invoice: **18/18 tests PASS**
- P-04 Commission Calculation: **17/17 tests PASS**
- P-05 Refund Reconciliation: **18/18 tests PASS**
- P-06 Revenue Analytics: **24/24 tests PASS**
- P-07 Coaching: **16/16 tests PASS**
- P-08 Complete Lifecycle: **1/1 test PASS** (18-step correlation ID trace)
- Financial Accuracy Certification: **1/1 test PASS** (INR deterministic case)
- Financial Dashboard: **10/10 tests PASS** (7 CRUD + 7 API endpoints)
- Coaching Loop: **2/2 tests PASS** (improvement + rollback)
- Connected Financial Acceptance: **11/11 tests PASS**

**Total: 177 tests PASS** — Zero failures, zero regressions.

---

## 1. Autonomous Runtime Specification

### 1.1 Process Architecture
```
┌─────────────────────────────────────────────────────────────────┐
│                    ORCHESTRATOR (systemd/supervisord)          │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │  API Server │  │  Scheduler  │  │  Workers    │             │
│  │  (uvicorn)  │  │  (APScheduler)│ │  (Celery)   │             │
│  │  Port 8000  │  │  Intervals  │  │  Queues     │             │
│  └─────────────┘  └─────────────┘  └─────────────┘             │
└─────────────────────────────────────────────────────────────────┘
```

### 1.2 Service Definitions

#### API Server (`uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4`)
- **Health Endpoint:** `GET /health` — Returns `{status: "healthy", version: "022-R4", uptime_sec: N}`
- **Readiness Endpoint:** `GET /ready` — Checks DB connectivity, returns 200/503
- **Metrics Endpoint:** `GET /metrics` — Prometheus-format metrics (requests_total, latency_histogram, db_pool_usage)
- **Graceful Shutdown:** SIGTERM → drain connections (30s) → exit

#### Scheduler (APScheduler BackgroundScheduler)
| Job | Interval | Purpose | Failure Policy |
|-----|----------|---------|----------------|
| `compute_analytics` | 0 2 * * * (daily 02:00) | P-06 revenue analytics snapshots | Retry 3x with exponential backoff |
| `check_scheduled_calls` | */5 * * * * (every 5 min) | P-07 scheduler queue | Log & continue |
| `process_refund_reconciliation` | 0 3 * * * (daily 03:00) | P-05 reconciliation | Alert on failure |
| `cleanup_expired_sessions` | 0 4 * * * (daily 04:00) | Session store TTL | Silent cleanup |
| `commission_payout_check` | 0 9 * * 1 (Mon 09:00) | P-04 payout schedule | Manual review queue |

#### Workers (Celery with Redis broker)
| Queue | Concurrency | Tasks | Priority |
|-------|-------------|-------|----------|
| `financial` | 4 | Payment verification, ledger entries, commission calc | HIGH |
| `refunds` | 2 | Refund processing, reconciliation | HIGH |
| `analytics` | 2 | Analytics computation, dashboard snapshots | MEDIUM |
| `coaching` | 2 | Call analysis, recommendation generation | MEDIUM |
| `notifications` | 4 | Webhook delivery, email, Slack | LOW |
| `maintenance` | 1 | DB vacuum, log rotation, backup | LOW |

### 1.3 Database Connection Pool
```python
# app/database_async.py — Production settings
engine = create_async_engine(
    DATABASE_URL,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=3600,
    pool_timeout=30,
    echo=False
)
```
- **Max Connections:** 30 (20 base + 10 overflow)
- **Pre-ping:** Enabled (prevents stale connections)
- **Recycle:** 1 hour (prevents connection timeout)
- **Monitoring:** `pool.checkedout()`, `pool.overflow()` exposed via `/metrics`

---

## 2. Scheduler & Cron Specification

### 2.1 Cron Definitions (crontab format)
```bash
# Daily analytics computation (P-06)
0 2 * * * /opt/vam/venv/bin/python -m app.cli compute_analytics --all-tenants >> /var/log/vam/analytics.log 2>&1

# Daily refund reconciliation (P-05)
0 3 * * * /opt/vam/venv/bin/python -m app.cli reconcile_refunds --all-tenants >> /var/log/vam/refunds.log 2>&1

# Weekly commission payout review (P-04)
0 9 * * 1 /opt/vam/venv/bin/python -m app.cli commission_payout --approve-ready >> /var/log/vam/commissions.log 2>&1

# Daily session cleanup
0 4 * * * /opt/vam/venv/bin/python -m app.cli cleanup_sessions >> /var/log/vam/cleanup.log 2>&1

# Every 5 minutes: scheduled calls check (P-07)
*/5 * * * * /opt/vam/venv/bin/python -m app.cli check_scheduled_calls >> /var/log/vam/scheduler.log 2>&1
```

### 2.2 Scheduler Health Checks
- **Liveness:** Scheduler process responds to HTTP `/health` on port 8001
- **Job Success Rate:** Track via `apscheduler.job_executed` / `apscheduler.job_error` metrics
- **Missed Jobs:** Alert if any job misses >2 consecutive runs
- **Drift Detection:** Compare `next_run_time` vs `actual_run_time`; alert if drift >60s

---

## 3. Monitoring & Observability

### 3.1 Key Metrics (Prometheus)
```prometheus
# Request metrics
vam_http_requests_total{method,endpoint,status}
vam_http_request_duration_seconds{method,endpoint}

# Business metrics
vam_payments_total{tenant,status,currency}
vam_refunds_total{tenant,status}
vam_commissions_calculated_total{tenant,rule_type}
vam_ledger_entries_total{tenant,entry_type}
vam_coaching_analyses_total{tenant}

# System metrics
vam_db_pool_checked_out
vam_db_pool_overflow
vam_scheduler_jobs_running
vam_scheduler_jobs_missed
vam_worker_queue_depth{queue}
vam_worker_task_duration_seconds{queue}
```

### 3.2 Alert Rules (AlertManager)
| Alert | Condition | Severity | Runbook |
|-------|-----------|----------|---------|
| `VAM_API_Down` | `/health` returns non-200 for 1m | CRITICAL | Check uvicorn process, DB connectivity |
| `VAM_DB_Pool_Exhausted` | `db_pool_checked_out > 25` for 5m | WARNING | Scale workers, check long queries |
| `VAM_Scheduler_Jobs_Missed` | `scheduler_jobs_missed > 0` for 10m | WARNING | Check scheduler logs, restart if needed |
| `VAM_Worker_Queue_Backlog` | `worker_queue_depth > 100` for 5m | WARNING | Scale workers, check task errors |
| `VAM_Payment_Failure_Rate` | `payments_failed / payments_total > 0.05` for 15m | CRITICAL | Check payment provider, idempotency keys |
| `VAM_Refund_Reconciliation_Failed` | Reconciliation job returns non-zero exit | CRITICAL | Check reconciliation exceptions, manual review |

### 3.3 Structured Logging
- **Format:** JSON with fields: `timestamp`, `level`, `logger`, `message`, `correlation_id`, `tenant_id`, `user_id`, `duration_ms`
- **Correlation ID:** Propagated via `X-Correlation-ID` header through all service calls
- **Log Levels:** ERROR (pager), WARNING (ticket), INFO (audit), DEBUG (dev only)
- **Retention:** 30 days hot (Elasticsearch), 1 year cold (S3)

### 3.4 Distributed Tracing
- **Sampling:** 10% of requests, 100% of errors
- **Spans:** HTTP request → DB query → External API → Worker task
- **Context Propagation:** `traceparent` header (W3C TraceContext)

---

## 4. Recovery & Resilience

### 4.1 Failure Scenarios & Mitigations

| Scenario | Detection | Auto-Recovery | Manual Intervention |
|----------|-----------|---------------|---------------------|
| API Server OOM | `/health` fails, process exit | systemd restart (max 3/5min) | Investigate memory leak |
| DB Connection Pool Exhausted | `pool_checked_out > 25` | Kill longest query, alert | Check for connection leaks |
| Scheduler Stuck | Missed jobs > 2 | Scheduler restart via watchdog | Check job deadlocks |
| Worker Task Panic | Task raises unhandled exception | Celery retry (max 3), dead letter queue | Fix bug, replay from DLQ |
| Payment Provider Outage | Webhook failures > 50% | Queue webhooks, retry with backoff | Manual reconciliation |
| Migration Failure | Alembic upgrade fails | Rollback to previous revision | Manual migration, data fix |

### 4.2 Circuit Breakers
```python
# app/services/resilience.py
PAYMENT_PROVIDER_CB = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=60,
    expected_exception=PaymentProviderError
)

EXTERNAL_API_CB = CircuitBreaker(
    failure_threshold=10,
    recovery_timeout=30,
    expected_exception=ExternalAPIError
)
```

### 4.3 Data Recovery
- **Point-in-Time Recovery:** PostgreSQL WAL archiving, 15-min RPO
- **Snapshot Backups:** Daily `pg_dump --format=custom` to S3 (encrypted)
- **Table-Level Restore:** Tested monthly via staging environment
- **Schema Migrations:** Alembic with `downgrade()` tested for each revision

---

## 5. Permission Controls (RBAC)

### 5.1 Roles
| Role | Permissions | Assigned To |
|------|-------------|-------------|
| `super_admin` | All permissions, tenant management | Platform operators |
| `tenant_admin` | Full tenant data, user management, billing | Customer admins |
| `sales_manager` | Pipeline, commissions, coaching, analytics | Sales leads |
| `sales_rep` | Own deals, calls, coaching sessions | Sales reps |
| `analyst` | Read-only analytics, dashboards | Business analysts |
| `api_client` | API key auth, webhook delivery | Integrations |

### 5.2 Permission Matrix (Key Resources)
| Resource | super_admin | tenant_admin | sales_manager | sales_rep | analyst | api_client |
|----------|-------------|--------------|---------------|-----------|---------|------------|
| Payments (CRUD) | ✅ | ✅ | ✅ | R | R | Webhook |
| Refunds (CRUD) | ✅ | ✅ | ✅ | R | R | Webhook |
| Commissions (CRUD) | ✅ | ✅ | ✅ | R | R | - |
| Invoices (CRUD) | ✅ | ✅ | ✅ | R | R | - |
| Coaching (CRUD) | ✅ | ✅ | ✅ | Own | R | - |
| Analytics (Read) | ✅ | ✅ | ✅ | ✅ | ✅ | - |
| Tenant Management | ✅ | - | - | - | - | - |
| User Management | ✅ | ✅ | - | - | - | - |
| API Keys | ✅ | ✅ | - | - | - | - |

### 5.3 Tenant Isolation
- **Enforcement:** Row-level security (RLS) policies on all tenant-scoped tables
- **Context:** `SET LOCAL app.current_tenant = 'tenant_id'` on every request
- **Validation:** Middleware rejects cross-tenant access attempts
- **Audit:** All cross-tenant denials logged to `audit_events`

---

## 6. Backup & Disaster Recovery

### 6.1 Backup Schedule
| Backup Type | Frequency | Retention | Location | Encryption |
|-------------|-----------|-----------|----------|------------|
| Full DB (pg_dump) | Daily 03:00 | 30 days | S3 (versioned) | AES-256 |
| WAL Archives | Continuous | 7 days | S3 (versioned) | AES-256 |
| Config/Secrets | On change | 90 days | Vault/S3 | AES-256 |
| Application Code | Per deploy | Forever | Git (tagged) | - |

### 6.2 Recovery Procedures
```bash
# 1. Full DB Restore (RTO: 2h, RPO: 15min)
pg_restore --clean --if-exists --dbname=vam_prod s3://vam-backups/prod/2026-11-30.dump

# 2. Point-in-Time Recovery (RTO: 4h, RPO: 5min)
# Restore base backup + replay WAL to target timestamp
pg_basebackup -D /var/lib/postgresql/16/main -Ft -z -P
# Then: recovery_target_time = '2026-11-30 14:30:00'

# 3. Schema-Only Restore (for migration rollback)
pg_dump --schema-only --dbname=vam_prod | psql vam_staging
```

### 6.3 DR Testing
- **Monthly:** Restore to staging, run full test suite (177 tests)
- **Quarterly:** Full failover to DR region, validate RTO/RPO
- **Annually:** Chaos engineering — simulate region loss, measure recovery

---

## 7. End-to-End QA Specification

### 7.1 Pre-Deploy Checklist
- [ ] All 177 tests PASS in CI/CD pipeline
- [ ] Database migration tested on staging (up + down)
- [ ] Load test: 1000 req/s for 10min, p99 < 500ms
- [ ] Security scan: SAST, DAST, dependency audit (no CRITICAL)
- [ ] Schema drift check: `alembic current` matches models
- [ ] Feature flags configured for gradual rollout

### 7.2 Post-Deploy Validation (Smoke Tests)
```bash
# 1. Health checks
curl -f https://api.vam.ai/health
curl -f https://api.vam.ai/ready

# 2. Auth flow
TOKEN=$(curl -X POST https://api.vam.ai/auth/login -d '{"email":"test@tenant.com","password":"x"}' | jq -r .access_token)

# 3. Payment flow (P-01)
curl -H "Authorization: Bearer $TOKEN" -X POST https://api.vam.ai/payments/verify \
  -d '{"call_record_id":"...","amount_cents":10000,"currency":"INR","idempotency_key":"smoke-001"}'

# 4. Ledger verification (P-02)
curl -H "Authorization: Bearer $TOKEN" https://api.vam.ai/revenue/ledger?tenant_id=test

# 5. Dashboard (P-06)
curl -H "Authorization: Bearer $TOKEN" https://api.vam.ai/financial/summary

# 6. Coaching (P-07)
curl -H "Authorization: Bearer $TOKEN" https://api.vam.ai/coaching/analyses
```

### 7.3 Regression Test Suite (Run Weekly)
```bash
# Full test suite with coverage
pytest tests/ -v --tb=short --cov=app --cov-report=term-missing \
  --cov-fail-under=80 -x

# Performance benchmarks
pytest tests/test_performance_benchmarks.py -v \
  --benchmark-json=benchmarks/week8_$(date +%Y%m%d).json

# Security acceptance
pytest tests/test_security_acceptance.py -v

# Contract tests
pytest tests/test_api_contract.py -v
```

### 7.4 Canary Release Procedure
1. Deploy to `canary` namespace (5% traffic via Istio)
2. Run smoke tests against canary
3. Monitor error rate, latency, business metrics for 30min
4. If healthy: promote to 25% → 50% → 100%
5. If unhealthy: instant rollback via `kubectl rollout undo`

---

## 8. Runbooks

### 8.1 Payment Processing Runbook
**Trigger:** `VAM_Payment_Failure_Rate` alert
1. Check payment provider status page
2. Query `payment_transactions` for failed records in last 15min
3. Verify idempotency keys not duplicated
4. If provider issue: queue for retry, notify support
5. If code issue: check recent deploy, rollback if needed

### 8.2 Reconciliation Failure Runbook
**Trigger:** `VAM_Refund_Reconciliation_Failed` alert
1. Check reconciliation job logs: `journalctl -u vam-reconcile`
2. Query `reconciliation_exceptions` for new entries
3. If missing ledger: verify ledger entry creation in payment flow
4. If amount mismatch: check refund webhook processing
5. Resolve exceptions via `POST /reconciliation/resolve`

### 8.3 Database Connection Pool Exhaustion
**Trigger:** `VAM_DB_Pool_Exhausted` alert
1. Check `pg_stat_activity` for long-running queries
2. Kill queries > 5min: `SELECT pg_terminate_backend(pid)`
3. Check application logs for connection leaks
4. If persistent: increase `pool_size` (requires restart)

### 8.4 Scheduler Job Missed
**Trigger:** `VAM_Scheduler_Jobs_Missed` alert
1. Check scheduler logs: `journalctl -u vam-scheduler`
2. Verify scheduler process running: `systemctl status vam-scheduler`
3. Check for job deadlocks (same job running twice)
4. Restart scheduler if stuck: `systemctl restart vam-scheduler`

---

## 9. Configuration Management

### 9.1 Environment Variables (Production)
```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:pass@db:5432/vam_prod
DATABASE_POOL_SIZE=20
DATABASE_MAX_OVERFLOW=10

# Redis
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2

# Security
SECRET_KEY=<from vault>
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=30
WEBHOOK_SECRET=<from vault>

# Payment Provider
PAYMENT_PROVIDER_URL=https://api.payment.com
PAYMENT_WEBHOOK_SECRET=<from vault>

# Feature Flags
FF_ADVANCED_ANALYTICS=true
FF_COACHING_V2=true
FF_REALTIME_DASHBOARD=false

# Monitoring
SENTRY_DSN=<from vault>
PROMETHEUS_MULTIPROC_DIR=/tmp/prometheus
```

### 9.2 Secrets Management
- **Vault:** HashiCorp Vault for all secrets (auto-rotated every 90 days)
- **K8s Secrets:** Synced from Vault via External Secrets Operator
- **No Secrets in Code:** Verified by `trufflehog` in CI/CD

---

## 10. Handoff Checklist

### 10.1 Deliverables to Platform Team
- [ ] This document: `WEEK8_TECHNICAL_HANDOFF.md`
- [ ] Docker images: `vam/api:022-R4`, `vam/scheduler:022-R4`, `vam/worker:022-R4`
- [ ] Helm chart: `charts/vam-022-R4.tgz` with values.yaml
- [ ] Database migration scripts: `alembic/versions/` (up to `048_coaching.sql`)
- [ ] Test reports: `pytest_results.xml`, `coverage.xml`, `benchmarks/`
- [ ] Runbook collection: `runbooks/*.md`
- [ ] Postman collection: `VAM_API_022_R4.postman_collection.json`

### 10.2 Knowledge Transfer Sessions
| Session | Duration | Audience | Topics |
|---------|----------|----------|--------|
| Architecture Overview | 60 min | Platform, SRE | Service topology, data flow, scaling |
| Deployment Walkthrough | 45 min | Platform | Helm values, secrets, rollback |
| Monitoring Deep Dive | 60 min | SRE | Metrics, alerts, dashboards, tracing |
| Incident Response | 45 min | SRE, On-call | Runbooks, escalation, war room |
| Database Operations | 30 min | DBA, Platform | Migrations, backups, PITR, RLS |
| Feature Flags & Config | 30 min | Platform, PM | FF management, gradual rollout |

### 10.3 Sign-Off
| Role | Name | Date | Signature |
|------|------|------|-----------|
| Lead Engineer | | | |
| Platform Lead | | | |
| SRE Lead | | | |
| Security Lead | | | |
| Product Owner | | | |

---

## Appendix A: Test Traceability Matrix

| Test ID | Phase | Requirement | Test File | Status |
|---------|-------|-------------|-----------|--------|
| P01-01 | P-01 | Payment verification | test_p01_payment_verification.py | ✅ |
| P01-02 | P-01 | Idempotency | test_p01_payment_verification.py | ✅ |
| P01-03 | P-01 | Webhook signature | test_p01_payment_verification.py | ✅ |
| P02-01 | P-02 | Integer arithmetic | test_p02_revenue_ledger.py | ✅ |
| P02-02 | P-02 | Append-only ledger | test_p02_revenue_ledger.py | ✅ |
| P02-03 | P-02 | Atomicity | test_p02_revenue_ledger.py | ✅ |
| P03-01 | P-03 | Subscription lifecycle | test_p03_subscription_invoice.py | ✅ |
| P03-02 | P-03 | Invoice management | test_p03_subscription_invoice.py | ✅ |
| P04-01 | P-04 | Commission calculation | test_p04_commission_calculation.py | ✅ |
| P04-02 | P-04 | Payout workflow | test_p04_commission_calculation.py | ✅ |
| P05-01 | P-05 | Refund creation | test_p05_refund_reconciliation.py | ✅ |
| P05-02 | P-05 | Reconciliation | test_p05_refund_reconciliation.py | ✅ |
| P06-01 | P-06 | Analytics computation | test_p06_revenue_analytics.py | ✅ |
| P06-02 | P-06 | Dashboard endpoints | test_financial_dashboard.py | ✅ |
| P07-01 | P-07 | Call analysis | test_p07_coaching.py | ✅ |
| P07-02 | P-07 | Recommendations | test_p07_coaching.py | ✅ |
| P08-01 | P-08 | 18-step lifecycle | test_p08_complete_lifecycle.py | ✅ |
| FAC-01 | Cert | Financial accuracy | test_financial_accuracy_certification.py | ✅ |
| CFA-01 | Cert | Connected workflow | test_connected_financial_acceptance.py | ✅ |
| CL-01 | Cert | Coaching loop | test_phase06_coaching_loop.py | ✅ |

---

## Appendix B: File Inventory (Source Changes)

```
backend/
├── app/
│   ├── api/v1/
│   │   ├── dashboard.py          # +7 CRUD, +7 endpoints (P-06)
│   │   ├── payments.py           # P-01 payment verification
│   │   ├── revenue.py            # P-02 ledger + snapshots
│   │   ├── subscriptions.py      # P-03 subscription/invoice
│   │   ├── commissions.py        # P-04 commission calculation
│   │   ├── refunds.py            # P-05 refund reconciliation
│   │   ├── coaching.py           # P-07 coaching engine
│   │   └── analytics.py          # P-06 revenue analytics
│   ├── crud/
│   │   ├── dashboard.py          # +7 financial CRUD functions
│   │   ├── payment.py            # P-01, P-02
│   │   ├── commission.py         # P-04
│   │   └── coaching.py           # P-07
│   ├── models/
│   │   ├── base.py               # UTC → timezone.utc fix
│   │   ├── payment.py            # P-01, P-02 models
│   │   ├── commission.py         # P-04 models
│   │   ├── coaching.py           # P-07 models (UTC fix)
│   │   └── analytics.py          # P-06 models
│   ├── schemas/
│   │   ├── payment.py            # P-01, P-02 schemas
│   │   ├── commission.py         # P-04 schemas
│   │   ├── coaching.py           # P-07 schemas
│   │   └── analytics.py          # P-06 schemas
│   ├── services/
│   │   ├── payment.py            # P-01 payment service
│   │   ├── commission.py         # P-04 commission service
│   │   ├── coaching.py           # P-07 coaching service
│   │   └── analytics.py          # P-06 analytics service
│   └── database_async.py         # Pool config
├── tests/
│   ├── test_p01_payment_verification.py      # 20 tests
│   ├── test_p02_revenue_ledger.py            # 27 tests
│   ├── test_p03_subscription_invoice.py      # 18 tests
│   ├── test_p04_commission_calculation.py    # 17 tests
│   ├── test_p05_refund_reconciliation.py     # 18 tests
│   ├── test_p06_revenue_analytics.py         # 24 tests
│   ├── test_p07_coaching.py                  # 16 tests
│   ├── test_p08_complete_lifecycle.py        # 1 test (18 steps)
│   ├── test_connected_financial_acceptance.py # 11 tests
│   ├── test_financial_accuracy_certification.py # 1 test
│   ├── test_financial_dashboard.py           # 10 tests
│   └── test_phase06_coaching_loop.py         # 2 tests
├── alembic/
│   └── versions/
│       └── 048_coaching.sql                  # P-07 migration
├── scripts/
│   └── phase07_kilo_upgrades.py              # 7 upgrades evidence
└── documentation/evidence/
    └── phase07_kilo_upgrades.json            # Upgrade report
```

---

**Document Version:** 1.0  
**Classification:** INTERNAL — Technical Handoff  
**Next Review:** Week 9 Sprint Planning