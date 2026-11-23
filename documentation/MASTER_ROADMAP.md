# AI Sales Agency — Master Roadmap (Option A)

Locked eight-week development sequence. Do not alter stages without authorization.

## Development sequence

| Week | Milestone | Focus |
|------|-----------|-------|
| Week 1 | Environment audit and project foundation | Hardware/software audit, resource diagnostics, project scaffold, Git, FastAPI health endpoint, frontend config |
| Week 2 | CRM Backend — DEVELOPMENT ACCEPTED | PostgreSQL schema, CRM data layer |
| Week 2 | CRM Frontend — COMPLETE | React dashboard connected to FastAPI CRM API. Command 015-V4: CRM search/persistence fixed and browser verified. Command 016: Live CRM Dashboard implemented — tenant-scoped metrics API, KPI cards, stage breakdowns, pipeline by currency, recent activity, manual refresh + ~60s polling. |
| Week 3 | AI Lead Hunter — IN PROGRESS | Command 017: Lead Hunter research engine — research job API, tenant-scoped data model (research_jobs, research_candidates, research_evidence, research_reviews), source adapter framework with SSRF protection, duplicate detection, qualification engine, review-first CRM import |
| Week 4 | AI Sales Expert reasoning and sales training | Agent 2: consultative sales, objection handling, ethical negotiation, call analysis |
| Week 5 | Hindi/Hinglish browser voice agent | STT/TTS integration, voice conversation pipeline, latency benchmarking |
| Week 6 | Compliant telephony and permissions | Calling-permission verification, consent, telecom compliance |
| Week 7 | Verified payments, commission tracking and evaluated coaching | Payment verification, commission attribution, call-evaluation feedback loop |
| Week 8 | Integration, quality testing and controlled pilot | End-to-end testing, QA, pilot readiness |

## Governance rules

- Primary Developer: Google Antigravity
- Architecture and QA Supervisor: Business Claude
- Hermes: Excluded from initial implementation
- Two core AI agents only (Lead Hunter, Sales Expert)
- Free-first development
- No unapproved external outreach
- No real payments without authorization
- No automatic stage advancement
- Evidence-based acceptance gates

## Acceptance gates

Each week must demonstrate working evidence before advancing to the next week. Scaffold existence alone does not complete a milestone.

### Command 015 Status
- Command 015-V1: Local server startup — PASS
- Command 015-V2: Frontend quality repair — PASS  
- Command 015-V3: CRM create form interaction fix — PASS
- Command 015-V4: Search & pagination repair — PASS (browser verified)

### Command 016 Status
- Command 016: Live CRM Dashboard — IMPLEMENTED
  - Backend: `GET /api/v1/dashboard/summary` — tenant-scoped aggregations
  - Frontend: Dashboard page with KPI cards, stage breakdowns, pipeline by currency, recent activity
  - Live refresh: Manual button + ~60s polling (stops on unmount)
  - Development data indicator displayed
  - Browser verification: PENDING (no browser automation available)

### Command 017 Status
- Command 017: Lead Hunter Research Engine — IMPLEMENTED
  - Backend: 5 new API route modules (research_jobs, research_candidates, research_evidence, research_reviews, research_import)
  - Backend: 4 new CRUD modules, 4 new model files, 4 new schema files
  - Backend: 7 new service modules (source_adapter, orchestrator, extractor, verifier, qualifier, duplicate_detector, crm_integration)
  - Database: Migration 002_lead_hunter_schema.sql (4 tables, tenant-scoped, composite FKs, soft-delete)
  - 17/17 acceptance tests pass (isolated synthetic database)
  - 70/70 backend regression tests pass
  - Browser verification: PENDING (no browser automation available)

### Command 017-V1 Status
- Command 017-V1: Lead Hunter Real-World Validation & Security QA — PASS
  - 17/17 Lead Hunter acceptance tests pass (isolated synthetic database)
  - 70/70 backend regression tests pass
  - 24/24 SSRF penetration tests pass
  - Real public-source test: example.com HTTP 200, content extracted successfully
  - Frontend typecheck: 0 errors
  - Frontend Vite build: successful
  - Browser verification: PENDING (no browser automation available)
