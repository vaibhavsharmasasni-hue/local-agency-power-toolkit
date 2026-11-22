# AI Sales Agency — System Architecture

## Overview

Frontend (React + TypeScript + Tailwind CSS) communicates with Backend (Python + FastAPI) over HTTP. SQLite is the development/test database. The frontend connects to the backend via CORS-configured HTTP requests from `http://127.0.0.1:5173` (Vite dev server) to `http://127.0.0.1:8000` (FastAPI).

## Component relationships

```mermaid
flowchart LR
    subgraph FE [Frontend]
      A[React Dashboard — Vite]
    end
    subgraph BE [Backend]
      B[FastAPI API]
    end
    subgraph DB [(SQLite CRM)]
      D[(Leads, Contacts, Deals, Activities)]
    end
    A <--> B
    B <--> D
```

## Frontend

- Framework: React 18 + TypeScript + Vite
- Styling: Tailwind CSS (dark theme)
- API layer: Typed TypeScript contracts (`src/api/types.ts`) matching FastAPI Pydantic schemas, centralized fetch helper (`src/api/client.ts`) with abort/timeout support, endpoint functions (`src/api/endpoints.ts`)
- Routing: Hash-based client-side routing (`#/crm`, `#/contacts`, `#/leads`, `#/activities`, `#/pipeline`)
- Port: 5173 (Vite default, CORS-allowed)

## Backend

- Framework: FastAPI + SQLAlchemy 2.x
- Database: SQLite (`crm_dev.db`) via synchronous SQLAlchemy sessions
- Migrations: Versioned SQL migrations (`app/migrations/001_initial_schema.sql`), sole source of truth for schema
- Tenant isolation: Backend-resolved `dev_tenant_id`, `X-Client-Id` header NOT trusted
- Bootstrap: `bootstrap_enabled` defaults to `False`; `POST /client-companies/` returns 403 when disabled
- CORS: Restricted to localhost origins only (3000, 5173)
- Port: 8000

## API Endpoints (v1)

| Resource | Endpoints |
|----------|-----------|
| Client companies | POST, GET, GET/{id}, PUT/{id} |
| Prospect companies | POST, GET, GET/{id} |
| Contacts | POST, GET, GET/{id} (no update/delete) |
| Leads | POST, GET, GET/{id}, PUT/{id}/stage |
| Deals | POST, GET, GET/{id}, PUT/{id}/stage |
| CRM activities | POST, GET, GET/{id}, GET/leads/{id} |
| Audit events | GET, GET/{id} (read-only) |

Lead stages: new, qualified, contacted, converted, lost
Deal stages: open, qualified, proposal, negotiation, won, lost

## Security

- Tenant identity resolved by backend, never from request headers
- `bootstrap_enabled` defaults to `False`
- No unauthenticated client creation in normal operation
- CORS restricted to localhost development origins
- No payment, calling, or AI agent logic implemented

