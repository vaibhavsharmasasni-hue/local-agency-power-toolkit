# VAM AI Sales Agency - Agent Documentation

## Project Overview

VAM (Vikram's AI Marketing) is an AI-powered sales agency platform that provides autonomous lead generation, sales outreach, and CRM management capabilities.

## Architecture

### AI Agents (2)
1. **Lead Hunter** - Autonomous lead discovery and qualification
2. **Sales Expert** - Sales conversation and deal management

### Technology Stack
- Backend: Python 3.10, FastAPI, SQLAlchemy, SQLite/PostgreSQL
- Frontend: TypeScript, React/Vite
- Scheduler: APScheduler with SQLAlchemy jobstore
- Testing: pytest with 177+ tests

## Constraints

- INR 0 expenditure (no paid dependencies)
- No live outreach or payments (simulation-only)
- Per-send owner approval active
- RED01-RED05 owner-only operations
- Hermes certification not extended (expiry: 2026-11-30T23:25:52 IST)

## Development Status

- VAM 022-R4: All 10 phases COMPLETE
- 177 tests PASS, zero regressions
- Git checkpoint: aab458c
- Week 8 acceptance: Tasks 01-10 complete

## Key Directories

- `backend/app/` - FastAPI application
- `backend/tests/` - Test suite
- `.kilo/command/` - Kilo commands
- `.kilo/agent/` - Kilo agents
