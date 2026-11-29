# Enterprise HR Agent — System Architecture & Implementation Plan

> **Stack:** LangChain Deep Agents (`deepagents`) · LangGraph · FastAPI · PostgreSQL + `pgvector` · Redis + Celery · S3/MinIO · LangSmith  
> **Source Specification:** [`hr_product_idea.md`](./hr_product_idea.md)

---

## 1. Executive Summary & Core Engineering Principles

This document defines the production system design, multi-agent architecture, FastAPI backend structure, data model, security controls, and phased implementation plan for an **AI-powered Virtual HR Department** covering all 15 HR functional domains.

### Non-Negotiable Architectural Principles

1. **Strict Separation of Responsibilities**
   * **LLM / Deep Agents** = Intent understanding, multi-step planning, subagent delegation, synthesis, and natural language interaction.
   * **Python Domain Services** = Deterministic business logic (leave accrual math, payroll formulas, tax slabs, RBAC checks, Bangladesh Labour Act rule validation).
   * **PostgreSQL** = Single authoritative source of truth for all transactional HR data, approvals, and audit logs. Never store transactional state solely in agent memory or Markdown files.
   * **Human-in-the-Loop (HITL)** = Mandatory control gate for every sensitive HR action (leave exceptions, payroll disbursement, hiring/rejection, salary revisions, terminations, disciplinary/grievance resolutions).
2. **Hierarchical Multi-Agent Design (1 Supervisor + 7 Subagents)**
   * Instead of 15 independent agents (which causes routing ambiguity, context bloat, and high token cost), the 15 HR departments are consolidated into **7 cohesive specialized subagents** orchestrated by **1 HR Supervisor Agent** using LangChain Deep Agents' built-in `task` tool.
3. **Zero-Trust Tool Execution**
   * Every tool receives an immutable `HRRequestContext` (`user_id`, `employee_id`, `role`, `department_id`, `permissions`) injected by FastAPI from the verified JWT — never trusted from LLM arguments.
4. **Progressive Context Disclosure**
   * Policies, department playbooks, workflows, and templates live in a virtual filesystem (`CompositeBackend`) and are loaded on demand via Deep Agents `skills` and `read_file`, keeping the Supervisor's context window lean.

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Clients["Client Layer"]
        Web["Web App & HR Dashboard"]
        Chat["Slack / MS Teams Bots"]
        Bio["Biometric / External Webhooks"]
    end

    subgraph Edge["API & Auth Layer (FastAPI)"]
        GW["FastAPI API Gateway\n(JWT AuthN · RBAC · Rate Limit)"]
        Stream["SSE Streaming Endpoint\n(astream + subgraphs=True)"]
        HITL_API["Approval & Resume API\n(Command resume)"]
        CRUD["HR REST APIs & File Upload"]
    end

    subgraph AgentCore["LangChain Deep Agents Runtime"]
        Sup["HR Supervisor Agent\n(create_deep_agent)"]
        Sub1["employee-operations"]
        Sub2["talent-acquisition"]
        Sub3["employee-development"]
        Sub4["hr-knowledge"]
        Sub5["employee-relations"]
        Sub6["workforce-intelligence"]
        Sub7["employee-lifecycle"]
        MW["Middleware Stack\n(RBAC Audit · PII Guard · HITL · Skills · Memory)"]
    end

    subgraph Domain["Deterministic Python Services"]
        Svc["HR Domain Services\n(Leave · Payroll · Attendance · Compliance · Approval Engine)"]
        RAG["Permission-Aware RAG\n(Docling/PyMuPDF + Hybrid Search)"]
        Sandbox["Isolated Analytics Sandbox\n(Read-Only SQL + Python Charts)"]
    end

    subgraph Async["Async & Proactive Layer"]
        Redis["Redis Broker & Cache"]
        Celery["Celery Workers\n(Batch CV Screening · Emails · PDFs)"]
        Beat["Celery Beat Scheduler\n(Proactive HR Monitors)"]
    end

    subgraph Storage["Persistence & Observability"]
        PG["PostgreSQL + pgvector\n(HR Tables · Checkpoints · Store · Embeddings)"]
        Obj["Object Storage (S3 / MinIO)\n(CVs · NIDs · Contracts · Reports)"]
        LS["LangSmith\n(Tracing · Evals · Latency/Cost)"]
    end

    Clients --> GW
    GW --> Stream & HITL_API & CRUD
    Stream & HITL_API --> Sup
    Sup --> MW
    Sup -- "task tool" --> Sub1 & Sub2 & Sub3 & Sub4 & Sub5 & Sub6 & Sub7
    Sub1 & Sub2 & Sub3 & Sub5 & Sub7 --> Svc
    Sub4 --> RAG
    Sub6 --> Sandbox
    Svc & RAG & Sandbox --> PG
    Svc & CRUD --> Obj
    Svc & CRUD --> Redis --> Celery
    Beat --> Redis
    Celery --> Svc
    AgentCore -. "Telemetry" .-> LS
```

---

## 3. Multi-Agent Architecture (LangChain Deep Agents)

### 3.1 Department-to-Subagent Mapping

All 15 HR departments from `hr_product_idea.md` map cleanly to **1 Supervisor + 7 Declarative `SubAgent`s**:

| Agent Name | HR Departments Covered | Core Responsibilities | Primary Tools / Systems |
|---|---|---|---|
| **`hr-supervisor`** *(Main Deep Agent)* | Central Intelligence & HR Administration | Intent classification, multi-step planning, delegating via `task`, consolidating multi-agent outputs, SLA/approval tracking | Built-in `task`, `ls`/`read_file`, `get_pending_approvals`, `get_org_chart` |
| **`employee-operations`** | Employee Management, Attendance & Shifts, Leave Management, Payroll & Benefits | Employee profiles, attendance/overtime summaries, leave balance & request submission, payroll validation & salary slips | Employee DB tools, Attendance tools, Leave tools, Payroll calculation tools |
| **`talent-acquisition`** | Recruitment & Hiring | Job descriptions, candidate search, CV parsing/scoring, interview scheduling, candidate comms, recruitment funnel metrics | CV parser, Candidate vector search, Calendar/Email tools, Recruitment DB |
| **`employee-development`** | Performance Management, Learning & Development | KPI tracking, appraisal summaries, PIP tracking, skill-gap analysis, training roadmaps & completion tracking | KPI/Appraisal tools, LMS/Training tools, Skill-gap analyzer |
| **`hr-knowledge`** | HR Documents, Compliance & Policies | Policy RAG (handbook, leave, payroll, overtime), HR letter generation, document expiry tracking, Bangladesh Labour Act compliance checks | Permission-filtered `pgvector` retriever, Template renderer, Compliance checker |
| **`employee-relations`** | Employee Relations, Internal Communication | Confidential grievance intake/routing, HR helpdesk FAQs, support tickets, company announcements, holiday/birthday reminders | Grievance case tools (restricted), Ticket tools, Notification/Email/Slack tools |
| **`workforce-intelligence`** | HR Analytics & Reporting, Workforce Planning | Headcount, attrition/turnover, absenteeism, payroll expenditure comparison, hiring forecasts, HTML/PDF executive reports | Read-only SQL tool (allowlisted views), Sandboxed Python analytics + chart generator |
| **`employee-lifecycle`** | Onboarding, Offboarding, Transfers | Multi-step onboarding/offboarding checklists, IT/Admin/Finance task coordination, asset returns, final settlement estimates, relieving/experience letters | Workflow task tools, Cross-department notification tools, Document checklist tools |

### 3.2 Exact LangChain Deep Agents Implementation Blueprint

Using the current `deepagents` Python API (`create_deep_agent`, `SubAgent`, `CompositeBackend`, `StateBackend`, `FilesystemBackend`, `StoreBackend`, `FilesystemPermission`) and LangGraph Postgres persistence (`AsyncPostgresSaver`, `AsyncPostgresStore`):

```python
from dataclasses import dataclass
from deepagents import create_deep_agent
from deepagents.backends import (
    CompositeBackend,
    FilesystemBackend,
    StateBackend,
    StoreBackend,
)
from deepagents.middleware.subagents import SubAgent
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres import AsyncPostgresStore


@dataclass(frozen=True)
class HRRequestContext:
    """Immutable run-scoped security context injected by FastAPI from JWT."""
    tenant_id: str
    user_id: str
    employee_id: str
    role: str                 # employee | manager | hr_exec | hr_manager | payroll_officer | sysadmin
    department_id: str
    permissions: frozenset[str]


def build_hr_supervisor(
    *,
    checkpointer: AsyncPostgresSaver,
    store: AsyncPostgresStore,
    company_context_dir: str,
):
    backend = CompositeBackend(
        default=StateBackend(),  # Thread-scoped scratchpad for drafts/reports
        routes={
            "/company/": FilesystemBackend(root_dir=company_context_dir),
            "/memories/": StoreBackend(
                namespace=lambda rt: (rt.context.tenant_id, "users", rt.context.user_id),
            ),
            "/org_memory/": StoreBackend(
                namespace=lambda rt: (rt.context.tenant_id, "org"),
            ),
        },
    )

    subagents: list[SubAgent] = [
        SubAgent(
            name="employee-operations",
            description=(
                "Handles employee profile queries, attendance records, shift schedules, "
                "leave balances, leave requests, and payroll calculations/salary slips."
            ),
            system_prompt=EMPLOYEE_OPS_PROMPT,
            tools=[
                get_employee, search_employees,
                get_attendance_summary, detect_attendance_anomalies,
                get_leave_balance, validate_leave_request, submit_leave_request,
                calculate_payroll_preview, get_salary_slip, execute_payroll_run,
            ],
            skills=["/company/skills/employee-operations/"],
            interrupt_on={
                "execute_payroll_run": True,
                "update_employee_salary": True,
            },
        ),
        SubAgent(
            name="talent-acquisition",
            description=(
                "Handles job descriptions, CV screening/matching, candidate shortlisting, "
                "interview scheduling, candidate emails, and recruitment funnel reports."
            ),
            system_prompt=TALENT_ACQ_PROMPT,
            tools=[
                create_job_vacancy, search_candidates, enqueue_batch_cv_screening,
                get_screening_results, check_interviewer_availability,
                schedule_interview, send_candidate_email,
            ],
            skills=["/company/skills/talent-acquisition/"],
            interrupt_on={
                "send_candidate_email": {
                    "allowed_decisions": ["approve", "edit", "reject"],
                    "when": lambda req: req.tool_call["args"].get("email_type") in {"offer", "rejection"},
                },
            },
        ),
        SubAgent(
            name="hr-knowledge",
            description=(
                "Answers HR policy/handbook questions via permission-aware RAG, generates "
                "approved HR letters, tracks expiring documents, and runs labor compliance checks."
            ),
            system_prompt=HR_KNOWLEDGE_PROMPT,
            tools=[
                search_hr_documents, generate_hr_letter,
                find_expiring_documents, check_labor_compliance,
            ],
            skills=["/company/skills/hr-knowledge/"],
        ),
        SubAgent(
            name="employee-development",
            description=(
                "Manages employee KPIs, performance appraisals, PIPs, skill-gap analysis, "
                "and training/L&D recommendations."
            ),
            system_prompt=EMPLOYEE_DEV_PROMPT,
            tools=[
                get_employee_kpis, generate_appraisal_summary,
                analyze_skill_gaps, recommend_training, list_incomplete_mandatory_training,
            ],
            skills=["/company/skills/employee-development/"],
        ),
        SubAgent(
            name="employee-relations",
            description=(
                "Handles confidential employee grievances, workplace complaints, HR support "
                "tickets, announcements, and employee helpdesk queries."
            ),
            system_prompt=EMPLOYEE_RELATIONS_PROMPT,
            tools=[
                register_grievance, get_grievance_status,
                create_hr_ticket, send_hr_announcement, schedule_confidential_hr_meeting,
            ],
            skills=["/company/skills/employee-relations/"],
            interrupt_on={"send_hr_announcement": True},
        ),
        SubAgent(
            name="workforce-intelligence",
            description=(
                "Performs multi-step HR analytics, attrition/turnover analysis, payroll cost "
                "comparisons, workforce forecasting, and generates HTML/PDF management reports."
            ),
            system_prompt=WORKFORCE_INTEL_PROMPT,
            tools=[
                execute_readonly_hr_sql, run_analytics_script, generate_management_report,
            ],
            skills=["/company/skills/workforce-intelligence/"],
        ),
        SubAgent(
            name="employee-lifecycle",
            description=(
                "Orchestrates employee onboarding, offboarding, transfers, clearance checklists, "
                "IT/Admin/Finance notifications, and final settlement estimates."
            ),
            system_prompt=EMPLOYEE_LIFECYCLE_PROMPT,
            tools=[
                start_onboarding_workflow, start_offboarding_workflow,
                create_cross_dept_task, get_workflow_status,
                calculate_final_settlement_estimate, generate_exit_documents,
            ],
            skills=["/company/skills/employee-lifecycle/"],
            interrupt_on={
                "start_offboarding_workflow": True,
                "finalize_termination": True,
            },
        ),
    ]

    return create_deep_agent(
        model="google_genai:gemini-2.5-pro",  # Explicit model (or configurable via env)
        name="hr-supervisor",
        system_prompt=HR_SUPERVISOR_PROMPT,
        tools=[get_pending_approvals, get_org_chart, get_workflow_overview],
        subagents=subagents,
        memory=["/company/AGENTS.md", "/memories/preferences.md"],
        skills=["/company/skills/supervisor/"],
        backend=backend,
        middleware=[
            RBACPolicyMiddleware(),
            AuditTrailMiddleware(),
            PromptInjectionGuardMiddleware(),
        ],
        context_schema=HRRequestContext,
        checkpointer=checkpointer,
        store=store,
    )
```

> **Model Tiering Optimization:** Assign a strong reasoning model (e.g., Gemini Pro) to `hr-supervisor` and `workforce-intelligence`, and a fast/cost-effective model (e.g., Gemini Flash or Qwen) to high-volume subagents like `hr-knowledge`, `employee-relations`, and `employee-operations` via each `SubAgent(model=...)` parameter.

### 3.3 Multi-Agent Workflow Examples

#### Workflow A: Cross-Department Onboarding (Parallel Delegation)
```mermaid
sequenceDiagram
    actor HR as HR Manager
    participant API as FastAPI Gateway
    participant Sup as HR Supervisor
    participant LC as employee-lifecycle
    participant KN as hr-knowledge
    participant OPS as employee-operations
    participant REL as employee-relations
    participant DB as PostgreSQL + Celery

    HR->>API: "Prepare onboarding for new AI Engineer joining Dec 1"
    API->>Sup: astream(messages, context=HRRequestContext)
    par Parallel task() calls
        Sup->>KN: Retrieve onboarding policy & required docs
        KN-->>Sup: Policy checklist (NID, certs, tax form, contract)
    and
        Sup->>LC: Create onboarding workflow & checklist
        LC->>DB: Insert hr_tasks (IT laptop, email, desk, orientation)
        LC-->>Sup: Workflow ID + 8 tracked tasks
    and
        Sup->>OPS: Reserve employee profile & department assignment
        OPS->>DB: Create draft employee record (status=onboarding)
        OPS-->>Sup: Assigned EMP-248, Dept=Engineering
    end
    Sup->>REL: Send welcome packet & notify IT/Admin/Manager
    REL->>DB: Enqueue Celery notification jobs
    REL-->>Sup: Notifications queued
    Sup-->>API: Consolidated Onboarding Report + Task Tracker
    API-->>HR: Streamed summary & actionable links
```

#### Workflow B: Leave Request with Asynchronous Manager Approval
1. Employee asks: *"I want 3 days of casual leave starting Dec 10."*
2. `hr-supervisor` delegates to `employee-operations`.
3. `employee-operations` calls:
   * `get_leave_balance()` (employee ID taken from `runtime.context.employee_id`, **not** user text).
   * `validate_leave_request()` (Python service checks policy rules, blackout dates, and team overlap).
   * `submit_leave_request()` (creates `leave_requests` row with `status='pending'` and `approvals` row routed to reporting manager; enqueues manager notification via Celery).
4. **Never auto-approves** unless an explicit organizational rule table marks that leave type as auto-approvable.

---

## 4. Memory, Context Engineering & Virtual Filesystem

Using Deep Agents' `CompositeBackend`, memory is cleanly separated into **four tiers**:

| Memory Tier | Deep Agents Mechanism | Backing Store | Lifecycle & Isolation | What Lives Here |
|---|---|---|---|---|
| **1. Conversation & Execution State** | `checkpointer` + `StateBackend` | `AsyncPostgresSaver` | Per `thread_id` | Chat turns, tool outputs, paused HITL interrupt state, draft reports |
| **2. User-Scoped Memory** | `StoreBackend` mounted at `/memories/` | `AsyncPostgresStore` | Cross-thread, scoped to `(tenant_id, "users", user_id)` | Employee/HR user preferences, communication style, recurring report filters |
| **3. Organizational Context & Skills** | `FilesystemBackend` mounted at `/company/` (read-only) | Version-controlled files on disk / S3 sync | Org-wide, read-only for agents | `AGENTS.md`, department playbooks, workflow SOPs, letter templates, `SKILL.md`s |
| **4. Transactional & Workflow State** | Python Services + Tools | PostgreSQL relational tables | Permanent, ACID, RBAC-enforced | Employees, attendance, leaves, payroll, approvals, grievances, audit logs |

### Filesystem Context Layout (`/company/`)

```text
company_context/
├── AGENTS.md                          # Core HR Agent rules, escalation matrix, tone & safety policy
├── company_profile.md                 # Legal entity, working days, holidays, BD Labour Act applicability
├── skills/
│   ├── supervisor/SKILL.md            # Delegation rules & multi-department coordination protocol
│   ├── employee-operations/SKILL.md   # Attendance anomaly rules, leave policy SOP, payroll checks
│   ├── talent-acquisition/SKILL.md    # CV rubric scoring, bias-free screening, interview flow
│   ├── hr-knowledge/SKILL.md          # Citation format, letter template usage, compliance disclaimers
│   ├── employee-development/SKILL.md  # KPI rubrics, appraisal & PIP guidelines
│   ├── employee-relations/SKILL.md    # Grievance severity triage & strict confidentiality rules
│   ├── workforce-intelligence/SKILL.md# Approved SQL views, KPI definitions (attrition formula, etc.)
│   └── employee-lifecycle/SKILL.md    # Onboarding/offboarding checklists & clearance SLAs
└── templates/
    ├── appointment_letter.md.j2
    ├── salary_certificate.md.j2
    ├── experience_certificate.md.j2
    ├── relieving_letter.md.j2
    └── interview_invitation.md.j2
```

---

## 5. Tooling, Domain Services & Permission-Aware RAG

### 5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)

Every LangChain `@tool` is a **thin, typed adapter** that:
1. Extracts `HRRequestContext` from `ToolRuntime`.
2. Calls the corresponding Python service method (which enforces RBAC, runs deterministic business logic, writes to PostgreSQL, and records an audit log).
3. Returns a structured, concise response (never dumping raw sensitive tables into the LLM context).

```python
from langchain.tools import tool, ToolRuntime

@tool
async def submit_leave_request(
    leave_type: str,
    start_date: str,
    end_date: str,
    reason: str,
    runtime: ToolRuntime[HRRequestContext],
) -> dict:
    """Validate and submit a leave request for manager approval. Never approves directly."""
    ctx = runtime.context
    return await leave_service.submit_request(
        actor=ctx,
        employee_id=ctx.employee_id,  # Enforced from JWT context
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        reason=reason,
    )
```

### 5.2 Permission-Aware HR Document RAG (`hr-knowledge`)

* **Ingestion Pipeline (Celery Worker):**
  1. Upload PDF/DOCX via `POST /api/v1/documents/upload` → store original in S3/MinIO.
  2. Parse with **Docling** (primary, preserves tables/clauses) with **PyMuPDF** fallback.
  3. Chunk semantically by policy section/clause with metadata: `document_id`, `version`, `effective_date`, `category`, `classification` (`public | internal | confidential | restricted`), `allowed_roles`, `owner_employee_id`, `department_id`.
  4. Embed and store in PostgreSQL `pgvector` (`document_chunks` table) alongside full-text `tsvector` index for **hybrid search (BM25 + vector cosine + RRF)**.
* **Pre-Retrieval ACL Filtering (Critical Security Rule):**
  * The SQL query filters `allowed_roles` and `owner_employee_id` **inside the `WHERE` clause before vector ranking**, ensuring a general employee can never retrieve another employee's salary certificate, contract, or disciplinary file.
* **Version & Conflict Detection:**
  * Only `is_active = TRUE` documents are retrieved by default; a dedicated compliance tool compares active vs superseded versions to flag conflicting clauses.

### 5.3 Safe Analytics Execution (`workforce-intelligence`)

* **Never grant the LLM raw table write access or direct access to PII columns.**
* Create a dedicated PostgreSQL read-only role (`hr_analytics_ro`) with access **only** to curated SQL views (e.g., `v_headcount_by_dept`, `v_attrition_monthly`, `v_attendance_summary`, `v_payroll_dept_aggregates`).
* Validate every generated SQL query with `sqlglot` (AST must be a single `SELECT`, zero DDL/DML, mandatory `LIMIT`, statement timeout `5s`).
* Run Python chart/report generation inside an **isolated sandbox container** (no network, no DB credentials, memory/CPU limits) that reads only the already-authorized CSV/JSON dataset and outputs PNG/HTML/PDF to S3.

---

## 6. FastAPI Backend Architecture

### 6.1 Repository & Module Structure

```text
HR_AGENT/
├── pyproject.toml
├── docker-compose.yml
├── alembic.ini
├── migrations/                        # Alembic DB migrations
├── company_context/                   # Read-only AGENTS.md, skills/, templates/
├── src/
│   └── hr_agent/
│       ├── main.py                    # FastAPI app factory + lifespan (PG pool, checkpointer, store, agent)
│       ├── config.py                  # Pydantic Settings (DB, Redis, S3, LLM keys, JWT, LangSmith)
│       ├── api/
│       │   ├── deps.py                # JWT auth, RBAC dependencies, HRRequestContext builder
│       │   ├── v1/
│       │   │   ├── chat.py            # POST /chat/stream (SSE), GET /threads, GET /threads/{id}
│       │   │   ├── approvals.py       # GET /approvals/pending, POST /approvals/{id}/decide (HITL resume)
│       │   │   ├── employees.py       # Employee CRUD & org chart endpoints
│       │   │   ├── documents.py       # Upload, index, download HR docs & CVs
│       │   │   ├── recruitment.py     # Vacancies, batch CV upload, screening status
│       │   │   ├── webhooks.py        # Biometric attendance, Slack, MS Teams webhooks
│       │   │   └── health.py          # /healthz, /readyz
│       ├── agents/
│       │   ├── supervisor.py          # build_hr_supervisor() using create_deep_agent
│       │   ├── subagents/             # 7 subagent specs & prompts
│       │   ├── middleware/            # RBACPolicyMiddleware, AuditTrailMiddleware, PromptInjectionGuard
│       │   └── tools/                 # Domain-grouped @tool adapters
│       ├── services/                  # Deterministic business logic layer
│       │   ├── rbac_service.py
│       │   ├── employee_service.py
│       │   ├── attendance_service.py
│       │   ├── leave_service.py
│       │   ├── payroll_service.py
│       │   ├── recruitment_service.py
│       │   ├── performance_service.py
│       │   ├── lifecycle_service.py
│       │   ├── grievance_service.py
│       │   ├── compliance_service.py
│       │   ├── approval_service.py
│       │   ├── rag_service.py
│       │   └── audit_service.py
│       ├── db/
│       │   ├── session.py             # Async SQLAlchemy engine & session factory
│       │   ├── models/                # SQLAlchemy ORM models (all HR entities)
│       │   └── repositories/          # Clean data access layer
│       ├── workers/
│       │   ├── celery_app.py          # Celery + Redis config
│       │   ├── tasks/                 # cv_screening.py, doc_indexing.py, notifications.py, reports.py
│       │   └── schedules.py           # Celery Beat proactive HR jobs
│       └── integrations/              # SMTP/SES email, Google/MS Calendar, Slack/Teams, S3/MinIO
└── tests/
    ├── unit/                          # Service logic, RBAC, leave/payroll math
    ├── integration/                   # FastAPI + Testcontainers PostgreSQL
    └── evals/                         # LangSmith golden datasets per subagent
```

### 6.2 FastAPI Lifespan & SSE Streaming Pattern

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres import AsyncPostgresStore
from psycopg_pool import AsyncConnectionPool

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncConnectionPool(settings.DATABASE_URL_PSYCOPG, open=False) as pool:
        await pool.open()
        checkpointer = AsyncPostgresSaver(pool)
        store = AsyncPostgresStore(pool)
        await checkpointer.setup()
        await store.setup()

        app.state.db_pool = pool
        app.state.hr_agent = build_hr_supervisor(
            checkpointer=checkpointer,
            store=store,
            company_context_dir=settings.COMPANY_CONTEXT_DIR,
        )
        yield
```

* **`POST /api/v1/chat/stream`**: Streams Server-Sent Events (`text/event-stream`) from `agent.astream(..., stream_mode=["messages", "updates", "custom"], subgraphs=True, context=hr_context, config={"configurable": {"thread_id": thread_id}})`:
  * `token` events → live assistant response streaming.
  * `subagent_progress` events → real-time UI indicator (*"Screening CVs…"*, *"Checking leave policy…"*).
  * `interrupt` events → pauses execution and renders an approval card in the UI when a tool hits `interrupt_on`.
* **`POST /api/v1/approvals/{approval_id}/decide`**:
  * Verifies the caller has approval authority for that `approval_id` (e.g., direct manager or HR Manager).
  * Atomically updates the `approvals` table + writes an immutable `audit_logs` entry.
  * If linked to a paused LangGraph thread, resumes execution via `Command(resume={"decisions": [{"type": decision, ...}]})`.

### 6.3 Proactive HR Operations (Celery Beat)

What turns this from a reactive chatbot into a virtual HR department is scheduled background monitoring:

| Scheduled Job | Frequency | Action |
|---|---|---|
| `check_probation_endings` | Daily 09:00 | Finds employees within 7 days of probation end without manager evaluation → notifies Manager & HR |
| `check_expiring_contracts` | Daily 09:15 | Flags contracts/IDs expiring in 30 days → creates `hr_tasks` + notifies HR |
| `detect_missing_checkouts` | Daily 20:00 | Scans attendance logs for missing check-outs or repeated late arrivals → notifies employee/manager |
| `remind_pending_approvals` | Every 24h | Reminds managers of leave/onboarding/payroll approvals pending > 48h |
| `mandatory_training_reminders` | Weekly Mon | Identifies employees behind on compliance/onboarding training |
| `monthly_hr_digest` | 1st of month | Triggers `workforce-intelligence` to build executive HTML/PDF report |

---

## 7. PostgreSQL Data Model & Entity Relationships

PostgreSQL (`16+`) with `pgvector` serves both transactional HR data and semantic retrieval.

```mermaid
erDiagram
    departments ||--o{ employees : contains
    designations ||--o{ employees : defines
    employees ||--o{ employees : "reports_to"
    employees ||--o{ employment_history : has
    employees ||--o{ attendance_records : logs
    employees ||--o{ leave_balances : holds
    employees ||--o{ leave_requests : submits
    employees ||--o{ payroll_records : receives
    employees ||--o{ salary_history : tracks
    employees ||--o{ performance_reviews : evaluated_in
    employees ||--o{ training_records : completes
    employees ||--o{ grievances : files
    employees ||--o{ hr_tasks : assigned_to
    job_vacancies ||--o{ applications : receives
    candidates ||--o{ applications : submits
    applications ||--o{ interviews : schedules
    documents ||--o{ document_chunks : "split_into (pgvector)"
    approvals ||--o{ audit_logs : recorded_in
```

### Core Tables & Key Fields

| Domain | Tables | Key Design Notes |
|---|---|---|
| **Core HR** | `employees`, `departments`, `designations`, `employment_history` | Soft-delete (`archived_at`), `employee_code` (`EMP-102`), encrypted sensitive columns (NID, bank account) |
| **Time & Leave** | `attendance_records`, `shift_schedules`, `leave_policies`, `leave_balances`, `leave_requests` | Optimistic locking on `leave_balances`; unique constraint on `(employee_id, work_date)` |
| **Payroll** | `payroll_runs`, `payroll_records`, `salary_history` | `payroll_runs.status` state machine (`draft → validated → approved → disbursed`); immutable once `disbursed` |
| **Recruitment** | `job_vacancies`, `candidates`, `applications`, `interviews` | `applications.match_score`, `missing_skills_json`, `screening_summary`; CV files stored in S3 |
| **Performance & L&D** | `kpi_definitions`, `performance_reviews`, `training_programs`, `training_records` | Supports self-assessment, manager rating, PIP status, and skill-gap mapping |
| **Knowledge & RAG** | `documents`, `document_chunks` | `embedding vector(1536)` + `tsvector` + ACL columns (`classification`, `allowed_roles`, `owner_employee_id`) |
| **Relations & Workflow** | `grievances`, `hr_tickets`, `hr_tasks`, `approvals`, `audit_logs` | `grievances` encrypted & restricted to designated HR officers; `approvals` stores `langgraph_thread_id` for HITL resume; `audit_logs` is append-only |
| **LangGraph Persistence** | `checkpoints`, `checkpoint_writes`, `store` | Managed automatically by `AsyncPostgresSaver.setup()` and `AsyncPostgresStore.setup()` |

---

## 8. Security, RBAC, Compliance & Governance

### 8.1 Role-Based Access Control (RBAC Matrix)

| Role | Employee Data | Attendance & Leave | Payroll | Recruitment | Grievances | Approvals |
|---|---|---|---|---|---|---|
| **Employee** | Self only | Self only (submit leave) | Own salary slips only | Internal job board | File & view own | None |
| **Manager** | Direct/indirect reports | Team attendance & leaves | None | Interview feedback (assigned) | None | Team leave & appraisals |
| **HR Executive** | Org profiles (non-salary) | Org attendance & leaves | None | Full operational | Triage assigned cases | Operational tasks |
| **HR Manager** | Full org HR data | Full org | Summary view | Full + hiring approval | Full confidential access | Leave exceptions, hiring, lifecycle |
| **Payroll Officer** | Compensation & bank info | Overtime/unpaid leave feed | Full calculation & slips | None | None | Payroll prep (disbursement needs Finance/Director sign-off) |
| **System Admin** | Technical config only | None | None | None | None | Technical ops only (no automatic HR PII access) |

### 8.2 Defense-in-Depth Controls

1. **Tool-Level Authorization:** Every service function checks `rbac_service.authorize(actor=ctx, resource=..., action=...)` independently of the LLM prompt.
2. **Two-Layer Human-in-the-Loop:**
   * **Synchronous HITL (`interrupt_on`):** Used when an HR Manager or Payroll Officer triggers a high-impact action in chat (e.g., *"Execute November payroll"*, *"Send rejection emails"*, *"Start termination offboarding"*). The agent pauses, displays exact parameters, and waits for `approve` / `edit` / `reject`.
   * **Asynchronous HITL (`approvals` table):** Used when an employee triggers a request that another person must approve later (e.g., employee submits leave → manager approves hours later via dashboard/Slack).
3. **Prompt Injection Defense (Uploaded CVs & Documents):**
   * All uploaded CVs and external documents are treated as **untrusted data**.
   * `PromptInjectionGuardMiddleware` wraps retrieved document/CV chunks in explicit `<untrusted_document>` delimiters, strips hidden instructions/zero-width characters during Docling ingestion, and forbids the `talent-acquisition` subagent from invoking state-mutating tools solely based on text inside a CV.
4. **Bangladesh Labour Act Compliance Engine:**
   * Configurable statutory rule set (working hours, overtime multiplier, annual/casual/sick/maternity leave minimums, probation & notice period rules) versioned and signed off by HR/legal counsel.
   * Every compliance output includes a mandatory disclaimer flagging potential non-compliance for qualified HR/legal review rather than acting as legal counsel.
5. **Immutable Audit Trail:**
   * `AuditTrailMiddleware` + service-layer hooks log every sensitive read (salary, grievance, NID) and every write/approval with `actor_id`, `role`, `tool_name`, `target_entity`, `before_hash`, `after_hash`, `approval_id`, and `timestamp`.

---

## 9. Observability, Testing & Deployment

### 9.1 Observability
* **LangSmith:** Full trace tree from `hr-supervisor` → `SubAgent` → tool calls → token usage, latency, and cost per department.
* **Application Telemetry:** OpenTelemetry + structured JSON logs (`structlog`) with `request_id`, `thread_id`, and `tenant_id` correlation.

### 9.2 Testing Strategy
* **Unit Tests (`pytest`):** Deterministic tests for leave balance math, payroll/overtime/tax formulas, RBAC matrix enforcement, and SQL AST validator (must reject `UPDATE`/`DELETE`/unauthorized tables).
* **Integration Tests:** FastAPI `AsyncClient` + ephemeral PostgreSQL (`pgvector`) verifying end-to-end auth, document ACL isolation (Employee A cannot retrieve Employee B's contract), and HITL interrupt → `Command(resume=...)` flows.
* **Agent Evals (LangSmith Datasets):** Golden prompt suites per subagent measuring:
  * Routing accuracy (Supervisor delegates to the right subagent).
  * Tool-call correctness & zero unauthorized data leakage.
  * Prompt-injection resistance on adversarial CVs.

### 9.3 Deployment Topology
* **Containerized Stack (`Docker Compose` for dev/staging → `Kubernetes` for prod):**
  * `nginx` (TLS termination, SSE buffering disabled via `X-Accel-Buffering: no`)
  * `api` (FastAPI + Uvicorn/Gunicorn async workers)
  * `celery-worker` (separate queues: `default`, `cv_screening`, `notifications`)
  * `celery-beat` (single replica for proactive monitors)
  * `postgres` (PostgreSQL 16 + `pgvector` + automated encrypted backups)
  * `redis` (broker + rate limiting + short-lived cache)
  * `minio` / S3 (encrypted object storage)

---

## 10. Phased Implementation Roadmap (MVP → Full Enterprise)

Build incrementally so every phase delivers verifiable business value without boiling the ocean.

| Phase | Scope & Deliverables | Subagents Active | Exit Criteria |
|---|---|---|---|
| **Phase 0: Foundation** *(Week 1–2)* | Repo setup, FastAPI skeleton, JWT + RBAC middleware, PostgreSQL + `pgvector` + Alembic, `AsyncPostgresSaver` + `AsyncPostgresStore`, LangSmith wiring, Docker Compose | `hr-supervisor` (skeleton) | Authenticated SSE `/chat/stream` works end-to-end with persisted threads |
| **Phase 1: HR Knowledge Assistant** *(Week 3–4)* | Docling/PyMuPDF ingestion, hybrid `pgvector` RAG with document-level ACLs, `/company/` skills & templates, HR letter generation | + `hr-knowledge` | Employees get grounded policy answers with citations; cross-user document leak tests pass 100% |
| **Phase 2: Employee Operations & Leave** *(Week 5–6)* | Employee master DB, attendance queries, leave balance/validation service, async Manager Approval Engine, SSE approval cards | + `employee-operations` | Employees query profile/attendance/leave & submit leave; managers approve/reject via API |
| **Phase 3: Recruitment Assistant** *(Week 7–8)* | Job vacancies, batch CV screening via Celery, candidate vector search, match scoring, interview scheduling, HITL on offer/rejection emails | + `talent-acquisition` | Screen 100 CVs asynchronously against a JD; prompt-injection CV tests pass |
| **Phase 4: HR Analytics & Reporting (MVP Complete)** *(Week 9–10)* | Read-only SQL views + `sqlglot` validator, sandboxed Python chart/HTML/PDF report generator | + `workforce-intelligence` | Generate monthly HR & recruitment management reports safely with zero write SQL |
| **Phase 5: Employee Lifecycle & Relations** *(Week 11–13)* | Multi-department onboarding/offboarding checklists, cross-dept task tracking, confidential grievance intake, Slack/Teams integration | + `employee-lifecycle`, `employee-relations` | End-to-end onboarding & offboarding workflows track IT/Admin/Finance tasks to completion |
| **Phase 6: Payroll, Performance & Proactive Ops** *(Week 14–16)* | Payroll calculation & discrepancy detection (HITL disbursement), KPI/appraisal/L&D skill-gap engine, Bangladesh Labour Act compliance checks, Celery Beat proactive monitors | + `employee-development` (All 7 active) | Proactive probation/contract/checkout alerts running; full audit trail & LangSmith evals green |

---

## 11. Recommended Immediate Next Steps

1. Initialize the Python project (`pyproject.toml` with `uv`, FastAPI, `deepagents`, `langgraph-checkpoint-postgres`, `sqlalchemy[asyncio]`, `pgvector`, `celery`, `redis`, `alembic`).
2. Create `docker-compose.yml` for local **PostgreSQL (`pgvector/pgvector:pg16`) + Redis + MinIO**.
3. Scaffold Phase 0 (`main.py`, `HRRequestContext`, RBAC deps, initial Alembic migration, and `build_hr_supervisor`) and verify the first streamed conversation + LangGraph checkpoint persistence.
