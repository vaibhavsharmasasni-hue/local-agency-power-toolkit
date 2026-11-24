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

---

## LOCKED FEATURE ADDENDUM — AI LEAD HUNTER V2: 16-STAGE OPPORTUNITY INTELLIGENCE ARCHITECTURE

This addendum is permanent and locked. It defines the full Lead Hunter V2 capability set. It does NOT add a third core AI agent — all 16 stages belong to the single AI Lead Hunter agent. It does NOT restructure Weeks 1-8. Advanced functionality not completed during Week 3 is tracked as a deferred acceptance requirement with an explicit target phase.

### The 16 stages

**01. CLIENT BUSINESS DNA** — Understand products, services, value proposition, target customers, constraints, exclusion criteria and offer suitability.

**02. SMART ICP BUILDER** — Define industry, geography, company size, business characteristics, target buyer roles, fit requirements and exclusion conditions.

**03. MARKET OPPORTUNITY MAPPING** — Identify addressable business segments, market gaps and prospective opportunity clusters using legally available evidence.

**04. MULTI-SOURCE COMPANY DISCOVERY** — Discover companies only from explicitly permitted and validated sources.

**05. DEEP COMPANY INTELLIGENCE** — Research company identity, business operations, services, sectors, locations and verifiable public facts.

**06. SOURCE TRUST AND FRESHNESS** — Maintain source attribution, freshness, confidence, conflicts, observation timestamps and evidence lineage.

**07. BUYING-SIGNAL WATCHTOWER** — Track permitted, documented business events and relevant changes. A business signal is NOT proof of purchase intent or contact permission.

**08. BUSINESS NEED HYPOTHESIS** — Generate evidence-based hypotheses about potential business needs, with uncertainty, counter-evidence and alternative explanations.

**09. BUYER ROLE MAPPING** — Identify relevant organizational decision roles and buying processes without fabricating identities or harvesting unauthorized personal contact information.

**10. MULTI-DIMENSIONAL QUALIFICATION** — Calculate separate explainable dimensions: ideal customer fit, evidence confidence, need indicators, timing/urgency, data completeness. Never invent confidence or intent.

**11. NEGATIVE SCREENING** — Disqualify inactive, irrelevant, prohibited, duplicated, low-confidence and wrong-fit opportunities.

**12. ENTITY GRAPH AND DEDUPLICATION** — Resolve company identities using reliable identifiers (CIN when available). Handle name variants, aliases, known parent/subsidiary relations and conflicting records. Do not invent relationships.

**13. OPPORTUNITY PRIORITIZATION** — Rank evidence-supported prospects using clear scoring rules, confidence and commercial relevance. Uncertainty must remain visible.

**14. AI OPPORTUNITY BRIEF** — Generate a structured, source-grounded brief for the future AI Sales Expert: company facts, evidence references, potential needs, uncertainties, relevant product fit, discovery questions, restrictions and required approvals. Do not implement Sales Expert conversations during Week 3.

**15. HUMAN EXCEPTION REVIEW AND CRM HANDOFF** — Require trusted authorization for sensitive decisions and CRM import. Preserve reviewer identity, review history, source provenance, tenant isolation, audit logs and outreach permission boundaries.

**16. CONTINUOUS LEARNING AND MONITORING** — Use verified outcomes to improve research quality and prioritization. Future 24x7 capabilities: bounded scheduling, durable execution, recovery, safe retries, monitoring, cost/resource budgets, alerts, automatic safe pause. Never fabricate feedback or business outcomes.

### Mapping to the eight-week roadmap

- **Week 3:** Build and validate the Lead Hunter research and opportunity intelligence foundation (stages 1-15 core; stage 14 handoff data contract only).
- **Stage 14 (handoff contract):** created in Week 3; its conversational consumption belongs to Week 4 (AI Sales Expert).
- **Week 7:** integrate verified sales-outcome feedback and conversion analytics (stage 16 feedback loop).
- **Week 8:** integrate production-grade 24x7 monitoring, orchestration and recovery (stage 16 runtime).
- Two core agents only: AI Lead Hunter, AI Sales Expert. No additional core agent.

### Per-stage implementation status matrix

Status legend: IMPLEMENTED / PARTIAL / NOT STARTED / BLOCKED / DEFERRED. "Design doc only" is never IMPLEMENTED.

| # | Stage | Required outcome | Existing impl | Missing | Deps | Phase | Test evidence | Browser evidence | Acceptance criteria | Status |
|---|-------|------------------|---------------|---------|------|-------|---------------|------------------|---------------------|--------|
| 01 | Client Business DNA | Products/services/ICP inputs | ClientCompany fields | Structured DNA capture | — | Wk3 | CRUD tests | partial | DNA captured & used | PARTIAL |
| 02 | Smart ICP Builder | Industry/geo/size/roles/exclusions | research_jobs target fields | Size/roles/exclusions | 01 | Wk3 | job tests | partial | ICP filters discovery | PARTIAL |
| 03 | Market Opportunity Mapping | Segments/gaps/clusters | — | Whole stage | 02 | Wk3+ | none | none | Segments derived legally | NOT STARTED |
| 04 | Multi-source Discovery | Permitted sources only | PublicSourceAdapter (disabled), FixtureAdapter | Approved live sources | 02 | Wk3 | 14 transport tests | fixture | Only approved sources | PARTIAL |
| 05 | Deep Company Intelligence | Identity/ops/services/facts | dossier.py + CandidateDetails | Deep enrichment | 04 | Wk3 | 8 dossier tests | Chrome desktop+390px | Facts from evidence | PARTIAL |
| 06 | Source Trust & Freshness | Provenance/timestamps/conflicts | source_trust.py + endpoint | Prod auth | 05 | Wk3 | 10 trust tests | partial | Lineage traceable | PARTIAL |
| 07 | Buying-Signal Watchtower | Documented business events | — | Whole stage | 06 | Wk3+ | none | none | Signals ≠ intent | NOT STARTED |
| 08 | Business Need Hypothesis | Evidence-based hypotheses | qualification_explanation | Hypothesis objects | 05 | Wk3+ | qualifier tests | partial | Uncertainty visible | PARTIAL |
| 09 | Buyer Role Mapping | Decision roles, no PII harvest | — | Whole stage | 05 | Wk3+ | none | none | No fabricated identities | NOT STARTED |
| 10 | Multi-dimensional Qualification | 5 explainable dimensions | qualifier (score+confidence) | Fit/timing/completeness dims | 05 | Wk3 | qualifier tests | partial | Separate explainable dims | PARTIAL |
| 11 | Negative Screening | Disqualify bad-fit | duplicate_detector | Full screening | 10 | Wk3 | dedup tests | partial | Bad-fit removed | PARTIAL |
| 12 | Entity Graph & Dedup | CIN-based resolution | dedup by name/source | CIN graph, aliases | 06 | Wk3 | dedup + ingestion | fixture | CIN-resolved dedup | PARTIAL |
| 13 | Opportunity Prioritization | Ranked, confidence-visible | qualification_score | Ranking rules | 10,11 | Wk3+ | partial | uncertainty visible | Ranked with confidence | PARTIAL |
| 14 | AI Opportunity Brief | Source-grounded handoff | — | Brief schema | 05-13 | Wk3 | none | none | Handoff contract | DEFERRED (Wk4 consumption) |
| 15 | Human Exception Review & CRM Handoff | Trusted auth review/import | Reviewer auth + fail-closed import | Prod reviewer auth | — | Wk3 | 13 auth tests | partial | Trusted auth required | PARTIAL |
| 16 | Continuous Learning & Monitoring | 24x7 learning/ops | — | Whole stage | all | Wk7/Wk8 | none | none | Verified outcomes only | DEFERRED (Wk7/8) |

### Deferred acceptance requirements (tracked, not complete)

- Stage 03 Market Opportunity Mapping — deferred.
- Stage 07 Buying-Signal Watchtower — deferred.
- Stage 09 Buyer Role Mapping — deferred.
- Stage 14 conversational consumption — Week 4 (AI Sales Expert).
- Stage 16 24x7 runtime (scheduling, durable execution, recovery, budgets, alerts, auto-pause) — Weeks 7-8.
- Real approved live source ingestion — BLOCKED pending explicit source authorization + verifiable API key.
- Production reviewer/executor authentication — BLOCKED pending reviewed identity provider.

No stage is marked complete merely because this design document exists.

---

## LOCKED POST-WEEK-8 EXPANSION: MASTER ROADMAP V3.0 — 10 POWER UPGRADES

> **OWNER DECISION (locked):** The ten modules below are approved for **future development scope only**. They become eligible for implementation **AFTER** the original Week 8 is formally completed and accepted, **AND** after the owner separately authorizes the expansion implementation. Historical week references in earlier V3 proposals do NOT grant permission to start early. This addendum is documentation-only; no module here is implemented by Command 018-R18.

These are ten additional development modules, **NOT ten new AI agents**. The two core agents remain: AI Lead Hunter and AI Sales Expert.

**01. OPPORTUNITY RADAR** — Monitor authorized company evidence for relevant changes and verified opportunity signals. Separate observed facts from business-need hypotheses.

**02. INTELLIGENT RESEARCH & MODEL ROUTER** — Route simple/complex tasks to appropriate models and deterministic processing paths. Optimize quality, latency and cost. Preserve accuracy and safety.

**03. SALES PLAYBOOK INTELLIGENCE** — Version client-approved sales knowledge, product details, pricing rules, objection responses and conversation policies.

**04. INBOUND REVENUE ACCELERATOR** — Support compliant inbound enquiry response, qualification, routing, calendar scheduling and outcome tracking after authorized channels are operational.

**05. CONVERSATION QUALITY & OBJECTION INTELLIGENCE** — Evaluate authorized conversations, identify missed objections, measure quality and recommend reviewed sales improvements.

**06. DURABLE AUTONOMOUS WORKFLOW ENGINE** — Strengthen queues, persistent checkpoints, retries, idempotency, recovery and failure handling.

**07. CLOSED-LOOP LEARNING** — Use verified business outcomes to evaluate better prompts, rules, rankings and models. Require evaluation and approval before promoting changes.

**08. REVENUE & PROFITABILITY INTELLIGENCE** — Track verified cash collected, client costs, contribution margins, receivables, billing and revenue attribution.

**09. RETENTION & EXPANSION INTELLIGENCE** — Analyze real client health, service quality, renewal signals and permissioned expansion or referral opportunities.

**10. ONE-PERSON AUTONOMOUS CONTROL CENTER** — Provide portfolio-level oversight, permissions, jobs, failures, costs, approvals, pause/kill controls and operating summaries.

### Per-module specification (future scope, NOT implemented)

For each module, future implementation must document: intended business objective; functional scope; architecture/dependencies; security/authorization boundaries; performance and reliability targets; testing and acceptance criteria; cost-control requirements; human review conditions.

### Implementation gate

- **Exactly 10 modules**, locked in this order (01-10).
- **Post-Week-8 only.** No module may begin until Week 8 is formally accepted AND the owner separately authorizes expansion implementation.
- Two core agents preserved (Lead Hunter, Sales Expert). No third core agent.
- All 16 Lead Hunter V2 stages preserved.
- Existing reliability, security, test coverage, authorization, source integrity and core workflow requirements remain mandatory within the original 8-week plan — this expansion must NOT be used to postpone essential Week 1-8 requirements.
- Advanced omnichannel/video features remain in the future backlog.

*End of locked V3.0 addendum.*
