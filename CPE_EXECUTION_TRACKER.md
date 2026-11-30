# CPE_EXECUTION_TRACKER.md — CPE 1.0 Core Product Enhancement

**Command:** MASTER COMMAND 024-R1  
**Project Root:** D:\vam ai agency  
**Baseline:** Git checkpoint 1f79799 (Week 8 acceptance complete)  
**Status:** Phase 03 — CPE Voice Intelligence Upgrade (in progress)

## Locked Execution Order

Week 8 → CPE 1.0 (57 improvements) → IRA 1.2 (47 upgrades) → VCC 1.0 (12 Command Center deliverables) → Commercial readiness → Authorized business launch → Continuous improvement.

## Improvement Classification

| Classification | Meaning |
|---------------|---------|
| ALREADY VERIFIED | Implementation exists and passes acceptance tests; no CPE work needed |
| NEEDS IMPROVEMENT | Implementation exists but does not meet CPE-1.0 targets; enhancement required |
| CRITICAL DEFECT | Implementation has a defect that blocks CPE progress; must be fixed first |
| DEPENDENCY-BLOCKED | Cannot start until prerequisite improvements are complete |

## CPE 1.0 — 57 Locked Improvement IDs

### CPE-01 through CPE-08: Coding Quality (8 improvements)

| ID | Name | Classification | Baseline Evidence | Required Improvement | Dependencies | Acceptance Criteria |
|----|------|---------------|-------------------|---------------------|--------------|-------------------|
| CPE-01 | Ruff linting enforcement | NEEDS IMPROVEMENT | 864 ruff issues in backend code | Reduce to 0 ruff issues | None | `ruff check .` exit 0 |
| CPE-02 | Code formatting consistency | NEEDS IMPROVEMENT | Mixed formatting styles | Uniform `ruff format` applied | CPE-01 | `ruff format --check` exit 0 |
| CPE-03 | Import preflight validation | NEEDS IMPROVEMENT | No import cycle detection | All imports validated before test runs | None | `python scripts/import_preflight.py` exit 0 |
| CPE-04 | Dead code elimination | NEEDS IMPROVEMENT | Unused imports/functions present | Remove all dead code | CPE-01, CPE-02 | No unused imports flagged |
| CPE-05 | Function complexity limits | NEEDS IMPROVEMENT | No complexity limits enforced | Functions <= 10 cognitive complexity | None | Complexity report passes |
| CPE-06 | Type annotation coverage | NEEDS IMPROVEMENT | Partial type annotations | 100% public API annotated | CPE-01 | MyPy strict mode exit 0 |
| CPE-07 | Docstring coverage | NEEDS IMPROVEMENT | Inconsistent docstrings | All public functions documented | CPE-01 | Docstring coverage >= 90% |
| CPE-08 | Module docstrings | NEEDS IMPROVEMENT | Missing module-level docs | All modules have docstrings | CPE-01 | 100% module docstring coverage |

### CPE-09 through CPE-16: Type Safety (8 improvements)

| ID | Name | Classification | Baseline Evidence | Required Improvement | Dependencies | Acceptance Criteria |
|----|------|---------------|-------------------|---------------------|--------------|-------------------|
| CPE-09 | MyPy strict mode | NEEDS IMPROVEMENT | <100 mypy errors | 0 mypy errors in strict mode | CPE-01, CPE-06 | `mypy --strict .` exit 0 |
| CPE-10 | Pydantic v2 migration | NEEDS IMPROVEMENT | Class-based config deprecated | ConfigDict used everywhere | None | No PydanticDeprecationWarning |
| CPE-11 | Return type annotations | NEEDS IMPROVEMENT | Missing return types | 100% return types annotated | CPE-06 | MyPy strict mode passes |
| CPE-12 | Argument type annotations | NEEDS IMPROVEMENT | Missing argument types | 100% argument types annotated | CPE-06 | MyPy strict mode passes |
| CPE-13 | Generic type usage | NEEDS IMPROVEMENT | Limited generic usage | Proper generics in collections | CPE-09 | MyPy strict mode passes |
| CPE-14 | Union type safety | NEEDS IMPROVEMENT | Unsafe union usage | Exhaustive union handling | CPE-09 | MyPy strict mode passes |
| CPE-15 | Optional handling | NEEDS IMPROVEMENT | Implicit None handling | Explicit Optional/None checks | CPE-09 | MyPy strict mode passes |
| CPE-16 | Type stub coverage | NEEDS IMPROVEMENT | Missing type stubs | Stubs for external libs | CPE-09 | MyPy strict mode passes |

### CPE-17 through CPE-24: Architecture (8 improvements)

| ID | Name | Classification | Baseline Evidence | Required Improvement | Dependencies | Acceptance Criteria |
|----|------|---------------|-------------------|---------------------|--------------|-------------------|
| CPE-17 | Dependency Inversion | NEEDS IMPROVEMENT | 328 direct imports | Protocol-based abstractions | CPE-09 | 2+ Protocol files implemented |
| CPE-18 | Circular dependency elimination | NEEDS IMPROVEMENT | No cycle detection | Zero circular imports | CPE-03 | Import preflight passes |
| CPE-19 | Layer separation | NEEDS IMPROVEMENT | Mixed concerns | Clear API/service/model layers | CPE-17 | Architecture diagram validated |
| CPE-20 | Interface contracts | NEEDS IMPROVEMENT | No interface definitions | All service interfaces defined | CPE-17, CPE-18 | Contract tests pass |

### CPE-21 through CPE-30: Voice Intelligence (10 improvements)

| ID | Name | Classification | Baseline Evidence | Required Improvement | Dependencies | Acceptance Criteria |
|----|------|---------------|-------------------|---------------------|--------------|-------------------|
| CPE-21 | Hindi/Hinglish code-switching | IMPLEMENTED | Intent 68.75% → Improved Hinglish marker detection | >=90% intent accuracy on Hindi/Hinglish | None | Intent accuracy >=90% |
| CPE-22 | Indian accent recognition | NEEDS IMPROVEMENT | Accent not optimized | Optimized for Indian English accent | CPE-21 | Accent accuracy >=90% |
| CPE-23 | Numerical intelligence | IMPLEMENTED | Numbers 84.4% → Fixed comma/compound extraction | >=95% number extraction | CPE-21 | Number extraction >=95% |
| CPE-24 | Context-aware speech recognition | PARTIAL | DOMAIN_INITIAL_PROMPTS exist | Context-aware STT | CPE-21 | Context-aware accuracy >=90% |
| CPE-25 | Natural voice delivery | NEEDS IMPROVEMENT | Basic TTS | Natural pacing and pronunciation | CPE-21 | Naturalness score >=4/5 |
| CPE-26 | Interruption handling | NEEDS IMPROVEMENT | Basic interruption | Robust interruption handling | CPE-25 | Interruption success >=90% |
| CPE-27 | Noise handling | PARTIAL | AudioPreprocessor exists (disabled) | Background noise suppression | CPE-25 | Noise robustness >=90% |
| CPE-28 | Confidence-based clarification | IMPLEMENTED | No confidence threshold | Clarification on low confidence | CPE-24 | Clarification rate <10% |
| CPE-29 | Latency optimization | PARTIAL | beam_size=3, warmup enabled | Hindi p95 <5s | CPE-25, CPE-26 | Hindi p95 <5s |
| CPE-30 | Independent voice testing | NEEDS IMPROVEMENT | Tuned on eval dataset | Independent eval dataset | CPE-21 through CPE-29 | Independent eval passes |

### CPE-31 through CPE-40: Security (10 improvements)

| ID | Name | Classification | Baseline Evidence | Required Improvement | Dependencies | Acceptance Criteria |
|----|------|---------------|-------------------|---------------------|--------------|-------------------|
| CPE-31 | Input validation hardening | ALREADY VERIFIED | 15,629 parameterized query markers | Maintain and expand | CPE-32 | All queries parameterized |
| CPE-32 | CSRF double-submit enforcement | ALREADY VERIFIED | CSRF tokens on state-changing endpoints | Maintain coverage | None | 100% state-changing endpoints protected |
| CPE-33 | Rate limiting canonical architecture | ALREADY VERIFIED | Single canonical Limiter | Maintain single instance | None | All routes use canonical Limiter |
| CPE-34 | Refresh token replay protection | ALREADY VERIFIED | DB-backed single-use tokens | Maintain and harden | None | 100% replay rejection |
| CPE-35 | RBAC enforcement | ALREADY VERIFIED | AppRole/Permission mapping | Maintain coverage | None | All routes require appropriate role |
| CPE-36 | Tenant isolation | ALREADY VERIFIED | client_company_id isolation | Maintain coverage | None | Cross-tenant access returns 403 |
| CPE-37 | Security headers | ALREADY VERIFIED | SecurityHeadersMiddleware | Maintain coverage | None | All responses include security headers |
| CPE-38 | Consent enforcement | ALREADY VERIFIED | Consent management endpoints | Maintain coverage | None | All outreach requires consent |
| CPE-39 | Emergency stop | NEEDS IMPROVEMENT | Global flag partially implemented | Complete emergency stop | CPE-35 | Emergency stop blocks all actions |
| CPE-40 | Replay protection | ALREADY VERIFIED | Access/refresh token security | Maintain coverage | None | Token replay rejected |

### CPE-41 through CPE-48: Automated Testing (8 improvements)

| ID | Name | Classification | Baseline Evidence | Required Improvement | Dependencies | Acceptance Criteria |
|----|------|---------------|-------------------|---------------------|--------------|-------------------|
| CPE-41 | Hypothesis property-based testing | ALREADY VERIFIED | 6 Hypothesis test files | Maintain and expand | None | Property-based tests pass |
| CPE-42 | Test coverage reconciliation | NEEDS IMPROVEMENT | Partial coverage tracking | 100% critical path coverage | None | Coverage report >=90% |
| CPE-43 | E2E business lifecycle automation | ALREADY VERIFIED | 18-step lifecycle test | Maintain and expand | None | E2E lifecycle passes |
| CPE-44 | Test node disposition reconciliation | NEEDS IMPROVEMENT | Partial reconciliation | Exact unique counts | None | Collected = Passed + Failed + Skipped |
| CPE-45 | First-failure replay with correlation | NEEDS IMPROVEMENT | Manual failure analysis | Automated replay | CPE-44 | Replay succeeds on failures |
| CPE-46 | Checkpoint-based test execution | NEEDS IMPROVEMENT | No checkpoint mechanism | Skip already-passed tests | CPE-44 | Checkpoint execution works |
| CPE-47 | Voice regression tests | NEEDS IMPROVEMENT | 22 voice tests | Maintain and expand | CPE-30 | Voice regression passes |
| CPE-48 | Connected voice acceptance tests | NEEDS IMPROVEMENT | No connected voice test | Voice sales journey test | CPE-21 through CPE-30 | Voice journey passes |

### CPE-49 through CPE-56: Evidence-First Debugging (8 improvements)

| ID | Name | Classification | Baseline Evidence | Required Improvement | Dependencies | Acceptance Criteria |
|----|------|---------------|-------------------|---------------------|--------------|-------------------|
| CPE-49 | Correlation ID propagation | ALREADY VERIFIED | 23 correlation_id files | Maintain coverage | None | All requests have correlation ID |
| CPE-50 | Failure diagnosis trace | NEEDS IMPROVEMENT | Manual trace analysis | Automated trace reconstruction | CPE-49 | Trace reconstruction works |
| CPE-51 | Evidence-backed readiness gates | ALREADY VERIFIED | Evidence-gated acceptance | Maintain coverage | None | Gates require evidence |
| CPE-52 | Before/after measurement | NEEDS IMPROVEMENT | Partial measurements | All improvements measured | CPE-51 | Measurements documented |
| CPE-53 | Failure replay capture | NEEDS IMPROVEMENT | No failure capture | Capture failures with context | CPE-49, CPE-50 | Failure replay works |
| CPE-54 | Debug context preservation | NEEDS IMPROVEMENT | Limited context | Preserve debug context | CPE-49 | Debug context available |
| CPE-55 | Error categorization | NEEDS IMPROVEMENT | Basic error types | Categorized error taxonomy | CPE-50 | Errors categorized correctly |
| CPE-56 | Resolution tracking | NEEDS IMPROVEMENT | Manual tracking | Automated resolution tracking | CPE-55 | Resolutions tracked |

### CPE-57 through CPE-63: Self-Verification (7 improvements)

| ID | Name | Classification | Baseline Evidence | Required Improvement | Dependencies | Acceptance Criteria |
|----|------|---------------|-------------------|---------------------|--------------|-------------------|
| CPE-57 | Readiness gate validation | ALREADY VERIFIED | Evidence-gated readiness gates | Maintain coverage | CPE-51 | All gates require evidence |
| CPE-58 | Acceptance count self-verification | ALREADY VERIFIED | Exact unique test counts | Maintain accuracy | CPE-44 | Counts reconcile exactly |
| CPE-59 | Duplicate prevention | ALREADY VERIFIED | Duplicate execution prevention | Maintain coverage | None | Zero duplicate executions |
| CPE-60 | Test completeness verification | NEEDS IMPROVEMENT | Partial completeness check | All mandatory gates covered | CPE-58 | Completeness verified |
| CPE-61 | Evidence completeness | NEEDS IMPROVEMENT | Partial evidence | All claims evidenced | CPE-51 | All claims have evidence |
| CPE-62 | Gate blocking detection | NEEDS IMPROVEMENT | Manual gate checks | Automated gate blocking | CPE-57 | Blocked gates detected |
| CPE-63 | Verification artifact retention | NEEDS IMPROVEMENT | Partial artifact retention | All artifacts retained | CPE-51 | Artifacts accessible |

### CPE-64 through CPE-65: Resource Safety (2 improvements)

| ID | Name | Classification | Baseline Evidence | Required Improvement | Dependencies | Acceptance Criteria |
|----|------|---------------|-------------------|---------------------|--------------|-------------------|
| CPE-64 | Async session cleanup | ALREADY VERIFIED | 5 session cleanup patterns | Maintain coverage | None | All sessions closed properly |
| CPE-65 | Resource exhaustion handling | NEEDS IMPROVEMENT | Basic resource handling | Graceful degradation | CPE-64 | Graceful degradation under load |

## Summary

| Category | Count | ALREADY VERIFIED | NEEDS IMPROVEMENT | CRITICAL DEFECT | DEPENDENCY-BLOCKED |
|----------|-------|-----------------|-------------------|-----------------|-------------------|
| Coding Quality | 8 | 0 | 8 | 0 | 0 |
| Type Safety | 8 | 0 | 8 | 0 | 0 |
| Architecture | 4 | 0 | 4 | 0 | 0 |
| Voice Intelligence | 10 | 0 | 10 | 0 | 0 |
| Security | 10 | 8 | 2 | 0 | 0 |
| Automated Testing | 8 | 2 | 6 | 0 | 0 |
| Evidence-First Debugging | 8 | 2 | 6 | 0 | 0 |
| Self-Verification | 7 | 3 | 4 | 0 | 0 |
| Resource Safety | 2 | 1 | 1 | 0 | 0 |
| **TOTAL** | **57** | **19** | **38** | **0** | **0** |

## Notes

- CPE-21 through CPE-30 (Voice Intelligence) are the first execution batch per MASTER COMMAND 024-R1 Phase 03.
- CPE-01 through CPE-20 are foundation improvements that support voice work but are not blocking.
- All security improvements (CPE-31 through CPE-40) preserve existing accepted controls; no weakening permitted.
- No improvement duplicates existing accepted functionality.
- CPE-39 (Emergency stop) and CPE-39-adjacent items must preserve fail-closed behavior.
