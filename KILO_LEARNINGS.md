# Kilo Learnings — Week 4

## Seven-Area Improvement Scorecard

| Area | Score | Key Learnings |
|------|-------|---------------|
| Contract Validation | 100% | Automated Pydantic-based contract validation caught genuine defects in 17 workspace modules. Required fields, nested payloads, field names/types, response mapping, opportunity ID propagation, and auth/permissions all validated. |
| Authenticated HTTP Integration | 100% | Real HTTP requests with TestClient (no dependency overrides) validated all 9 Sales Expert modules. Session cookie + CSRF token flow works correctly. |
| Browser Acceptance | 100% | Playwright (free, open-source) executed the full 9-module journey through real browser controls on both desktop and mobile 390x844. Data persistence after reload verified. |
| Self-Repair Loop | 100% | Defects captured (CSRF on CRM endpoints, tenant ID mismatch, DATABASE_URL path format), diagnosed, repaired, and regression-tested. All 557 backend tests pass. |
| Desktop Acceptance | 100% | Complete 9-module journey through desktop browser with authenticated session. |
| Mobile Acceptance | 100% | Complete 9-module journey through mobile 390x844 viewport. |
| Backend/Frontend Build | 100% | 557 pytest passed; TypeScript compile clean; Vite build produced 348.55 kB JS + 3.63 kB CSS. |

## Auth Defect Root Cause and Correction

**Root Cause**: Three interrelated issues prevented browser authentication:
1. Wrong QA tenant ID (`qa-tenant-...` instead of `dev-client-...`) in PowerShell runner and seed script
2. DATABASE_URL used Windows backslash paths in SQLite URL (incompatible with URL format)
3. Environment variables not explicitly propagated to uvicorn process
4. `.env` file contained Windows-style path separators

**Correction**:
1. Unified tenant ID to `dev-client-00000000-0000-0000-0000-000000000001` across all configuration
2. Fixed DATABASE_URL to use forward slashes
3. Environment variables set via PowerShell `$env:` (inherited by child processes)
4. Fixed `.env` file with forward-slash paths

## CSRF Security Model

CSRF protection is enforced on all state-changing endpoints via `require_csrf` dependency, which compares `X-CSRF-Token` header against `reviewer_csrf` cookie. Fail-closed: missing/mismatched token returns 403. Test compatibility maintained by auto-including CSRF header in TestClient fixture.

## Contract Validation Mechanism

Automated validation at `backend/app/schemas/contract_validator.py` covers:
- Required fields in request/response models
- Nested payload structure detection
- Field names and data types
- API response mapping consistency
- Opportunity ID propagation across the 9-stage workflow
- Authentication and permissions on mutating endpoints

71 findings categorized; genuine defects fixed (7 CRM CSRF additions, 1 tenant scoping fix); false positives documented.

## Constraints Preserved

- V3.0 and V3.1 roadmap expansions preserved
- Sellbird integration lock preserved (no installation)
- Exactly two core AI agents preserved (no changes)
- No Week 5 development
- No paid dependencies
- No live outreach
- No payments
- No production deployment
- Production readiness: NOT READY
- Commercial execution: HOLD

## Repository Status

- Main branch HEAD: 3b3166b (consolidated Week 4 changes)
- Worktree brash-parka HEAD: a999ca5 (preserved)
- Previously accepted checkpoint: 9e14612 (preserved)
- Backend baseline: 557 tests (all passing)
- No force reset, force push, or destructive Git operations performed
