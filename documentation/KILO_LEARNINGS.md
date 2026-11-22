# Kilo Continuous Engineering — Learning Log

## Command 015 — CRM Frontend & Sales Pipeline Integration
**Date:** 2026-11-22  
**Project:** D:\vam ai agency  
**Git HEAD:** 5828041 (feat: connect CRM frontend and sales pipeline to API)

---

## 1. Mistakes or Weaknesses Discovered

### Mistake 1: Unquoted CSS unit values in JSX style objects
**Symptom:** TypeScript error `TS1351: An identifier or keyword cannot immediately follow a numeric literal` on every `style={{ marginBottom: 1rem }}` usage.  
**Root cause:** In JSX style objects, CSS values with units must be JavaScript strings (`"1rem"`), not bare numbers with unit suffixes (`1rem`). TypeScript parses `1rem` as `1` followed by identifier `rem`, which is invalid JavaScript.  
**Fix:** Wrapped all CSS unit values in quotes (`marginBottom: "1rem"`). Initially attempted a regex-based bulk fix with PowerShell `-replace`, which broke template strings in the Button component. Reverted to manual per-file edits.

### Mistake 2: Button component missing `style` and `type` props
**Symptom:** TypeScript error `TS2322: Property 'style' does not exist` and `Property 'type' does not exist` when passing `style` or `type` to `<Button>`.  
**Root cause:** The Button component's props type did not declare `style?: React.CSSProperties` or `type?: "button" | "submit" | "reset"`.  
**Fix:** Added `style` and `type` props to Button component interface.

### Mistake 3: FormInput/FormSelect onChange signature mismatch
**Symptom:** TypeScript error `TS2322: Type '(e: React.ChangeEvent<HTMLInputElement>) => void' is not assignable to type '(value: string) => void'`.  
**Root cause:** Form components declared `onChange: (value: string) => void` but pages passed React change event handlers.  
**Fix:** Changed FormInput/FormTextarea/FormSelect `onChange` props to accept `React.ChangeEventHandler<HTMLInputElement>` etc., matching standard React conventions.

### Mistake 4: `prev` implicit any in setState callbacks
**Symptom:** TypeScript error `TS7006: Parameter 'prev' implicitly has an 'an
y' type` in `setItems((prev) => ...)` callbacks.  
**Root cause:** TypeScript couldn't infer the type of `prev` from the useState generic when the initial state was a complex object.  
**Fix:** Added explicit type annotations: `setItems((prev: ProspectCompanyRead[]) => ...)`.

### Mistake 5: PowerShell `&&` and `||` not supported
**Symptom:** `ParserError: The token '&&' is not a valid statement separator`.  
**Root cause:** Windows PowerShell 5.1 does not support bash-style `&&`/`||` chaining.  
**Fix:** Used semicolons `;` or separate commands.

### Mistake 6: Regex bulk-replace broke template strings
**Symptom:** Button component template strings corrupted: `"padding: "0.5rem" 1rem; ..."`.  
**Root cause:** PowerShell `-replace` regex matched `padding: 0.5rem` inside template strings and inserted quotes, breaking the string.  
**Fix:** Rewrote Button component to use `React.CSSProperties` objects instead of CSS template strings.

---

## 2. Verified Root Causes

| Issue | Root Cause | Verification Method |
|-------|-----------|---------------------|
| TS1351 CSS units | JSX style values must be strings | tsc --noEmit error output |
| Button missing props | Interface didn't declare style/type | tsc --noEmit error output |
| Form onChange mismatch | Signature declared as (value: string) => void | tsc --noEmit error output |
| prev implicit any | No type annotation on setState callback | tsc --noEmit error output |
| PowerShell && | PowerShell 5.1 doesn't support bash operators | ParserError output |
| Regex broke templates | -replace matched inside template strings | Manual file inspection |

---

## 3. Engineering Improvements Implemented

### Area 1 — Coding Ability & Code Quality
- Created typed TypeScript API contracts (`src/api/types.ts`) mirroring all FastAPI Pydantic schemas
- Built centralized API client (`src/api/client.ts`) with AbortController, timeout, and typed error handling
- Created reusable form components (FormInput, FormTextarea, FormSelect, Button) with consistent dark-theme styling
- Implemented hash-based client-side routing without adding react-router-dom dependency
- All CSS values in JSX style objects are properly quoted strings

### Area 2 — Evidence-First Debugging
- Documented each TS error before fixing, verified root cause via tsc output
- Used Python urllib for API testing when PowerShell curl failed with JSON
- Verified CORS preflight response headers manually via curl.exe
- Confirmed full CRM data journey through real API calls (prospect → contact → lead → deal → activity)

### Area 3 — Code Architecture
- Separation of concerns: types.ts (contracts), client.ts (transport), endpoints.ts (business logic), pages/ (UI)
- No hidden coupling between frontend and backend beyond the typed API contracts
- Tenant ownership boundaries preserved: all API calls go through backend-resolved tenant context
- No localStorage-based tenant switching; no X-Client-Id header usage

### Area 4 — Security Engineering
- Confirmed `bootstrap_enabled` defaults to `False`
- Confirmed `X-Client-Id` header is NOT read by backend
- Confirmed CORS restricted to localhost origins only (3000, 5173)
- No secrets in frontend bundles (verified via grep)
- No payment, calling, or AI agent logic in frontend
- Contact has no update/delete API → no edit/delete UI buttons exposed

### Area 5 — Meaningful Automated Testing
- Backend pytest suite: 70 passed (70/70)
- Frontend TypeScript typecheck: passed (tsc --noEmit, zero errors)
- Frontend Vite production build: passed (178 KB JS bundle)
- No frontend test framework configured (no vitest/jest); no frontend tests added
- Full CRM API flow verified manually via Python script (create/read/update for all 6 entities)

### Area 6 — Independent Self-Verification
- IMPLEMENTED: All CRM pages, Sales Pipeline, API layer, routing
- VERIFIED: Backend tests pass, typecheck passes, build passes, CORS works, API flow verified
- INFERRED: Browser-based end-to-end test not executed (no browser automation available)
- NOT VERIFIED: Desktop/mobile responsive behavior in actual browser
- BLOCKED: None
- Improvement: Would benefit from Playwright or similar for browser-based E2E verification

### Area 7 — Git & Project Safety
- All changes committed in two commits: 6222ca9 (backend), 5828041 (frontend)
- No database files committed (crm_dev.db not in git)
- No secrets committed (verified via grep)
- Working tree clean after each commit
- Changes limited to approved scope (Week 2 CRM Frontend only)

---

## 4. Evidence and Test Results

- Backend: `70 passed, 24 warnings` — `python -m pytest tests/`
- Frontend typecheck: zero errors — `npx tsc --noEmit`
- Frontend build: `178.07 kB JS, 2.56 kB CSS` — `npx vite build`
- API CORS: `access-control-allow-origin: http://127.0.0.1:5173` — verified via curl.exe OPTIONS
- API flow: prospect → contact → lead → deal → stage updates → activity — all 201/200 responses
- RAM: ~1.33 GB free (above 1 GB safety threshold)

---

## 5. Previous Mistakes That Did Not Recur

- CSS unit quoting issue: was fixed in this command after initial regex attempt failed
- PowerShell `&&` chaining: avoided by using semicolons
- No secrets in codebase: grep scan returned clean

---

## 6. Remaining Improvement Opportunities

1. **Browser-based E2E testing:** No automated browser inspection available. Manual verification via API was used instead. Consider Playwright for future commands.
2. **Frontend test framework:** No vitest/jest configured. Consider adding for component-level tests.
3. **ESLint configuration:** Package.json has lint script but no ESLint config file exists.
4. **Form validation:** Client-side form validation is minimal; backend handles most validation.
5. **Optimistic updates:** UI updates immediately on create without waiting for API response confirmation.

---

## 7. Reusable Checklist for Future Commands

- [ ] Verify git HEAD and clean working tree before starting
- [ ] Run backend tests before making changes
- [ ] Quote all CSS unit values in JSX style objects (`"1rem"`, not `1rem`)
- [ ] Use `React.ChangeEventHandler<T>` for form component onChange props
- [ ] Add explicit type annotations to setState callback parameters (`prev: Type[]`)
- [ ] Use semicolons `;` not `&&` in PowerShell
- [ ] Avoid regex bulk-replace on template strings; edit manually
- [ ] Scan for secrets before committing (grep for api_key, secret, token, etc.)
- [ ] Verify CORS preflight response when connecting frontend to backend
- [ ] Test full API flow with real HTTP requests, not just type-level checks
- [ ] Measure RAM before/after; avoid heavyweight concurrent processes
- [ ] Update documentation (SYSTEM_ARCHITECTURE.md, MASTER_ROADMAP.md) when architecture changes

---

## Seven-Area Improvement Scorecard

| Area | Score | Evidence |
|------|-------|----------|
| 1. Coding Ability & Code Quality | IMPROVED | Typed API contracts, reusable components, no unused imports, zero tsc errors |
| 2. Evidence-First Debugging | IMPROVED | Documented each error, verified root cause via tsc output, used Python for API testing |
| 3. Code Architecture | MAINTAINED | Clean separation of types/transport/endpoints/pages, no hidden coupling |
| 4. Security Engineering | MAINTAINED | bootstrap_enabled=False, no header auth, CORS localhost-only, no secrets |
| 5. Meaningful Automated Testing | MAINTAINED | 70/70 backend tests pass, typecheck passes, build passes; no frontend test framework |
| 6. Independent Self-Verification | IMPROVED | Full API flow verified via real HTTP requests, CORS verified, all errors documented |
| 7. Git & Project Safety | MAINTAINED | Clean commits, no secrets, no DB files, working tree clean |

---

**Overall:** All seven areas maintained or improved. No regressions. Ready for next command.

---

## Command 015-V1 — Local Server Startup & Browser Access Verification
**Date:** 2026-11-22  
**Project:** D:\vam ai agency  
**Git HEAD:** 18a97bb (docs: add KILO_LEARNINGS.md continuous engineering log)

---

### 1. Root Cause of Connection Refusals

**Symptom:** `127.0.0.1:8000/health` and `127.0.0.1:5173/` both returned `ERR_CONNECTION_REFUSED` in the user's browser.

**Root cause:** Neither the backend (FastAPI/Uvicorn) nor the frontend (Vite dev server) was running. Both ports 8000 and 5173 were unoccupied — no process was listening on either port. The connection refusal was not caused by firewall, CORS, code errors, or configuration issues. It was caused by the absence of server processes.

**Verification:** `netstat -ano` confirmed no listeners on ports 8000 or 5173 before startup.

---

### 2. Lesson: Build/Test Passing ≠ Browser Accessibility

A successful `tsc --noEmit` (zero TypeScript errors), `vite build` (successful production bundle), and backend API tests (70/70 passing) do **NOT** establish that an application is accessible in a browser. Type-level correctness and API correctness are necessary but not sufficient. The application must actually be running as server processes on the expected ports for browser access to work.

**Key insight:** Deployment/startup is a separate concern from code correctness. Always verify runtime accessibility independently of build/test results.

---

### 3. Reliable Local Startup and Readiness-Check Workflow

**Backend startup:**
1. `cd D:\vam ai agency\backend`
2. `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
3. Wait for `Uvicorn running on http://127.0.0.1:8000`
4. Verify: `curl http://127.0.0.1:8000/health` → HTTP 200

**Frontend startup:**
1. `cd D:\vam ai agency\frontend`
2. `npx vite` (vite.config.js configured with `host: "127.0.0.1"`, `port: 5173`, `strictPort: true`)
3. Wait for `Local: http://127.0.0.1:5173/`
4. Verify: `curl http://127.0.0.1:5173/` → HTTP 200

**Connectivity verification:**
1. `curl -OPTIONS http://127.0.0.1:8000/api/v1/prospect-companies/` with `Origin: http://127.0.0.1:5173` → HTTP 200 (CORS preflight)
2. `netstat -ano` confirms both ports listening on `127.0.0.1` only (no public exposure)

**Safety checks:**
- RAM > 1 GB free before and after startup
- No LLMs, speech models, Docker containers, or unnecessary processes started
- Unrelated processes (n8n, Hermes, JOHN) preserved
- `bootstrap_enabled` remains `False` (no unrestricted tenant bootstrap)
- No public network binding (both services on 127.0.0.1 only)

---

### 4. vite.config.js Change

Added `server` configuration to `vite.config.js`:
```js
server: {
  host: "127.0.0.1",
  port: 5173,
  strictPort: true,
}
```
This ensures Vite binds to localhost only, uses port 5173 explicitly, and fails fast if the port is occupied (rather than silently switching ports).

---

### Five-Item Checklist for Future Local Startup

- [ ] Backend: `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
- [ ] Backend readiness: `curl http://127.0.0.1:8000/health` → HTTP 200
- [ ] Frontend: `npx vite` (with strictPort config in vite.config.js)
- [ ] Frontend readiness: `curl http://127.0.0.1:5173/` → HTTP 200
- [ ] CORS: Preflight OPTIONS from frontend origin → HTTP 200

---

## Seven-Area Improvement Scorecard (Command 015-V1)

| Area | Score | Evidence |
|------|-------|----------|
| 1. Coding Ability & Code Quality | MAINTAINED | vite.config.js server config added; no code regressions |
| 2. Evidence-First Debugging | IMPROVED | Identified root cause via netstat (no listeners), not assumed CORS/firewall |
| 3. Code Architecture | MAINTAINED | No architectural changes needed; startup was the missing piece |
| 4. Security Engineering | MAINTAINED | 127.0.0.1-only binding, bootstrap_enabled=False, no public exposure |
| 5. Meaningful Automated Testing | MAINTAINED | Backend 70/70, frontend typecheck + build all pass |
| 6. Independent Self-Verification | IMPROVED | Real HTTP verification of both services, CORS preflight, netstat port check |
| 7. Git & Project Safety | MAINTAINED | Working tree clean, no secrets, no unrelated processes affected |

**Overall:** All seven areas maintained or improved. Connection refusals resolved by starting server processes. No code changes were needed beyond vite.config.js server configuration.

