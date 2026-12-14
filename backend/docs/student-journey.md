# Student journey (Features 02, 03 and 04)

One flow in three steps, each on its existing route:

1. **Choose Your Support** (`/engine/permissions`): pick recommended departments, see exactly what each
   would receive, say yes or no to each, approve the plan.
2. **Your Support Roadmap** (`/engine/routing`): a connected roadmap built from the approved details.
3. **Your Case Timeline & Outcome** (`/engine/follow-through`): planned dates, real progress, the
   outcome summary, and an email copy.

Code: `app/services/journey_workflow.py` (rules and storage), `journey_engine.py` (LLM and output
checks), `journey_schedule.py` (dates), `app/api/v1/endpoints/journey.py`.

## Who decides what

The LLM only suggests and writes. The backend decides.

| Decision | Made by |
| --- | --- |
| Which departments exist and can be recommended | Active departments in the database |
| Which case facts a department may be offered | Department access rules and institutional policies |
| Which of those facts are proposed | LLM picks fact ids; the backend copies the text from the case |
| What is shared | The student, per department, then once more for the whole plan |
| Dates | Backend: Monday to Friday, starting the working day after approval |
| In progress / completed | The department itself, with a note |
| Email sent | The mail server's confirmation |

LLM output is checked against a strict schema and against content rules: no promises or made-up
figures, no whole-case sharing, no copying one department's details into another's plan, no
circular steps. Output that fails is corrected at most twice, then refused. Nothing is saved.

## Security model

- **Students** can open only cases linked to them (`cases.student_actor_id`). Staff set the link and
  the email on the Understand page (`PUT /cases/{id}/student-contact`).
- **Only a student** can select, approve, restart, approve a roadmap or send the email.
- **Approval is tied to what was shown.** Decisions carry a hash of the proposal; a changed proposal
  is refused and must be reviewed again.
- **Departments** see only their own approved snapshot, and only with their own credential from
  `DEPARTMENT_ACCESS_TOKENS`. The older shared officer token is not accepted here because its
  department comes from a header the caller controls.
- **Changing choices** withdraws the approval immediately. Earlier versions are kept as history.
- The browser only ever receives a masked email address.
- The new tables have row level security enabled with no policies, so Supabase's public API roles
  cannot read them. The backend connects as the table owner.
- Once a case has an approved journey plan, the older consent, routing and follow-through routes
  return `409 case_uses_student_journey` for it, so there is one source of truth. Old records are
  kept and are never shown as results of the new plan.

For local development, `APP_ENV=development` with `ALLOW_DEV_COORDINATOR_AUTH=true` lets the app act
as a student or coordinator without tokens. Never enable this on a deployed system.

## Configuration

Set these in `.env` (names are also in `.env.example`):

| Variable | Purpose |
| --- | --- |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` | Mail server sign-in |
| `SMTP_FROM_EMAIL` | Sender address |
| `SMTP_USE_TLS` | `true` for STARTTLS (587) or TLS (465) |
| `EMAIL_PROVIDER` | `smtp`, `resend`, or blank to use SMTP when `SMTP_HOST` is set |
| `STUDENT_ACCESS_TOKENS` | JSON: `{"student-id": "long random code"}` |
| `DEPARTMENT_ACCESS_TOKENS` | JSON: `{"department_code": "long random token"}` |
| `APP_TIMEZONE` | Time zone for planned dates |

Without email settings the email button explains that sending is not set up, and reports no success.

## Recording department progress

There is no staff screen for this yet. Use the API with a department token:

```text
GET  /api/v1/cases/{case_id}/journey/department-view
POST /api/v1/cases/{case_id}/journey/actions/{action_id}/updates
     {"status": "in_progress" | "completed", "note": "at least 10 characters"}
```

The timeline updates and the outcome is rewritten the next time the student opens the page.

## Migration

`0007_simplified_student_journey` only adds: two nullable columns on `cases` and seven `journey_*`
tables. Run from `backend/`:

```powershell
..\.venv\Scripts\alembic.exe upgrade head
```

## Tests

`tests/test_journey_api.py` runs against a temporary PostgreSQL that it starts itself when
PostgreSQL is installed, or against `TEST_DATABASE_URL`. It never uses `DATABASE_URL`. The LLM and
mail server are replaced with fakes, so a passing test does not mean a real email was sent.
