# AI Sales Agency — System Architecture

## Overview

Frontend (React + TypeScript + Tailwind) communicates with Backend (Python + FastAPI) over HTTP. PostgreSQL is the final CRM database. SQLite is an optional temporary development/test database. n8n provides self-hosted workflow orchestration.

## Component relationships

```mermaid
flowchart LR
    subgraph FE [Frontend]
      A[React Dashboard]
    end
    subgraph BE [Backend]
      B[FastAPI API]
      C[Agents]
    end
    subgraph DB [(PostgreSQL CRM)]
      D[(Leads, Calls, Payments)]
    end
    subgraph N8N [n8n Workflows]
      E[Workflows]
    end
    subgraph VOICE [Voice]
      F[STT / TTS]
    end
    A <--> B
    B <--> C
    B <--> D
    B <--> E
    C <--> F
```

## Database

- Final CRM database: PostgreSQL (self-hosted via Docker).
- Temporary development/test database: SQLite (optional, file-based). Does not change the final PostgreSQL architecture.
- Tables: leads, calls, conversions, payments, commissions, evaluations.

## Agent 1 — Lead Hunter pipeline

Research → verify → qualify → score → record source → check outreach eligibility → handoff to CRM → Agent 2.

## Agent 2 — Sales Expert pipeline

Inbound lead → voice conversation (Hindi/English/Hinglish) → consultative selling → qualification → objection handling → ethical negotiation → conversion/follow-up → payment collection (authorized) → call analysis → evaluation → strategy update.

## CRM event architecture

Lead created → assigned → contacted → converted → paid → commission attributed → evaluated.

## Real-time dashboard update mechanism

Backend emits events; frontend polls or subscribes via SSE/WebSocket for activity, call status, leads, conversions, payments, commissions, performance.

## Voice framework integration

STT (faster-whisper) → LLM reasoning → TTS (Hindi/Hinglish). Integration point only; not implemented in Week 1.

## Calling-permission verification

Outbound calls only after explicit consent and telecom compliance check. No real calls without authorization.

## Payment verification and commission attribution

Payment received → verified → commission attributed to agent/lead. Sandbox first; real payments require authorization.

## Call-evaluation feedback loop

Call recorded → transcribed → evaluated → coaching feedback → strategy update (controlled).

## Human approval and emergency-stop mechanisms

Human-in-the-loop for payments and strategy changes. Emergency-stop halts outbound activity immediately.
