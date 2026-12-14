# LOOPBACK architecture (initial foundation)

## Deployment split
- Frontend: Next.js / React / TypeScript, deployed as a separate Render service.
- Backend: FastAPI, deployed as a separate Render web service.
- Transactional data: Supabase PostgreSQL.
- Institutional retrieval: ChromaDB collection(s), separate from transactional case records.
- LLM and email providers: server-side adapters selected through environment configuration.

## Core feature boundaries
1. Intake: natural-language concern -> validated structured case draft.
2. Choose support: reviewed case -> recommended departments -> minimum details per department -> student approval.
3. Support roadmap: approved details only -> connected plan of department actions -> student approval.
4. Timeline and outcome: approved plan + department updates -> dated timeline, outcome summary and email copy.

See `backend/docs/student-journey.md` for features 2 to 4.

## Agent safety boundaries
- AI can extract, suggest, rank and draft; deterministic backend policy checks enforce access and state transitions.
- The student is the source of consent. A coordinator cannot create student consent by checking a box.
- Departments receive only the details the student approved for them.
- Planned, in progress and completed are distinct states; only the department can record progress.
- Agent tools receive least-privilege access; all state-changing actions create audit events.

## RAG boundary
ChromaDB stores approved institutional knowledge only. PostgreSQL stores cases, consent, handoffs,
recipients, communications and audit events. Retrieval must return document/source metadata so
routing explanations can be traced to the source material.
