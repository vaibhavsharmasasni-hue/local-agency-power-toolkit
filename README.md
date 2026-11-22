# AI Sales Agency

Professional, free-first, performance-based AI Sales Agency.

Two core AI agents:
- Agent 1: AI Lead Hunter — prospect research, qualification, scoring, CRM handoff
- Agent 2: AI Sales Expert — consultative voice sales (Hindi, English, Hinglish)

Central CRM + live digital dashboard.

## Project root

`D:\vam ai agency`

## Folder structure

```
frontend/            React + TypeScript + Tailwind dashboard
backend/             Python + FastAPI API
  app/               Application source
  tests/             Backend tests
agents/
  lead_hunter/       Agent 1 implementation
  sales_expert/      Agent 2 implementation
crm/                 CRM schema and data layer
voice/               STT / TTS / voice framework wiring
integrations/
  telephony/         Telephony adapters
  payments/          Payment adapters
evaluation/          Call analysis, evals, coaching
tests/               Cross-cutting tests
documentation/       Architecture, roadmap, runbooks
infrastructure/      docker-compose, n8n configs, env templates
```

## Status

Week 1 foundation scaffold only. No agents, voice, telephony, or payments implemented yet.

See `documentation/MASTER_ROADMAP.md` and `documentation/SYSTEM_ARCHITECTURE.md`.

## Safety

- Read-only audits performed in Commands 001–002. No existing Hermes, JOHN, Claude, or VAM projects modified.
- No credentials stored in this repository. See `.env.example`.
- No real phone calls, outreach, or payments without explicit authorization.
