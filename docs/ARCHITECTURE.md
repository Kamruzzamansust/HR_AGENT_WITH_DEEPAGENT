# Architecture

A modular monolith: one deployable app, one folder per business domain, thin HTTP routers, and an agent layer that only assembles what the modules provide.

## Layout

```
src/hr_agent/
  main.py              app factory: lifespan, error handlers, routers
  worker.py            Celery entry point (imports each module's tasks)
  models.py            registry: imports every module's models (Alembic, seed, create_schema)
  core/                shared plumbing, no business rules
    config.py  db.py  auth.py  rbac.py  errors.py  clock.py  ratelimit.py  observability.py  celery_app.py
  api/
    deps.py            FastAPI dependencies (who is calling, chat access, rate limit, agent graph)
    routers.py         the list of all routers
  modules/             one folder per HR domain
    <domain>/
      models.py        SQLAlchemy tables for this domain
      schemas.py       Pydantic request and response models (the HTTP contract)
      service.py       business rules and SQL. The only place rules live
      router.py        HTTP endpoints, thin (only where the domain has an API)
      tools.py         the assistant's tools for this domain, thin wrappers over service.py
      tasks.py         background jobs (Celery), if any
  agents/              the assistant layer
    supervisor.py      builds one graph per role from the subagent registry
    subagents/         one folder per specialist: prompt.py, agent.py (tools per role, spec()), __init__.py
    toolkit.py         helpers shared by tools (guarded, get_current_date, skills_for)
    middleware.py      audit, PII guard, call limits
  seed/                fictional company data
```

Domains today: `employees`, `leave`, `attendance`, `approvals`, `recruitment`, `analytics`, `lifecycle`, `grievances`, `announcements`, `notifications`, `knowledge`, `threads`, `audit`, `relations` (tickets), `identity`, `system`, `payroll`, `performance`, `monitoring`, `insights`, `feedback`.

## Rules

1. **Routers are thin.** Parse the request schema, call one `service` function, return a `response_model`. No SQL, no business rules, no `try/except` for domain errors.
2. **Services own the rules and the security.** Every service function that touches protected data calls `rbac.authorize` and re-checks its inputs. The assistant's tools and the HTTP routers call the same service functions, so the rules cannot differ.
3. **Errors are raised, not returned.** Services raise `DomainError` subclasses from `core/errors.py` (`NotFound`, `Conflict`, `Invalid`, `NotAllowed`, `Expired`, `Unavailable`). `register_handlers` maps them to HTTP in one place. Agent tools wrap with `@guarded` so the model gets the message instead of a crash.
4. **Dependency direction:** `router -> service -> models -> core`. Modules may call another module's `service` (for example leave and recruitment use `approvals`), never its router. `core` never imports a module. `agents` import modules; modules never import `agents` except the shared `HRRequestContext`.
5. **Models stay in their module.** Cross-module foreign keys use table-name strings (`"hr.employees.id"`), so modules do not import each other's models just for a relationship.
6. **Identity comes from the verified token.** `HRRequestContext` is built from the JWT. Tools and services never accept a user id from the model.
7. **Humans decide.** A sensitive action is an approval request (`approvals`), executed by a handler after an authorised person approves. Assistants propose; they have no deciding tool.
8. **Personal data stays out of the LLM.** Tools return references and closed-vocabulary facts. See `recruitment/tools.py` and `approvals.list_pending(for_agent=True)`.

## Analytics and reports (`modules/analytics`)

Read-only by construction, four layers deep: (1) `sql_guard.py` (sqlglot) accepts one SELECT on allowlisted views, refuses DML, system functions and other schemas, strips comments and forces a LIMIT, and the service runs the SQL it re-rendered; (2) the no-login DB role `hr_analytics_ro` can only SELECT the `analytics.*` views; (3) the transaction is read-only with a 5 s timeout; (4) the payroll and gender views check `app.role` inside the database. The views (migration `0004`) hold aggregates only and hide groups under 5 (`analytics.k`). There is no `models.py` because the module owns views, not tables.

The monthly report (`report.py`) runs fixed queries through the same guarded path, renders one Jinja template to HTML and (PyMuPDF Story) PDF, and draws charts as static SVG (`charts.py`, following the data-viz rules: validated palette, one hue for magnitude, a table beside every chart). Sections depend on the role (variants `base`, `pay`, `pay-div` in the file name), and a file is downloadable only by a caller who may see every section in it. Files go to `REPORTS_DIR` (default `data/reports`).

Reseeding drops the `analytics` schema; restore it with `alembic downgrade 0001 && alembic upgrade head`.

## Lifecycle, relations and notifications

- **`lifecycle`**: onboarding, offboarding and transfer workflows. Templates are data (`templates.py`: task, owning department, due offset). Onboarding starts after a confirm card; offboarding and transfer are approval-engine proposals (`offboarding_start`, `transfer`, approved by the HR manager). Tasks are completed by people in the owning department (IT, Finance, HR, Admin; the HR manager may complete any), and **only the last completed task** runs the completion step that changes the employee (onboarding: probation and sign-in; offboarding: resigned, access ends; transfer: department and manager).
- **`grievances`**: intake records a category only (summary text is generic; the story is taken by a human officer). Harassment and discrimination go to the HR manager, everything else to the least-loaded HR executive, never the complainant. Reads run under the no-login role `hr_grievance_reader` with row-level security (migration `0005`) on top of the service checks; every read is audited. Officers acknowledge (2 working days) and resolve through the API; the assistant has no tool for either.
- **`announcements`**: HR executive drafts, HR manager approves (`announcement_publish`) or publishes directly; publishing notifies the audience.
- **`notifications`**: in-app notices written inside the producing transaction (leave decisions, workflow events, grievance updates, announcements); bodies never carry sensitive detail.
- Reseeding drops the grievance RLS as well; `alembic downgrade 0001 && alembic upgrade head` restores it.

## Payroll and performance (Phase 6)

- **`payroll`**: `rules.py` holds the pay rules as data and pure functions (FICTIONAL placeholders; Finance and HR/legal must sign off, and `RULES_VERSION` is stored on every run). `service.calculate` recomputes a month from salary history, attendance and approved unpaid leave; `preview` and `find_discrepancies` compare it with a stored run (the assistant uses these, payroll officer only). The run lifecycle is people-only: prepare (draft) -> validate (refused while any discrepancy exists; stores a records hash) -> HR manager approval through the approval engine (`payroll_run`, hash re-checked) -> hand-off to Finance after month end (hash re-checked, employees notified their slip is ready). **There is no assistant tool that prepares, approves, hands over or pays**, and disbursement stays in Finance's system.
- Database guards (migration `0006`): a trigger enforces the state machine and makes a handed-off run immutable; a second trigger freezes the records of any run that is not a draft; row-level security on `hr.payroll_records` (role `hr_payroll_reader`: the payroll officer sees all, anyone else only their own row from a handed-off run). Slip reads and the Finance export run under that role. Slips render as PDF in memory (never written to disk, `Cache-Control: no-store`).
- **`performance`**: appraisal history and factual drafts, skill gaps (designation requirement minus recorded level), mandatory training, PIP status, training assignment, and two proposals through the approval engine (`pip_update`: complete or extend; `promotion`: one level up with a percentage, checked again at approval, the new gross computed from the current salary so the proposer never sees pay). Reads are scoped (self, reports, HR) and reads of another person's data are audited. Groups under 5 are not analysed together.
- The assistant sees employee codes only; names and pay appear in the approver's view and are hidden from the assistant (`approvals.AGENT_HIDDEN`).
- Reseeding drops these triggers and the payroll RLS as well; `alembic downgrade 0001 && alembic upgrade head` restores them.

## Proactive operations (Phase 7)

- **`monitoring`**: scheduled checks that are plain SQL, no model. `detectors.py` (probation ending, contracts and documents expiring, attendance reminders, approvals waiting, overdue training and tasks, unacknowledged grievances), `compliance.py` (eight checks against the rule table in `rules.py`), and the anomaly detectors from `insights`. Every check returns `Finding`s; `service.run_monitor` is the only writer. It records each finding once (`hr.monitor_findings`, unique on monitor plus key), tells people and opens the HR task **once** when a finding is first raised, resolves what has cleared, logs the run (`hr.monitor_runs`, exception class only) and writes a system audit event. Running a check twice raises nothing new. Compliance and anomaly checks tell the HR manager once per run with a count, never one notice per person.
- **Schedule**: `schedule.py` is the Beat table as data (company time, Asia/Dhaka). `tasks.py` has the Celery tasks; a failed monitor is recorded and does not stop the others, and is not retried blindly (a retry could send a notice twice). Run: `celery -A hr_agent.worker worker -l info -c 2` and `celery -A hr_agent.worker beat -l info`. A test fails if a detector is not scheduled or a scheduled task does not exist. Jobs that need a database engine use `core/asyncjob.run`.
- **Compliance rule table** (`monitoring/rules.py`): company-policy limits (from the policy documents) and statutory limits. The statutory rows are **FICTIONAL placeholders** (`STATUTORY_VERSION = "FICTIONAL-BD-2026.1"`); HR and legal must replace them with the current law and bump the version. Each compliance finding stores the version it was checked against. A finding is a reason to check, never legal advice or a confirmed breach.
- **`insights`**: `anomalies.py` (robust z-score against the person's own department, company-wide if the department has under 5 people, with a minimum amount so small numbers never flag; hard rules for a shared bank account, a payroll line after the exit date, and a pay jump with no salary change; leave and sick leave are never read), `forecast.py` (company-wide headcount from the guarded analytics view, with a range and a backtest on the last three months), `conflicts.py` (the same rule with different numbers in different active policy documents; the HR manager decides which to correct). Anomaly findings are flags for review: HR only (pay-related flags also the payroll officer), reads are audited, and nothing in the system acts on one.
- **`feedback`**: voluntary, anonymous. `hr.feedback` has no employee column (month, department only when it has 5 or more people, topic, 1-5 rating, optional short comment, lexicon sentiment); `hr.feedback_receipts` allows one submission per person per month and holds no feedback id. Comments are screened (contact details, employee codes, employee names), cleared after 3 to 4 months, and never returned one by one. HR sees aggregates for groups of 5 or more responses and words used by at least 5 comments. The assistant has no submit tool (a chat thread belongs to a user), and the submit path writes no audit row with the sender. Residual risk for the DPO: someone with direct database access could narrow a month and department to the few people who submitted that month.
- **Agents**: `compliance-monitoring` (new; HR roles, and the payroll officer for pay-related flags only) reads findings and policy conflicts; `workforce-intelligence` gained `forecast_headcount` and `get_feedback_summary` (HR roles). All read-only: no tool acknowledges, resolves, runs, messages or submits. People acknowledge findings through the API.
- **Not built**: birthday and work-anniversary notices (they need each person's consent and an opt-out store), email and chat delivery (in-app notices only), per-department forecasts (groups under 5), a model-written digest (the monthly digest generates the existing report and notifies the HR manager), sentiment in languages other than English.

## Report jobs and the web UI

- **Monthly report is a background job.** `analytics/jobs.py`: `start` checks `report.monthly`, writes a `hr.report_jobs` row and queues `hr.generate_report` (Celery); the worker rebuilds the requester's context from `hr.users` (current role) and calls `report.generate`, then notifies the requester. Only the requester reads a job (`get_report_status`, `GET /api/v1/reports/jobs/{id}`); others get 404. A job runs only from `queued` (a redelivered message cannot run it twice) and one older than 10 minutes reads as failed. The assistant tools are `start_monthly_report` and `get_report_status`; `POST /api/v1/reports/monthly` still builds synchronously for API callers.
- **Frontend** (`frontend/`, React + TypeScript + Vite). Chat over SSE (`fetch` stream, not `EventSource`: it needs a body and a token header), confirm cards for human-in-the-loop actions, notifications bell, report links opened through the signed-in session. Dev: `cd frontend && npm install && npm run dev` (port 5173, `/api` proxied to `127.0.0.1:8000`, so no CORS in development). Tests: `npm test`. The token is in `sessionStorage`, the page loads no third-party scripts and renders no raw HTML. Production needs a same-origin reverse proxy (or CORS for one origin) and OIDC sign-in in place of the dev login; both are open items.

## Add a new domain (example: payroll)

1. (Payroll was added this way; `modules/payroll` is a worked example.) `modules/payroll/models.py` exists. Add columns, then `alembic revision --autogenerate`, review it, and test it on a scratch database.
2. `schemas.py`: request and response models.
3. `service.py`: the rules. Start each public function with `rbac.authorize(ctx, "payroll.read_self")` and add the permission to `core/rbac.py`.
4. `router.py`: thin endpoints with `response_model`. Add the router to `api/routers.py`.
5. `tools.py`: thin `@tool` wrappers (`@guarded` where useful). Never take a user id as an argument.
6. If it needs an approval, register a `Handler` with `approvals.register(...)` in `service.py` and import that service in `api/routers.py`.
7. Tests in `tests/test_<domain>.py`: happy path, every refusal, and a mutation check on each safety rule.

## Add a new specialist agent

Create a folder `agents/subagents/<name>/` with `prompt.py` (`PROMPT`, `ROUTING_HINT`), `agent.py` (`tools_for(role)`, `spec(role, fallback)`, returning `None` for roles that must not get it) and an `__init__.py` that exports `spec` and `ROUTING_HINT` (the spec passes `skills_for("<name>")` and its playbooks live in `company_context/skills/<name>/`), then add the package to `MODULES` in `agents/subagents/__init__.py`. The supervisor's prompt and subagent list are built from that list.

## Skills (playbooks for the specialists)

Each specialist has detailed, task-specific playbooks as Deep Agents skills: `company_context/skills/<subagent-name>/<skill-name>/SKILL.md` (plus optional `references/`). The subagent spec passes `"skills": skills_for("<subagent-name>")`; custom subagents do not inherit skills, and skill state is isolated per subagent. Skills are read through the read-only `/company/` route.

- **In the prompt:** short, always-on safety rules (never approve, no personal data, cite sources). **In a skill:** step-by-step method, decision tables, examples. Do not move a safety rule into a skill, because skills load only when the model chooses them.
- **Rules for a skill:** frontmatter `name` equals the folder name (lowercase, hyphens); `description` says what it does and when to use it; body under 200 lines; link supporting files one level deep (`references/x.md`). Tools named in backticks must exist for that subagent. `tests/test_skills.py` enforces all of this.
- **Facts:** numbers that code or tools own (leave rules, scores) stay in the tools. A skill explains how to present them and tells the model the tool result wins.
- **Add a skill:** create the folder, write `SKILL.md`, run `pytest tests/test_skills.py`. **Add skills for a new subagent:** create `company_context/skills/<name>/`.

## Add a background job

Create `modules/<domain>/tasks.py` with `@celery_app.task` functions (import `celery_app` from `core/celery_app.py`) and import it in `worker.py`. Run: `celery -A hr_agent.worker worker -l info -c 2`.

## Commands

- API: `uvicorn hr_agent.main:app`
- Worker: `celery -A hr_agent.worker worker -l info -c 2`
- Live trace of every chat run in the API terminal: set `AGENT_TRACE=true` (`core/trace.py`). It prints model calls (provider, model, tokens, time, failures), tool calls and specialist hand-offs, and never message text; tool arguments show names only, except the specialist name, month, limit and analytics SELECTs. It also hides the `/notifications` polling from the access log.
- Worker and Beat in Docker: `docker compose up -d --build` (services `worker`, `beat`; `Dockerfile`, non-root, no secrets in the image, `.env` is passed at run time). Run exactly one `beat`. They use host networking so they reach the dev Postgres on 127.0.0.1:5433; change that for any other setup (see the header of `docker-compose.yml`). Health: `docker compose ps` (worker pings itself).
- Seed fake data: `python -m hr_agent.seed --yes` (**destructive**: drops and recreates every table, see its docstring for the follow-up steps), then `python -m hr_agent.seed.documents`
- Index policy documents: `python -m hr_agent.modules.knowledge.ingest`
- Migrations: `alembic upgrade head`, `alembic check`
- Tests: `pytest`
