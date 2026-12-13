# LOOPBACK architecture (initial foundation)

## Deployment split
- Frontend: Next.js / React / TypeScript, deployed as a separate Render service.
- Backend: FastAPI, deployed as a separate Render web service.
- Transactional data: Supabase PostgreSQL.
- Institutional retrieval: ChromaDB collection(s), separate from transactional case records.
- LLM and email providers: server-side adapters selected through environment configuration.

## Core feature boundaries
1. Intake: natural-language concern -> validated structured case draft.
2. Consent: case + permission scope -> department-specific authorized information package.
3. Routing: verified case + approved information + service directory -> explainable coordinated plan.
4. Follow-through: approved plan + events -> handoffs, acknowledgment tracking, reminders, replanning and human-confirmed closure.

## Agent safety boundaries
- AI can extract, suggest, rank and draft; deterministic backend policy checks enforce access and state transitions.
- The student is the source of consent. A coordinator cannot create student consent by checking a box.
- Referrals require coordinator approval.
- Sent, accepted and resolved are distinct states.
- Case closure requires coordinator approval and a recorded outcome.
- Agent tools receive least-privilege access; all state-changing actions create audit events.

## RAG boundary
ChromaDB stores approved institutional knowledge only. PostgreSQL stores cases, consent, handoffs,
recipients, communications and audit events. Retrieval must return document/source metadata so
routing explanations can be traced to the source material.

## Current scaffold scope
Only service configuration, CORS, a health endpoint, a lazy database-engine factory, a Chroma
client factory and a health test are included. No case workflows, LLM calls, email sends, uploads
or automated reminders are implemented yet.
