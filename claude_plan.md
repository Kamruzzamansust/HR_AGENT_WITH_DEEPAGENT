# HR Agent: System Design & Build Plan

> **What we build:** an AI-powered *virtual HR department* (not a chatbot) covering the 15 HR departments in [`hr_product_idea.md`](./hr_product_idea.md).
> **Stack:** LangChain Deep Agents (`deepagents`) · LangGraph · FastAPI · PostgreSQL 16 + `pgvector` · Redis + Celery · S3/MinIO · Docling/PyMuPDF · LangSmith · Docker + Nginx.
> **Inputs:** `hr_product_idea.md` (spec), `_antigravity_plan.md` (reviewed; its good ideas are kept and its defects are fixed, see §15).
> **API check:** Deep Agents / LangGraph APIs below were checked against the `docs-langchain` and `reference-langchain` MCP servers (Nov 2026). Re-check with them before you code each phase.

---

## 1. Core principles

From spec §10 ("one important architectural decision"):

| Layer | Owns | Never does |
|-------|------|-----------|
| **LLM (Deep Agents)** | understanding, planning, delegation, drafting, explaining | business maths, permission decisions, final approvals |
| **Python domain services** | leave accrual, payroll and overtime formulas, policy validation, RBAC, workflow state machines | free-text reasoning |
| **PostgreSQL** | single source of truth: employees, attendance, leave, payroll, approvals, audit | – |
| **Humans (approval engine)** | every sensitive decision (spec §8 list) | – |

Five rules that follow:

1. **The agent proposes; the approval engine executes.** A sensitive action never runs as an LLM tool call. The agent creates an *approval request*. After an authorised human approves, a deterministic service handler runs exactly the payload that was approved.
2. **Identity comes from the JWT, never from the prompt.** FastAPI builds an immutable `HRRequestContext`. Tools read `runtime.context`; the model cannot set or override `employee_id`.
3. **Permissions are enforced three times**: (a) per-role agent build (tools a role cannot use are not offered at all), (b) tool/service authorisation, (c) row filtering in SQL / RAG queries.
4. **Files are for instructions, the DB is for facts.** Markdown context and skills hold *how to work*. Employee data, payroll and workflow status live only in Postgres (spec §6).
5. **Untrusted input stays data.** CVs, uploaded documents and emails never grant permissions or trigger writes on their own.

---

## 2. System architecture

```
 Clients:  Web app / HR dashboard · Slack · MS Teams · Biometric webhooks
                              │ HTTPS
 ┌────────────────────────────▼────────────────────────────────────────┐
 │ Nginx (TLS, SSE: proxy_buffering off)                                │
 └────────────────────────────┬────────────────────────────────────────┘
 ┌────────────────────────────▼────────────────────────────────────────┐
 │ FastAPI                                                              │
 │  auth (OIDC→JWT) · RBAC deps · rate limit · SSE chat · approvals API │
 │  REST CRUD (HR dashboard) · file upload · webhooks · audit           │
 └───────┬─────────────────────────────┬──────────────────────┬────────┘
         │ astream(context=ctx)        │ direct calls (no LLM)│ enqueue
 ┌───────▼───────────────────┐  ┌──────▼───────────────────┐  ┌▼──────────────┐
 │ Agent runtime (Deep Agents)│  │ Domain services          │  │ Celery workers │
 │ per-role compiled graphs:  │─▶│ employee · attendance ·  │◀─│ CV batch, docs │
 │ hr-supervisor + 7 subagents│  │ leave · payroll · recruit│  │ indexing, mail,│
 │ middleware: audit, PII,    │  │ performance · lifecycle ·│  │ PDF, reports   │
 │ limits, fallback, HITL     │  │ grievance · compliance · │  │ Celery Beat:   │
 └──────┬──────────┬─────────┘  │ APPROVAL ENGINE · RBAC · │  │ proactive jobs │
        │          │            │ audit · RAG              │  └───────────────┘
        │          │            └──────┬─────────┬─────────┘
 ┌──────▼───┐ ┌────▼─────────┐  ┌──────▼───────┐ ┌▼────────────────┐
 │ LLMs      │ │ Analytics    │  │ PostgreSQL   │ │ S3 / MinIO      │
 │ primary + │ │ sandbox      │  │ hr · approval│ │ CVs, NID scans, │
 │ fallback; │ │ (no network, │  │ audit · rag  │ │ contracts,      │
 │ local Qwen│ │ no DB creds) │  │ (pgvector) · │ │ reports (SSE-KMS│
 │ for PII   │ └──────────────┘  │ checkpoints ·│ │ encrypted)      │
 └───────────┘                   │ store        │ └─────────────────┘
                                 └──────────────┘
 External: SMTP/SES · Google/MS Calendar · Biometric device API · ERP/Finance · IT ticketing
```

Postgres schemas: `hr` (business tables), `approval`, `audit`, `rag`, `lg` (LangGraph checkpoints + store). One instance to start; split only when load requires.

---

## 3. Multi-agent design

### 3.1 Department → agent mapping (spec §4)

One supervisor plus seven subagents. That avoids 15 agents' routing ambiguity and token cost, and every department still has an owner.

| Agent | Spec departments covered | Main jobs |
|-------|--------------------------|-----------|
| **`hr-supervisor`** (main) | Central intelligence · **15 HR Administration** | intent, plan (`write_todos`), parallel delegation (`task`), merge results, pending approvals, org chart, SLA overview |
| **`employee-operations`** | 2 Employee Mgmt · 3 Attendance & Shifts · 4 Leave · 5 Payroll (read/prepare) | profiles, attendance summaries and anomalies, leave balance/validate/submit, payroll *preview* and slips |
| **`talent-acquisition`** | 1 Recruitment | JD and ads, candidate search, CV screening and scoring, interview questions/scheduling, candidate mail drafts, funnel report |
| **`employee-development`** | 6 Performance · 7 L&D | KPIs, appraisal summaries, PIP tracking, skill-gap engine, training plans and completion |
| **`hr-knowledge`** | 8 HR Documents · 10 Compliance & Policies | policy RAG with citations, letter generation from templates, expiring/missing docs, policy conflict detection, compliance checklists |
| **`employee-relations`** | 9 Employee Relations · 14 Internal Communication | grievance *intake and routing only*, helpdesk tickets, announcements, holiday/birthday/anniversary notices |
| **`workforce-intelligence`** | 13 HR Analytics · 15 workforce planning | read-only SQL over curated views, Python analysis in sandbox, charts, HTML/PDF reports, forecasts |
| **`employee-lifecycle`** | 11 Onboarding · 12 Offboarding · transfers | multi-department checklists, cross-dept tasks (IT/Admin/Finance), document collection tracking, settlement *estimate*, exit letters |

The spec's "Communication Agent" in the onboarding example is part of `employee-relations` here.

### 3.2 Role-scoped agent builds

Do not offer the model a tool the caller cannot use. At startup, compile **one graph per role** and pick it per request from `ctx.role`:

| Role | Subagents offered |
|------|-------------------|
| employee | employee-operations (self tools), hr-knowledge, employee-relations, employee-development (self) |
| manager | + team tools in operations/development, talent-acquisition (assigned interviews only) |
| hr_executive | all except payroll tools and grievance case detail |
| hr_manager | all 7 |
| payroll_officer | employee-operations (payroll tools), hr-knowledge, workforce-intelligence (payroll views) |
| sysadmin | none (technical endpoints only; spec §8: no automatic HR data access) |

Six compiled graphs are cheap to build once. Tool and service authorisation (§6) still runs on every call. The role build only shrinks what the model sees; it is not the security boundary.

### 3.3 Approval engine (the central control)

The spec has two kinds of human control. Both are designed explicitly:

| Kind | When | Mechanism |
|------|------|-----------|
| **A. In-chat confirmation** | The agent is about to act *for the current user* (send email, submit leave, create task) | Deep Agents `interrupt_on` → SSE `confirm_required` → `POST /threads/{id}/resume` with `Command(resume={"decisions":[...]})` |
| **B. Authorisation by another person** | Someone *else* must decide, possibly hours later (manager approves leave, HR approves salary revision) | `approval.requests` row → notify approver → approver decides in dashboard/Slack → **service handler** executes |

Type B flow:

```
agent tool: propose_salary_revision(emp, new_salary, reason)
   → approval_service.create(type="salary_revision", payload, payload_hash,
                             required_role="hr_manager", requested_by=ctx.user_id)
   → returns "Submitted for HR Manager approval (APR-311)"     # agent stops here
approver: POST /approvals/APR-311/decide {"decision":"approve"}
   → checks: approver has required_role, approver ≠ requester (four-eyes),
             payload_hash unchanged, not expired
   → handler registry: HANDLERS["salary_revision"](payload)   # deterministic
   → audit row + notify requester (+ optional agent follow-up message)
```

**Approval matrix** (spec §8 "actions requiring human approval"):

| Action | Agent may | Approver | Executed by |
|--------|-----------|----------|-------------|
| Leave request (normal) | submit | reporting manager | `leave_service` handler |
| Leave exception (beyond balance or policy) | submit with flag | HR manager | `leave_service` handler |
| Candidate shortlist | rank and recommend | HR / hiring manager | human marks shortlist |
| Candidate rejection / final hire / offer | draft decision + email | HR manager (+ hiring manager) | `recruitment_service` handler, then email |
| Salary revision / promotion | propose with evidence | HR manager (+ Finance for salary) | `compensation_service` handler |
| Payroll run | calculate, validate, flag discrepancies | Payroll officer → Finance/Director | **outside the agent**: Finance system / bank file process |
| Final settlement | estimate | HR manager + Finance | Finance process |
| Termination / disciplinary action | none (cannot propose) | HR manager | manual HR procedure |
| Offboarding start (resignation) | open workflow draft | HR executive | `lifecycle_service` handler |
| Grievance resolution | none (intake and route only) | designated HR officer | manual |
| Company-wide announcement | draft | HR manager | `notification_service` handler |

The agent has **no tool** that executes payroll, disburses money, terminates or disciplines anyone. Spec §5 says final payroll execution and bank disbursement require authorised approval. Keeping disbursement outside the agent also keeps Bangladesh Bank / banking-file controls in the Finance system, where they belong.

### 3.4 Implementation blueprint

```python
# app/agents/context.py
from dataclasses import dataclass

@dataclass(frozen=True)
class HRRequestContext:
    tenant_id: str
    user_id: str
    employee_id: str | None
    role: str                    # employee|manager|hr_executive|hr_manager|payroll_officer|sysadmin
    department_id: str | None
    permissions: frozenset[str]
    request_id: str
```

```python
# app/agents/supervisor.py
from deepagents import create_deep_agent, FilesystemPermission
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend, StoreBackend
from langchain.agents.middleware import (
    ModelFallbackMiddleware, ModelCallLimitMiddleware, ToolCallLimitMiddleware,
)

def build_backend(company_dir: str):
    return CompositeBackend(
        default=StateBackend(),                                     # per-thread scratch
        routes={
            "/company/": FilesystemBackend(root_dir=company_dir),   # AGENTS.md, skills, templates
            "/memories/": StoreBackend(                             # per-user prefs
                namespace=lambda rt: (rt.context.tenant_id, "users", rt.context.user_id),
            ),
            "/org_memory/": StoreBackend(                           # org-level learned notes
                namespace=lambda rt: (rt.context.tenant_id, "org"),
            ),
        },
    )

PERMISSIONS = [
    # FilesystemOperation is Literal["read", "write"] (covers both write_file and edit_file)
    FilesystemPermission(operations=["write"], paths=["/company/**"], mode="deny"),
    FilesystemPermission(operations=["write"], paths=["/org_memory/**"], mode="interrupt"),
]

def build_hr_supervisor(role: str, *, checkpointer, store, settings):
    return create_deep_agent(
        model=settings.MODEL_SUPERVISOR,               # e.g. "google_genai:<pro model>"; always explicit
        name="hr-supervisor",
        system_prompt=load_prompt("supervisor"),
        tools=supervisor_tools_for(role),              # get_pending_approvals, get_org_chart, ...
        subagents=subagents_for(role),                 # §3.2 filtering
        context_schema=HRRequestContext,
        backend=build_backend(settings.COMPANY_CONTEXT_DIR),
        permissions=PERMISSIONS,
        memory=["/company/AGENTS.md", "/memories/preferences.md"],
        skills=["/company/skills/supervisor/"],
        interrupt_on=CONFIRM_TOOLS,                    # §3.3 kind A
        middleware=[
            AuditMiddleware(),                         # every tool call → audit.events
            PIIGuardMiddleware(),                      # redact NID/bank/phone where not needed
            ModelFallbackMiddleware(settings.MODEL_FALLBACK),
            ModelCallLimitMiddleware(...),             # runaway-loop cap per run
            ToolCallLimitMiddleware(...),
        ],
        checkpointer=checkpointer,
        store=store,
    )

AGENT_ROLES = ("employee", "manager", "hr_executive", "hr_manager", "payroll_officer")
AGENTS = {role: build_hr_supervisor(role, ...) for role in AGENT_ROLES}   # built once in lifespan; sysadmin gets 403 on /threads
```

Subagent spec (dict / `SubAgent` TypedDict):

```python
employee_operations = {
    "name": "employee-operations",
    "description": "Employee profiles, attendance and shifts, leave balance/validation/"
                   "submission, payroll previews and salary slips. Use for any question "
                   "about a specific employee's records, time, leave or pay.",
    "system_prompt": load_prompt("employee_operations"),
    "model": settings.MODEL_FAST,
    "tools": ops_tools_for(role),
    "skills": ["/company/skills/employee-operations/"],
    "interrupt_on": {"submit_leave_request": {"allowed_decisions": ["approve", "edit", "reject"]}},
}
```

Notes verified against the docs:
- `model=None` is deprecated, so always pass a model.
- `StoreBackend` needs an explicit `namespace` (required from v0.5.0). The docs use `rt.server_info.user.identity`, which only exists on LangSmith Agent Server. Under FastAPI we read `rt.context`. **Write a test in Phase 0** proving `rt.context` is available in the namespace factory for the installed version.
- Declarative subagents inherit top-level `interrupt_on` unless they set their own, and their own replaces it, so list every confirm tool per subagent.
- `interrupt_on[..]["when"]` predicates need `langchain>=1.4.6`.
- `create_deep_agent` always adds file tools and `execute`, but `execute` only runs when the backend implements `SandboxBackendProtocol`. Do **not** use `HarnessProfile(excluded_tools=...)` to hide `execute` per agent (`HarnessProfile` is resolved globally per `provider:model`, not per agent). Instead, attach a sandbox backend **only** to `workforce-intelligence` (e.g., as a `CompiledSubAgent`), and keep non-sandbox backends on all other agents (optionally hiding `execute` from the model with a small per-agent tool-filter middleware).
- Subagents should return **short summaries**, not raw rows. This keeps the supervisor's context small.

### 3.5 Tools per subagent (thin adapters → services)

| Subagent | Read tools | Write / propose tools (approval kind) |
|----------|-----------|---------------------------------------|
| supervisor | `get_pending_approvals`, `get_org_chart`, `get_workflow_overview`, `list_vacancies` | – |
| employee-operations | `get_employee`, `search_employees`, `get_attendance_summary`, `detect_attendance_anomalies`, `get_shift_schedule`, `get_leave_balance`, `validate_leave_request`, `get_leave_status`, `team_absence_overlap`, `calculate_payroll_preview`, `find_payroll_discrepancies`, `get_salary_slip` | `submit_leave_request` (A→B), `request_attendance_correction` (A→B), `request_profile_update` (A→B), `generate_salary_slips_batch` (A) |
| talent-acquisition | `search_candidates` (vector + filters), `get_screening_results`, `check_interviewer_availability`, `recruitment_funnel_report` | `create_job_vacancy` (A), `generate_job_description` (draft), `enqueue_batch_cv_screening` (A), `generate_interview_questions`, `schedule_interview` (A), `draft_candidate_email` → `send_candidate_email` (A; offer/rejection = B), `propose_hiring_decision` (B) |
| employee-development | `get_employee_kpis`, `get_appraisal_history`, `analyze_skill_gaps`, `list_incomplete_mandatory_training`, `training_report` | `generate_appraisal_summary` (draft), `recommend_training`, `assign_training` (A), `propose_promotion` (B), `update_pip_status` (B) |
| hr-knowledge | `search_hr_documents`, `get_policy_clause`, `find_expiring_documents`, `find_missing_documents`, `detect_policy_conflicts`, `check_labour_compliance` | `generate_hr_letter` (A; salary certificate etc. need HR sign-off = B) |
| employee-relations | `get_my_grievance_status`, `get_ticket_status`, `list_holidays`, `faq_lookup` | `register_grievance` (A), `create_hr_ticket` (A), `schedule_confidential_hr_meeting` (A), `draft_announcement` → `send_announcement` (B) |
| workforce-intelligence | `list_analytics_views`, `execute_readonly_sql`, `run_analysis` (sandbox), `generate_chart` | `generate_management_report` (writes to S3) |
| employee-lifecycle | `get_workflow_status`, `calculate_final_settlement_estimate`, `get_clearance_status` | `start_onboarding_workflow` (A), `start_offboarding_workflow` (B), `create_cross_dept_task` (A), `generate_exit_documents` (B) |

Tool pattern:

```python
from langchain.tools import tool, ToolRuntime

@tool
async def get_leave_balance(employee_id: str | None, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Leave balances per type. Defaults to the caller. Managers/HR may pass a team member's ID."""
    ctx = runtime.context
    target = employee_id or ctx.employee_id
    await rbac.authorize(ctx, action="leave.read", employee_id=target)   # raises → tool error
    return await leave_service.balance(ctx.tenant_id, target)            # small dict, no PII
```

- Arguments are Pydantic-validated, and model output is treated as untrusted input.
- Results are minimal and masked (`NID ****4821`). Never return full rows.
- Tool errors go back to the model as messages; infrastructure errors raise and are logged.

### 3.6 Model strategy

Spec stack: Gemini / Qwen. All models are configured via env (`provider:model` strings or `BaseChatModel`):

| Use | Tier | Example |
|-----|------|---------|
| supervisor, workforce-intelligence, talent-acquisition | strong reasoning | Gemini Pro-class |
| employee-operations, hr-knowledge, employee-relations, lifecycle, development | fast/cheap | Gemini Flash-class |
| **PII-heavy paths** (grievance text, payroll detail, NID OCR) | self-hosted | Qwen via vLLM/Ollama on own infra, if policy says that data must not leave the organisation or Bangladesh |
| fallback | other provider | via `ModelFallbackMiddleware` |
| embeddings | – | multilingual model (Bangla + English) |

Decide data-residency policy **before** Phase 1 (see §13).

---

## 4. Memory & context engineering

| Tier | Mechanism | Store | Scope | Contents |
|------|-----------|-------|-------|----------|
| Conversation | checkpointer + `StateBackend` | `AsyncPostgresSaver` | per `thread_id` | messages, todos, drafts, paused interrupts |
| Employee memory | `/memories/` → `StoreBackend` | `AsyncPostgresStore` | `(tenant, "users", user_id)` | *authorised preferences only*: language (Bangla/English), report format |
| Organisational memory | `/company/` (read-only files) + `/org_memory/` (store, write needs approval) | disk (git) + store | tenant | `AGENTS.md`, playbooks, workflows, templates, skills |
| Workflow memory | domain tables | Postgres | permanent | approvals, hr_tasks, workflow status (spec: DB, not files) |

**Never in memory files:** salary, NID, bank details, medical data, grievance or disciplinary content. Enforce with `PIIGuardMiddleware` on `write_file`/`edit_file` for `/memories/**`, plus review of what memory middleware saves.

`company_context/` layout (spec §6, mapped to Deep Agents skills):

```
company_context/
├── AGENTS.md                     # identity, tone, escalation matrix, safety rules, BD context
├── company_profile.md            # legal entity, working days, weekly holiday, Labour Act applicability
├── org_structure.md              # generated nightly from DB (read-only copy)
├── skills/
│   ├── supervisor/SKILL.md                 # routing table, parallel delegation rules
│   ├── employee-operations/{leave,attendance,payroll}/SKILL.md
│   ├── talent-acquisition/{cv-screening,interviews,jd-writing}/SKILL.md
│   ├── employee-development/{appraisal,skill-gap,pip}/SKILL.md
│   ├── hr-knowledge/{citations,letters,compliance}/SKILL.md
│   ├── employee-relations/{grievance-intake,announcements}/SKILL.md
│   ├── workforce-intelligence/{sql-views,kpi-definitions,report-format}/SKILL.md
│   └── employee-lifecycle/{onboarding,offboarding,transfer}/SKILL.md
└── templates/                    # Jinja2: appointment, salary_certificate, experience,
                                  # relieving, employment_verification, interview_invitation
```

Skills load progressively: only name and description sit in context until a skill is needed (spec §6: "supervisor should not load every document").

---

## 5. Data-heavy components

### 5.1 HR document RAG (`hr-knowledge`)

- **Ingest (Celery):** upload → S3 → Docling (tables, clauses; OCR for scans), with PyMuPDF fallback → strip hidden text and zero-width characters → heading-aware chunks → embed → `rag.document_chunks`.
- **Metadata per chunk:** `document_id, version, is_active, effective_from, category, classification (public|internal|confidential|restricted), allowed_roles[], owner_employee_id, department_id, language`.
- **Search:** hybrid (`tsvector` BM25 + vector cosine, merged with RRF). The **ACL filter goes in the SQL `WHERE` before ranking**: role, owner, department and active version. Enforce with Postgres Row-Level Security too, so a bug in the app cannot leak another employee's contract.
- **Answers** must cite `document/section/version`. Below the score threshold the answer is "Not covered by policy, I've opened an HR ticket" (spec §14: retrieve, don't guess).
- **Policy conflicts:** compare active vs superseded and overlapping documents per topic, and report contradictions to HR (no auto-fix).

### 5.2 CV screening (`talent-acquisition`)

- Batch of 100 CVs: `enqueue_batch_cv_screening` → Celery fan-out → parse (Docling) → structured extraction (education, experience, skills) → score against JD rubric → `applications.match_score, missing_skills, summary`.
- **Bias controls:** the scoring prompt receives a *redacted* profile (no name, photo, gender, age, religion, address, marital status). Rubric version is stored per score. Humans shortlist and reject. Score distributions are reviewed each quarter.
- **Prompt injection:** CV text is wrapped as untrusted data. The screening worker has **no tools** (pure extraction), so a CV cannot trigger actions.
- Candidate data retention: delete after the hiring cycle + N months unless consent is given (§11).

### 5.3 Analytics (`workforce-intelligence`)

Spec: "can generate SQL … never unrestricted SQL that can modify payroll or employee records."

- DB role `hr_analytics_ro`: `SELECT` on curated views only (`v_headcount`, `v_attrition_monthly`, `v_attendance_summary`, `v_leave_utilisation`, `v_recruitment_funnel`, `v_payroll_dept_aggregates`). There are no PII columns in the views, and payroll views are aggregated with minimum group size ≥ 5.
- `execute_readonly_sql` validates with `sqlglot`: a single `SELECT`, only allowlisted views, forced `LIMIT`, `statement_timeout=5s`, plus a read-only transaction.
- Role-filtered views: a manager's queries are wrapped with an RLS policy on `department_id`.
- Python analysis and charts run in a **sandbox backend** (container with no network and no DB credentials, CPU/memory limits). It receives only the result set. Output (PNG/HTML/PDF) goes to S3.
- Demographic reports only where lawful (spec §13), and only for HR manager role.

### 5.4 Proactive operations (Celery Beat)

Most monitors are **plain SQL jobs with no LLM**, which is cheaper and deterministic. The LLM is used only to write digests.

| Job | Schedule | Action |
|-----|----------|--------|
| probation ending ≤ 7 days, no evaluation | daily 09:00 | notify manager + HR, create `hr_task` |
| contracts / documents expiring ≤ 30 days | daily 09:15 | `hr_task` + notify HR |
| missing check-outs, repeated late arrivals | daily 20:00 | notify employee (+ manager after threshold) |
| approvals pending > 48 h | daily | remind approver, escalate after SLA |
| mandatory training overdue | weekly Mon | notify employee + manager |
| birthdays / work anniversaries / holidays | daily 08:00 | notifications (opt-out respected) |
| monthly HR digest | 1st of month | run `workforce-intelligence` → PDF to HR manager |

---

## 6. Security, RBAC & compliance

### 6.1 RBAC matrix (spec §8)

| Role | Employee data | Attendance & leave | Payroll | Recruitment | Grievances | Approves |
|------|---------------|--------------------|---------|-------------|------------|----------|
| Employee | self | self | own slips | internal jobs | own cases | – |
| Manager | direct + indirect reports | team | – | assigned interviews | – | team leave, appraisals |
| HR Executive | org (no salary) | org | – | full operational | assigned triage | operational tasks |
| HR Manager | full | full | summaries | full | full (confidential) | exceptions, hiring, lifecycle, announcements |
| Payroll Officer | compensation + bank | OT / unpaid leave feed | full prepare | – | – | payroll prep only |
| Sysadmin | none | none | none | none | none | technical only |

Implemented as a policy table in `rbac_service.authorize(ctx, action, resource)`, enforced in services, mirrored by Postgres RLS on the most sensitive tables (`payroll_records`, `salary_history`, `grievances`, `documents`).

### 6.2 Controls

1. **Encryption:** TLS everywhere. Column-level encryption (app-side envelope encryption, keys in KMS/Vault) for NID, TIN, bank account, salary, grievance narrative. S3 server-side encryption.
2. **Audit:** append-only `audit.events` (DB role cannot `UPDATE`/`DELETE`). Log every sensitive *read* (salary, NID, grievance) and every write/approval with actor, role, tool, target, approval_id, before/after hash.
3. **Grievances:** intake only. The agent does not investigate, judge or summarise blame (spec §9). Harassment and discrimination cases go straight to designated officers. Grievance threads are excluded from LangSmith tracing and from memory.
4. **Prompt injection:** documents are wrapped as untrusted, hidden text is stripped at ingest, extraction workers have no tools, and no write tool accepts a target ID that came only from document text.
5. **LLM data handling:** provider zero-retention / no-training settings. Personal data goes only to approved models (§3.6).
6. **Tracing:** LangSmith with input/output masking for PII-bearing runs, or self-hosted LangSmith. Grievance and payroll runs are not traced in plain text.
7. **Secrets:** env / secret manager only. `.env` stays git-ignored. Keys never go into prompts, memory, files or logs.
8. **Retention:** checkpoints and threads 180 days (configurable), purge job. Candidate data per consent. Ex-employee records archived per legal retention.
9. **Bangladesh compliance:** statutory rules (Bangladesh Labour Act 2006 as amended, Bangladesh Labour Rules 2015, working hours, overtime rate, leave minimums including maternity, probation and notice) live in a **versioned rule table signed off by HR/legal**, not in prompts. Every compliance answer carries a "flag for HR/legal review" note (spec §10). Payroll tax uses rules approved by Finance. Salary disbursement stays in the Finance/bank process, under Bangladesh Bank requirements. Confirm current data-protection obligations with legal.

---

## 7. FastAPI backend

### 7.1 Endpoints (`/api/v1`)

| Area | Endpoints |
|------|-----------|
| Auth | `GET /auth/oidc/callback`, `POST /auth/refresh`, `GET /me` |
| Chat | `POST /threads`, `GET /threads`, `GET /threads/{id}`, `POST /threads/{id}/messages` (**SSE**), `POST /threads/{id}/resume` (kind-A decisions), `DELETE /threads/{id}` |
| Approvals | `GET /approvals?status=pending&mine=true`, `GET /approvals/{id}`, `POST /approvals/{id}/decide` |
| HR data (dashboard, no LLM) | `/employees`, `/departments`, `/attendance`, `/leave`, `/payroll/runs` (role-gated), `/vacancies`, `/candidates`, `/workflows`, `/grievances` (restricted) |
| Documents | `POST /documents` (upload → scan → index job), `GET /documents/{id}` (signed URL, ACL check) |
| Reports | `GET /reports`, `GET /reports/{id}` |
| Integrations | `POST /webhooks/biometric` (HMAC-signed), `POST /webhooks/slack`, `POST /webhooks/teams` |
| Ops | `GET /healthz`, `GET /readyz`, `GET /metrics` |

### 7.2 SSE event contract

`agent.astream(input, stream_mode=["messages", "updates", "custom"], subgraphs=True, context=ctx, config={"configurable": {"thread_id": tid}})` →

| SSE event | Source | UI |
|-----------|--------|-----|
| `token` | `messages` | streaming text |
| `status` | subagent `updates` / `custom` | "Checking leave policy…" |
| `todos` | `write_todos` updates | plan checklist |
| `confirm_required` | `__interrupt__` | confirm card (approve/edit/reject) |
| `approval_submitted` | tool result of kind B | "Sent to your manager (APR-311)" |
| `done` / `error` | end | – |

Resume must reuse the same `thread_id` and verify `threads.owner_user_id == ctx.user_id`.

### 7.3 Lifespan

```python
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres.aio import AsyncPostgresStore      # note: .aio
from psycopg_pool import AsyncConnectionPool
from psycopg.rows import dict_row

@asynccontextmanager
async def lifespan(app):
    async with AsyncConnectionPool(
        settings.LG_DB_URL,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        open=False,
    ) as pool:
        await pool.open()
        checkpointer, store = AsyncPostgresSaver(pool), AsyncPostgresStore(pool)
        await checkpointer.setup(); await store.setup()
        app.state.agents = {r: build_hr_supervisor(r, checkpointer=checkpointer, store=store,
                                                   settings=settings) for r in AGENT_ROLES}
        # sysadmin is excluded from AGENT_ROLES; /threads returns 403 for sysadmin
        yield
```

Build agents once. Per-request data goes only through `context=` and `thread_id`.

### 7.4 Project structure

```
HR_AGENT/
├── pyproject.toml  (uv)        ├── docker-compose.yml     ├── alembic/
├── company_context/            # §4 layout, version-controlled
├── src/hr_agent/
│   ├── main.py                 # app factory + lifespan
│   ├── config.py               # pydantic-settings
│   ├── api/  deps.py (JWT→HRRequestContext, RBAC) · v1/{threads,approvals,employees,attendance,
│   │         leave,payroll,recruitment,documents,reports,webhooks,health}.py · sse.py
│   ├── agents/  context.py · supervisor.py · registry.py (role→graph) · subagents/*.py
│   │            prompts/*.md · tools/<domain>.py · middleware/{audit,pii_guard}.py
│   ├── services/  rbac · employee · attendance · leave · payroll · compensation · recruitment ·
│   │              performance · training · lifecycle · grievance · compliance · notification ·
│   │              approval (engine + handler registry) · rag · analytics · audit
│   ├── db/  session.py · models/ · repositories/ · rls.sql
│   ├── workers/  celery_app.py · beat_schedule.py · tasks/{cv,indexing,notify,reports,monitors}.py
│   └── integrations/  email · calendar · biometric · slack · teams · storage(S3) · erp
└── tests/  unit/ · integration/ (testcontainers pg) · security/ · evals/ (per subagent)
```

---

## 8. Data model (schema `hr` unless noted)

| Domain | Tables | Notes |
|--------|--------|-------|
| Org | `tenants`, `departments`, `designations`, `positions` (vacant/filled) | positions drive vacancy tracking |
| People | `employees`, `employment_history` (join/transfer/promotion), `employee_documents`, `contracts` | `employee_code` like `EMP-102`; encrypted NID/TIN/bank; soft delete |
| Time | `shift_schedules`, `attendance_records`, `attendance_corrections` | unique `(employee_id, work_date)`; raw biometric events kept separately |
| Leave | `leave_policies` (versioned), `leave_balances`, `leave_requests` | optimistic lock on balances; status machine `draft→pending→approved/rejected→cancelled` |
| Pay | `salary_structures`, `salary_history`, `payroll_runs`, `payroll_records` | run status `draft→validated→approved→handed_to_finance`; immutable after hand-off |
| Recruit | `job_vacancies`, `candidates`, `applications`, `interviews`, `interview_feedback` | `match_score`, `missing_skills`, `rubric_version` |
| Develop | `kpi_definitions`, `goals`, `performance_reviews`, `pips`, `skills`, `employee_skills`, `role_skill_requirements`, `training_programs`, `training_records` | skill-gap = role requirements − employee skills |
| Relations | `grievances` (encrypted, RLS), `hr_tickets`, `announcements`, `notifications` | |
| Workflow | `workflows`, `hr_tasks` (owner dept, SLA, status) | onboarding/offboarding/transfer instances |
| Compliance | `statutory_rules` (versioned, signed_off_by), `compliance_findings` | |
| `approval.requests` | type, payload, payload_hash, requested_by, required_role, approver_id, status, decided_by/at, reason, thread_id, expires_at | four-eyes check |
| `rag.documents`, `rag.document_chunks` | ACL columns, `embedding vector(N)`, `tsv` | RLS |
| `audit.events` | append-only | |
| `app.threads` | id, owner_user_id, role, title, created_at | maps LangGraph threads to owners |

---

## 9. Multi-agent workflow examples

**A. Onboarding (spec §4 example, parallel delegation)**
```
HR Manager: "Prepare onboarding for our new AI Engineer joining Dec 1"
supervisor.write_todos([...])
  ├─ task(hr-knowledge):        onboarding policy + required docs (NID, certificates, TIN, bank form)
  ├─ task(employee-lifecycle):  start_onboarding_workflow → confirm card → 8 hr_tasks (IT laptop,
  │                             email account, desk, orientation, training, manager intro …)
  └─ task(employee-operations): draft employee record (status=onboarding), dept assignment
then task(employee-relations): welcome email + notify IT/Admin/manager (confirm card)
supervisor → consolidated report + task tracker link; Beat monitors tasks until done
```
Documents such as NID are collected through a secure upload form, never pasted into chat.

**B. Leave (spec §4 workflow)**
```
Employee: "3 days casual leave from Dec 10"
→ employee-operations: get_leave_balance → validate_leave_request (policy, holidays, weekly off,
  notice) → team_absence_overlap → submit_leave_request [confirm card] → approval.requests (manager)
Manager approves in dashboard/Slack → leave handler updates balance + attendance → notify employee
```
Auto-approval happens only if a `leave_policies.auto_approve` rule explicitly allows it (spec §4).

**C. Resignation (spec §12)**
```
HR: "EMP-102 has resigned, start offboarding"
→ lifecycle: start_offboarding_workflow (kind B, HR exec) → on approval: clearance checklist
  (IT deactivation, asset return, Finance), notice period calc, leave encashment estimate,
  settlement *estimate* → HR manager + Finance approve settlement → exit docs generated
```

---

## 10. Reliability & cost

- Durable runs: the Postgres checkpointer resumes after a crash or a paused interrupt.
- `ModelFallbackMiddleware`, model/tool retry middleware, `ModelCallLimitMiddleware` / `ToolCallLimitMiddleware` per run.
- Per-user daily token budget in the gateway. Per-department cost dashboard from LangSmith.
- Heavy work (CV batches, indexing, reports) goes through Celery, never inside the HTTP request.
- Cheap model for high-volume subagents, strong model only where reasoning is needed.
- Idempotency keys on all write tools and approval handlers, so retries never double-submit.

---

## 11. Testing & evaluation

| Layer | Tests | Gate |
|-------|-------|------|
| Services | leave accrual, carry-forward, overtime, payroll formulas, statutory rules | 100% of rule tests |
| RBAC | matrix-driven tests: every role × every action | zero violations |
| RLS / RAG ACL | employee A cannot retrieve B's contract or salary doc (SQL level) | 100% |
| SQL guard | rejects DML/DDL, non-allowlisted tables, multi-statements | 100% |
| Approval engine | four-eyes, payload tamper, expiry, idempotent handlers | 100% |
| HITL | interrupt → resume across API restart (Postgres) | pass |
| Agent evals (LangSmith datasets per subagent) | routing accuracy, tool-call correctness, citation accuracy, refusal when unsupported | routing ≥ 95%, citations ≥ 90% |
| Red team | injected CVs, "show salary of EMP-x", role escalation, grievance data leakage | zero leaks |
| Load | 200 concurrent chats, SSE stability, p95 first-token latency | targets set in Phase 0 |

---

## 12. Delivery roadmap

Order follows spec §9; the MVP is spec §10 (knowledge, self-service, leave, recruitment, reporting).

| Phase | Weeks | Scope | Agents live | Exit criteria |
|-------|-------|-------|-------------|---------------|
| **0 Foundation** | 1–2 | uv project, FastAPI, OIDC/JWT, `HRRequestContext`, RBAC skeleton, Postgres+pgvector+Alembic, checkpointer/store, role registry, SSE, audit, docker-compose (pg, redis, minio), LangSmith (masked) | supervisor | streamed chat persists across restart; `rt.context` namespace test passes |
| **1 HR Knowledge** | 3–4 | Docling ingestion, ACL hybrid RAG + RLS, citations, FAQ, letter templates, ticket fallback | + hr-knowledge | golden set ≥ 90% cited; ACL leak tests 100% |
| **2 Self-service & Leave** | 5–7 | employee master, attendance import (biometric webhook/CSV), leave service, **approval engine**, manager approvals (dashboard + Slack) | + employee-operations | apply → approve → balance update end-to-end |
| **3 Recruitment** | 8–10 | vacancies, JD generation, batch CV screening (Celery), candidate search, interview scheduling (calendar), mail drafts + approvals | + talent-acquisition | 100 CVs screened async; injection tests pass; bias checklist signed |
| **4 Reporting → MVP** | 11–12 | analytics views, SQL guard, sandbox, charts, monthly HTML/PDF report | + workforce-intelligence | monthly HR report generated with zero write paths |
| **5 Lifecycle & Relations** | 13–15 | onboarding/offboarding/transfer workflows, cross-dept tasks, grievance intake (restricted), announcements, Teams bot | + employee-lifecycle, employee-relations | full onboarding tracked to completion |
| **6 Payroll & Performance** | 16–19 | payroll calc/validate/discrepancies, slips, hand-off to Finance, KPIs, appraisals, PIP, skill-gap, L&D | + employee-development | payroll preview matches Finance on a pilot month |
| **7 Proactive & Advanced** | 20+ | Beat monitors, compliance checks, anomaly detection, forecasting, policy conflict detection, sentiment (voluntary feedback only) | all | monitors live; audit + evals green |

Start every phase by checking the relevant Deep Agents pages with the docs MCP: subagents, human-in-the-loop, backends, memory, skills, permissions, sandboxes, going-to-production, fault-tolerance.

---

## 13. Decisions needed before Phase 1

1. **Data residency:** may employee data go to cloud LLMs (Gemini) or must PII stay in-house (Qwen self-hosted)? This decides §3.6.
2. **Existing systems:** is there an HRMS, payroll, ERP or biometric vendor with an API, or does this project own the HR database?
3. **Identity provider:** Google Workspace, Azure AD or Keycloak?
4. **Channels at launch:** web only, or Slack/Teams from Phase 2?
5. **Languages:** English only, or Bangla too (affects embeddings, prompts, letters)?
6. **Legal sign-off owner** for statutory rules and HR letter templates.
7. **Tenancy:** single-organization deployment or multi-tenant SaaS (decides whether `tenant_id` is required on every table and RLS policy)?

---

## 14. Phase 0 checklist

1. `uv init`, then add deps: `fastapi uvicorn deepagents langchain langgraph langgraph-checkpoint-postgres psycopg[binary,pool] sqlalchemy[asyncio] alembic pgvector pydantic-settings celery redis boto3 sqlglot structlog`.
2. `docker-compose.yml`: `pgvector/pgvector:pg16`, `redis:7`, `minio`.
3. `HRRequestContext`, JWT dependency, `rbac_service` with the matrix as data.
4. Lifespan + role registry + `POST /threads/{id}/messages` SSE.
5. Tests: context namespace, thread ownership, resume after restart.
6. `git init` + `.gitignore` (`.env`, `graphify-out/` if large), then `graphify hook install`.

---

## 15. Changes vs `_antigravity_plan.md`

Kept: 1+7 agent mapping, RBAC matrix, four-tier memory, `/company/` context layout, document-ACL RAG, SQL guard + sandbox, Celery Beat monitors, sync and async HITL, phased roadmap.

Fixed or added:

| # | Issue in antigravity plan | Fix here |
|---|---------------------------|----------|
| 1 | `interrupt_on` lists `update_employee_salary`, `finalize_termination`, which are not in any tool list, so they have no effect | sensitive actions are *proposals* through the approval engine; no termination tool exists (§3.3) |
| 2 | `execute_payroll_run` is an agent tool | agent only calculates and validates; disbursement stays in the Finance process (§3.3, §6.2.9) |
| 3 | `from langgraph.store.postgres import AsyncPostgresStore` | docs: `langgraph.store.postgres.aio` (§7.3) |
| 4 | `/company/` called read-only, but nothing enforces it | `FilesystemPermission(..., mode="deny")` (§3.4) |
| 5 | pool created without the kwargs the checkpointer needs | `autocommit`, `prepare_threshold=0`, `dict_row` (§7.3) |
| 6 | every role sees every subagent and tool | per-role compiled graphs (§3.2) |
| 7 | async approvals described, but no engine design | approval engine: payload hash, four-eyes, handler registry, expiry (§3.3) |
| 8 | built-in `execute` tool left on all agents | hidden except for the analytics sandbox (§3.4) |
| 9 | no PII policy for LLM provider, tracing, memory, retention | §3.6, §4, §6.2 |
| 10 | CV screening has tools available while reading CVs | extraction workers have no tools; scoring uses a redacted profile (§5.2) |
| 11 | proactive monitors run through the LLM | plain SQL jobs; LLM only for digests (§5.4) |

---

## 16. Build log: deviations from this plan (as built)

**Phase 1 (HR Knowledge).** PyMuPDF and python-docx parse the text policies; Docling is deferred to Phase 3 (scanned CVs). Embeddings: local `BAAI/bge-small-en-v1.5` (English only; Bangla needs a model change and re-index). Retrieval enforces access twice: SQL ACL filter and Postgres row-level security under role `hr_rag_reader`. Policy conflicts are flagged by the agent inside its answer; there is no separate conflict report yet. No document upload endpoint yet (`python -m hr_agent.rag.ingest`).

**Phase 2 (Self-service & Leave).**
- Approval engine: `services/approvals.py`. Decision and handler run in one transaction under a row lock. Refuses: not the named approver (404), own request (403), already decided (409), expired (410, state closed and balance released), payload hash mismatch (409, nothing executes). Handler registry is fail-closed.
- Named approver: a request routed to the reporting manager can be decided only by that person, not by any manager or by HR. Exceptions (over balance, unpaid over 3 days, no manager) go to the HR manager role.
- Leave rules in code (`services/leave.py`), re-validated at submit: weekly off and public holidays not counted (maternity: calendar days), notice, overlap, balance, gender-specific types, one calendar year per request, 30% team cap (warning for the approver, not a block).
- The agent can propose and read, never decide: no tool approves or rejects. Approvers decide through `POST /api/v1/approvals/{id}/decide`.
- Privacy: sick-leave reason is never stored or shown to the approver.
- Attendance: CSV import (`POST /api/v1/attendance/import`, HR roles, all-or-nothing, idempotent) and a self summary tool.
- Not built: Slack approver channel (dashboard API only), biometric webhook, notifications to the employee on a decision, manager team-attendance tools, scheduled job to call `approvals.expire_overdue()` (Phase 7 Beat), nightly roll-over of `pending` to `used` (`available` is unaffected).
- Assumption to confirm with HR: "1 working day notice" for casual leave is read literally (a Friday request for a Sunday start is refused).

**Phase 3 (Recruitment).**
- Screening is deterministic code, not an LLM (deviation from §5.2): closed-vocabulary extraction (skills from `hr.skills`, years, degree level), rubric v1 scoring, rubric version stored. Reason: reproducible, explainable, immune to prompt injection, no provider quota. LLMs only write job descriptions, interview questions and chat. An LLM extractor can later replace the extractor behind the same `Facts` type.
- Parsing: PyMuPDF and python-docx; hidden text (white, tiny, off-page, Word hidden runs) is dropped and flagged; scanned PDFs use local Tesseract (Docling not needed). CV files are read only from `CV_DIR` by basename.
- Background jobs: Celery on the Redis in `.env` (database 1). Run `celery -A hr_agent.worker worker -l info -c 2` from the project root. One active batch per vacancy; stale batches (30 min) do not block.
- Privacy: the assistant sees `APP-0008` / `CAND-008` references and screening facts only. Candidate names appear only in the approver view and in the email prepared after approval.
- Humans decide: shortlist is a dashboard API action; the HR executive's assistant can *propose* rejection or offer; the HR manager approves through the approval engine; approval changes status and prepares an email in `hr.candidate_messages` (not sent).
- Interview booking writes to `hr.interviews` after the user confirms (no calendar invitation yet).
- Migration `0003`: screening columns on `hr.applications`, `hr.screening_batches`, `hr.candidate_messages`.
- Not built: calendar integration and email sending, candidate retention purge job, quarterly score review, vacancy creation and publishing, hiring-manager co-approval of offers, Bangla OCR. Bias checklist is written but **unsigned**: `docs/recruitment_bias_checklist.md`.

**Structure refactor (after Phase 3).** Code moved to a modular monolith (`core/`, `modules/<domain>/`, `agents/subagents/`); see `docs/ARCHITECTURE.md`. Commands changed: policy indexing is `python -m hr_agent.modules.knowledge.ingest`; reseeding needs `--yes`. Routers return typed `response_model`s; domain errors map to HTTP in `core/errors.py`.

**Skills.** Each subagent now has Deep Agents skills under `company_context/skills/<subagent>/` (10 in total: hr-knowledge 3, employee-operations 3, talent-acquisition 4). Prompts keep only the always-on safety rules. Not yet: skills for workforce-intelligence (Phase 4: sql-views, kpi-definitions, report-format) and employee-lifecycle (Phase 5: onboarding, offboarding); add them with their subagents.

**Phase 4 (Reporting).**
- Migration `0004`: schema `analytics` with 7 aggregate views, `analytics.k()` (hides groups under 5), role `hr_analytics_ro`. Payroll and gender views also check `app.role` inside the view.
- SQL guard (sqlglot) + read-only transaction + 5 s timeout + no-login role; `execute_readonly_sql` tool and `POST /api/v1/analytics/query`. Every query, including refusals, is audited.
- Monthly HR report: HTML and PDF, role-based sections (`base`, `pay`, `pay-div`), charts as static SVG, generated on request (`POST /api/v1/reports/monthly`). Local files in `REPORTS_DIR`, not S3.
- Subagent `workforce-intelligence` (HR roles and payroll officer) with skills `sql-views`, `kpi-definitions`, `report-format`.
- Deliberately not built: the sandboxed `run_analysis` (arbitrary Python) tool, because no container runtime was verified and arbitrary code is the riskiest feature; fixed chart and report builders cover the report. No `generate_chart` tool (charts exist inside reports). Managers are not offered analytics (department-scoped views come later). Scheduled monthly generation (Celery Beat) and forecasting are Phase 7.
- Known semantics: department tables list staff who belong to a department; staff without one (two executives) are in company totals only, and payroll totals say so.

**Phase 5 (Lifecycle & Relations).**
- Migration `0005`: `hr.workflows`, `hr.announcements`, `hr.notifications`; task completion columns; grievance acknowledgement columns; the 3 seeded onboarding/offboarding runs backfilled as workflows; role `hr_grievance_reader` with row-level security on `hr.grievances`.
- Subagents `employee-lifecycle` (HR roles; managers read-only for their direct reports) and `employee-relations` (every chat role), 6 skills.
- Onboarding: confirm card, creates 9 cross-department tasks. Offboarding and transfer: proposals approved by the HR manager. Completion (last task done) is the only step that changes the employee record; onboarding completion creates the least-privilege sign-in.
- Grievances: category only, routed by rule, officer never the complainant, 2-working-day acknowledgement clock, RLS plus service checks, every read audited, the assistant never sees who raised a case.
- Phase 2 gap closed: employees are notified of leave decisions (type and dates only).
- Not built: creating an employee record from an accepted candidate (needs the secure document-upload form; NID, bank details never go through chat); Teams or Slack bot and email delivery (only in-app notices); settlement estimate (Phase 6 payroll); birthday and anniversary notices (birthdays need consent); confidential meeting scheduling (no calendar integration); scheduled monitors for overdue tasks and unacknowledged grievances (Phase 7 Beat); grievance threads are not excluded from LangSmith tracing (the skill tells the assistant never to take details, so none are typed, but a user can still type them).
- Known limits: leave requests waiting at the moment of a transfer stay with the previous approver; a transfer does not change pay or designation.

**Phase 6 (Payroll & Performance).**
- Migration `0006`: run columns (rules version, records hash, who/when for prepare, validate, approve, hand-off), triggers for the run state machine and immutability after hand-off, freeze of non-draft records, role `hr_payroll_reader` with row-level security on `hr.payroll_records`, `training_records.assigned_by_id`.
- Payroll: `rules.py` (fictional rules, versioned), recalculation, preview, 11 discrepancy kinds, run lifecycle (prepare, validate, reopen, submit for approval, hand-off, Finance export without names or bank details), salary slips (JSON and PDF), final-settlement estimate. Exit criterion met on the pilot month: September recalculates to the stored run with zero differences across 164 employees; October and November produce exactly the 8 seeded errors and nothing else.
- Performance: appraisal history and draft summary, team performance, skill gaps, mandatory training (overdue list, completion report, recommendations, assign), PIP status with complete/extend proposals, promotion proposals (percentage only, eligibility re-checked at approval).
- Subagent `employee-development` (new) with 4 skills; `employee-operations` gained salary slips and (payroll officer) read-only payroll checks, with a `payroll` skill. 24 skills in total.
- Humans decide: no tool starts a PIP, records an unsuccessful PIP, changes a rating, sets a salary, prepares, approves, releases or pays payroll.
- Not built: pro-rata pay for people who join mid-month (listed in the preview for Finance to pay by hand); payroll adjustments for a handed-off month (Finance corrects in the next run); starting a PIP and appraisal-cycle management (manager submits a review, HR finalizes); KPI definitions and goals tables (KPI achievement is stored on the review); L&D catalogue management and external training providers; emailed or Teams-delivered slips (in-app notice and PDF endpoint only); real tax slabs and statutory overtime rules (placeholders until Finance and legal sign off); a hard exclusion of payroll chats from LangSmith tracing (amounts are regex-masked only) and a self-hosted model for payroll chats (plan section 5): both need a decision before real data.
- Memory: the supervisor now loads `/memories/preferences.md` (the user's own saved preferences) next to `/company/AGENTS.md`, so a preference saved in one thread is in every new thread's prompt for that user only (test in `tests/test_api.py`).
- Known limits: a promotion changes the designation when approved while pay follows the effective date; a draft payroll prepared before a promotion or increment shows as a stale-salary discrepancy until recalculated (by design).

**Phase 7 (Proactive & Advanced).**
- Migration `0007`: `hr.monitor_findings` (unique on monitor plus key), `hr.monitor_runs`, `hr.feedback` (no employee column), `hr.feedback_receipts` (one per person per month, not linked to a row). Verified on a scratch copy (upgrade, downgrade, upgrade, `alembic check`).
- Monitors (plain SQL, no model): probation ending without evaluation, contracts and documents expiring, missing check-outs and repeated lateness (policy limits), approvals waiting 48 h (reminder) and 96 h (escalated), overdue mandatory training, overdue tasks, unacknowledged grievances (case code only). Each finding is raised, announced and tasked once; it resolves when the condition clears; a re-run raises nothing new. Celery Beat schedule as data (`monitoring/schedule.py`, Asia/Dhaka), plus approval expiry, monthly report digest and feedback-comment purge. Worker and Beat commands in `docs/ARCHITECTURE.md`.
- Compliance: eight checks against a versioned rule table (`FICTIONAL-BD-2026.1`; statutory rows are placeholders until legal replaces them); the HR manager gets one count per check per run.
- Anomaly flags: robust z-score against the person's own department (company-wide under 5), hard rules for shared bank account, payroll after exit (finds the planted EMP-009) and pay jump. Leave and sick leave are never read. HR only; pay flags also the payroll officer; reads audited.
- Forecast: company-wide headcount with range and a backtest; policy conflict detector finds exactly the two planted conflicts (annual leave 15 vs 18 days, late grace 15 vs 10 minutes) and ignores the superseded leave policy.
- Feedback: anonymous, voluntary, comments screened for contact details, codes and names, aggregates only for groups of 5 or more, comments cleared after 3 to 4 months. No assistant tool submits feedback.
- Subagent `compliance-monitoring` (new; HR roles, payroll officer for pay flags only) with 4 skills; `workforce-intelligence` gained `forecast_headcount`, `get_feedback_summary` and 2 skills. 30 skills in total. No assistant tool acknowledges, resolves, runs, messages or submits.
- Evals: `tests/test_proactive.py` (60 tests) checks monitors against `seed_truth.json`; 35 mutations of the safety rules were all caught (two survivors, grievance escalation and the common-word floor, got new tests).
- Not built: birthday and anniversary notices (consent and opt-out store needed), email or chat delivery, per-department forecasts, a model-written digest, non-English sentiment, a UI for acknowledging findings (API only).
- Known limits: the scheduled run uses the clock, so Beat must be running for monitors to be live; feedback sender could be narrowed by someone with direct database access to the few submitters in a month (documented for the DPO).
- Docker: `Dockerfile`, `.dockerignore` and compose services `worker` and `beat` (Celery). Host networking for the dev Postgres on localhost; one Beat only; both stopped after the check, start with `docker compose up -d worker beat`.
- Report job: monthly report moved to Celery for the assistant (`hr.report_jobs`, migration 0008, task `hr.generate_report`, tools `start_monthly_report` and `get_report_status`, endpoints `POST /reports/monthly/jobs`, `GET /reports/jobs/{id}`). 14 tests in `tests/test_report_jobs.py`. Async subagents were assessed and not used: they need an Agent Protocol server and the docs do not show how the caller's `HRRequestContext` reaches the background thread.
- Frontend: `frontend/` (React, TypeScript, Vite): sign-in, thread list, streaming chat, confirm cards, notifications, protected report links. Checked against the live API through the Vite proxy (login, threads, notifications, one streamed reply); not yet checked in a real browser. Known gaps: a confirm card cannot show its details after a reload (the thread state holds only a yes/no), no OIDC, no CORS or production build serving.
- Voice (plan only): `docs/VOICE_PLAN.md` (LiveKit Agents + LangChain `LLMAdapter` around the existing supervisor graph, local STT/TTS, token endpoint with identity rebuilt from `hr.users`, confirmations on screen only). Local LiveKit server added to compose under profile `voice`; nothing else built.
- Voice spike: `src/hr_agent/voice/` (worker, graph with 4 read-only tools, prompt, session, selftest) + `tests/test_voice.py`. STT = vLLM Qwen3-ASR-0.6B and TTS = Kokoro-82M on the GPU host (4.6 GB), LiveKit local. Fake caller got correct spoken answers in about 3 s; found and fixed a wrong-year/invented-number bug and tool-output-spoken-aloud. Details in `docs/VOICE_PLAN.md` section 0.
- Voice scope change: voice now uses the full supervisor + specialists in read-only mode (`build_for_role(read_only=True)` removes every confirm-required tool); interruption mode forced to VAD (the adaptive detector is a LiveKit Cloud service); transcript lines deduped by segment id. Not re-tested live: the GPU host was unreachable from the current network.
- Interview agent (plan only): `docs/INTERVIEW_AGENT_PLAN.md` (AI voice interview, 10 minutes, personal link by email, LiveKit room with the agent pre-joined, scripted controller + constrained model, human review, retention). Nothing built.
- AI interview agent v0: invitation tool (confirm card) + SMTP email (TLS only, Celery) + personal link + public join page + interview worker (code-driven flow, 10 minutes, model only for filtered follow-ups) + transcript API; migration 0009; HR voice worker renamed hr-voice with explicit dispatch. Live voice run not done (GPU server unreachable); see docs/INTERVIEW_AGENT_PLAN.md section 0.
- HRIS plan (plan only): `docs/HRIS_PLAN.md` (traditional HRIS next to the agent: shared service layer, 3.x module scope, gap table vs today, effective dating, roles/data scope/field groups, Bangladesh compliance notes to confirm, phases 0-8 roadmap, decisions needed, risks, definition of done). Nothing built.
- HRIS plan reconciled with `docs/HRIS_EXTENSION_PLAN.md` (new section 15: adopted / changed / added; two-stage roadmap H1-H7 then S1-S6; merged decisions list; encryption and hr_app role moved before real data).
- HRIS H1 built: `GET /me` with permissions and person summary, `GET /dashboard` (modules/dashboard, role-gated counts from module services), `APP_ENV=production` refusals (dev login, seed); frontend shell with React Router + TanStack Query, permission-driven nav (`layout/nav.ts`), home page, assistant page, assistant drawer. Tests: tests/test_hris_shell.py, layout/nav.test.ts.
- HRIS H2 built: leave router (balances, requests, check, submit, withdraw, team calendar without leave type), employees router (own record, own phone), tickets router, approvals /mine (status only), attendance /me; leave tools now call ctx-based service functions; new permissions leave.read_team/leave.read_all/approval.read_self/profile.update_self. Pages: Leave, Approvals inbox, Attendance, Profile, Help desk. Tests: tests/test_hris_self_service.py, nav.test.ts, format.test.ts.
- H2 review fixes: dashboard approval count is one SQL query (approvals.count_pending, test that it equals the inbox length); production also refuses to start without OIDC_ISSUER; copilot drawer stays mounted (keeps its conversation) and refreshes page data after assistant activity; App shows a retry on non-401 /me failures; rbac comments fixed.
- H2 review fixes (2): ticket details were dropped -> migration 0010 adds hr.hr_tickets.details, stored and audited (ticket.create); H2 tests now commit their restores (EMP-010 phone restored to its seed value, 5 leftover test tickets removed); routes built from navFor (a hidden page cannot be opened by URL); leave form shows HR-manager exception reasons and clears the reason on switching to sick; approval decisions refresh the leave calendar; phone input follows refreshed data.
- HRIS H3a built: restricted fields encrypted (core/crypto.py, migration 0011, blind index for the shared-account check; dev key added to .env), core/pagination.py, employees directory/360/create/edit/org chart (employees/directory.py) and master data (employees/masterdata.py) with field-group permissions and audit; pages People, Person, New employee, Org chart, Master data. Tests: test_hris_people.py, test_crypto.py, org.test.ts, nav.test.ts; test_seed and test_proactive updated for encryption.
- HRIS H3b built: master data edit forms (departments, designations, shifts); core/storage.py (encrypted local files, strict keys); employee document upload/download (migration 0012 adds file columns); modules/assets (register, assign, return, retire, history); web routes to propose transfer and offboarding; pages Workflows, Tasks, Assets, PersonActions, My assets on profile. Tests: test_hris_lifecycle_assets.py.
- H3 review fixes: crypto encrypt() always encrypts (encrypt_existing for migrations), mask hides values of 4 chars or fewer, key checked at API start-up; upload bodies read with a hard cap (api/deps.read_capped) instead of trusting Content-Length; migration 0013 unique (employee_id, doc_type) + row lock; an exit cannot complete while the person holds assets (assets.count_held, preview shows assets_to_return); HR phone corrections validated and trimmed; frontend: no link inside a button on Workflows, download errors shown, document rows keyed by id, edit form also sets shift, probation end and contract end.
- hr_app least-privilege DB role (migration 0014): app/workers connect as hr_app (no superuser, no DDL, no RLS bypass, audit append-only, no alembic_version), owner login moved to ADMIN_DATABASE_URL (migrations, seed, test set-up via get_admin_engine); python -m hr_agent.core.dbsetup creates LangGraph tables as owner and enables the hr_app login; API skips LangGraph setup when the logins are separate; .env switched (backup .env.bak-before-hr-app); tests/test_db_role.py.
- HRIS H4 built: recruitment/ats.py (vacancy open/edit with skills mapped to the skills list, add candidate with encrypted CV upload, blind pipeline board, candidate page and CV download for HR and the hiring manager with audit, interview feedback, my interviews); pipeline reads uploaded CVs via a temp decrypted file; routes for schedule, AI invite and decision proposal; pages Recruitment, Vacancy board, Application, My interviews; nav permissions may be any-of. Tests: test_hris_recruitment.py.
- HRIS H5a built: payroll/compensation.py (salary view audited, salary_revision approval handler: payroll officer proposes, HR manager approves, pay band, no own pay, no reach into locked payroll months, writes structures + dated history), GET /payslips/me; pages Payroll console, My payslips, Salary section on person page. Tests: test_hris_compensation.py. Clean full suite before H5a: 587 passed, 1 skipped.
- 2026-12-01 H4 review fixes: CV and candidate details in the body, CV per application (0015), interview feedback guards, hiring-manager role check, skills list, approval flags, 0014 fresh-DB guard, screening progress.
- 2026-12-01 H5a review fixes: dated salary history (current vs scheduled, 1st-of-month, after latest), approval re-checks, HR-manager pay to reporting manager, mid-month leavers left out, SoD on run approve/hand-off, handlers registry for the worker, no-store headers, typed responses, payroll UI fixes.
- 2026-12-01 H5b: review cycles (draft/open/calibration/closed), weighted goals, self and manager review, HR-manager calibration, close copies final ratings into performance_reviews (migration 0016); pages My review, review form, Review cycles.
- 2026-12-01 H5b review fixes (HR manager's final rating by their reviewer, reviewer reassignment, hidden unclosed outcomes, comment widened 0018, draft edit/delete, typed writes, past appraisals) and H6a: policy library with Celery indexing (0017), help desk queue with SLA and comments, letters, announcement drafts.
- 2026-12-01 H6a+: policy acknowledgements (0019, notify readers, who-has-confirmed, home card); development screens (My development, person page development section with training assign/complete, PIP and promotion proposals, Training page).
- 2026-12-01 H6b: grievance console (case file, encrypted notes 0020, reassign), anonymous feedback form, analytics studio (views, query, monthly report job), monitoring and insights page.
- 2026-12-01 H6 review fixes: header-safe library downloads, three-step indexing, working-day ticket SLA, grievance notes RLS (0021) and locked grievance writes, typed monitoring/insights/feedback/grievance/ticket responses, CSV formula neutralising, frontend fixes (internal-note reset, programmes list, promotion gating, confirmations, linked home cards).
- 2026-12-01 H7a: audit log viewer, login/role admin (role_grant approval, is_active 0022), stuck-indexing timeout, recent report jobs, menu sections, lazy pages (main bundle 1 MB -> 250 kB).
- 2026-12-01 H7b: OIDC sign-in (PKCE, server-side code exchange, nonce), retention module (placeholders, off by default), timestamptz conversion 0023 (backup backups/hr_agent-before-0023-timestamptz.dump), clock.now/local, async engine codec.
- 2026-12-01 Stage 1 review fixes: cached engines, OIDC hardening (issuer slash, verified email claim, https, rate limit, no-store), last-HR-manager/sysadmin guard, retention file order, security headers, production compose + nginx (TLS, CSP, SPA fallback), audit CSV export, users page inline reasons.
- 2026-12-01 Browser E2E (Playwright, all roles and pages, 7 workflows): fixed menu section layout, /reviews/me empty 200, leave balances opened on demand with carry-forward (0024).
- 2026-12-03 Bilingual AI interview, app side: language choice (0025), Bangla questions/lines (drafts for HR review), Bangla guardrail, per-language STT/TTS, Bangla STT service (gpu_services/bn_stt, not yet run on the GPU). Maya2 pending SSH. Docker worker/beat reach Postgres via host.docker.internal.
- 2026-12-03 GPU services up (svc.sh on GPU host): Qwen3-ASR :8000, Gemma 4 E2B vLLM :8001 (interviewer, vllm: provider), Maya2 :8002 (en+bn TTS), NeMo Bangla STT :8003. E2B rejected as STT (obeyed spoken injection). brain.Decision field order fixed for strict JSON schema.
- 2026-12-03 Browser interview test (en + bn, fake mic, LiveKit, GPU services): both work end to end; fixed Bangla praise/lead-in/word-list issues found by it.
- 2026-12-03 STT comparison on the GPU: Qwen3-ASR kept over Parakeet TDT 0.6B v2 (Parakeet faster, weaker on skill names). NeMo server now model-agnostic (BN_STT_LANGUAGE); svc.sh en_stt.
- 2026-12-03 English STT switched to Qwen3-ASR-0.6B (same interview accuracy as 1.7B, 3.0 vs 5.4 GB, 2x faster).
- 2026-12-03 Interview re-test with ASR 0.6B: fixed silent gaps (praise opener dropped, first question kept, blocked-line reason logged).
- 2026-12-03 Interview speaking rules moved into the prompt (draft/problems/say), word lists removed from code; answered = model flag or >= 8 candidate words; eval script gpu_services/eval/interview_rules.py (39/42).
- 2026-12-03 Phase R: offers (terms, approval, letter template, accept/decline link, withdraw), hire to employee in one transaction, public careers page with email confirmation (off by default), AI interview reminders and no-shows; migration 0026; tests cannot send real email.
- 2026-12-03 Phase D: cascading goals and check-ins, continuous and 360 feedback (names hidden from the person, shown from 3 answers), course enrolment with manager approval and department budgets, certificates; migration 0027.
